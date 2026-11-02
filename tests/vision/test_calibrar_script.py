"""scripts/calibrar_ejercicio.py: el análisis (puro) con poses sintéticas y la línea de comandos."""

import os

import pytest

from app import vision_perfiles as VP
from scripts import calibrar_ejercicio as C
from tests.vision import sintetico_otago as O
from tests.vision.conftest import VIDEOS


def cuadros_de(r):
    """Los cuadros de una corrida sintética, en el formato de ``analizar``."""
    return [{"valor": i.get("angulo_principal"), "estado": i.get("estado_sesion", "sin_persona"), "cuenta": i["count"],
             "rango": i.get("rango_movimiento")} for i in r.infos]


@pytest.fixture
def corrida(monkeypatch):
    def _corrida(clave, ciclos=5):
        r = O.ReproductorPerfil(monkeypatch, clave)
        r.recorrer(O.armado(clave))
        for _ in range(ciclos):
            r.recorrer(O.ciclo(clave))
        return cuadros_de(r)
    return _corrida


@pytest.mark.parametrize("clave", O.PERFILES)
def test_el_analisis_compara_lo_contado_con_lo_anotado(corrida, clave):
    cuadros = corrida(clave, ciclos=5)
    ok = C.analizar(clave, cuadros, esperadas=5)
    assert ok["contadas"] == 5 and ok["coincide"] is True and len(ok["rangos"]) == 5
    mal = C.analizar(clave, cuadros, esperadas=6)
    assert mal["coincide"] is False
    assert C.analizar(clave, cuadros)["coincide"] is None


@pytest.mark.parametrize("clave", O.PERFILES)
def test_el_analisis_sugiere_umbrales_con_lo_observado(corrida, clave):
    r = C.analizar(clave, corrida(clave))
    assert r["distribucion"]["min"] <= r["distribucion"]["p50"] <= r["distribucion"]["max"]
    s = r["sugerencia"]
    assert set(s) == {"reposo", "llegada", "recorrido_observado", "rango_minimo"} and s["recorrido_observado"] > 0


def test_sin_cuadros_armados_no_inventa_una_distribucion():
    r = C.analizar("knee_bend", [{"valor": 170.0, "estado": "validando_postura", "cuenta": 0, "rango": None}] * 10, esperadas=3)
    assert r["distribucion"] is None and r["sugerencia"] is None and r["cuadro_de_armado"] is None and r["coincide"] is False


def test_los_ejercicios_con_procesador_propio_se_analizan_pero_no_reciben_sugerencia():
    cuadros = [{"valor": 120.0 + i % 40, "estado": "contando", "cuenta": 0, "rango": 0.0} for i in range(50)]
    r = C.analizar("knee_extension", cuadros)
    assert r["distribucion"] is not None and r["sugerencia"] is None


def test_la_linea_de_comandos_imprime_la_tabla(capsys):
    assert C.principal(["--tabla"]) == 0
    assert VP.tabla_markdown() in capsys.readouterr().out


def test_la_linea_de_comandos_rechaza_lo_que_no_entiende(capsys):
    with pytest.raises(SystemExit):
        C.principal(["video.mp4"])                                   # falta --tipo
    with pytest.raises(SystemExit):
        C.principal(["video.mp4", "--tipo", "moonwalk"])
    with pytest.raises(SystemExit):
        C.principal(["a.mp4", "b.mp4", "--tipo", "knee_bend", "--esperadas", "10"])   # un conteo por video


@pytest.mark.vision
def test_el_script_reproduce_un_video_real_y_coincide_con_las_repeticiones_anotadas(modelo_de_pose, capsys):
    """squat2.mp4 tiene 8 sentadillas verificadas a mano (ver test_conteo_en_video.py)."""
    assert C.principal([os.path.join(VIDEOS, "squat2.mp4"), "--tipo", "squat", "--esperadas", "8"]) == 0
    assert "COINCIDE" in capsys.readouterr().out
