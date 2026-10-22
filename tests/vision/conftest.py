"""Fixtures del motor de vision: modelo de pose y reproduccion de videos."""

import os
from dataclasses import dataclass, field

import cv2 as cv
import pytest

from app import functions as F

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VIDEOS = os.path.join(RAIZ, "app", "static", "videos")
ANCHO_PRODUCCION = 640  # app/socket_events.py reduce todo frame a este ancho


def pytest_collection_modifyitems(items):
    for item in items:
        if "tests/vision/test_conteo_en_video" in item.nodeid.replace(os.sep, "/") or "tests/vision/test_sesion.py" in item.nodeid.replace(os.sep, "/"):
            item.add_marker(pytest.mark.vision)


@pytest.fixture(scope="session")
def modelo_de_pose():
    """Ruta al modelo; en CI su ausencia es un fallo, no un salto silencioso."""
    if os.path.exists(F._MODEL_PATH):
        return F._MODEL_PATH
    mensaje = "Falta app/models/pose_landmarker_lite.task (ejecutar app/models/descargar_modelo.sh)"
    if os.environ.get("CI"):
        pytest.fail(mensaje)
    pytest.skip(mensaje)


@dataclass
class Resultado:
    cuenta_final: int
    frames: int
    estados: set = field(default_factory=set)
    # (frame, conteo, rango_de_movimiento) por cada repeticion contada
    repeticiones: list = field(default_factory=list)
    frame_de_armado: int | None = None
    se_perdio_la_persona: bool = False


def reproducir(nombre_video, tipo, usar_filtro=True):
    """Procesa un video como lo hace la app: frames a 640 px, timestamps de
    video (frame/fps) para que el resultado sea repetible, maquina de estados
    de sesion activa."""
    cap = cv.VideoCapture(os.path.join(VIDEOS, nombre_video))
    assert cap.isOpened(), nombre_video
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0
    sesion = F.EjercicioSession(tipo, usar_filtro=usar_filtro)
    res = Resultado(cuenta_final=0, frames=0)
    previo = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[1] > ANCHO_PRODUCCION:
                escala = ANCHO_PRODUCCION / frame.shape[1]
                frame = cv.resize(frame, (ANCHO_PRODUCCION, round(frame.shape[0] * escala)))
            _, info = sesion.procesar(frame, timestamp_ms=int(res.frames * 1000 / fps))
            res.estados.add(sesion.estado_sesion)
            if sesion.estado_sesion == F.ESTADO_PERSONA_PERDIDA:
                res.se_perdio_la_persona = True
            if sesion.estado_sesion == F.ESTADO_CONTANDO and res.frame_de_armado is None:
                res.frame_de_armado = res.frames
            n = sesion.estado["count"]
            if n != previo:
                res.repeticiones.append((res.frames, n, info.get("rango_movimiento")))
                previo = n
            res.frames += 1
        res.cuenta_final = sesion.estado["count"]
    finally:
        cap.release()
        sesion.cerrar()
    return res


@pytest.fixture(scope="session")
def sentadilla(modelo_de_pose):
    return reproducir("squat2.mp4", "squat")


@pytest.fixture(scope="session")
def flexion(modelo_de_pose):
    return reproducir("push1.mp4", "pushup")
