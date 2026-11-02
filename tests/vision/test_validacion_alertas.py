"""HU-33: las alertas de calidad disparan cuando corresponden y callan cuando no (scripts/validar_alertas.py).

El control (squat2.mp4, ejecucion correcta) corre siempre que haya modelo. Los videos de repeticiones mal hechas a proposito
**aun no existen** (hay que grabarlos: docs/validacion_alertas.md); mientras falten, sus pruebas se saltan CON ese motivo, y en
cuanto se agreguen al manifiesto y a la carpeta pasan a exigirse."""

import json
import os

import pytest

from scripts import validar_alertas as V

with open(V.MANIFIESTO, encoding="utf-8") as f:
    MANIFIESTO = json.load(f)["videos"]
DISPONIBLES = [v for v in MANIFIESTO if os.path.isfile(os.path.join(V.VIDEOS, v["archivo"]))]
PENDIENTES = [v for v in MANIFIESTO if v not in DISPONIBLES]


@pytest.mark.vision
@pytest.mark.parametrize("video", DISPONIBLES, ids=[v["archivo"] for v in DISPONIBLES])
def test_cada_video_cumple_lo_que_se_espera_de_sus_alertas(video, modelo_de_pose):
    observado = V.reproducir(os.path.join(V.VIDEOS, video["archivo"]), video["ejercicio"])
    assert V.evaluar(observado, video["esperado"]) == [], observado


@pytest.mark.skipif(not PENDIENTES, reason="ya estan todos los videos de validacion")
def test_faltan_videos_de_repeticiones_mal_hechas_por_grabar():
    pytest.skip("[PENDIENTE: grabar] " + ", ".join(v["archivo"] for v in PENDIENTES))


# ---- el evaluador en si (rapido, sin video)
def test_el_evaluador_detecta_una_alerta_que_no_disparo_y_una_que_disparo_sin_corresponder():
    obs = {"repeticiones": 8, "repeticiones_incompletas": 0, "movimientos_bruscos": 2, "errores_forma": {"inclinacion_tronco": 1}}
    assert V.evaluar(obs, {"repeticiones_incompletas": {"min": 1}}) == ["repeticiones_incompletas: 0 < 1 (la alerta no disparó cuando correspondía)"]
    assert V.evaluar(obs, {"movimientos_bruscos": {"max": 0}}) == ["movimientos_bruscos: 2 > 0 (la alerta disparó sin corresponder)"]
    assert V.evaluar(obs, {"errores_forma": {"min": 1, "max": 1}, "repeticiones": {"min": 8, "max": 8}}) == []
    assert V.evaluar(obs, {"campo_inexistente": {"min": 1}}) == ["campo_inexistente: no se observó"]


def test_el_manifiesto_es_coherente_y_cubre_cada_alerta_con_su_control():
    alertas = {c for v in MANIFIESTO for c in v["esperado"]}
    assert {"repeticiones_incompletas", "movimientos_bruscos", "alertas_asimetria", "errores_forma"} <= alertas
    for v in MANIFIESTO:
        assert v["ejercicio"] in {"squat", "pushup", "sit_to_stand", "knee_extension"} and v["archivo"].endswith(".mp4")
    controles = [v for v in MANIFIESTO if v.get("control")]
    assert {v["ejercicio"] for v in controles} >= {"squat", "sit_to_stand", "knee_extension"}       # cada ejercicio con su control
    for c in controles:                                      # un control no debe esperar que ninguna alerta dispare
        assert all(lim.get("min", 0) == 0 for k, lim in c["esperado"].items() if k != "repeticiones"), c["archivo"]
