"""
Manejadores de WebSocket para la retroalimentación de cámara en tiempo real.

ARQUITECTURA: el navegador captura el video con `getUserMedia` (ver
app/static/js/camara.js) y envía cada frame como JPEG en base64 por este
canal. El backend nunca abre un dispositivo de cámara directamente — por
eso puede correr dentro de un contenedor Docker sin necesitar passthrough
de hardware USB, algo que en Windows no está bien soportado todavía.

Se mantiene una `EjercicioSession` (app/functions.py) por cliente
conectado, indexada por el `sid` (session id) que asigna Flask-SocketIO.
"""
import base64

import cv2 as cv
import numpy as np
from flask import request
from flask_login import current_user
from flask_socketio import emit

from app import socketio
from app.functions import EjercicioSession, EJERCICIOS_VALIDOS

# sid -> EjercicioSession
_sesiones: dict[str, EjercicioSession] = {}


def _decodificar_frame(data_url: str):
    """Convierte un data URL 'data:image/jpeg;base64,...' en un frame BGR."""
    header, encoded = data_url.split(",", 1)
    binario = base64.b64decode(encoded)
    arreglo = np.frombuffer(binario, dtype=np.uint8)
    return cv.imdecode(arreglo, cv.IMREAD_COLOR)


def _codificar_frame(frame_bgr) -> str:
    ok, buffer = cv.imencode(".jpg", frame_bgr)
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("ascii")


@socketio.on("iniciar_sesion")
def on_iniciar_sesion(payload):
    if not current_user.is_authenticated:
        emit("error_sesion", {"mensaje": "No autenticado"})
        return

    tipo_ejercicio = (payload or {}).get("tipo_ejercicio")
    if tipo_ejercicio not in EJERCICIOS_VALIDOS:
        emit("error_sesion", {"mensaje": f"Ejercicio inválido: {tipo_ejercicio}"})
        return

    sid = request.sid
    anterior = _sesiones.pop(sid, None)
    if anterior:
        anterior.cerrar()
    _sesiones[sid] = EjercicioSession(tipo_ejercicio)
    emit("sesion_lista", {"tipo_ejercicio": tipo_ejercicio})


@socketio.on("frame")
def on_frame(payload):
    sid = request.sid
    sesion = _sesiones.get(sid)
    if sesion is None:
        emit("error_sesion", {"mensaje": "Sesión no inicializada. Envía 'iniciar_sesion' primero."})
        return

    frame = _decodificar_frame(payload["image"])
    if frame is None:
        return

    frame_anotado, info = sesion.procesar(frame)
    emit("frame_procesado", {
        "image": _codificar_frame(frame_anotado),
        **info,
    })


@socketio.on("disconnect")
def on_disconnect():
    sesion = _sesiones.pop(request.sid, None)
    if sesion:
        sesion.cerrar()
