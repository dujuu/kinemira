"""V3 (integridad) contra Postgres y Storage REALES: quien ve los videos y quien puede mover la autorizacion.

Requiere ``supabase start`` con las migraciones aplicadas y SUPABASE_TEST_ANON_KEY, SUPABASE_TEST_SERVICE_KEY y SUPABASE_TEST_JWT_SECRET en el
entorno (el CI las entrega; localmente salen de ``supabase status -o env``): si faltan, se saltan. Las llaves nunca se escriben en el repo.

Datos propios: usuarios ``v3_*``, pacientes ``v3_paciente_*`` y sus filas/archivos de video; todo se borra al terminar (la AUDITORIA es de
solo agregar: las peticiones de las pruebas de la aplicacion real dejan filas ``v3_*`` que ningun permiso puede borrar).

Como el resto de las pruebas contra la base, firma los JWT como los firma el servidor (``emitir_jwt``) y consulta PostgREST igual que la
aplicacion. Las marcas ``xfail(strict=True)`` documentan defectos y limites (ver tests/test_integridad_acceso.py para la misma convencion).
"""

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from pydantic import SecretStr

from app import app as flask_app
from app.auth import hash_password
from app.extensions import limiter
from app.repositories import set_repo
from app.repositories.identidad import Identidad, emitir_jwt
from app.services import acceso_paciente, almacen_video, grabaciones
from tests.conftest import datos_de_pagina

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SERVICIO = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
ANON = os.environ.get("SUPABASE_TEST_ANON_KEY")
SECRETO = os.environ.get("SUPABASE_TEST_JWT_SECRET")


def _disponible():
    if not (SERVICIO and ANON and SECRETO):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": SERVICIO}, timeout=2)
        r = httpx.get(f"{URL}/rest/v1/Grabaciones?select=id&limit=1", headers={"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}"}, timeout=2)
    except httpx.HTTPError:
        return False
    return r.status_code == 200          # sin la migracion de grabaciones aplicada no hay nada que probar


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local no disponible o sin la migracion de grabaciones")

CLAVE = "ClaveV3-Prueba99"
CODIGO = "VVVVVVVVVV"          # codigo de acceso de la persona mayor del paciente 1 (nunca existio fuera de esta prueba)
VIDEO = b"\x1a\x45\xdf\xa3" + b"v3-contenido-de-video-" * 60                     # empieza como un WebM; 1.3 kB
OTRO = b"\x1a\x45\xdf\xa3" + b"v3-video-del-otro-paciente-" * 40


# ---------------------------------------------------------------------------------------------------------- acceso a la base
def _cab(token=None, apikey=None):
    c = {"apikey": apikey or ANON, "Content-Type": "application/json", "Prefer": "return=representation"}
    if token:
        c["Authorization"] = f"Bearer {token}"
    return c


class Quien:
    """Una identidad que pregunta a PostgREST con su JWT firmado por el servidor (o sin ninguno)."""

    def __init__(self, identidad=None, token=None):
        self.token = token or (emitir_jwt(identidad, SECRETO, ttl=3600) if identidad else None)

    def pedir(self, metodo, ruta, **kw):
        cab = {**_cab(self.token), **kw.pop("cabeceras", {})}
        return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=cab, timeout=15, **kw)

    def ver(self, ruta):
        r = self.pedir("GET", ruta)
        return r.json() if r.status_code == 200 else None


def servicio(metodo, ruta, **kw):
    return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=_cab(SERVICIO, SERVICIO), timeout=15, **kw)


def _crear(tabla, datos):
    r = servicio("POST", tabla, json=datos)
    assert r.status_code == 201, r.text
    return r.json()[0]


def uno(tabla, filtro):
    filas = servicio("GET", f"{tabla}?{filtro}").json()
    return filas[0] if filas else None


def _almacen(metodo, ruta, token=None, apikey=None, **kw):
    cab = {"apikey": apikey or ANON, **kw.pop("cabeceras", {})}
    if token:
        cab["Authorization"] = f"Bearer {token}"
    return httpx.request(metodo, f"{URL}/storage/v1/{ruta}", headers=cab, timeout=20, **kw)


def _subir_objeto(ruta, datos):
    r = _almacen("POST", f"object/grabaciones/{ruta}", token=SERVICIO, apikey=SERVICIO, content=datos, cabeceras={"Content-Type": "video/webm"})
    assert r.status_code == 200, r.text


def _borrar_objeto(ruta):
    _almacen("DELETE", f"object/grabaciones/{ruta}", token=SERVICIO, apikey=SERVICIO)


def _limpiar():
    """Borra TODO lo de esta prueba: primero los archivos de las filas de sus pacientes, luego los pacientes (cascada) y las cuentas."""
    pacientes = servicio("GET", "Pacientes?select=id_paciente&nombre_completo=like.v3_paciente_*").json()
    if pacientes:
        ids = ",".join(str(p["id_paciente"]) for p in pacientes)
        for fila in servicio("GET", f"Grabaciones?select=ruta&fk_id_paciente=in.({ids})").json():
            _borrar_objeto(fila["ruta"])
        servicio("DELETE", f"Grabaciones?fk_id_paciente=in.({ids})")
        servicio("DELETE", f"Pacientes?id_paciente=in.({ids})")                  # cascada: cuenta, accesos, registros
    servicio("DELETE", "Usuarios?username=like.v3_*")


def _grabar(paciente, ejercicio, datos=VIDEO, dias_de_edad=2, dias_de_vida=14):
    """Una grabacion como la deja la subida: el archivo en el bucket privado y su fila (con el servicio, como el servidor)."""
    sesion = str(uuid.uuid4())
    ruta = f"{paciente}/{sesion}.webm"
    _subir_objeto(ruta, datos)
    creado = datetime.now(timezone.utc) - timedelta(days=dias_de_edad)
    fila = _crear("Grabaciones", {"fk_id_paciente": paciente, "fk_id_ejercicio": ejercicio, "sesion_camara": sesion, "ruta": ruta,
                                  "mime": "video/webm", "bytes": len(datos), "duracion": 12.5, "creado_en": creado.isoformat(),
                                  "eliminar_en": (creado + timedelta(days=dias_de_vida)).isoformat()})
    return fila


@pytest.fixture(scope="module")
def mundo():
    """Dos kinesiologos con un paciente cada uno (y la cuenta de su persona mayor), un administrador, un video vigente por paciente y uno vencido."""
    _limpiar()
    ninguna = uno("Limitaciones", "nombre=eq.Ninguna&select=id")["id"]
    ejercicio = uno("Ejercicios", "select=id&order=id&limit=1")["id"]
    clave = hash_password(CLAVE)
    k1, k2, admin = (_crear("Usuarios", {"username": f"v3_{n}", "password": clave, "rol": rol, "nombre_completo": f"{n} v3_"})
                     for n, rol in (("k1", "Kinesiologo"), ("k2", "Kinesiologo"), ("admin", "Administrador")))
    p1 = _crear("Pacientes", {"fk_id_kinesiologo": k1["id"], "fk_id_limitacion": ninguna, "nombre_completo": "v3_paciente_1"})
    p2 = _crear("Pacientes", {"fk_id_kinesiologo": k2["id"], "fk_id_limitacion": ninguna, "nombre_completo": "v3_paciente_2"})
    u1 = _crear("Usuarios", {"username": "v3_m1", "password": clave, "rol": "Paciente", "nombre_completo": "m1 v3_", "fk_id_paciente": p1["id_paciente"]})
    u2 = _crear("Usuarios", {"username": "v3_m2", "password": clave, "rol": "Paciente", "nombre_completo": "m2 v3_", "fk_id_paciente": p2["id_paciente"]})
    expira = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()          # el codigo con el que entra la persona mayor del paciente 1
    _crear("AccesosPaciente", {"fk_id_paciente": p1["id_paciente"], "huella": acceso_paciente.huella(CODIGO, flask_app.secret_key), "expira_en": expira,
                               "creado_por": k1["id"]})
    g1 = _grabar(p1["id_paciente"], ejercicio)
    g2 = _grabar(p2["id_paciente"], ejercicio, datos=OTRO)
    # «Vencida» SIN estarlo de verdad en la base: vence en 2 dias y las pruebas adelantan el reloj de la aplicacion (``_reloj_adelantado``). Una
    # fila realmente vencida la barreria cualquier ``purgar`` que corra a la vez contra esta misma base (la purga recorre TODA la tabla).
    vencida = _grabar(p1["id_paciente"], ejercicio, dias_de_edad=12, dias_de_vida=14)
    datos = dict(k1=k1, k2=k2, admin=admin, p1=p1, p2=p2, u1=u1, u2=u2, g1=g1, g2=g2, vencida=vencida, ejercicio=ejercicio, ninguna=ninguna)
    try:
        yield {
            **datos,
            "como_k1": Quien(Identidad(k1["id"], "Kinesiologo")), "como_k2": Quien(Identidad(k2["id"], "Kinesiologo")),
            "como_admin": Quien(Identidad(admin["id"], "Administrador")),
            "como_m1": Quien(Identidad(u1["id"], "Paciente", p1["id_paciente"])), "como_m2": Quien(Identidad(u2["id"], "Paciente", p2["id_paciente"])),
            "como_anon": Quien(),
        }
    finally:
        _limpiar()


def _ids(filas):
    return {f["id"] for f in filas}


DIAS_ADELANTADOS = 5          # ``mundo["g1"]`` vence en 12 dias (sigue vigente); ``mundo["vencida"]`` en 2 (ya vencio)


def _reloj_adelantado(monkeypatch, dias=DIAS_ADELANTADOS):
    """La aplicacion cree que hoy es dentro de ``dias``: lo que vence antes ya esta vencido y NADIE lo purgo."""
    import app.blueprints._ficha as ficha
    import app.blueprints.grabaciones as bp
    real = datetime

    class Adelantado(datetime):
        @classmethod
        def now(cls, tz=None):
            return real.now(tz) + timedelta(days=dias)

    monkeypatch.setattr(bp, "_ahora", lambda: real.now(timezone.utc) + timedelta(days=dias))
    monkeypatch.setattr(ficha, "datetime", Adelantado)


def _mias(mundo):
    return {mundo["g1"]["id"], mundo["g2"]["id"], mundo["vencida"]["id"]}


@pytest.fixture
def tocable(mundo):
    """Un paciente DESECHABLE del kinesiologo 1 (autoriza_video apagado) para las pruebas que mueven la casilla; se borra al terminar."""
    p = _crear("Pacientes", {"fk_id_kinesiologo": mundo["k1"]["id"], "fk_id_limitacion": mundo["ninguna"], "nombre_completo": "v3_paciente_tocable"})
    yield p
    servicio("DELETE", f"Pacientes?id_paciente=eq.{p['id_paciente']}")


# ================================================================================================ (e) la politica de fila de Grabaciones
def test_el_kinesiologo_dueno_ve_sus_filas_y_ninguna_ajena(mundo):
    filas = mundo["como_k1"].ver("Grabaciones?select=*")
    assert filas is not None
    visibles = _ids(filas) & _mias(mundo)
    assert visibles == {mundo["g1"]["id"], mundo["vencida"]["id"]}                       # las dos suyas
    assert not [f for f in filas if f["fk_id_paciente"] == mundo["p2"]["id_paciente"]]                  # nada del paciente del otro kinesiologo
    uno_solo = mundo["como_k1"].ver(f"Grabaciones?id=eq.{mundo['g1']['id']}")
    assert [f["id"] for f in uno_solo] == [mundo["g1"]["id"]] and uno_solo[0]["ruta"] == mundo["g1"]["ruta"]


def test_otro_kinesiologo_solo_ve_las_de_sus_propios_pacientes(mundo):
    filas = mundo["como_k2"].ver("Grabaciones?select=id,fk_id_paciente")
    assert _ids(filas) & _mias(mundo) == {mundo["g2"]["id"]}
    for ajeno in (mundo["g1"], mundo["vencida"]):
        assert mundo["como_k2"].ver(f"Grabaciones?id=eq.{ajeno['id']}") == []
    assert mundo["como_k2"].ver(f"Grabaciones?fk_id_paciente=eq.{mundo['p1']['id_paciente']}") == []


@pytest.mark.parametrize("quien", ["como_admin", "como_m1", "como_m2"])
def test_el_administrador_y_las_personas_mayores_no_ven_ninguna_fila_ni_la_propia(mundo, quien):
    """La persona mayor tampoco ve el video de SU ficha, y el administrador (que si ve las fichas) no ve ninguno."""
    yo = mundo[quien]
    assert _ids(yo.ver("Grabaciones?select=id") or []) & _mias(mundo) == set()
    for g in (mundo["g1"], mundo["g2"], mundo["vencida"]):
        assert yo.ver(f"Grabaciones?id=eq.{g['id']}") == []
    assert yo.ver(f"Grabaciones?fk_id_paciente=eq.{mundo['p1']['id_paciente']}") == []


def test_sin_identidad_no_se_lee_nada(mundo):
    r = mundo["como_anon"].pedir("GET", "Grabaciones?select=*")
    assert r.status_code in (401, 403) and "ruta" not in r.text
    assert Quien(token="no.es.un.jwt").pedir("GET", "Grabaciones?select=*").status_code == 401
    otra_clave = Quien(token=emitir_jwt(Identidad(mundo["k1"]["id"], "Kinesiologo"), "otra-clave-que-no-es-la-del-proyecto-00000"))
    assert otra_clave.pedir("GET", "Grabaciones?select=*").status_code == 401
    vencido = Quien(token=emitir_jwt(Identidad(mundo["k1"]["id"], "Kinesiologo"), SECRETO, ahora=datetime.now().timestamp() - 7200))
    assert vencido.pedir("GET", "Grabaciones?select=*").status_code == 401


@pytest.mark.parametrize("quien", ["como_admin", "como_m1", "como_k2"])
@pytest.mark.parametrize("consulta", [
    "Grabaciones?select=*", "Grabaciones?select=id,ruta,sesion_camara&ruta=like.*", "Grabaciones?or=(id.gt.0,id.lt.1)&select=id", "Grabaciones?id=gt.0&order=id.desc&limit=1000",
    "Grabaciones?select=id,Pacientes(nombre_completo)", "Grabaciones?select=id&fk_id_paciente=not.is.null", "Grabaciones?and=(id.gte.0)&select=*",
    "Grabaciones?select=id&eliminar_en=lt.2100-01-01", "Grabaciones?select=id&mime=in.(video/webm,video/mp4)",
])
def test_ningun_filtro_ni_union_ni_orden_esquiva_la_politica(mundo, quien, consulta):
    filas = mundo[quien].ver(consulta)
    assert filas is not None and not (_ids(filas) & ({mundo["g1"]["id"], mundo["vencida"]["id"]} | ({mundo["g2"]["id"]} if quien != "como_k2" else set())))
    assert "v3-contenido" not in str(filas)


@pytest.mark.parametrize("quien", ["como_admin", "como_m1", "como_m2"])
def test_el_conteo_no_delata_cuantos_videos_hay(mundo, quien):
    propios = f"fk_id_paciente=in.({mundo['p1']['id_paciente']},{mundo['p2']['id_paciente']})"
    r = mundo[quien].pedir("GET", f"Grabaciones?select=id&{propios}", cabeceras={"Prefer": "count=exact"})
    assert r.status_code == 200 and r.json() == [] and r.headers["content-range"].endswith("/0"), (r.status_code, r.headers.get("content-range"))
    visto_por_el_dueno = mundo["como_k1"].pedir("GET", f"Grabaciones?select=id&fk_id_paciente=eq.{mundo['p1']['id_paciente']}", cabeceras={"Prefer": "count=exact"})
    assert visto_por_el_dueno.headers["content-range"].endswith("/2")                              # control: el dueño si cuenta sus dos


def test_la_union_desde_pacientes_trae_las_grabaciones_solo_al_dueno(mundo):
    consulta = f"Pacientes?select=id_paciente,Grabaciones(id,ruta,sesion_camara)&id_paciente=eq.{mundo['p1']['id_paciente']}"
    dueno = mundo["como_k1"].ver(consulta)
    assert {g["id"] for g in dueno[0]["Grabaciones"]} == {mundo["g1"]["id"], mundo["vencida"]["id"]}
    for quien in ("como_admin", "como_m1"):                     # SI ven la ficha, pero la union viene vacia
        filas = mundo[quien].ver(consulta)
        assert filas and filas[0]["id_paciente"] == mundo["p1"]["id_paciente"] and filas[0]["Grabaciones"] == [], quien
    assert mundo["como_k2"].ver(consulta) == []                  # ni la ficha


@pytest.mark.parametrize("quien", ["como_k1", "como_k2", "como_admin", "como_m1", "como_anon"])
def test_ninguna_identidad_puede_insertar_actualizar_ni_borrar_ni_el_dueno(mundo, quien):
    yo, g1 = mundo[quien], mundo["g1"]
    antes = servicio("GET", f"Grabaciones?select=*&id=eq.{g1['id']}").json()
    propios = f"fk_id_paciente=in.({mundo['p1']['id_paciente']},{mundo['p2']['id_paciente']})"          # «en masa», pero solo sobre los datos de esta prueba
    nueva = {"fk_id_paciente": mundo["p1"]["id_paciente"], "fk_id_ejercicio": mundo["ejercicio"], "sesion_camara": str(uuid.uuid4()),
             "ruta": f"{mundo['p1']['id_paciente']}/v3-{uuid.uuid4()}.webm", "mime": "video/webm", "bytes": 10,
             "eliminar_en": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()}
    intentos = [
        yo.pedir("POST", "Grabaciones", json=nueva),
        yo.pedir("POST", "Grabaciones?on_conflict=sesion_camara", json={**nueva, "sesion_camara": g1["sesion_camara"], "eliminar_en": "2100-01-01T00:00:00+00:00"},
                 cabeceras={"Prefer": "resolution=merge-duplicates,return=representation"}),
        yo.pedir("PATCH", f"Grabaciones?id=eq.{g1['id']}", json={"eliminar_en": "2100-01-01T00:00:00+00:00"}),
        yo.pedir("PATCH", f"Grabaciones?{propios}", json={"fk_id_paciente": mundo["p2"]["id_paciente"]}),
        yo.pedir("DELETE", f"Grabaciones?id=eq.{g1['id']}"),
        yo.pedir("DELETE", f"Grabaciones?{propios}"),
    ]
    for r in intentos:
        assert r.status_code in (401, 403), (quien, r.request.method, r.status_code, r.text[:200])      # sin permiso de tabla: ni siquiera «0 filas»
    assert servicio("GET", f"Grabaciones?select=*&id=eq.{g1['id']}").json() == antes
    assert not servicio("GET", f"Grabaciones?sesion_camara=eq.{nueva['sesion_camara']}").json()
    assert not servicio("GET", f"Grabaciones?ruta=eq.{nueva['ruta']}").json()


def test_el_servicio_si_escribe_y_borra_asi_que_las_negativas_de_arriba_son_de_los_permisos(mundo):
    """Control: el rechazo de las identidades de usuario no es porque la tabla este rota."""
    fila = _grabar(mundo["p1"]["id_paciente"], mundo["ejercicio"], datos=OTRO)
    try:
        assert uno("Grabaciones", f"id=eq.{fila['id']}") is not None
    finally:
        assert servicio("DELETE", f"Grabaciones?id=eq.{fila['id']}").status_code in (200, 204)
        _borrar_objeto(fila["ruta"])
    assert uno("Grabaciones", f"id=eq.{fila['id']}") is None


def test_si_el_paciente_cambia_de_kinesiologo_el_acceso_se_mueve_en_el_acto(mundo):
    p1 = mundo["p1"]["id_paciente"]
    try:
        assert servicio("PATCH", f"Pacientes?id_paciente=eq.{p1}", json={"fk_id_kinesiologo": mundo["k2"]["id"]}).status_code == 200
        assert mundo["como_k1"].ver(f"Grabaciones?id=eq.{mundo['g1']['id']}") == []
        assert [f["id"] for f in mundo["como_k2"].ver(f"Grabaciones?id=eq.{mundo['g1']['id']}")] == [mundo["g1"]["id"]]
    finally:
        servicio("PATCH", f"Pacientes?id_paciente=eq.{p1}", json={"fk_id_kinesiologo": mundo["k1"]["id"]})
    assert [f["id"] for f in mundo["como_k1"].ver(f"Grabaciones?id=eq.{mundo['g1']['id']}")] == [mundo["g1"]["id"]]


@pytest.mark.parametrize("quien", ["como_k1", "como_admin", "como_anon"])
def test_la_funcion_de_la_politica_y_su_esquema_no_se_ofrecen_como_api(mundo, quien):
    """``kinemira.es_kine_del_paciente`` vive en un esquema que PostgREST no expone: nadie la llama por la API ni pide ese perfil."""
    r = mundo[quien].pedir("POST", "rpc/es_kine_del_paciente", json={"p_id": mundo["p1"]["id_paciente"]})
    assert r.status_code in (401, 404)
    r = mundo[quien].pedir("GET", "Grabaciones?select=id", cabeceras={"Accept-Profile": "kinemira"})
    assert r.status_code in (401, 406)


def test_un_jwt_con_el_rol_de_otro_no_abre_mas_de_lo_que_dice(mundo):
    """El servidor firma uid y rol; la politica solo cree en lo que dice la firma. Un kinesiologo sin pacientes (el administrador con rol de kine) ve cero."""
    sin_pacientes = Quien(Identidad(mundo["admin"]["id"], "Kinesiologo"))
    assert _ids(sin_pacientes.ver("Grabaciones?select=id")) & _mias(mundo) == set()
    # y una cuenta de persona mayor que dice ser de otro paciente solo cambia a QUE ficha tiene acceso, nunca a los videos
    disfrazada = Quien(Identidad(mundo["u1"]["id"], "Paciente", mundo["p2"]["id_paciente"]))
    assert _ids(disfrazada.ver("Grabaciones?select=id")) & _mias(mundo) == set()


# =============================================================================================================== el bucket privado
@pytest.mark.parametrize("quien", ["como_k1", "como_k2", "como_admin", "como_m1", "como_anon"])
def test_el_bucket_no_entrega_ni_lista_ni_firma_nada_a_ninguna_identidad(mundo, quien):
    """Ni siquiera el kinesiologo dueño llega al archivo por Storage: el video sale solo por la aplicacion."""
    token, ruta = mundo[quien].token, mundo["g1"]["ruta"]
    peticiones = [("GET", f"object/grabaciones/{ruta}", {}), ("GET", f"object/authenticated/grabaciones/{ruta}", {}),
                  ("GET", f"object/public/grabaciones/{ruta}", {}), ("GET", f"object/info/grabaciones/{ruta}", {}),
                  ("POST", f"object/sign/grabaciones/{ruta}", {"json": {"expiresIn": 60}}),
                  ("POST", "object/list/grabaciones", {"json": {"prefix": "", "limit": 1000}}),
                  ("POST", "object/list/grabaciones", {"json": {"prefix": str(mundo["p1"]["id_paciente"]), "limit": 1000}})]
    for metodo, destino, extra in peticiones:
        r = _almacen(metodo, destino, token=token, **extra)
        assert b"v3-contenido-de-video" not in r.content, (quien, destino)
        assert r.status_code != 200 or r.json() in ([], {}) or (isinstance(r.json(), list) and not any(mundo["g1"]["ruta"].split("/")[1] in str(o) for o in r.json())), (quien, destino, r.text[:200])
        assert "signedURL" not in r.text and "signedUrl" not in r.text, (quien, destino)
    ajenos = [("POST", f"object/grabaciones/{mundo['p1']['id_paciente']}/v3-intruso.webm", {"content": VIDEO, "cabeceras": {"Content-Type": "video/webm"}}),
              ("PUT", f"object/grabaciones/{ruta}", {"content": b"x", "cabeceras": {"Content-Type": "video/webm"}}),
              ("DELETE", f"object/grabaciones/{ruta}", {}), ("DELETE", "object/grabaciones", {"json": {"prefixes": [ruta]}})]
    for metodo, destino, extra in ajenos:
        r = _almacen(metodo, destino, token=token, **extra)
        assert r.status_code != 200 or r.json() in ([], {}), (quien, metodo, destino, r.text[:200])
    _borrar_objeto(f"{mundo['p1']['id_paciente']}/v3-intruso.webm")                    # por si alguna defensa fallara, no queda basura
    leido = _almacen("GET", f"object/grabaciones/{ruta}", token=SERVICIO, apikey=SERVICIO)
    assert leido.status_code == 200 and leido.content == VIDEO                           # el archivo sigue ahi, intacto (control)


def test_el_servicio_si_ve_el_archivo_y_lo_lista(mundo):
    prefijo = str(mundo["p1"]["id_paciente"])
    r = _almacen("POST", "object/list/grabaciones", token=SERVICIO, apikey=SERVICIO, json={"prefix": prefijo, "limit": 100})
    assert r.status_code == 200 and mundo["g1"]["ruta"].split("/")[1] in r.text


# ====================================================================== (f) quien puede cambiar Pacientes.autoriza_video con su JWT directo
def _casilla(paciente):
    return {k: v for k, v in uno("Pacientes", f"id_paciente=eq.{paciente['id_paciente']}&select=autoriza_video,autoriza_video_en").items()}


def test_el_dueno_si_puede_mover_su_casilla_directo_en_la_api(mundo, tocable):
    """Control (lo que la aplicacion hace con la identidad del kinesiologo): el arreglo de la brecha NO debe romper esto."""
    r = mundo["como_k1"].pedir("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}",
                               json={"autoriza_video": True, "autoriza_video_en": datetime.now(timezone.utc).isoformat()})
    assert r.status_code == 200 and r.json()[0]["autoriza_video"] is True
    r = mundo["como_k1"].pedir("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}", json={"autoriza_video": False, "autoriza_video_en": None})
    assert r.status_code == 200 and _casilla(tocable) == {"autoriza_video": False, "autoriza_video_en": None}


@pytest.mark.parametrize("quien", ["como_k2", "como_m1", "como_anon"])
def test_ni_otro_kinesiologo_ni_la_persona_mayor_ni_un_anonimo_mueven_la_casilla(mundo, tocable, quien):
    r = mundo[quien].pedir("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}", json={"autoriza_video": True})
    assert r.status_code in (401, 403) or (r.status_code == 200 and r.json() == []), (quien, r.status_code, r.text)
    assert _casilla(tocable) == {"autoriza_video": False, "autoriza_video_en": None}
    r = mundo[quien].pedir("PATCH", "Pacientes?nombre_completo=like.v3_paciente_*", json={"autoriza_video": True})          # y en masa (solo los de la prueba)
    assert not (r.status_code == 200 and any(f["id_paciente"] == tocable["id_paciente"] for f in r.json())), (quien, r.text[:200])
    assert _casilla(tocable)["autoriza_video"] is False


def test_el_administrador_no_puede_autorizar_el_video_de_un_paciente_por_la_api(mundo, tocable):
    r = mundo["como_admin"].pedir("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}",
                                  json={"autoriza_video": True, "autoriza_video_en": datetime.now(timezone.utc).isoformat()})
    try:
        assert r.status_code in (401, 403) or (r.status_code == 200 and r.json() == []), (r.status_code, r.text[:300])
        assert _casilla(tocable)["autoriza_video"] is False
    finally:
        servicio("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}", json={"autoriza_video": False, "autoriza_video_en": None})


def test_el_administrador_no_puede_retirar_la_autorizacion_de_un_paciente_por_la_api(mundo, tocable):
    servicio("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}", json={"autoriza_video": True, "autoriza_video_en": datetime.now(timezone.utc).isoformat()})
    r = mundo["como_admin"].pedir("PATCH", f"Pacientes?id_paciente=eq.{tocable['id_paciente']}", json={"autoriza_video": False, "autoriza_video_en": None})
    assert r.status_code in (401, 403) or (r.status_code == 200 and r.json() == []), (r.status_code, r.text[:300])
    assert _casilla(tocable)["autoriza_video"] is True


def test_el_administrador_no_puede_crear_un_paciente_ya_autorizado_para_video(mundo):
    r = mundo["como_admin"].pedir("POST", "Pacientes", json={"fk_id_kinesiologo": mundo["k1"]["id"], "fk_id_limitacion": mundo["ninguna"],
                                                              "nombre_completo": "v3_paciente_alta_admin", "autoriza_video": True,
                                                              "autoriza_video_en": datetime.now(timezone.utc).isoformat()})
    try:
        assert r.status_code in (401, 403), (r.status_code, r.text[:300])
    finally:
        servicio("DELETE", "Pacientes?nombre_completo=eq.v3_paciente_alta_admin")


def test_el_administrador_si_puede_dar_de_alta_un_paciente_sin_autorizacion_de_video(mundo):
    """Control del arreglo propuesto: restringir SOLO la casilla; el resto de lo que hace el administrador sobre fichas sigue igual."""
    r = mundo["como_admin"].pedir("POST", "Pacientes", json={"fk_id_kinesiologo": mundo["k1"]["id"], "fk_id_limitacion": mundo["ninguna"],
                                                              "nombre_completo": "v3_paciente_alta_admin_sin_video"})
    try:
        assert r.status_code == 201 and r.json()[0]["autoriza_video"] is False
        r = mundo["como_admin"].pedir("PATCH", f"Pacientes?id_paciente=eq.{r.json()[0]['id_paciente']}", json={"nombre_completo": "v3_paciente_alta_admin_sin_video2"})
        assert r.status_code == 200
    finally:
        servicio("DELETE", "Pacientes?nombre_completo=like.v3_paciente_alta_admin_sin_video*")


# ========================================================================= la aplicacion REAL (Flask + PostgREST + Storage de verdad)
@pytest.fixture(scope="module")
def entorno_real(mundo):
    """La aplicacion con su repositorio de verdad apuntando a la base local (como tests/test_integracion_app_rls.py), una vez por modulo."""
    import app as paquete
    from app.settings import get_settings
    from supabase import create_client

    with pytest.MonkeyPatch.context() as mp:
        ajustes = get_settings()
        mp.setattr(ajustes, "supabase_url", URL)
        mp.setattr(ajustes, "supabase_anon_key", SecretStr(ANON))
        mp.setattr(ajustes, "supabase_jwt_secret", SecretStr(SECRETO))
        mp.setattr(paquete, "supabase", create_client(URL, SERVICIO))
        set_repo(None)
        flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        limiter.enabled = False
        yield flask_app
        set_repo(None)


@pytest.fixture
def real(entorno_real, monkeypatch):
    """Por prueba: el almacen REAL (Storage local; el autouse ``almacen_fake`` de conftest lo reemplaza en cada prueba) y sin purga."""
    from supabase import create_client
    almacen_video.set_almacen(almacen_video.AlmacenVideo(create_client(URL, SERVICIO)))
    # La purga barre TODA la tabla (tambien lo vencido de quien corre otras pruebas a la vez): aqui no se permite que corra.
    monkeypatch.setattr(grabaciones, "purgar_si_toca", lambda *a, **k: None)
    yield entorno_real


@pytest.fixture
def sin_errores(caplog):
    """Un error registrado (fallo de la base, permiso negado) es una falla aunque la ruta lo disimule."""
    with caplog.at_level(logging.WARNING):
        yield
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == []


def _entrar(usuario):
    c = flask_app.test_client()
    r = c.post("/login", data={"nombreUsuario": f"v3_{usuario}", "password": CLAVE})
    assert r.status_code == 302, r.data.decode()[:300]
    return c


def _entrar_persona_mayor():
    c = flask_app.test_client()
    assert c.post("/ingreso", data={"codigo": CODIGO}).status_code == 302
    return c


@pytest.fixture(scope="module")
def _sesiones(entorno_real, mundo):
    """Cada rol entra UNA vez (la auditoria es de solo agregar: cada ingreso deja una fila que nadie puede borrar)."""
    return {"dueño": _entrar("k1"), "kine_ajeno": _entrar("k2"), "administrador": _entrar("admin"),
            "persona_mayor": _entrar_persona_mayor(), "anonimo": flask_app.test_client()}


@pytest.fixture
def actores(real, _sesiones):
    return _sesiones


RUTAS = ("/grabaciones/{id}", "/grabaciones/{id}/archivo", "/grabaciones/{id}/descargar")


def test_el_dueno_ve_reproduce_y_descarga_el_archivo_guardado_en_storage(actores, mundo, sin_errores):
    g = mundo["g1"]["id"]
    assert actores["dueño"].get(f"/grabaciones/{g}").status_code == 200
    r = actores["dueño"].get(f"/grabaciones/{g}/archivo")
    assert r.status_code == 200 and r.data == VIDEO and r.headers["Content-Type"] == "video/webm" and r.headers["X-Content-Type-Options"] == "nosniff"
    r = actores["dueño"].get(f"/grabaciones/{g}/archivo", headers={"Range": "bytes=10-19"})
    assert r.status_code == 206 and r.data == VIDEO[10:20]
    r = actores["dueño"].get(f"/grabaciones/{g}/descargar")
    assert r.status_code == 200 and r.data == VIDEO and r.headers["Content-Disposition"].startswith("attachment; filename=video-paciente-")
    assert mundo["g1"]["ruta"] not in r.headers["Content-Disposition"]


@pytest.mark.parametrize("ruta", ("archivo", "descargar"))
def test_una_fila_viva_sin_su_archivo_en_el_almacen_real_da_410_y_no_un_503_de_almacen_caido(actores, mundo, sin_errores, ruta):
    """F8 con Storage de verdad: el objeto falta (404 «Object not found»), no es una caida. Solo el dueño lo ve; el resto, el 404 de siempre."""
    g = _grabar(mundo["p1"]["id_paciente"], mundo["ejercicio"])
    try:
        _borrar_objeto(g["ruta"])
        r = actores["dueño"].get(f"/grabaciones/{g['id']}/{ruta}")
        assert r.status_code == 410 and "no responde" not in r.get_data(as_text=True)
        assert actores["kine_ajeno"].get(f"/grabaciones/{g['id']}/{ruta}").status_code == 404
    finally:
        servicio("DELETE", f"Grabaciones?id=eq.{g['id']}")


def _lo_manda_a_ingresar(respuesta):
    """La sesion de la persona mayor no vale fuera de su zona (app/zonas.py): en las paginas del personal es un desconocido."""
    return respuesta.status_code == 302 and "/login" in respuesta.headers["Location"] and VIDEO not in respuesta.data


@pytest.mark.parametrize("ruta", RUTAS)
def test_con_la_base_real_la_persona_mayor_no_llega_a_las_paginas_de_video_del_personal(actores, mundo, sin_errores, ruta):
    assert actores["persona_mayor"].get("/mi").status_code == 200                               # su sesion esta viva: no es que haya caducado
    for id_ in (mundo["g1"]["id"], 2_000_000_000):                                              # y no distingue uno real de uno inventado
        assert _lo_manda_a_ingresar(actores["persona_mayor"].get(ruta.format(id=id_)))


@pytest.mark.parametrize("quien", ["kine_ajeno", "administrador"])
@pytest.mark.parametrize("ruta", RUTAS)
def test_con_la_base_real_nadie_mas_recibe_nada_y_es_el_mismo_404_que_un_id_inexistente(actores, mundo, sin_errores, quien, ruta):
    ajena = actores[quien].get(ruta.format(id=mundo["g1"]["id"]))
    inexistente = actores[quien].get(ruta.format(id=2_000_000_000))
    assert ajena.status_code == inexistente.status_code == 404 and VIDEO not in ajena.data and len(ajena.data) == len(inexistente.data)


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_sesion_se_va_al_login_con_la_base_real(actores, mundo, ruta):
    r = actores["anonimo"].get(ruta.format(id=mundo["g1"]["id"]))
    assert r.status_code == 302 and "/login" in r.headers["Location"] and VIDEO not in r.data


@pytest.mark.parametrize("quien", ["dueño", "kine_ajeno"])
@pytest.mark.parametrize("id_", ["9223372036854775807", "9223372036854775808", str(10 ** 30)])
def test_ids_enormes_o_negativos_no_llegan_a_romper_la_base_ni_dan_500(actores, sin_errores, quien, id_):
    for ruta in RUTAS:
        assert actores[quien].get(ruta.format(id=id_)).status_code == 404, (quien, id_, ruta)


def test_un_video_vencido_y_sin_purgar_da_410_solo_a_su_kinesiologo_y_no_se_purga_al_verlo(actores, mundo, monkeypatch, sin_errores):
    v, vigente = mundo["vencida"], mundo["g1"]
    _reloj_adelantado(monkeypatch)
    for ruta in RUTAS:
        assert actores["dueño"].get(ruta.format(id=v["id"])).status_code == 410, ruta
        assert actores["dueño"].get(ruta.format(id=vigente["id"])).status_code == 200, ruta           # el otro video del mismo paciente sigue vivo
        for quien in ("kine_ajeno", "administrador"):
            assert actores[quien].get(ruta.format(id=v["id"])).status_code == 404, (quien, ruta)
        assert _lo_manda_a_ingresar(actores["persona_mayor"].get(ruta.format(id=v["id"]))), ruta
    assert uno("Grabaciones", f"id=eq.{v['id']}") is not None                                   # ver no borra
    assert _almacen("GET", f"object/grabaciones/{v['ruta']}", token=SERVICIO, apikey=SERVICIO).status_code == 200


def test_la_base_protege_al_administrador_aunque_la_app_dejara_de_frenarlo(actores, mundo, monkeypatch, sin_errores):
    """Dos barreras independientes: quitando el chequeo de rol de la aplicacion (aqui simulado), la politica de fila le sigue ocultando la fila."""
    import app.blueprints.grabaciones as bp

    class TodosKinesiologo:
        def __getattr__(self, nombre):
            return "Kinesiologo" if nombre == "rol" else getattr(real_current_user, nombre)

    real_current_user = bp.current_user
    monkeypatch.setattr(bp, "current_user", TodosKinesiologo())
    for ruta in RUTAS:
        assert actores["administrador"].get(ruta.format(id=mundo["g1"]["id"])).status_code == 404, ruta        # la base devuelve «ninguna fila»
        assert actores["dueño"].get(ruta.format(id=mundo["g1"]["id"])).status_code == 200                       # y al dueño no se le estorba


def _filas_con_video(datos):
    """Las filas del historial (con su clave ``video``) dentro de los datos que el servidor entrega a la pantalla."""
    if isinstance(datos, dict):
        if "video" in datos and "ejercicio" in datos:
            yield datos
        for v in datos.values():
            yield from _filas_con_video(v)
    elif isinstance(datos, list):
        for v in datos:
            yield from _filas_con_video(v)


def test_el_historial_real_enlaza_solo_el_video_vigente_y_el_enlace_abre(actores, mundo, monkeypatch, sin_errores):
    _reloj_adelantado(monkeypatch)
    registros = {}
    for nombre in ("g1", "vencida"):
        g = mundo[nombre]
        registros[nombre] = _crear("Registros", {"fk_id_paciente": mundo["p1"]["id_paciente"], "fk_id_ejercicio": mundo["ejercicio"], "repeticiones": 5,
                                                 "duracion": 30, "sesion_camara": g["sesion_camara"], "modo": "autoguiado",
                                                 "finalizado_en": datetime.now(timezone.utc).isoformat()})["id"]
    r = actores["dueño"].get(f"/paciente/{mundo['p1']['id_paciente']}?pestana=historial")
    assert r.status_code == 200
    filas = {f["id"]: f for f in _filas_con_video(datos_de_pagina(r))}
    assert set(filas) >= set(registros.values())
    assert filas[registros["g1"]]["video"]["id"] == mundo["g1"]["id"] and set(filas[registros["g1"]]["video"]) == {"id", "elimina"}
    assert filas[registros["vencida"]]["video"] is None                                         # vencida y sin purgar: ni enlace ni rastro
    html = r.get_data(as_text=True)
    assert mundo["g1"]["ruta"] not in html and mundo["g1"]["sesion_camara"] not in html and mundo["vencida"]["ruta"] not in html
    assert actores["dueño"].get(f"/grabaciones/{filas[registros['g1']]['video']['id']}").status_code == 200       # el enlace abre
    assert actores["kine_ajeno"].get(f"/paciente/{mundo['p1']['id_paciente']}?pestana=historial").status_code == 403


def test_la_casilla_con_la_base_real_solo_la_mueve_su_kinesiologo(actores, mundo, tocable, sin_errores):
    datos = {"nombrePaciente": "v3_paciente_tocable", "fechaNacimiento": "1950-01-01", "genero": "femenino", "fkIdLimitacion": str(mundo["ninguna"]),
             "vision": "normal", "audicion": "normal", "autorizaVideo": "y"}
    url = f"/paciente/{tocable['id_paciente']}/editar"
    for quien in ("kine_ajeno", "administrador"):
        assert actores[quien].post(url, data=datos).status_code in (403, 404), quien
    assert _lo_manda_a_ingresar(actores["persona_mayor"].post(url, data=datos))
    assert actores["anonimo"].post(url, data=datos).status_code == 302
    assert _casilla(tocable) == {"autoriza_video": False, "autoriza_video_en": None}
    assert actores["dueño"].post(url, data=datos).status_code == 302
    ficha = _casilla(tocable)
    assert ficha["autoriza_video"] is True
    assert abs(datetime.fromisoformat(ficha["autoriza_video_en"]) - datetime.now(timezone.utc)) < timedelta(minutes=2)
    assert actores["dueño"].post(url, data={k: v for k, v in datos.items() if k != "autorizaVideo"}).status_code == 302
    assert _casilla(tocable) == {"autoriza_video": False, "autoriza_video_en": None}
    cambios = servicio("GET", f"Auditoria?select=accion,username,paciente_id&paciente_id=eq.{tocable['id_paciente']}"
                              "&accion=in.(pacientes.video_autorizado,pacientes.video_retirado)&order=id").json()
    assert [(c["accion"], c["username"]) for c in cambios] == [("pacientes.video_autorizado", "v3_k1"), ("pacientes.video_retirado", "v3_k1")]


def test_el_alta_de_un_paciente_ya_autorizado_funciona_con_la_base_real_solo_para_su_kinesiologo(actores, mundo, sin_errores):
    """F1: el disparador de la base deja pasar a la aplicacion (identidad del kinesiologo dueño) y sigue sin dejar al administrador."""
    datos = {"nombrePaciente": "v3_paciente_alta_app", "fechaNacimiento": "1950-01-01", "genero": "femenino", "fkIdLimitacion": str(mundo["ninguna"]),
             "vision": "normal", "audicion": "normal", "autorizaVideo": "y"}
    try:
        assert actores["administrador"].post("/pacientes/nuevo", data=datos).status_code in (403, 404)
        assert servicio("GET", "Pacientes?nombre_completo=eq.v3_paciente_alta_app&select=id_paciente").json() == []
        assert actores["dueño"].post("/pacientes/nuevo", data=datos).status_code == 302
        fila = servicio("GET", "Pacientes?nombre_completo=eq.v3_paciente_alta_app&select=fk_id_kinesiologo,autoriza_video,autoriza_video_en").json()
        assert [(f["fk_id_kinesiologo"], f["autoriza_video"], f["autoriza_video_en"] is not None) for f in fila] == [(mundo["k1"]["id"], True, True)]
    finally:
        servicio("DELETE", "Pacientes?nombre_completo=eq.v3_paciente_alta_app")


def test_la_auditoria_real_guarda_ver_archivo_y_descargar_con_su_paciente(actores, mundo, sin_errores):
    g = mundo["g1"]
    for ruta in RUTAS:
        actores["dueño"].get(ruta.format(id=g["id"]))
    eventos = servicio("GET", "Auditoria?select=accion,username,paciente_id,estado_http,resultado,ruta&username=eq.v3_k1&accion=like.grabaciones.*"
                              f"&ruta=like./grabaciones/{g['id']}*&order=id").json()
    assert {(e["accion"], e["paciente_id"], e["estado_http"], e["resultado"]) for e in eventos} >= {
        ("grabaciones.ver", g["fk_id_paciente"], 200, "ok"), ("grabaciones.archivo", g["fk_id_paciente"], 200, "ok"),
        ("grabaciones.descargar", g["fk_id_paciente"], 200, "ok")}
    assert not any(g["ruta"] in str(e) for e in eventos)


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): con la base real el intento de otro kinesiologo queda SIN paciente_id (la politica le oculta la fila antes de que "
                                       "la ruta pueda anotar de quien era); solo queda la ruta con el numero. Con el doble en memoria si queda")
def test_el_intento_ajeno_con_la_base_real_queda_con_el_paciente_del_video(actores, mundo, sin_errores):
    actores["kine_ajeno"].get(f"/grabaciones/{mundo['g1']['id']}/archivo")
    (e,) = servicio("GET", "Auditoria?select=paciente_id,estado_http,resultado,ruta&username=eq.v3_k2&accion=eq.grabaciones.archivo"
                           f"&ruta=eq./grabaciones/{mundo['g1']['id']}/archivo&order=id.desc&limit=1").json()
    assert (e["estado_http"], e["resultado"]) == (404, "fallido") and e["paciente_id"] == mundo["p1"]["id_paciente"]
