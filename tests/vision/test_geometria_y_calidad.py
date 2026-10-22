"""Funciones puras del motor de vision: angulos, calidad de repeticion y seleccion de persona."""

import math

import pytest
from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark

from app.functions import (
    EJERCICIOS_VALIDOS,
    _actualizar_calidad,
    _angulo_ley_cosenos,
    _area_bounding_box,
    _finalizar_repeticion_calidad,
    _seleccionar_persona,
    _serializar_landmarks,
)


# ------------------------------------------------------- ley de cosenos
def test_angulo_recto():
    # Triangulo 3-4-5: el angulo entre los lados 3 y 4 mide 90 grados.
    assert _angulo_ley_cosenos(3, 4, 5) == pytest.approx(90.0)


def test_angulo_extendido_y_plegado():
    assert _angulo_ley_cosenos(1, 1, 2) == pytest.approx(180.0)
    assert _angulo_ley_cosenos(1, 1, 0) == pytest.approx(0.0)


def test_angulo_equilatero():
    assert _angulo_ley_cosenos(2, 2, 2) == pytest.approx(60.0)


def test_lados_nulos_no_dividen_por_cero():
    assert _angulo_ley_cosenos(0, 0, 0) == 0.0
    assert _angulo_ley_cosenos(0, 5, 5) == 0.0


def test_ruido_de_punto_flotante_no_sale_del_dominio_de_acos():
    # coseno apenas fuera de [-1, 1]: antes lanzaba ValueError y congelaba la sesion.
    valor = _angulo_ley_cosenos(1.0, 1.0, 2.0000000001)
    assert math.isfinite(valor) and valor == pytest.approx(180.0)


# ------------------------------------------------ calidad de la repeticion
def test_velocidad_angular_entre_frames():
    estado = {}
    assert _actualizar_calidad(estado, 100.0, 0) == 0.0
    assert _actualizar_calidad(estado, 110.0, 100) == pytest.approx(100.0)  # +10 grados en 0.1 s


def test_velocidad_con_timestamp_repetido_es_cero():
    estado = {}
    _actualizar_calidad(estado, 100.0, 50)
    assert _actualizar_calidad(estado, 120.0, 50) == 0.0


def test_rango_de_movimiento_acumula_minimo_y_maximo():
    estado = {}
    for t, a in enumerate([170, 120, 80, 130, 175]):
        _actualizar_calidad(estado, float(a), t * 33)
    assert estado["_calidad_min"] == 80 and estado["_calidad_max"] == 175


def test_repeticion_completa_vs_incompleta():
    completa = {"_calidad_min": 70.0, "_calidad_max": 170.0}
    _finalizar_repeticion_calidad(completa, 170.0, rango_minimo_grados=60.0)
    assert completa["_ultimo_rango_movimiento"] == 100.0
    assert completa["_ultima_repeticion_incompleta"] is False

    corta = {"_calidad_min": 130.0, "_calidad_max": 170.0}
    _finalizar_repeticion_calidad(corta, 170.0, rango_minimo_grados=60.0)
    assert corta["_ultima_repeticion_incompleta"] is True


def test_cerrar_una_repeticion_abre_una_ventana_nueva():
    estado = {"_calidad_min": 70.0, "_calidad_max": 170.0}
    _finalizar_repeticion_calidad(estado, 165.0, 60.0)
    assert estado["_calidad_min"] == estado["_calidad_max"] == 165.0


# --------------------------------------------------- seleccion de persona
def _persona(x0, x1, y0, y1):
    puntos = [(x0, y0), (x1, y1)] + [((x0 + x1) / 2, (y0 + y1) / 2)] * 31
    return [NormalizedLandmark(x=x, y=y, z=0.0, visibility=1.0, presence=1.0) for x, y in puntos]


def test_area_del_bounding_box():
    assert _area_bounding_box(_persona(0.1, 0.5, 0.2, 0.7)) == pytest.approx(0.4 * 0.5)


def test_se_elige_a_la_persona_mas_cercana_sin_importar_el_orden():
    lejana, cercana = _persona(0.4, 0.5, 0.4, 0.6), _persona(0.1, 0.7, 0.05, 0.95)
    assert _seleccionar_persona([lejana, cercana]) is cercana
    assert _seleccionar_persona([cercana, lejana]) is cercana


def test_serializar_landmarks_redondea_para_el_overlay():
    lm = NormalizedLandmark(x=0.123456, y=0.987654, z=0.0, visibility=0.876, presence=1.0)
    assert _serializar_landmarks([lm]) == [[0.1235, 0.9877, 0.88]]


def test_ejercicios_validos_incluyen_los_cuatro_que_cuentan():
    assert {"squat", "pushup", "sit_to_stand", "knee_extension"} <= set(EJERCICIOS_VALIDOS)
