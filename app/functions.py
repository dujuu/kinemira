"""
Detección de pose y conteo de repeticiones para Adult-Trainer.

ADAPTACIÓN: mediapipe retiró la API legacy `mp.solutions.pose` de sus
paquetes recientes en favor de la Tasks API (`mp.tasks.vision`), la única
disponible y con soporte activo de Google desde mediapipe 0.10.30+. Este
módulo fue migrado a esa API; la lógica de cálculo de ángulos y conteo de
repeticiones (ley de cosenos sobre los mismos índices de landmarks
BlazePose de 33 puntos) se mantiene idéntica a la versión original.

ADAPTACIÓN (arquitectura): la captura de cámara se movió al navegador
(ver app/static/js/camara.js y app/templates/views/kine/cam.html), que
envía los frames al backend por WebSocket. Por eso las funciones ya no
reciben un `cv.VideoCapture` ni hacen su propio bucle `while True`: cada
una procesa **un frame a la vez**, y el estado (contador, landmarker,
timestamp) se mantiene entre llamadas en la clase `EjercicioSession`,
una instancia por cliente conectado.
"""
import os
import time
from math import acos, degrees, hypot

import cv2 as cv
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "pose_landmarker_lite.task")

# Conexiones del esqueleto BlazePose (33 puntos), equivalentes a las que
# exponía mp.solutions.pose.POSE_CONNECTIONS antes de ser retirada.
POSE_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 7), (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
    (11, 12), (11, 13), (13, 15), (15, 17), (15, 19), (15, 21), (17, 19),
    (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32), (28, 32),
]

EJERCICIOS_VALIDOS = ("squat", "pushup", "dibujar_articulaciones")


def _crear_landmarker():
    """Instancia un PoseLandmarker en modo VIDEO (procesamiento síncrono
    frame a frame con timestamp creciente), equivalente al `with
    mp_pose.Pose(...) as pose:` de la API legacy."""
    base_options = mp_python.BaseOptions(model_asset_path=_MODEL_PATH)
    options = mp_vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=mp_vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return mp_vision.PoseLandmarker.create_from_options(options)


def _detectar(landmarker, frame_bgr, timestamp_ms):
    """Corre la detección sobre un frame BGR de OpenCV.
    Devuelve la lista de 33 landmarks de la primera persona detectada,
    o None si no se detectó a nadie."""
    frame_rgb = cv.cvtColor(frame_bgr, cv.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
    result = landmarker.detect_for_video(mp_image, timestamp_ms)
    if not result.pose_landmarks:
        return None
    return result.pose_landmarks[0]


def _procesar_dibujar_articulaciones(frame, landmarks, width, height, estado):
    # Índices BlazePose: 12=hombro derecho, 14=codo derecho, 16=muñeca derecha
    right_shoulder = landmarks[12]
    right_elbow = landmarks[14]
    right_wrist = landmarks[16]

    shoulder_to_elbow = (right_shoulder.x - right_elbow.x, right_shoulder.y - right_elbow.y)
    wrist_to_elbow = (right_wrist.x - right_elbow.x, right_wrist.y - right_elbow.y)

    dot_product = shoulder_to_elbow[0] * wrist_to_elbow[0] + shoulder_to_elbow[1] * wrist_to_elbow[1]
    shoulder_to_elbow_length = hypot(*shoulder_to_elbow)
    wrist_to_elbow_length = hypot(*wrist_to_elbow)
    angle_radians = acos(dot_product / (shoulder_to_elbow_length * wrist_to_elbow_length))
    angle_degrees = degrees(angle_radians)

    cv.putText(frame, f"Ángulo del codo: {angle_degrees:.2f} grados", (10, 30), cv.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    for a, b in POSE_CONNECTIONS:
        pa, pb = landmarks[a], landmarks[b]
        cv.line(frame, (int(pa.x * width), int(pa.y * height)),
                (int(pb.x * width), int(pb.y * height)), (0, 255, 0), 2)
    for lm in landmarks:
        cv.circle(frame, (int(lm.x * width), int(lm.y * height)), 3, (0, 0, 255), -1)

    return {"angulo_codo": round(angle_degrees, 1), "count": 0}


def _procesar_squat(frame, landmarks, width, height, estado):
    #Declaración del joint 11(hombro derecho)
    rsw = int(landmarks[11].x * width)
    rsh = int(landmarks[11].y * height)

    #Declaración del joint 12(hombro izquierdo)
    lsw = int(landmarks[12].x * width)
    lsh = int(landmarks[12].y * height)

    #Declaración del joint 23(cadera derecha)
    rhw = int(landmarks[23].x * width)
    rhh = int(landmarks[23].y * height)

    #Declaración del joint 24(cadera izquierda)
    lhw = int(landmarks[24].x * width)
    lhh = int(landmarks[24].y * height)

    #Declaración del joint 25(rodilla derecha)
    rkw = int(landmarks[25].x * width)
    rkh = int(landmarks[25].y * height)

    #Declaración del joint 26(rodilla izquierda)
    lkw = int(landmarks[26].x * width)
    lkh = int(landmarks[26].y * height)

    #Declaración del joint 27(tobillo derecha)
    raw = int(landmarks[27].x * width)
    rah = int(landmarks[27].y * height)

    #Declaración del joint 28(tobillo izquierda)
    law = int(landmarks[28].x * width)
    lah = int(landmarks[28].y * height)

    #Declaración de puntos de referencia
    hi = np.array([lsw, lsh])
    hr = np.array([rsw, rsh])

    ci = np.array([lhw, lhh])
    cr = np.array([rhw, rhh])

    ti = np.array([law, lah])
    tr = np.array([raw, rah])

    ri = np.array([lkw, lkh])
    rr = np.array([rkw, rkh])

    #Declaración de lineas en base a los puntos de referencia
    l1 = np.linalg.norm(ri-ti)
    l2 = np.linalg.norm(ci-ti)
    l3 = np.linalg.norm(ci-ri)
    l4 = np.linalg.norm(rr-tr)
    l5 = np.linalg.norm(cr-tr)
    l6 = np.linalg.norm(cr-rr)
    l7 = np.linalg.norm(hi-ci)
    l8 = np.linalg.norm(hr-cr)
    l9 = np.linalg.norm(hi-ri)
    l10 = np.linalg.norm(hr-rr)

    #Cálculo de ángulos en base al tciángulo formado por los joints
    angle1 = degrees(acos((l1**2 + l3**2 - l2**2) / (2*l1*l3)))
    angle2 = degrees(acos((l4**2 + l6**2 - l5**2) / (2*l4*l6)))

    angle3 = degrees(acos((l7**2 + l3**2 - l9**2) / (2*l7*l3)))
    angle4 = degrees(acos((l8**2 + l6**2 - l10**2) / (2*l8*l6)))

    angleHip = (angle3 + angle4) / 2

    #Dibujado de joints
    cv.circle(frame, (lhw, lhh), 6, (0,0,255), 4)
    cv.circle(frame, (lkw, lkh), 6, (255,0,0), 6)
    cv.circle(frame, (rhw, rhh), 6, (0,0,255), 4)
    cv.circle(frame, (rkw, rkh), 6, (255,0,0), 6)
    cv.circle(frame, (rsw, rsh), 6, (0,0,255), 4)
    cv.circle(frame, (lsw, lsh), 6, (0,0,255), 4)

    #Dibujado de lineas entre los joints
    cv.line(frame, (lhw, lhh), (lkw, lkh), (255,0,0), 20)
    cv.line(frame, (rhw, rhh), (rkw, rkh), (255,0,0), 20)
    cv.line(frame, (lsw, lsh), (lhw, lhh), (255,0,0), 20)
    cv.line(frame, (rsw, rsh), (rhw, rhh), (255,0,0), 20)
    cv.line(frame, (rkw, rkh), (rsw, rsh), (0,0,255), 5)
    cv.line(frame, (lkw, lkh), (lsw, lsh), (0,0,255), 5)

    #Impresión de la imagen final
    cv.rectangle(frame, (40,12), (90,50), (150,150,150), -1)
    cv.putText(frame, str(estado["count"]), (50, 50), 1, 3.5, (0, 0, 255), 3)
    cv.putText(frame, str(int(angleHip)), (100, 80), 1, 3.5, (0, 0, 255), 3)
    cv.putText(frame, str(int(angle2)), (rhw-20, rhh+50), 1, 1.5, (0, 255, 0), 2)
    cv.putText(frame, str(int(angle1)), (lhw-20, lhh+50), 1, 1.5, (0, 255, 0), 2)

    #Contar la repetición de una sentadilla válida
    if angleHip >= 115: #Se encuentra acostado
        arrow_length = 100
        arrow_thickness = 3
        arrow_color = (0, 255, 0)  # Verde
        cv.arrowedLine(frame, (width - arrow_length, arrow_length), (width - arrow_length, arrow_length * 2),arrow_color, thickness=arrow_thickness, tipLength=0.3)
        estado["down"] = True
    if estado["down"] and not estado["up"] and angleHip <= 110:
        arrow_length = 100
        arrow_thickness = 3
        arrow_color = (0, 0, 255)
        x_start = frame.shape[1] - arrow_length
        y_start = arrow_length * 2
        x_end = frame.shape[1] - arrow_length
        y_end = arrow_length
        cv.arrowedLine(frame, (x_start, y_start), (x_end, y_end), arrow_color, thickness=arrow_thickness, tipLength=0.3)
        estado["up"] = True
    if estado["up"] and estado["down"] and angleHip >= 115:
        estado["count"] += 1
        estado["up"] = False
        estado["down"] = False

    #Dibujar el arco del área del ángulo
    cv.ellipse(frame, (lhw, lhh), (50, 50), 0, 360 - angle1 / 2, 360 + angle1 / 2, (0, 0, 255), -1)
    cv.ellipse(frame, (rhw, rhh), (50, 50), 0, 180 - angle2 / 2, 180 + angle2 / 2, (0, 0, 255), -1)
    cv.ellipse(frame, (lkw, lkh), (50, 50), 0, 360 - angle1 / 2, 360 + angle1 / 2, (0, 0, 255), -1)
    cv.ellipse(frame, (rkw, rkh), (50, 50), 0, 180 - angle2 / 2, 180 + angle2 / 2, (0, 0, 255), -1)

    return {"angulo_cadera": round(angleHip, 1), "count": estado["count"]}


def _procesar_pushup(frame, landmarks, width, height, estado):
    #Declaración del joint 11(hombro derecho)
    rsw = int(landmarks[11].x * width)
    rsh = int(landmarks[11].y * height)

    #Declaración del joint 12(hombro izquierdo)
    lsw = int(landmarks[12].x * width)
    lsh = int(landmarks[12].y * height)

    #Declaración del joint 13(codo derecho)
    rew = int(landmarks[13].x * width)
    reh = int(landmarks[13].y * height)

    #Declaración del joint 14(codo izquierdo)
    lew = int(landmarks[14].x * width)
    leh = int(landmarks[14].y * height)

    #Declaración del joint 15(muñeca derecha)
    rww = int(landmarks[15].x * width)
    rwh = int(landmarks[15].y * height)

    #Declaración del joint 16(muñeca izquierda)
    lww = int(landmarks[16].x * width)
    lwh = int(landmarks[16].y * height)

    #Declaración de puntos de referencia
    hi = np.array([lsw, lsh])
    hr = np.array([rsw, rsh])

    ci = np.array([lew, leh])
    cr = np.array([rew, reh])

    mi = np.array([lww, lwh])
    mr = np.array([rww, rwh])

    #Declaración de lineas en base a los puntos de referencia
    l1 = np.linalg.norm(hi-ci)
    l2 = np.linalg.norm(ci-mi)
    l3 = np.linalg.norm(hi-mi)
    l4 = np.linalg.norm(hr-cr)
    l5 = np.linalg.norm(cr-mr)
    l6 = np.linalg.norm(hr-mr)

    #Cálculo de ángulos en base al triángulo formado por los joints
    angle1 = degrees(acos((l1**2 + l2**2 - l3**2) / (2*l1*l2)))
    angle2 = degrees(acos((l4**2 + l5**2 - l6**2) / (2*l4*l5)))

    angleElbow = (angle1 + angle2)/2

     #Dibujado de joints
    cv.circle(frame, (lsw, lsh), 6, (0,0,255), 4)
    cv.circle(frame, (lew, leh), 6, (255,0,0), 6)
    cv.circle(frame, (lww, lwh), 6, (0,0,255), 4)
    cv.circle(frame, (rsw, rsh), 6, (0,0,255), 4)
    cv.circle(frame, (rew, reh), 6, (255,0,0), 6)
    cv.circle(frame, (rww, rwh), 6, (0,0,255), 4)

    #Dibujado de lineas entre los joints
    cv.line(frame, (lsw, lsh), (lew, leh), (255,0,0), 20)
    cv.line(frame, (lew, leh), (lww, lwh), (255,0,0), 20)
    cv.line(frame, (lsw, lsh), (lww, lwh), (0,0,255), 5)
    cv.line(frame, (rsw, rsh), (rew, reh), (255,0,0), 20)
    cv.line(frame, (rew, reh), (rww, rwh), (255,0,0), 20)
    cv.line(frame, (rsw, rsh), (rww, rwh), (0,0,255), 5)

    #Impresión de la imagen final
    cv.rectangle(frame, (40,12), (55,50), (255,255,255), -1)
    cv.putText(frame, str(estado["count"]), (50, 50), 1, 3.5, (0, 0, 255), 3)
    cv.putText(frame, str(int(angleElbow)), (100, 80), 1, 3.5, (0, 0, 255), 3)
    cv.putText(frame, str(int(angle2)), (rew+30, reh), 1, 1.5, (0, 255, 0), 2)
    cv.putText(frame, str(int(angle1)), (lew+30, leh), 1, 1.5, (0, 255, 0), 2)

    #contar la repetición de una flexión válida
    if angleElbow >= 150:
        arrow_length = 100
        arrow_thickness = 3
        arrow_color = (0, 255, 0)
        cv.arrowedLine(frame, (width - arrow_length, arrow_length), (width - arrow_length, arrow_length * 2),arrow_color, thickness=arrow_thickness, tipLength=0.3)
        estado["up"] = True
    if estado["up"] and not estado["down"] and angleElbow <= 90:
        arrow_length = 100
        arrow_thickness = 3
        arrow_color = (0, 0, 255)
        x_start = frame.shape[1] - arrow_length
        y_start = arrow_length * 2
        x_end = frame.shape[1] - arrow_length
        y_end = arrow_length
        cv.arrowedLine(frame, (x_start, y_start), (x_end, y_end), arrow_color, thickness=arrow_thickness, tipLength=0.3)
        estado["down"] = True
    if estado["up"] and estado["down"] and angleElbow >= 150:
        estado["count"] += 1
        estado["up"] = False
        estado["down"] = False

    center1 = (lew, leh)
    center2 = (rew, reh)
    cv.circle(frame, center1, 35, (255,255,255), 1)
    cv.circle(frame, center2, 35, (255,255,255), 0)
    if angle1 >= 160:
        cv.circle(frame, center1, 10, (0,255,0), -1)
    if angle2 >= 160:
        cv.circle(frame, center2, 10, (0,255,0), -1)
    if 160>=angle1 and angle1>= 135:
        cv.circle(frame, center1, 18, (0,180,255), -1)
    if 160>=angle2 and angle2>= 135:
        cv.circle(frame, center2, 18, (0,180,255), -1)
    if 135>=angle1 and angle1>= 115:
        cv.circle(frame, center1, 23, (0,85,230), -1)
    if 135>=angle2 and angle2>= 115:
        cv.circle(frame, center2, 23, (0,85,230), -1)
    if 115>=angle1 and angle1>= 100:
        cv.circle(frame, center1, 26, (0,80,255), -1)
    if 115>=angle2 and angle2>= 100:
        cv.circle(frame, center2, 26, (0,80,255), -1)
    if 100>=angle1 and angle1>= 85:
        cv.circle(frame, center1, 30, (0,75,255), -1)
    if 100>=angle2 and angle2>= 85:
        cv.circle(frame, center2, 30, (0,75,255), -1)
    if angle1<=85:
        cv.circle(frame, center1, 34, (0,25,255), -1)
    if angle2<=85:
        cv.circle(frame, center2, 34, (0,25,255), -1)

    return {"angulo_codo": round(angleElbow, 1), "count": estado["count"]}


_PROCESADORES = {
    "squat": _procesar_squat,
    "pushup": _procesar_pushup,
    "dibujar_articulaciones": _procesar_dibujar_articulaciones,
}


class EjercicioSession:
    """Mantiene el estado de una evaluación de ejercicio (landmarker de
    mediapipe, contador de repeticiones, timestamp) entre llamadas
    sucesivas a `procesar()`, una instancia por cliente conectado por
    WebSocket (ver app/socket_events.py)."""

    def __init__(self, tipo_ejercicio: str):
        if tipo_ejercicio not in EJERCICIOS_VALIDOS:
            raise ValueError(f"Ejercicio no soportado: {tipo_ejercicio}")
        self.tipo = tipo_ejercicio
        self.landmarker = _crear_landmarker()
        self._t0 = time.time()
        self.estado = {"up": False, "down": False, "count": 0}

    def procesar(self, frame_bgr):
        """Procesa un frame BGR y devuelve (frame_anotado, info_dict).
        info_dict siempre trae al menos {"count": int, "detectado": bool}."""
        height, width, _ = frame_bgr.shape
        timestamp_ms = int((time.time() - self._t0) * 1000)
        landmarks = _detectar(self.landmarker, frame_bgr, timestamp_ms)

        if landmarks is None:
            return frame_bgr, {"count": self.estado["count"], "detectado": False}

        info = _PROCESADORES[self.tipo](frame_bgr, landmarks, width, height, self.estado)
        info["detectado"] = True
        return frame_bgr, info

    def cerrar(self):
        self.landmarker.close()
