"""V1 (integridad) contra la base y el almacen REALES: retencion y borrado de los videos (modulo 1).

Ataca la purga con Postgres y Supabase Storage de verdad: ni archivos huerfanos ni filas sin archivo, vencido invisible aunque no
se haya purgado (y en el borde exacto), ``--simular`` sin efectos, fallas del almacen, idempotencia, dos purgas a la vez, el comando
``flask purgar-grabaciones`` de punta a punta, ``GRABACIONES_DIAS`` cambiado despues, los limites conocidos (ficha borrada a mano)
y la cuota. Los defectos van como ``xfail(strict=True)`` con la etiqueta DEFECTO y los limites aceptados como LIMITE.

Requiere `supabase start` con las migraciones aplicadas y SUPABASE_TEST_SERVICE_KEY, SUPABASE_TEST_ANON_KEY y
SUPABASE_TEST_JWT_SECRET (salen de `supabase status -o json`; no se copian a ningun archivo).

La base local la comparten otras personas y agentes: todo lo que se crea lleva el prefijo ``v1_`` (sesiones ``v1-``), se borra al
terminar y la purga de estas pruebas solo ve lo de sus propios pacientes (``RepoV1``). La unica prueba que purga sin acotar (el
comando en un proceso aparte) comprueba antes que no haya videos vencidos ajenos; si los hay, se salta en vez de borrarlos.
"""

import logging
import os
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import httpx
import pytest
from pydantic import SecretStr
from supabase import create_client

from app import app as flask_app
from app.auth import hash_password
from app.extensions import limiter
from app.repositories import Repositorio, set_repo
from app.repositories.grabaciones import _iso
from app.repositories.identidad import Identidad, cliente_para
from app.services import almacen_video, grabaciones
from app.services.almacen_video import AlmacenVideo
from app.settings import get_settings

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SERVICIO = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
ANON = os.environ.get("SUPABASE_TEST_ANON_KEY")
SECRETO = os.environ.get("SUPABASE_TEST_JWT_SECRET")
RAIZ = Path(__file__).resolve().parent.parent
MB = 1024 * 1024


def _disponible():
    if not (SERVICIO and ANON and SECRETO):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": SERVICIO}, timeout=2)
        r = httpx.get(f"{URL}/rest/v1/Grabaciones?select=id&limit=1", headers={"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}"}, timeout=2)
    except httpx.HTTPError:
        return False
    return r.status_code == 200          # la migracion 20261128100000 tiene que estar aplicada


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local sin las migraciones de video")


def servicio(metodo, ruta, **kw):
    cab = {"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}", "Content-Type": "application/json", "Prefer": "return=representation"}
    for intento in range(3):                    # la base la comparten otros: un 5xx o un corte momentaneo no es un hallazgo
        try:
            r = httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=cab, timeout=30, **kw)
        except httpx.TransportError:
            if intento == 2:
                raise
            continue
        if r.status_code < 500 or intento == 2:
            return r
    return r


def _crear(tabla, datos):
    r = servicio("POST", tabla, json=datos)
    assert r.status_code == 201, r.text
    return r.json()[0]


def cabecera_webm(n=200):
    return b"\x1a\x45\xdf\xa3" + b"v" * (n - 4)


class RepoV1(Repositorio):
    """El repositorio REAL (misma consulta de vencidas), pero la purga solo ve lo de los pacientes ``v1_``: la base la comparten otros."""

    pacientes = ()
    falla_al_eliminar = ()

    def listar_grabaciones_vencidas(self, ahora, limite, excluir=()):
        todas = super().listar_grabaciones_vencidas(ahora, 1000, excluir)
        return [f for f in todas if f["fk_id_paciente"] in self.pacientes][:limite]

    def eliminar_grabacion(self, id_grabacion):
        if id_grabacion in self.falla_al_eliminar:
            raise RuntimeError("la base no respondio")
        super().eliminar_grabacion(id_grabacion)


class AlmacenManipulado:
    """El almacen REAL con fallas a pedido (no se puede romper el Storage local sin afectar a los demas)."""

    ruta_de = staticmethod(almacen_video.ruta_de)

    def __init__(self, real):
        self.real = real
        self.fallar_borrado = set()
        self.todo_el_borrado_falla = False
        self.antes_de_subir = None          # gancho: se ejecuta cuando la peticion ya paso la comprobacion previa y va a subir
        self.sube_y_lanza = False           # sube de verdad y despues dice que fallo (un tiempo de espera de la red)

    def subir(self, ruta, datos, mime):
        if self.antes_de_subir:
            self.antes_de_subir(ruta)
        self.real.subir(ruta, datos, mime)
        if self.sube_y_lanza:
            raise TimeoutError("la red se corto despues de guardar")

    def bajar(self, ruta):
        return self.real.bajar(ruta)

    def borrar(self, ruta):
        if self.todo_el_borrado_falla or ruta in self.fallar_borrado:
            raise RuntimeError("el almacen no respondio")
        self.real.borrar(ruta)


# ----------------------------------------------------------------------------------------------------------- mundo
_PIDS = set()           # todos los pacientes v1_ que se crearon (para barrer sus carpetas del bucket)


def _carpeta(cliente, pid):
    try:
        return {f"{pid}/{o['name']}" for o in cliente.storage.from_("grabaciones").list(str(pid), {"limit": 1000}) if o.get("id")}
    except Exception:
        return set()


def _limpiar(cliente):
    for p in servicio("GET", "Pacientes?nombre_completo=like.v1_*&select=id_paciente").json():
        _PIDS.add(p["id_paciente"])
    for pid in _PIDS:
        sobran = _carpeta(cliente, pid)
        if sobran:
            cliente.storage.from_("grabaciones").remove(sorted(sobran))
    servicio("DELETE", "Grabaciones?sesion_camara=like.v1-*")
    servicio("DELETE", "Pacientes?nombre_completo=like.v1_*")            # cascada: grabaciones
    servicio("DELETE", "Ejercicios?nombre=like.v1_*")
    servicio("DELETE", "Usuarios?username=like.v1_*")


@pytest.fixture(scope="module")
def cliente():
    return create_client(URL, SERVICIO)


@pytest.fixture(scope="module")
def mundo(cliente):
    _limpiar(cliente)
    ninguna = servicio("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    ejercicio = servicio("GET", "Ejercicios?select=id&order=id&limit=1").json()[0]["id"]
    clave = hash_password("clave12345")
    kine = _crear("Usuarios", {"username": "v1_kine", "password": clave, "rol": "Kinesiologo", "nombre_completo": "v1_kine"})
    pacientes = [_crear("Pacientes", {"fk_id_kinesiologo": kine["id"], "fk_id_limitacion": ninguna, "nombre_completo": f"v1_paciente_{n}",
                                      "autoriza_video": True}) for n in "ab"]
    pids = [p["id_paciente"] for p in pacientes]
    _PIDS.update(pids)
    almacen = AlmacenVideo(cliente)
    repo = RepoV1(cliente)
    repo.pacientes = tuple(pids)
    yield SimpleNamespace(cliente=cliente, almacen=almacen, repo=repo, kine=kine, pa=pids[0], pb=pids[1], pids=pids, ejercicio=ejercicio,
                          ninguna=ninguna, clave=clave)
    _limpiar(cliente)


@pytest.fixture(autouse=True)
def limpio(mundo):
    """Cada prueba parte sin videos de ``v1_`` (ni filas ni archivos) y los deja asi."""
    repo = mundo.repo
    repo.pacientes, repo.falla_al_eliminar = tuple(mundo.pids), ()
    _limpiar_videos(mundo)
    yield
    _limpiar_videos(mundo)


def _limpiar_videos(mundo):
    for pid in _PIDS:
        sobran = _carpeta(mundo.cliente, pid)
        if sobran:
            mundo.cliente.storage.from_("grabaciones").remove(sorted(sobran))
    servicio("DELETE", "Grabaciones?sesion_camara=like.v1-*")


def objetos(mundo, pids=None):
    """Rutas de los archivos que hay en el bucket en las carpetas de esos pacientes."""
    salida = set()
    for pid in (pids if pids is not None else mundo.pids):
        salida |= _carpeta(mundo.cliente, pid)
    return salida


def filas(mundo, pids=None):
    pids = list(pids if pids is not None else mundo.pids)
    return servicio("GET", f"Grabaciones?fk_id_paciente=in.({','.join(map(str, pids))})&select=*&order=id").json()


def huerfanos(mundo, pids=None):
    """(archivos sin fila, filas sin archivo): lo que una purga correcta no deja nunca."""
    archivos, rutas = objetos(mundo, pids), {f["ruta"] for f in filas(mundo, pids)}
    return archivos - rutas, rutas - archivos


def ticket(mundo, pid, sesion=None):
    return {"usuario": mundo.kine["id"], "paciente": pid, "ejercicio": mundo.ejercicio, "sesion_camara": sesion or f"v1-{uuid.uuid4()}"}


def grabar(mundo, pid, hace_dias=0.0, datos=None, mime="video/webm", sesion=None, almacen=None, real=False):
    """Un video guardado por el servicio de verdad (``grabaciones.guardar``) como si se hubiera hecho hace ``hace_dias`` dias (en el
    reloj de la prueba; con ``real=True``, en el reloj de verdad: solo para lo que corre en otro proceso)."""
    instante = (ahora_real() if real else ahora()) - timedelta(days=hace_dias)
    fila, motivo = grabaciones.guardar(mundo.repo, almacen or mundo.almacen, ticket(mundo, pid, sesion), datos or cabecera_webm(), mime, 12, instante)
    assert motivo is None and fila, (motivo, fila)
    return fila


def insertar(mundo, pid, eliminar_en, creado_en=None, archivo=True):
    """Fila + archivo con un ``eliminar_en`` exacto (para el borde), sin pasar por ``guardar``."""
    sesion = f"v1-{uuid.uuid4()}"
    ruta = almacen_video.ruta_de(pid, sesion, "video/webm")
    if archivo:
        mundo.almacen.subir(ruta, cabecera_webm(), "video/webm")
    fila, creada = mundo.repo.guardar_grabacion({
        "fk_id_paciente": pid, "fk_id_usuario": mundo.kine["id"], "fk_id_ejercicio": mundo.ejercicio, "sesion_camara": sesion, "ruta": ruta,
        "mime": "video/webm", "bytes": 200, "duracion": 5, "creado_en": (creado_en or eliminar_en - timedelta(days=14)).isoformat(),
        "eliminar_en": eliminar_en.isoformat()})
    assert creada
    return fila


# El reloj de ESTAS pruebas va 400 dias adelantado respecto del real: sus videos «vencidos» solo lo estan para la purga de la prueba
# (que pasa su ``ahora`` a mano), nunca para la purga que corre sola al subir/listar en otros procesos que comparten la base local.
DESFASE = timedelta(days=400)


def ahora_real():
    return datetime.now(timezone.utc)


def ahora():
    return ahora_real() + DESFASE


class RelojAdelantado(datetime):
    """``datetime`` con el reloj de la prueba (para que el comando, que lee la hora por su cuenta, vea los videos de la prueba vencidos)."""

    @classmethod
    def now(cls, tz=None):
        return datetime.now(tz) + DESFASE


@pytest.fixture
def con_real(mundo, monkeypatch):
    """La aplicacion usa el repositorio y el almacen reales (acotado a ``v1_``) para el comando; los restablece al terminar."""
    import app.cli as comando
    monkeypatch.setattr(comando, "datetime", RelojAdelantado)
    set_repo(mundo.repo)
    almacen_video.set_almacen(mundo.almacen)
    try:
        yield mundo
    finally:
        set_repo(None)
        almacen_video.set_almacen(None)


# ---------------------------------------------------------------------------------------------------- (a) la purga
def test_a_tras_purgar_no_quedan_archivos_huerfanos_ni_filas_sin_archivo(mundo):
    vencidas = [grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pa, 20), grabar(mundo, mundo.pb, 30)]
    vigentes = [grabar(mundo, mundo.pa, 0), grabar(mundo, mundo.pb, 13), grabar(mundo, mundo.pb, 1)]
    assert huerfanos(mundo) == (set(), set()) and len(objetos(mundo)) == 6          # antes de purgar todo cuadra (y nada se purgo solo)

    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (3, 0)

    sin_fila, sin_archivo = huerfanos(mundo)
    assert sin_fila == set() and sin_archivo == set()
    assert objetos(mundo) == {v["ruta"] for v in vigentes} == {f["ruta"] for f in filas(mundo)}
    for v in vigentes:                                          # lo vigente sigue entero, byte a byte
        assert mundo.almacen.bajar(v["ruta"]) == cabecera_webm()
    for v in vencidas:                                          # lo vencido no esta en el bucket (no basta con que no haya fila)
        with pytest.raises(Exception):
            mundo.almacen.bajar(v["ruta"])


def test_a_purgar_no_toca_a_los_pacientes_que_no_son_suyos(mundo):
    """El borrado va por ruta exacta de cada fila: el archivo de otro paciente, aunque vigente, no se toca."""
    vencida = grabar(mundo, mundo.pa, 15)
    ajeno = grabar(mundo, mundo.pb, 1)
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (1, 0)
    assert objetos(mundo) == {ajeno["ruta"]} and vencida["ruta"] not in objetos(mundo)


def test_a_si_la_base_real_rechaza_la_fila_no_queda_el_archivo_recien_subido(mundo, monkeypatch):
    """Nunca un archivo sin fila al guardar: con la base REAL (clave foranea y CHECK), no con un doble que lanza a mano."""
    sesion = f"v1-{uuid.uuid4()}"
    inexistente = {**ticket(mundo, mundo.pa, sesion), "ejercicio": 2_000_000_000}
    fila, motivo = grabaciones.guardar(mundo.repo, mundo.almacen, inexistente, cabecera_webm(), "video/webm", 5, ahora())
    assert (fila, motivo) == (None, "base")                                    # fk_id_ejercicio inexistente: la base lo rechaza
    assert objetos(mundo) == set() and filas(mundo) == []

    monkeypatch.setattr(get_settings(), "grabaciones_dias", 0)                  # eliminar_en == creado_en: viola el CHECK de la tabla
    fila, motivo = grabaciones.guardar(mundo.repo, mundo.almacen, ticket(mundo, mundo.pa), cabecera_webm(), "video/webm", 5, ahora())
    assert (fila, motivo) == (None, "base")
    assert objetos(mundo) == set() and filas(mundo) == []


# --------------------------------------------------------------------------------------------- (b) vencido invisible
def _kine(mundo):
    ajustes = SimpleNamespace(supabase_url=URL, supabase_anon_key=SecretStr(ANON), supabase_jwt_secret=SecretStr(SECRETO))
    return Repositorio(cliente_para(Identidad(mundo.kine["id"], "Kinesiologo"), ajustes))


def test_b_un_video_vencido_no_se_ve_aunque_no_se_haya_purgado(mundo):
    vencida, vigente = grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pa, 0)
    kine, t = _kine(mundo), ahora()

    assert [g["id"] for g in kine.listar_grabaciones_de(mundo.pa, t)] == [vigente["id"]]           # el listado (con RLS de su kinesiologo)
    historial = kine.listar_grabaciones_de_sesiones(mundo.pa, [vencida["sesion_camara"], vigente["sesion_camara"]], t)
    assert [g["id"] for g in historial] == [vigente["id"]]                                          # y el que marca «Ver video» en el historial
    assert filas(mundo) != [] and len(objetos(mundo)) == 2                                          # no se purgo: la fila y el archivo siguen
    asi = kine.get_grabacion(vencida["id"])                                                         # a su kinesiologo se le puede decir 410...
    assert asi is not None and grabaciones.esta_vigente(asi, t) is False                           # ...pero nunca se sirve
    assert grabaciones.esta_vigente(kine.get_grabacion(vigente["id"]), t) is True
    # la consulta REAL de vencidas (sin acotar a v1_): trae la vencida, no la vigente
    todas = Repositorio(mundo.cliente).listar_grabaciones_vencidas(t, 1000)
    assert vencida["id"] in {g["id"] for g in todas} and vigente["id"] not in {g["id"] for g in todas}


@pytest.mark.parametrize("zona", [timezone.utc, timezone(timedelta(hours=-3)), timezone(timedelta(hours=5, minutes=30))])
@pytest.mark.parametrize("microsegundos", [123456, 120000, 0, 1])
def test_b_en_el_borde_exacto_ya_no_existe(mundo, zona, microsegundos):
    """``eliminar_en == ahora``: ni en el listado, ni vigente, y la purga ya lo borra; un microsegundo antes todavia existe.
    Con la base real, en varias zonas horarias (el «+» de la zona viaja en la URL) y con ceros finales que Postgres recorta."""
    vence = datetime(2040, 12, 12, 15, 0, 0, microsegundos, tzinfo=timezone.utc)
    fila = insertar(mundo, mundo.pa, vence)
    kine, micro = _kine(mundo), timedelta(microseconds=1)
    en = lambda instante: instante.astimezone(zona)      # noqa: E731 - el mismo instante visto desde otra zona

    antes = kine.get_grabacion(fila["id"])
    assert grabaciones.esta_vigente(antes, en(vence - micro)) is True
    assert [g["id"] for g in kine.listar_grabaciones_de(mundo.pa, en(vence - micro))] == [fila["id"]]
    assert [g["id"] for g in kine.listar_grabaciones_de_sesiones(mundo.pa, [fila["sesion_camara"]], en(vence - micro))] == [fila["id"]]
    assert fila["id"] not in {g["id"] for g in Repositorio(mundo.cliente).listar_grabaciones_vencidas(en(vence - micro), 1000)}

    assert grabaciones.esta_vigente(antes, en(vence)) is False                                       # justo en el borde: ya no
    assert kine.listar_grabaciones_de(mundo.pa, en(vence)) == []
    assert kine.listar_grabaciones_de_sesiones(mundo.pa, [fila["sesion_camara"]], en(vence)) == []
    assert fila["id"] in {g["id"] for g in Repositorio(mundo.cliente).listar_grabaciones_vencidas(en(vence), 1000)}

    assert grabaciones.purgar(mundo.repo, mundo.almacen, en(vence - micro)) == (0, 0)               # un microsegundo antes: no se purga
    assert filas(mundo) != [] and len(objetos(mundo)) == 1
    assert grabaciones.purgar(mundo.repo, mundo.almacen, en(vence)) == (1, 0)                       # en el borde: se purga (lte)
    assert huerfanos(mundo) == (set(), set()) and filas(mundo) == [] and objetos(mundo) == set()


# ------------------------------------------------------------------------------------------------- (c) --simular
def _instantanea(mundo):
    return filas(mundo), objetos(mundo)


def test_c_simular_no_cambia_ni_filas_ni_archivos(con_real):
    mundo = con_real
    grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pb, 40), grabar(mundo, mundo.pa, 2)
    antes = _instantanea(mundo)

    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora(), simular=True) == (2, 0)
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones", "--simular"])
    assert r.exit_code == 0 and "Vencidas: 2" in r.output, r.output
    roto = AlmacenManipulado(mundo.almacen)
    roto.todo_el_borrado_falla = True                              # si --simular intentara borrar algo, el almacen lo delataria
    almacen_video.set_almacen(roto)
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones", "--simular"])
    assert r.exit_code == 0 and "Vencidas: 2" in r.output and "Fallidas" not in r.output, r.output

    assert _instantanea(mundo) == antes                            # mismas filas (todas sus columnas) y mismos archivos


# ---------------------------------------------------------------------------------- (d) si falla el borrado, reintenta
def test_d_si_falla_el_borrado_del_archivo_la_fila_queda_y_el_segundo_purgar_la_reintenta(mundo):
    mala, buena, vigente = grabar(mundo, mundo.pa, 16), grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pb, 0)
    roto = AlmacenManipulado(mundo.almacen)
    roto.fallar_borrado = {mala["ruta"]}

    assert grabaciones.purgar(mundo.repo, roto, ahora()) == (1, 1)
    assert {f["id"] for f in filas(mundo)} == {mala["id"], vigente["id"]}                  # la fila de la que fallo sigue
    assert mala["ruta"] in objetos(mundo) and buena["ruta"] not in objetos(mundo)
    assert huerfanos(mundo) == (set(), set())                                              # y aun asi: ningun archivo sin fila

    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (1, 0)                # el reintento termina el trabajo
    assert {f["id"] for f in filas(mundo)} == {vigente["id"]} and objetos(mundo) == {vigente["ruta"]}


def test_d_si_se_cae_la_base_despues_de_borrar_el_archivo_el_reintento_limpia_la_fila(mundo):
    """Estado intermedio (archivo borrado, fila viva): la fila esta vencida, asi que no se sirve, y el proximo pase la borra."""
    a, b = grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pa, 16)
    mundo.repo.falla_al_eliminar = (a["id"],)
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (1, 1)
    sin_fila, sin_archivo = huerfanos(mundo)
    assert sin_fila == set() and sin_archivo == {a["ruta"]}                                # la unica fila sin archivo, y esta vencida
    assert grabaciones.esta_vigente(mundo.repo.get_grabacion(a["id"]), ahora()) is False
    mundo.repo.falla_al_eliminar = ()
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (1, 0)
    assert huerfanos(mundo) == (set(), set()) and filas(mundo) == [] and b["ruta"] not in objetos(mundo)


def test_d_un_archivo_borrado_a_mano_del_bucket_no_traba_la_purga(mundo):
    fila = grabar(mundo, mundo.pa, 15)
    mundo.almacen.borrar(fila["ruta"])                                                     # alguien lo borro desde Studio
    assert huerfanos(mundo) == (set(), {fila["ruta"]})
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (1, 0)                # borrar lo que no esta no es un error
    assert filas(mundo) == []


def test_d_el_almacen_real_borra_dos_veces_y_lo_que_nunca_existio_sin_error(mundo):
    fila = grabar(mundo, mundo.pa, 0)
    mundo.almacen.borrar(fila["ruta"])
    mundo.almacen.borrar(fila["ruta"])
    mundo.almacen.borrar(f"{mundo.pa}/v1-nunca-existio-0000.webm")
    assert fila["ruta"] not in objetos(mundo)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="LIMITE (Menor): AlmacenVideo.borrar no verifica nada: Storage contesta sin error "
                   "cuando el archivo sigue ahi (sin permiso o bucket mal escrito) y la purga daria la fila por buena y la borraria")
def test_LIMITE_borrar_sin_permiso_o_en_otro_bucket_avisa_en_vez_de_callar(mundo):
    fila = grabar(mundo, mundo.pa, 15)
    sin_permiso = AlmacenVideo(create_client(URL, ANON))                       # la llave publica: Storage no le deja borrar...
    otro_bucket = AlmacenVideo(mundo.cliente, bucket="grabaciones_mal_escrito")
    avisaron = []
    for almacen in (sin_permiso, otro_bucket):
        try:
            almacen.borrar(fila["ruta"])
        except Exception:
            avisaron.append(True)
        else:
            avisaron.append(False)
    assert fila["ruta"] in objetos(mundo)                                       # el archivo real sigue ahi en los dos casos
    assert avisaron == [True, True], "borrar() no lanzo aunque no borro nada (la purga lo contaria como borrado)"


# ----------------------------------------------------------------------------------- (e) idempotencia y concurrencia
def test_e_purgar_varias_veces_es_idempotente(mundo):
    grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pb, 20)
    vigente = grabar(mundo, mundo.pa, 5)
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (2, 0)
    for _ in range(3):
        assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (0, 0)
    assert objetos(mundo) == {vigente["ruta"]} and [f["id"] for f in filas(mundo)] == [vigente["id"]]


def test_e_dos_purgas_casi_simultaneas_dejan_todo_limpio(mundo, cliente):
    vencidas = [grabar(mundo, mundo.pa if n % 2 else mundo.pb, 15 + n) for n in range(12)]
    vigentes = [grabar(mundo, mundo.pa, 1), grabar(mundo, mundo.pb, 2)]
    resultados, errores, salida = [], [], threading.Barrier(2)

    def purgar_aparte():
        try:
            propio = create_client(URL, SERVICIO)                                          # cada una con su cliente, como dos procesos
            repo = RepoV1(propio)
            repo.pacientes = tuple(mundo.pids)
            salida.wait(timeout=10)
            resultados.append(grabaciones.purgar(repo, AlmacenVideo(propio), ahora()))
        except Exception as e:
            errores.append(repr(e))

    hilos = [threading.Thread(target=purgar_aparte) for _ in range(2)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=60)

    print("purgas simultaneas (borradas, fallidas):", resultados)
    assert errores == [] and len(resultados) == 2
    assert sum(f for _, f in resultados) == 0                                              # ninguna fallo: borrar dos veces es inocuo
    assert len(vencidas) <= sum(b for b, _ in resultados) <= 2 * len(vencidas), resultados  # cada una cuenta lo que listo (puede repetirse)
    assert huerfanos(mundo) == (set(), set())
    assert objetos(mundo) == {v["ruta"] for v in vigentes} and len(filas(mundo)) == 2
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (0, 0)


def test_e_purgar_si_toca_con_muchos_hilos_corre_una_sola_vez(mundo):
    grabar(mundo, mundo.pa, 15)
    grabaciones.reiniciar_purga()
    t0, salida, resultados = ahora(), threading.Barrier(8), []

    def intentar():
        salida.wait(timeout=10)
        resultados.append(grabaciones.purgar_si_toca(mundo.repo, mundo.almacen, t0))

    hilos = [threading.Thread(target=intentar) for _ in range(8)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=30)
    assert sorted(str(r) for r in resultados) == sorted(["(1, 0)"] + ["None"] * 7), resultados
    grabaciones.reiniciar_purga()


# ------------------------------------------------------------------------------------------------- (f) el comando
def test_f_el_comando_borra_lo_vencido_e_informa_y_sale_con_cero(con_real):
    mundo = con_real
    grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pa, 30), grabar(mundo, mundo.pb, 99)
    vigente = grabar(mundo, mundo.pb, 3)
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code == 0 and "Borradas: 3" in r.output and "Fallidas: 0" in r.output, r.output
    assert objetos(mundo) == {vigente["ruta"]} and huerfanos(mundo) == (set(), set())
    otra = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"])                 # repetirlo no hace dano
    assert otra.exit_code == 0 and "Borradas: 0" in otra.output and objetos(mundo) == {vigente["ruta"]}


def test_f_con_fallidas_el_comando_las_cuenta_y_conserva_las_filas(con_real):
    mundo = con_real
    vencidas = [grabar(mundo, mundo.pa, 15), grabar(mundo, mundo.pa, 16)]
    roto = AlmacenManipulado(mundo.almacen)
    roto.todo_el_borrado_falla = True
    almacen_video.set_almacen(roto)
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert "Borradas: 0" in r.output and "Fallidas: 2" in r.output, r.output
    assert {f["id"] for f in filas(mundo)} == {v["id"] for v in vencidas} and len(objetos(mundo)) == 2       # nada se perdio
    almacen_video.set_almacen(mundo.almacen)                                                 # vuelve el almacen: el siguiente pase termina
    assert "Borradas: 2" in flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"]).output
    assert huerfanos(mundo) == (set(), set()) and filas(mundo) == []


def test_f_DEFECTO_con_fallidas_el_comando_sale_distinto_de_cero(con_real):
    mundo = con_real
    grabar(mundo, mundo.pa, 15)
    roto = AlmacenManipulado(mundo.almacen)
    roto.todo_el_borrado_falla = True
    almacen_video.set_almacen(roto)
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert "Fallidas: 1" in r.output
    assert r.exit_code != 0, f"salio con {r.exit_code} aunque hubo 1 fallida"


def test_f_las_que_fallan_siempre_no_bloquean_a_las_demas_y_se_cuentan_una_vez_con_la_base_real(con_real, monkeypatch):
    """F2 contra PostgREST de verdad: el filtro ``id not in (...)`` de las rondas siguientes (rondas de 2 para no subir 200 videos)."""
    import app.cli as comando
    mundo = con_real
    monkeypatch.setattr(comando, "_POR_RONDA", 2)
    viejas = [grabar(mundo, mundo.pa, dias) for dias in (40, 35)]                     # las dos mas viejas: la purga empieza por ellas
    buenas = [grabar(mundo, mundo.pa, dias) for dias in (30, 25, 20)]
    roto = AlmacenManipulado(mundo.almacen)
    roto.fallar_borrado = {v["ruta"] for v in viejas}
    almacen_video.set_almacen(roto)
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert "Borradas: 3" in r.output and "Fallidas: 2" in r.output, r.output          # cada fallida una sola vez, y las demas si se purgaron
    assert r.exit_code != 0, r.output
    assert {f["id"] for f in filas(mundo)} == {v["id"] for v in viejas} and objetos(mundo) == {v["ruta"] for v in viejas}
    assert not {b["ruta"] for b in buenas} & objetos(mundo)
    almacen_video.set_almacen(mundo.almacen)                                           # vuelve el almacen: el siguiente pase termina y sale con 0
    r = flask_app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code == 0 and "Borradas: 2" in r.output and huerfanos(mundo) == (set(), set()) and filas(mundo) == [], r.output


def _entorno_de_la_app():
    """El entorno de un proceso aparte: sin los valores de relleno que pone conftest (el .env real se lee solo)."""
    return {k: v for k, v in os.environ.items() if not k.startswith("SUPABASE_") and k not in ("FLASK_SECRET_KEY", "PASSWORD_SCRYPT_N")}


def _comando(*args, **entorno):
    return subprocess.run([sys.executable, "-m", "flask", "--app", "app", "purgar-grabaciones", *args], cwd=RAIZ, capture_output=True, text=True,
                          timeout=180, env={**_entorno_de_la_app(), **entorno})


def _vencidas_ajenas(mundo):
    r = servicio("GET", f"Grabaciones?eliminar_en=lte.{quote(_iso(ahora_real() + timedelta(minutes=5)))}&select=id,fk_id_paciente")
    if r.status_code != 200:
        pytest.skip(f"no se pudo comprobar si hay videos vencidos ajenos ({r.status_code}): no se purga a ciegas")
    return [g for g in r.json() if g["fk_id_paciente"] not in mundo.pids]


@pytest.mark.skipif(not (RAIZ / ".env").exists(), reason="sin .env no hay con que arrancar la aplicacion en un proceso aparte")
def test_f_el_comando_real_en_su_propio_proceso_de_punta_a_punta(mundo):
    """``flask --app app purgar-grabaciones`` como lo correria un cron: el .env real, el cliente de servicio y el bucket de verdad.
    No esta acotado a ``v1_``, asi que se salta si hay videos vencidos de otros (no se borra lo ajeno). Es la unica prueba cuyos videos
    vencen de verdad en el reloj real: si otro proceso corre su propia purga en esos segundos, los cuentas pueden diferir."""
    if _vencidas_ajenas(mundo):
        pytest.skip("hay videos vencidos ajenos en la base: no se purga a ciegas")
    grabar(mundo, mundo.pa, 15, real=True), grabar(mundo, mundo.pb, 22, real=True)          # vencidas de verdad: el proceso aparte usa el reloj real
    vigente = grabar(mundo, mundo.pa, 4, real=True)
    if _vencidas_ajenas(mundo):
        pytest.skip("aparecieron videos vencidos ajenos mientras se preparaba la prueba")

    simulado = _comando("--simular")
    assert simulado.returncode == 0 and "Vencidas: 2" in simulado.stdout, (simulado.stdout, simulado.stderr)
    assert len(filas(mundo)) == 3 and len(objetos(mundo)) == 3                              # --simular, en proceso aparte, no toco nada

    real = _comando()
    assert real.returncode == 0 and "Borradas: 2" in real.stdout and "Fallidas: 0" in real.stdout, (real.stdout, real.stderr)
    assert objetos(mundo) == {vigente["ruta"]} and huerfanos(mundo) == (set(), set())


@pytest.mark.skipif(not (RAIZ / ".env").exists(), reason="sin .env no hay con que arrancar la aplicacion en un proceso aparte")
def test_f_si_la_base_no_responde_el_comando_si_falla_en_voz_alta():
    """Contraste con las fallidas: si NO hay base, el comando termina con error (traza y codigo distinto de 0)."""
    r = _comando(SUPABASE_URL="http://127.0.0.1:9", SUPABASE_SERVICE_ROLE_KEY="x.y.z")
    assert r.returncode != 0 and "Borradas" not in r.stdout, (r.returncode, r.stdout, r.stderr[-300:])


# ------------------------------------------------------------------------------------ (g) GRABACIONES_DIAS cambia
def test_g_cambiar_los_dias_despues_solo_afecta_a_lo_nuevo(mundo, monkeypatch):
    ajustes = get_settings()
    t = ahora() - timedelta(days=1)
    vieja = grabar(mundo, mundo.pa, 1)                                                      # hecha con 14 dias
    assert grabaciones._instante(vieja["eliminar_en"]) - grabaciones._instante(vieja["creado_en"]) == timedelta(days=14)

    monkeypatch.setattr(ajustes, "grabaciones_dias", 3)
    nueva = grabar(mundo, mundo.pa, 1)
    monkeypatch.setattr(ajustes, "grabaciones_dias", 365)
    mas_nueva = grabar(mundo, mundo.pb, 1)
    ahora_ = {f["id"]: grabaciones._instante(f["eliminar_en"]) - grabaciones._instante(f["creado_en"]) for f in filas(mundo)}
    assert ahora_ == {vieja["id"]: timedelta(days=14), nueva["id"]: timedelta(days=3), mas_nueva["id"]: timedelta(days=365)}

    # con los dias ya en 365, la vieja y la de 3 dias siguen venciendo por su propia fecha: a los 5 dias la de 3 ya no existe y la de 14 si
    en_cinco = t + timedelta(days=5)
    assert grabaciones.purgar(mundo.repo, mundo.almacen, en_cinco) == (1, 0)
    assert {f["id"] for f in filas(mundo)} == {vieja["id"], mas_nueva["id"]}
    # y 15 dias despues de grabada, la vieja vencio aunque hoy la configuracion diga 365
    assert grabaciones.purgar(mundo.repo, mundo.almacen, t + timedelta(days=15)) == (1, 0)
    assert {f["id"] for f in filas(mundo)} == {mas_nueva["id"]} and huerfanos(mundo) == (set(), set())


# --------------------------------------------------------------------------------------- (h) limites: ficha borrada
def _paciente_aparte(mundo, nombre):
    p = _crear("Pacientes", {"fk_id_kinesiologo": mundo.kine["id"], "fk_id_limitacion": mundo.ninguna, "nombre_completo": f"v1_{nombre}",
                             "autoriza_video": True})
    _PIDS.add(p["id_paciente"])
    return p["id_paciente"]


def test_h_LIMITE_borrar_una_ficha_a_mano_deja_los_archivos_en_el_bucket(mundo):
    """Documenta lo que pasa HOY (la FK en cascada borra las filas, no los archivos) y como se detectaria: comparando el bucket con
    la tabla. La aplicacion nunca borra fichas (solo da de baja), asi que solo ocurre con un DELETE a mano."""
    pid = _paciente_aparte(mundo, "borrable")
    tres = [grabar(mundo, pid, 0), grabar(mundo, pid, 5), grabar(mundo, pid, 15)]
    assert huerfanos(mundo, [pid]) == (set(), set()) and len(objetos(mundo, [pid])) == 3

    assert servicio("DELETE", f"Pacientes?id_paciente=eq.{pid}").status_code in (200, 204)

    assert filas(mundo, [pid]) == []                                                        # la cascada borro las filas...
    quedan = objetos(mundo, [pid])
    assert quedan == {t["ruta"] for t in tres}                                              # ...y los 3 archivos siguen ahi (3 objetos huerfanos)
    sin_fila, _ = huerfanos(mundo, [pid])
    assert sin_fila == quedan                                                               # asi se detectan: archivo del bucket sin fila en Grabaciones
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora() + timedelta(days=60)) == (0, 0)    # y la purga NO los alcanza: no tiene fila
    assert objetos(mundo, [pid]) == quedan
    mundo.cliente.storage.from_("grabaciones").remove(sorted(quedan))                       # se limpia lo que dejo la prueba


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="LIMITE (aceptado, ruling T1-b): la FK on delete cascade borra las filas de "
                   "Grabaciones pero no los archivos del bucket; borrar una ficha a mano deja los videos huerfanos")
def test_h_LIMITE_al_borrar_la_ficha_tambien_se_borran_sus_archivos(mundo):
    pid = _paciente_aparte(mundo, "borrable_2")
    grabar(mundo, pid, 0), grabar(mundo, pid, 2)
    assert servicio("DELETE", f"Pacientes?id_paciente=eq.{pid}").status_code in (200, 204)
    sobran = objetos(mundo, [pid])
    try:
        assert sobran == set(), f"quedaron {len(sobran)} archivos huerfanos en el bucket: {sorted(sobran)}"
    finally:
        if sobran:
            mundo.cliente.storage.from_("grabaciones").remove(sorted(sobran))


def test_h_M8_un_ejercicio_con_video_no_se_puede_borrar_y_no_deja_huerfanos(mundo):
    """M8: la FK es ``restrict``: la base se niega, la fila y el archivo siguen juntos (no hay huerfanos por este camino)."""
    ej = _crear("Ejercicios", {"nombre": "v1_ejercicio", "tipo": "flexibilidad", "descripcion": "prueba de integridad"})
    t = {**ticket(mundo, mundo.pa), "ejercicio": ej["id"]}
    fila, motivo = grabaciones.guardar(mundo.repo, mundo.almacen, t, cabecera_webm(), "video/webm", 5, ahora())
    assert motivo is None
    r = servicio("DELETE", f"Ejercicios?id=eq.{ej['id']}")
    assert r.status_code == 409 and "23503" in r.text, (r.status_code, r.text)
    assert huerfanos(mundo) == (set(), set()) and len(objetos(mundo)) == 1
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora() + timedelta(days=15)) == (1, 0)    # vencido: ya se puede borrar
    assert servicio("DELETE", f"Ejercicios?id=eq.{ej['id']}").status_code in (200, 204)


@pytest.fixture
def app_real(mundo, monkeypatch):
    """La aplicacion con su repositorio de verdad (identidad por peticion, politicas de fila) contra la base local."""
    import app as paquete
    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "supabase_url", URL)
    monkeypatch.setattr(ajustes, "supabase_anon_key", SecretStr(ANON))
    monkeypatch.setattr(ajustes, "supabase_jwt_secret", SecretStr(SECRETO))
    monkeypatch.setattr(paquete, "supabase", mundo.cliente)
    set_repo(None)
    anterior = {k: flask_app.config.get(k) for k in ("TESTING", "WTF_CSRF_ENABLED")}
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    limiter_antes, limiter.enabled = limiter.enabled, False
    try:
        yield flask_app
    finally:
        set_repo(None)
        flask_app.config.update(anterior)
        limiter.enabled = limiter_antes


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor): el administrador que borra un ejercicio con un video vigente "
                   "recibe «No pudimos guardar los cambios» y un error en el registro: la ruta solo revisa rutinas y registros, no Grabaciones")
def test_h_M8_DEFECTO_borrar_un_ejercicio_con_video_explica_por_que_no_se_puede(app_real, mundo, caplog):
    admin = _crear("Usuarios", {"username": "v1_admin", "password": mundo.clave, "rol": "Administrador", "nombre_completo": "v1_admin"})
    ej = _crear("Ejercicios", {"nombre": "v1_ejercicio_con_video", "tipo": "flexibilidad", "descripcion": "prueba de integridad"})
    grabaciones.guardar(mundo.repo, mundo.almacen, {**ticket(mundo, mundo.pa), "ejercicio": ej["id"]}, cabecera_webm(), "video/webm", 5, ahora())
    cliente = app_real.test_client()
    assert cliente.post("/login", data={"nombreUsuario": "v1_admin", "password": "clave12345"}).status_code == 302, admin
    with caplog.at_level(logging.ERROR):
        assert cliente.post(f"/eliminar_ejercicio/{ej['id']}").status_code == 302
    with cliente.session_transaction() as sesion:
        avisos = [m for _, m in sesion.get("_flashes", [])]
    assert servicio("GET", f"Ejercicios?id=eq.{ej['id']}&select=id").json() != []               # no se borro nada (bien) y no hay huerfanos
    assert huerfanos(mundo) == (set(), set())
    assert any("video" in a.lower() for a in avisos) and not [r for r in caplog.records if r.levelno >= logging.ERROR], \
        f"avisos={avisos}; errores registrados={[r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]}"


# ------------------------------------------------------------------------------- DEFECTOS al guardar (huerfanos)
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor): si dos subidas de la misma sesion llegan a la vez con tipos "
                   "distintos (webm y mp4) la perdedora deja su archivo en el bucket sin fila: la purga nunca lo alcanza")
def test_DEFECTO_dos_subidas_simultaneas_de_una_sesion_no_dejan_un_archivo_sin_fila(mundo):
    sesion = f"v1-{uuid.uuid4()}"
    primera = AlmacenManipulado(mundo.almacen)
    resultado = {}

    def la_otra_peticion(ruta):                          # mientras la primera sube su mp4, la otra (webm) ya paso por todo y dejo su fila
        primera.antes_de_subir = None
        resultado["otra"] = grabaciones.guardar(mundo.repo, mundo.almacen, ticket(mundo, mundo.pa, sesion), cabecera_webm(), "video/webm", 5, ahora())
    primera.antes_de_subir = la_otra_peticion
    mp4 = b"\x00\x00\x00\x18ftypmp42" + b"m" * 100
    fila, motivo = grabaciones.guardar(mundo.repo, primera, ticket(mundo, mundo.pa, sesion), mp4, "video/mp4", 5, ahora())

    assert resultado["otra"][1] is None and motivo == "ya_subida" and fila["id"] == resultado["otra"][0]["id"]    # una sola fila, la de la primera en llegar
    sin_fila, sin_archivo = huerfanos(mundo)
    assert sin_fila == set() and sin_archivo == set(), f"archivos huerfanos: {sorted(sin_fila)}"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor): si la subida del archivo llega a guardarse pero la llamada "
                   "falla (tiempo de espera), guardar() no borra lo subido: queda un archivo sin fila")
def test_DEFECTO_si_la_subida_se_corta_despues_de_guardar_no_queda_un_archivo_sin_fila(mundo):
    roto = AlmacenManipulado(mundo.almacen)
    roto.sube_y_lanza = True
    fila, motivo = grabaciones.guardar(mundo.repo, roto, ticket(mundo, mundo.pa), cabecera_webm(), "video/webm", 5, ahora())
    assert (fila, motivo) == (None, "almacen")
    sin_fila, _ = huerfanos(mundo)
    assert sin_fila == set(), f"archivos huerfanos: {sorted(sin_fila)}"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor): si dos subidas de la misma sesion y el mismo tipo llegan a la vez, "
                   "la perdedora pisa el archivo de la ganadora (upsert) y la fila queda con el tamano del otro: archivo y fila ya no coinciden")
def test_DEFECTO_dos_subidas_simultaneas_del_mismo_tipo_no_pisan_el_archivo_de_la_fila(mundo):
    sesion = f"v1-{uuid.uuid4()}"
    primera = AlmacenManipulado(mundo.almacen)
    ganadora, perdedora = cabecera_webm(300), cabecera_webm(900)

    def la_otra_peticion(ruta):
        primera.antes_de_subir = None
        grabaciones.guardar(mundo.repo, mundo.almacen, ticket(mundo, mundo.pa, sesion), ganadora, "video/webm", 5, ahora())
    primera.antes_de_subir = la_otra_peticion
    grabaciones.guardar(mundo.repo, primera, ticket(mundo, mundo.pa, sesion), perdedora, "video/webm", 5, ahora())

    (fila,) = filas(mundo)
    guardado = mundo.almacen.bajar(fila["ruta"])
    assert fila["bytes"] == len(guardado), f"la fila dice {fila['bytes']} bytes y el archivo tiene {len(guardado)}"


# ----------------------------------------------------------------------- las reglas de la tabla (datos bien guardados)
def _fila_cruda(mundo, **cambios):
    sesion = f"v1-{uuid.uuid4()}"
    base = {"fk_id_paciente": mundo.pa, "fk_id_usuario": mundo.kine["id"], "fk_id_ejercicio": mundo.ejercicio, "sesion_camara": sesion,
            "ruta": f"{mundo.pa}/{sesion}.webm", "mime": "video/webm", "bytes": 10, "duracion": 1,
            "creado_en": "2040-11-28T10:00:00+00:00", "eliminar_en": "2040-12-12T10:00:00+00:00"}
    return {**base, **cambios}


@pytest.mark.parametrize("cambios,codigo", [
    ({"eliminar_en": "2040-11-28T10:00:00+00:00"}, "23514"),           # vence en el mismo instante en que se creo
    ({"eliminar_en": "2040-11-01T10:00:00+00:00"}, "23514"),           # vence antes de crearse
    ({"eliminar_en": None}, "23502"),                                  # sin fecha de eliminacion: nunca se purgaria
    ({"bytes": 0}, "23514"), ({"bytes": -5}, "23514"), ({"duracion": -1}, "23514"),
    ({"mime": "text/html"}, "23514"), ({"mime": "video/x-matroska"}, "23514"),
    ({"fk_id_paciente": 2_000_000_000}, "23503"), ({"fk_id_ejercicio": 2_000_000_000}, "23503"),
    ({"sesion_camara": None}, "23502"), ({"ruta": None}, "23502"),
])
def test_la_tabla_rechaza_filas_que_romperian_la_retencion(mundo, cambios, codigo):
    r = servicio("POST", "Grabaciones", json=_fila_cruda(mundo, **cambios))
    assert r.status_code in (400, 409) and r.json()["code"] == codigo, (cambios, r.status_code, r.text)
    assert filas(mundo) == []


def test_la_tabla_no_admite_dos_filas_para_la_misma_sesion_ni_la_misma_ruta(mundo):
    primera = _fila_cruda(mundo)
    assert servicio("POST", "Grabaciones", json=primera).status_code == 201
    mismas_sesion = servicio("POST", "Grabaciones", json=_fila_cruda(mundo, sesion_camara=primera["sesion_camara"]))
    misma_ruta = servicio("POST", "Grabaciones", json=_fila_cruda(mundo, ruta=primera["ruta"]))
    assert mismas_sesion.status_code == 409 and mismas_sesion.json()["code"] == "23505"
    assert misma_ruta.status_code == 409 and misma_ruta.json()["code"] == "23505"
    assert len(filas(mundo)) == 1


def test_si_se_borra_la_cuenta_de_quien_grabo_el_video_se_conserva_y_se_purga_igual(mundo):
    """``fk_id_usuario`` es ``on delete set null``: la fila (y su fecha de eliminacion) no depende de que la cuenta siga existiendo."""
    grabador = _crear("Usuarios", {"username": "v1_grabador", "password": mundo.clave, "rol": "Kinesiologo", "nombre_completo": "v1_grabador"})
    t = {**ticket(mundo, mundo.pa), "usuario": grabador["id"]}
    fila, motivo = grabaciones.guardar(mundo.repo, mundo.almacen, t, cabecera_webm(), "video/webm", 5, ahora() - timedelta(days=15))
    assert motivo is None and fila["fk_id_usuario"] == grabador["id"]
    assert servicio("DELETE", f"Usuarios?id=eq.{grabador['id']}").status_code in (200, 204)
    (queda,) = filas(mundo)
    assert queda["id"] == fila["id"] and queda["fk_id_usuario"] is None
    assert grabaciones.purgar(mundo.repo, mundo.almacen, ahora()) == (1, 0)
    assert huerfanos(mundo) == (set(), set()) and filas(mundo) == []


# ------------------------------------------------------------------------------------------------------- (i) cuota
def test_i_cuota_no_hay_tope_por_paciente_solo_por_archivo(mundo):
    """Siete videos de 5 MB de UN paciente a 14 dias: caben todos (35 MB > los 30 MB de GRABACIONES_MAX_MB, que es por ARCHIVO)."""
    cinco = b"\x1a\x45\xdf\xa3" + b"\0" * (5 * MB - 4)
    hechas = [grabar(mundo, mundo.pa, n, datos=cinco) for n in range(7)]
    total = sum(f["bytes"] for f in filas(mundo, [mundo.pa]))
    assert total == 7 * 5 * MB == 35 * MB and total > get_settings().grabaciones_max_mb * MB
    tamanos = [o["metadata"]["size"] for o in mundo.cliente.storage.from_("grabaciones").list(str(mundo.pa), {"limit": 100})]
    assert sorted(tamanos) == [5 * MB] * 7                                                  # el bucket de verdad guarda lo mismo que dice la tabla
    assert {grabaciones._instante(f["eliminar_en"]) - grabaciones._instante(f["creado_en"]) for f in hechas} == {timedelta(days=14)}


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="LIMITE: no hay cuota por paciente; los 30 MB (GRABACIONES_MAX_MB) son el tope "
                   "de CADA archivo. El espacio de un paciente a 14 dias crece con el numero de series que grabe")
def test_i_LIMITE_el_total_de_un_paciente_no_pasa_de_los_30_mb(mundo):
    cinco = b"\x1a\x45\xdf\xa3" + b"\0" * (5 * MB - 4)
    motivos = [grabaciones.guardar(mundo.repo, mundo.almacen, ticket(mundo, mundo.pa), cinco, "video/webm", 5, ahora())[1] for _ in range(7)]
    total = sum(f["bytes"] for f in filas(mundo, [mundo.pa]))
    assert total <= get_settings().grabaciones_max_mb * MB, f"{total / MB:.0f} MB guardados de un solo paciente; motivos={motivos}"


def test_i_el_tope_de_30_mb_por_archivo_en_el_borde_con_el_almacen_real(mundo):
    tope = get_settings().grabaciones_max_mb * MB
    justo = b"\x1a\x45\xdf\xa3" + b"\0" * (tope - 4)
    fila = grabar(mundo, mundo.pa, 0, datos=justo)                                           # exactamente 30 MiB: entra
    assert fila["bytes"] == tope and mundo.almacen.bajar(fila["ruta"]) == justo
    fila2, motivo = grabaciones.guardar(mundo.repo, mundo.almacen, ticket(mundo, mundo.pa), justo + b"\0", "video/webm", 5, ahora())
    assert (fila2, motivo) == (None, "demasiado_grande")                                     # 30 MiB + 1 byte: se rechaza sin subir nada
    assert len(objetos(mundo)) == 1 and len(filas(mundo)) == 1


def test_i_la_segunda_barrera_del_bucket_corta_en_50_mib(mundo):
    """Si alguien subiera GRABACIONES_MAX_MB a 50, el limite del bucket (50 MiB) sigue siendo el techo; 50 MiB + 1 byte lo rechaza Storage."""
    justo = b"\x1a\x45\xdf\xa3" + b"\0" * (50 * MB - 4)
    ruta_ok = f"{mundo.pa}/v1-limite-50mib-ok.webm"
    mundo.almacen.subir(ruta_ok, justo, "video/webm")
    assert ruta_ok in objetos(mundo)
    with pytest.raises(Exception):
        mundo.almacen.subir(f"{mundo.pa}/v1-limite-50mib-mas.webm", justo + b"\0", "video/webm")
    assert f"{mundo.pa}/v1-limite-50mib-mas.webm" not in objetos(mundo)

