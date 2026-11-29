"""V1 (integridad): retencion y borrado de los videos (modulo 1), sin base ni almacen reales.

Lo que se puede atacar con el doble en memoria: la vigencia REAL del ticket (6 h, viajando en el tiempo; el M3 diferido), la regla de
vencimiento coherente entre listado, ``esta_vigente`` y purga, y el comando ``purgar-grabaciones`` (M4: codigo de salida y recuento de
fallidas). Lo que necesita Postgres y Storage de verdad esta en ``tests/test_integracion_integridad_retencion.py``.

Los defectos van como ``xfail(strict=True)`` con la etiqueta DEFECTO; si un dia se arreglan, la prueba pasa a XPASS y falla la suite
(avisa que hay que sacarle el marcador).
"""

import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.repositories import Repositorio
from app.services import grabaciones
from tests.conftest import KINE_A

RAIZ = Path(__file__).resolve().parent.parent
SECRETO = "secreto-de-prueba-0123456789abcdef0123"
SESION = "6f1c2a9e-3b7d-4c55-9a10-7d2e8b1f0c44"
VIDEO = b"\x1a\x45\xdf\xa3" + b"v" * 64
MB = 1024 * 1024


def _sesion(n):
    return f"{n:08d}-1e2c-4a3b-8c7d-5e6f7a8b9c0d"


@pytest.fixture
def repo(fake_db):
    return Repositorio(fake_db)


def _guardada(repo, almacen, n, eliminar_en, paciente=1):
    ruta = f"{paciente}/{_sesion(n)}.webm"
    almacen.subir(ruta, VIDEO, "video/webm")
    fila, _ = repo.guardar_grabacion({
        "fk_id_paciente": paciente, "fk_id_usuario": 2, "fk_id_ejercicio": 9, "sesion_camara": _sesion(n), "ruta": ruta,
        "mime": "video/webm", "bytes": len(VIDEO), "duracion": 12, "creado_en": (eliminar_en - timedelta(days=14)).isoformat(),
        "eliminar_en": eliminar_en.isoformat()})
    return fila


# ----------------------------------------------------------------------------------- M3: la vigencia REAL del ticket
class _Reloj:
    """Congela ``time.time`` (lo que lee itsdangerous) para emitir y verificar el ticket a la hora que se quiera."""

    def __init__(self, monkeypatch, inicio=1_800_000_000):
        self.monkeypatch, self.ahora = monkeypatch, float(inicio)
        monkeypatch.setattr(time, "time", lambda: self.ahora)

    def pasan(self, segundos):
        self.ahora += segundos


def test_m3_el_ticket_vale_seis_horas_exactas_con_el_valor_por_defecto(monkeypatch):
    """El M3 decia que la prueba existente solo usaba ``max_age=-1``. Aqui se emite y se verifica con el defecto, 6 h despues."""
    reloj = _Reloj(monkeypatch)
    ticket = grabaciones.emitir_ticket(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=SESION)
    assert grabaciones.VIGENCIA_SEGUNDOS == 6 * 3600
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A)["paciente"] == 1                  # recien emitido
    reloj.pasan(6 * 3600 - 1)
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is not None                       # 5 h 59 min 59 s: sirve
    reloj.pasan(1)
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is not None                       # justo 6 h: todavia (vence al pasar)
    reloj.pasan(1)
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is None                           # 6 h y 1 s: ya no
    reloj.pasan(30 * 24 * 3600)
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is None                           # un mes despues, tampoco


def test_m3_un_ticket_vencido_no_guarda_nada_aunque_la_firma_sea_buena(monkeypatch, repo, almacen_fake, fake_db):
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)["autoriza_video"] = True
    reloj = _Reloj(monkeypatch)
    ticket = grabaciones.emitir_ticket(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=SESION)
    reloj.pasan(6 * 3600 + 5)
    verificado = grabaciones.verificar_ticket(SECRETO, ticket, KINE_A)
    assert verificado is None
    assert grabaciones.guardar(repo, almacen_fake, verificado, VIDEO, "video/webm", 5, datetime.now(timezone.utc)) == (None, "ticket")
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


# ------------------------------------------------- la regla de vencimiento es una sola (listado, vigente, purga)
@pytest.mark.parametrize("texto", ["2026-12-12T15:00:00.12+00:00", "2026-12-12T15:00:00.1+00:00", "2026-12-12T15:00:00+00:00",
                                   "2026-12-12T15:00:00.123456+00:00", "2026-12-12T15:00:00Z", "2026-12-12T12:00:00-03:00"])
def test_los_formatos_de_fecha_que_devuelve_postgrest_se_entienden(texto):
    """Postgres recorta los ceros finales de los microsegundos (``.12``): ``esta_vigente`` no debe fallar por eso."""
    vence = grabaciones._instante(texto)
    assert vence is not None and vence.tzinfo is not None
    assert grabaciones.esta_vigente({"eliminar_en": texto}, vence - timedelta(microseconds=1)) is True
    assert grabaciones.esta_vigente({"eliminar_en": texto}, vence) is False


@pytest.mark.parametrize("desfase", [timedelta(days=-1), timedelta(seconds=-1), timedelta(microseconds=-1), timedelta(0),
                                     timedelta(microseconds=1), timedelta(seconds=1), timedelta(days=1)])
@pytest.mark.parametrize("zona", [timezone.utc, timezone(timedelta(hours=-3))])
def test_cada_video_esta_en_un_solo_lado_vigente_para_listar_o_vencido_para_purgar(repo, almacen_fake, desfase, zona):
    vence = datetime(2026, 12, 12, 15, 0, 0, 123456, tzinfo=timezone.utc)
    fila = _guardada(repo, almacen_fake, 1, vence)
    ahora = (vence + desfase).astimezone(zona)
    vigente = grabaciones.esta_vigente(fila, ahora)
    listada = fila["id"] in {g["id"] for g in repo.listar_grabaciones_de(1, ahora)}
    en_historial = fila["id"] in {g["id"] for g in repo.listar_grabaciones_de_sesiones(1, [fila["sesion_camara"]], ahora)}
    purgable = fila["id"] in {g["id"] for g in repo.listar_grabaciones_vencidas(ahora, 10)}
    assert vigente == listada == en_historial == (not purgable) == (desfase < timedelta(0))         # justo en el borde: ya vencida


# -------------------------------------------------------------- M4: el comando de la purga (codigo de salida, recuento)
def _vencidas(repo, almacen, cuantas, desde=0):
    """``cuantas`` vencidas; la numero ``desde`` es la mas vieja (la purga empieza por las mas viejas)."""
    ahora = datetime.now(timezone.utc)
    return [_guardada(repo, almacen, n, ahora - timedelta(days=1, minutes=cuantas - n)) for n in range(desde, desde + cuantas)]


def test_m4_si_la_base_no_responde_el_comando_falla_con_error(app, repo, almacen_fake, monkeypatch):
    _vencidas(repo, almacen_fake, 2)

    def explota(self, ahora, limite):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "listar_grabaciones_vencidas", explota)
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code != 0 and "Borradas" not in r.output                  # sin base el cron SI se entera


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Importante): purgar-grabaciones sale con 0 aunque no haya podido "
                   "borrar ningun archivo (almacen caido o sin permisos): el cron no avisa y los videos pasan de los 14 dias")
def test_m4_DEFECTO_con_fallidas_el_comando_sale_distinto_de_cero(app, repo, almacen_fake):
    _vencidas(repo, almacen_fake, 3)
    almacen_fake.fallar.add("borrar")
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert "Borradas: 0" in r.output and "Fallidas: 3" in r.output          # lo informa por pantalla...
    assert r.exit_code != 0, f"salio con {r.exit_code}"                     # ...pero un cron mira el codigo de salida


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor): el comando cuenta dos veces las filas que siguen fallando "
                   "(las vuelve a listar en la ronda siguiente): 3 videos que fallan se informan como «Fallidas: 6»")
def test_m4_DEFECTO_cada_fallida_se_cuenta_una_sola_vez(app, repo, almacen_fake, fake_db):
    filas = _vencidas(repo, almacen_fake, 250)                              # 250 vencidas > 200 por ronda
    almacen_fake.fallar_borrado = {f["ruta"] for f in filas[:3]}            # las 3 mas viejas fallan siempre
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert "Borradas: 247" in r.output, r.output                            # lo demas si se purga
    assert len(fake_db.rows("Grabaciones")) == 3                            # y las 3 fallidas siguen ahi, una sola vez cada una
    assert "Fallidas: 3" in r.output, r.output


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor, improbable): 200 vencidas viejas que fallan siempre bloquean "
                   "al comando: lista las mismas 200 en cada ronda, no avanza y nunca llega a las demas")
def test_m4_DEFECTO_las_que_fallan_siempre_no_bloquean_a_las_demas(app, repo, almacen_fake, fake_db):
    filas = _vencidas(repo, almacen_fake, 205)
    almacen_fake.fallar_borrado = {f["ruta"] for f in filas[:200]}          # las 200 mas viejas fallan siempre
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert len(fake_db.rows("Grabaciones")) == 200, f"quedaron {len(fake_db.rows('Grabaciones'))} filas; la salida fue {r.output!r}"


def test_m4_el_comando_con_simular_no_cambia_nada_ni_con_el_almacen_roto(app, repo, almacen_fake, fake_db):
    _vencidas(repo, almacen_fake, 4)
    almacen_fake.fallar.add("borrar")                                       # si intentara borrar, lo delataria
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones", "--simular"])
    assert r.exit_code == 0 and "Vencidas: 4" in r.output and "Fallidas" not in r.output
    assert len(fake_db.rows("Grabaciones")) == 4 and len(almacen_fake.archivos) == 4 and almacen_fake.borrados == []


# ------------------------------------------------------------------------------------------ M9: GRABACIONES_DIAS
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DEFECTO (Menor, documentacion): ningun texto dice que cambiar GRABACIONES_DIAS "
                   "solo afecta a los videos NUEVOS (eliminar_en queda fijo al grabar); quien lo baje cree que libera lo ya grabado")
def test_m9_la_documentacion_dice_que_cambiar_los_dias_solo_afecta_a_lo_nuevo():
    textos = [(RAIZ / "docs/despliegue.md").read_text(encoding="utf-8"), (RAIZ / ".env.example").read_text(encoding="utf-8"),
              (RAIZ / "app/settings.py").read_text(encoding="utf-8")]
    frases = [linea for t in textos for linea in t.splitlines() if "GRABACIONES_DIAS" in linea or "grabaciones_dias" in linea]
    contexto = " ".join(frases).lower()
    assert re.search(r"(ya grabad|ya guardad|solo (a|afecta)|nuevos|a partir de|no cambia|no se recalcula)", contexto), frases


# ----------------------------------------------------------------------------------------------- (i) cuota, la cuenta
def test_i_cuanto_ocupan_n_videos_de_5_mb_a_14_dias_y_cuanto_cabe_en_el_tope():
    """La cuenta que va al informe: el espacio de un paciente es (videos por dia) x (MB por video) x 14; no hay tope por paciente."""
    por_video = 5
    assert grabaciones.vence_en(datetime(2026, 11, 28, tzinfo=timezone.utc)) - datetime(2026, 11, 28, tzinfo=timezone.utc) == timedelta(days=14)
    for videos_por_dia, esperado_mb in ((1, 70), (6, 420), (12, 840), (24, 1680)):
        assert videos_por_dia * por_video * 14 == esperado_mb                      # MB en regimen estable (el dia 14 ya se borra el primero)
    segundos = grabaciones.max_segundos()
    peor_caso = segundos * grabaciones.BITS_POR_SEGUNDO / 8
    # lo que graba el navegador a lo mas (293 s a 600 kbps = 20,9 MiB) cabe bajo los 30 MiB con holgura; el servidor igual acepta hasta 30 MiB
    assert segundos == 293 and 20 * MB < peor_caso < grabaciones.bytes_maximos() * 0.75
    assert 5 * MB * 8 / grabaciones.BITS_POR_SEGUNDO == pytest.approx(70, abs=1)    # 5 MB son ~70 s de video
    assert grabaciones.bytes_maximos() == 30 * MB
