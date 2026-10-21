"""Maquina de estados de sesion (L5/L6) y robustez de EjercicioSession, sin videos."""

import numpy as np
import pytest

from app import functions as F


@pytest.fixture
def sesion(modelo_de_pose):
    s = F.EjercicioSession("squat")
    yield s
    s.cerrar()


def test_ejercicio_desconocido_se_rechaza(modelo_de_pose):
    with pytest.raises(ValueError):
        F.EjercicioSession("salto_mortal")


def test_frame_vacio_no_detecta_persona_ni_cuenta(sesion):
    negro = np.zeros((480, 640, 3), dtype=np.uint8)
    _, info = sesion.procesar(negro, timestamp_ms=0)
    assert info["detectado"] is False and info["count"] == 0
    assert sesion.estado_sesion == F.ESTADO_SIN_PERSONA


def test_perder_a_la_persona_pausa_sin_perder_el_conteo(sesion, monkeypatch):
    monkeypatch.setattr(F, "_detectar_personas", lambda *a, **k: [])
    sesion.estado_sesion = F.ESTADO_CONTANDO
    sesion.estado.update(count=3, up=True, down=True)
    sesion.procesar(np.zeros((480, 640, 3), np.uint8), timestamp_ms=0)
    assert sesion.estado_sesion == F.ESTADO_PERSONA_PERDIDA
    assert sesion.estado["count"] == 3  # se conserva
    assert sesion.estado["up"] is False and sesion.estado["down"] is False  # repeticion a medias descartada


def test_tras_la_gracia_la_sesion_pasa_a_sin_persona(sesion, monkeypatch):
    monkeypatch.setattr(F, "_detectar_personas", lambda *a, **k: [])
    sesion.estado_sesion = F.ESTADO_CONTANDO
    for i in range(F.PERSONA_PERDIDA_FRAMES_GRACIA + 3):
        sesion.procesar(np.zeros((480, 640, 3), np.uint8), timestamp_ms=i * 33)
    assert sesion.estado_sesion == F.ESTADO_SIN_PERSONA


def test_apagar_y_prender_el_filtro_en_vivo(sesion):
    sesion.set_filtro(False)
    assert sesion.smoother is None
    sesion.set_filtro(True)
    assert sesion.smoother is not None
