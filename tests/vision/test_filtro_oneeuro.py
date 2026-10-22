"""Filtro OneEuro y suavizado de landmarks (app/vision_filters.py)."""

import math
import random

import pytest
from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark

from app.vision_filters import NUM_LANDMARKS, LandmarkSmoother, OneEuroFilter

DT = 1 / 30


def _correr(filtro, senal):
    return [filtro.filter(x, DT) for x in senal]


def test_el_primer_valor_pasa_sin_cambios():
    assert OneEuroFilter().filter(0.42, DT) == 0.42


def test_senal_constante_se_mantiene_constante():
    salida = _correr(OneEuroFilter(), [0.5] * 100)
    assert all(math.isclose(y, 0.5) for y in salida)


def test_atenua_el_jitter_alrededor_de_una_posicion_fija():
    azar = random.Random(7)
    ruido = [0.5 + azar.gauss(0, 0.01) for _ in range(300)]
    salida = _correr(OneEuroFilter(), ruido)

    def desviacion(v):
        m = sum(v) / len(v)
        return math.sqrt(sum((x - m) ** 2 for x in v) / len(v))

    assert desviacion(salida[30:]) < 0.5 * desviacion(ruido[30:])


def test_sigue_un_movimiento_rapido_sin_quedarse_muy_atras():
    rampa = [i * 0.01 for i in range(60)]
    salida = _correr(OneEuroFilter(), rampa)
    assert rampa[-1] - salida[-1] < 0.1


def test_un_escalon_converge_al_nuevo_valor():
    salida = _correr(OneEuroFilter(), [0.0] * 30 + [1.0] * 120)
    assert salida[-1] == pytest.approx(1.0, abs=0.02)


def test_reset_olvida_el_estado_anterior():
    f = OneEuroFilter()
    _correr(f, [0.9] * 20)
    f.reset()
    assert f.filter(0.1, DT) == 0.1


def test_dt_cero_o_negativo_no_rompe_el_filtro():
    f = OneEuroFilter()
    f.filter(0.2, DT)
    for dt in (0.0, -1.0):
        assert math.isfinite(f.filter(0.3, dt))


def _persona(x=0.5, y=0.5):
    return [NormalizedLandmark(x=x, y=y, z=0.1, visibility=0.9, presence=0.9) for _ in range(NUM_LANDMARKS)]


def test_smoother_devuelve_33_landmarks_y_copia_z_y_visibilidad():
    salida = LandmarkSmoother().suavizar(_persona(), 0)
    assert len(salida) == NUM_LANDMARKS
    assert salida[0].z == 0.1 and salida[0].visibility == 0.9


def test_smoother_atenua_el_salto_de_un_frame_ruidoso():
    s = LandmarkSmoother()
    for i in range(10):
        s.suavizar(_persona(0.5), i * 33)
    salida = s.suavizar(_persona(0.6), 10 * 33)
    assert 0.5 <= salida[0].x < 0.6


def test_smoother_se_reinicia_tras_un_hueco_largo():
    s = LandmarkSmoother(reset_gap_ms=500)
    for i in range(10):
        s.suavizar(_persona(0.2), i * 33)
    # La persona sale de cuadro y vuelve en otro lugar: sin reinicio habria un barrido fantasma.
    salida = s.suavizar(_persona(0.8), 10 * 33 + 2000)
    assert salida[0].x == pytest.approx(0.8)
