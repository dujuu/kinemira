"""
Detección de pose y conteo de repeticiones para Kinemira.

ADAPTACIÓN: mediapipe retiró la API legacy `mp.solutions.pose` de sus
paquetes recientes en favor de la Tasks API (`mp.tasks.vision`), la única
disponible y con soporte activo de Google desde mediapipe 0.10.30+. Este
módulo fue migrado a esa API; la lógica de cálculo de ángulos y conteo de
repeticiones (ley de cosenos sobre los mismos índices de landmarks
BlazePose de 33 puntos) se mantiene idéntica a la versión original.

ADAPTACIÓN (arquitectura): la captura de cámara se movió al navegador
(ver front/src/evaluacion.js y app/templates/views/kine/cam.html), que
envía los frames al backend por WebSocket. Por eso las funciones ya no
reciben un `cv.VideoCapture` ni hacen su propio bucle `while True`: cada
una procesa **un frame a la vez**, y el estado (contador, landmarker,
timestamp) se mantiene entre llamadas en la clase `EjercicioSession`,
una instancia por cliente conectado.

APORTE DE VISIÓN COMPUTACIONAL: `EjercicioSession` aplica un filtro
OneEuro (app/vision_filters.py) sobre los landmarks crudos antes de
calcular cualquier ángulo, para eliminar el jitter de MediaPipe que
producía falsos positivos/negativos en el conteo de repeticiones. Es
código nuevo, no heredado; los procesadores `_procesar_squat`,
`_procesar_pushup` y `_procesar_dibujar_articulaciones` no fueron
modificados para esto — reciben landmarks ya suavizados con la misma
interfaz de siempre.
"""
import os
import time
from math import acos, atan2, degrees, hypot

import cv2 as cv
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from app import vision_perfiles as VP
from app.vision_filters import LandmarkSmoother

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

# Los cuatro primeros tienen procesador propio; los de `VP.PERFILES` (ejercicios de Otago, ver app/vision_perfiles.py) comparten uno
# genérico que se parametriza con una fila de esa tabla.
EJERCICIOS_VALIDOS = ("squat", "pushup", "sit_to_stand", "knee_extension", *VP.PERFILES, "dibujar_articulaciones")

# APORTE DE VISIÓN COMPUTACIONAL (L3 del diagnóstico): el código original
# calculaba el ángulo de cada lado del cuerpo por separado pero solo usaba
# el promedio (angleHip / angleElbow) para dibujar y contar, descartando la
# asimetría izquierda/derecha, clínicamente relevante en rehabilitación
# (puede indicar compensación de un lado más fuerte, dolor o lesión no
# diagnosticada en el otro). Este umbral es una decisión heurística de este
# proyecto (no viene de una guía clínica específica) para marcar cuándo la
# diferencia deja de ser ruido de medición y pasa a ser una asimetría real.
ASIMETRIA_UMBRAL_GRADOS = 15.0

# APORTE DE VISIÓN COMPUTACIONAL (L2 del diagnóstico): el contador original
# solo mide CANTIDAD de repeticiones, no CALIDAD. Estos umbrales (rango de
# movimiento mínimo, velocidad angular máxima) son heurísticos de este
# proyecto, pensados para el público objetivo (adultos mayores): una
# repetición muy corta puede ser un movimiento incompleto/riesgoso, y una
# velocidad angular alta puede indicar un movimiento brusco no controlado.
RANGO_MINIMO_CADERA_GRADOS = 30.0
RANGO_MINIMO_CODO_GRADOS = 40.0
VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG = 300.0

# APORTE DE VISIÓN COMPUTACIONAL (nueva postura — sentarse y pararse /
# "sit-to-stand"): mismo criterio de calidad (L2) que sentadilla y flexión,
# reusando `_actualizar_calidad`/`_finalizar_repeticion_calidad` y el
# umbral de velocidad angular ya existente (genérico, no depende del
# ejercicio). Rango de movimiento algo mayor que la sentadilla porque el
# ciclo completo va de sentado (cadera muy flexionada) a de pie (cadera
# extendida) — heurística de partida, sin video propio para calibrar
# (a diferencia de squat2.mp4/push1.mp4), a revisar con datos reales.
RANGO_MINIMO_SIT_TO_STAND_GRADOS = 50.0

# APORTE DE VISIÓN COMPUTACIONAL (nueva postura — extensión de rodilla
# sentado, ejercicio de fuerza del Programa Otago): rango algo menor que
# sit-to-stand porque el recorrido articular de una sola rodilla (sentado,
# de flexionada a extendida) es más corto que el de cadera completo al
# pararse. Heurística de partida, sin video propio para calibrar.
RANGO_MINIMO_KNEE_EXTENSION_GRADOS = 40.0


def _actualizar_calidad(estado, angulo, timestamp_ms):
    """Actualiza en `estado` el rango de movimiento (mín/máx del ángulo
    principal desde la última repetición contada) y calcula la velocidad
    angular instantánea (°/s) entre este frame y el anterior. No depende
    de qué ejercicio sea: solo necesita el ángulo promedio ya calculado
    por el procesador (angleHip o angleElbow) y el timestamp del frame.
    Devuelve la velocidad angular de este frame."""
    tiempo_anterior = estado.get("_calidad_tiempo_ms")
    angulo_anterior = estado.get("_calidad_angulo_prev")
    velocidad = 0.0
    if tiempo_anterior is not None:
        dt = (timestamp_ms - tiempo_anterior) / 1000.0
        if dt > 0:
            velocidad = (angulo - angulo_anterior) / dt
    estado["_calidad_tiempo_ms"] = timestamp_ms
    estado["_calidad_angulo_prev"] = angulo

    if estado.get("_calidad_min") is None:
        estado["_calidad_min"] = angulo
        estado["_calidad_max"] = angulo
    else:
        estado["_calidad_min"] = min(estado["_calidad_min"], angulo)
        estado["_calidad_max"] = max(estado["_calidad_max"], angulo)

    return velocidad


def _finalizar_repeticion_calidad(estado, angulo_actual, rango_minimo_grados):
    """Se llama justo cuando el contador de repeticiones incrementa: cierra
    la ventana de rango de movimiento de la repetición recién contada,
    guarda el resultado en `estado` y arranca una ventana nueva desde el
    ángulo actual."""
    minimo = estado.get("_calidad_min", angulo_actual)
    maximo = estado.get("_calidad_max", angulo_actual)
    rango = maximo - minimo
    estado["_ultimo_rango_movimiento"] = rango
    estado["_ultima_repeticion_incompleta"] = rango < rango_minimo_grados
    estado["_calidad_min"] = angulo_actual
    estado["_calidad_max"] = angulo_actual


# APORTE DE VISIÓN COMPUTACIONAL (L5 + L6 del diagnóstico): estos dos puntos
# no son "aditivos" como L1/L2/L3 (que solo calculaban info extra sin tocar
# el conteo), sino de CONTROL: L6 exige validar la postura inicial antes de
# empezar a contar, y L5 decide a quién se le hace seguimiento y qué pasa con
# el estado cuando la persona desaparece o aparece otra. Ambos cuelgan de una
# misma máquina de estados de sesión (ver EjercicioSession) que gobierna el
# ciclo de vida de un seguimiento válido. Los estados posibles:
ESTADO_SIN_PERSONA = "sin_persona"            # nadie en cuadro
ESTADO_VALIDANDO_POSTURA = "validando_postura"  # hay target, falta postura inicial estable (L6)
ESTADO_CONTANDO = "contando"                  # armado: el conteo del procesador corre
ESTADO_PERSONA_PERDIDA = "persona_perdida"    # se estaba contando y se perdió el target (L5)

# Umbrales de L6 (heurísticos de este proyecto, no de una guía clínica; a
# revisar con datos reales). La postura inicial válida es "de pie / brazos
# extendidos": el ángulo principal (cadera en sentadilla, codo en flexión)
# debe estar por encima del mínimo durante varios frames seguidos, y los
# landmarks clave deben ser visibles (no ocluidos).
POSTURA_INICIAL_SQUAT_MIN_GRADOS = 150.0
POSTURA_INICIAL_PUSHUP_MIN_GRADOS = 150.0
POSTURA_FRAMES_ESTABLES = 8       # ~0.3 s a 25-30 fps
VISIBILIDAD_MINIMA = 0.5          # visibility de MediaPipe (0-1) por landmark
PERSONA_PERDIDA_FRAMES_GRACIA = 15  # ~0.5 s de gracia antes de dar por perdida la sesión

# APORTE DE VISIÓN COMPUTACIONAL — nueva postura terapéutica: sentarse y
# pararse ("sit-to-stand" / prueba de pararse y sentarse de la silla).
#
# Justificación clínica (no inventada, con respaldo bibliográfico):
#   - Es uno de los ejercicios de fuerza/equilibrio del Programa de
#     Ejercicios Otago (Otago Exercise Programme), el protocolo de
#     prevención de caídas en adultos mayores que SENAMA promueve en Chile
#     (junto con Vivifrail) — mismo público objetivo que Kinemira.
#   - Es además el movimiento del "30-second chair stand test" (parte del
#     Short Physical Performance Battery / Senior Fitness Test de Rikli &
#     Jones), la prueba clínica estándar de fuerza funcional de tren
#     inferior en geriatría: se cuentan ciclos completos sentado→de
#     pie→sentado en 30 segundos.
#   - La estimación de pose 2D para este movimiento específico en adultos
#     mayores ya está validada en la literatura: Hwang et al., "Sit-to-Stand
#     Power From 2D Pose Estimation as an Indicator of Muscle Strength in
#     Older Adults", Journal of Cachexia, Sarcopenia and Muscle (2026),
#     DOI 10.1002/jcsm.70208 — ICC de 0.83-0.89 en los ángulos articulares
#     (cadera/rodilla/tobillo) y 0.94 en la potencia pico, contra una
#     referencia clínica, en adultos mayores reales.
#
# Reutiliza EXACTAMENTE los mismos landmarks y el mismo cálculo de ángulo de
# cadera (ley de cosenos) que la sentadilla (ver _procesar_squat): la
# postura inicial es la INVERSA (sentado = cadera muy flexionada, en vez de
# de pie = cadera extendida), así que el umbral de postura es un MÁXIMO en
# vez de un mínimo. Umbrales de partida, heurísticos como los del resto del
# proyecto — no hay un video propio de este ejercicio en el repo para
# calibrarlos contra reps reales (a diferencia de squat2.mp4/push1.mp4), a
# revisar con datos reales antes de usarlo clínicamente.
POSTURA_INICIAL_SIT_TO_STAND_MAX_GRADOS = 100.0  # sentado: cadera bien flexionada
SIT_TO_STAND_DE_PIE_GRADOS = 160.0               # de pie: cadera extendida (cuenta la repetición)

# APORTE DE VISIÓN COMPUTACIONAL — nueva postura terapéutica: extensión de
# rodilla sentado ("knee extension"), otro ejercicio de fuerza del mismo
# Programa de Ejercicios Otago (ver justificación de sit-to-stand arriba;
# misma fuente, mismo público objetivo).
#
# Reutiliza el ángulo de RODILLA que `_procesar_squat` ya calculaba (ley de
# cosenos sobre cadera-rodilla-tobillo) pero descartaba — solo se usaba para
# dibujar los óvalos decorativos, nunca viajaba en el `info` dict. Acá pasa
# a ser el ángulo principal.
#
# DIFERENCIA IMPORTANTE con sentadilla/sit-to-stand: en Otago este ejercicio
# es UNILATERAL (una pierna a la vez), no bilateral. Extender una sola
# rodilla mientras la otra se mantiene flexionada es la ejecución CORRECTA,
# no una asimetría a alertar — por eso `_procesar_knee_extension` NO calcula
# `alerta_asimetria` (a diferencia de squat/sit_to_stand, donde ambos lados
# deberían moverse juntos y una diferencia grande sí es señal de
# compensación). Se sigue el ángulo de la rodilla MÁS extendida en cada
# frame (`max` de ambos lados) para no necesitar que el kinesiólogo indique
# de antemano qué pierna está trabajando la persona.
POSTURA_INICIAL_KNEE_EXTENSION_MAX_GRADOS = 110.0  # rodilla flexionada (sentado, pie apoyado)
KNEE_EXTENSION_EXTENDIDA_GRADOS = 160.0            # rodilla casi recta (cuenta la repetición)

# Configuración por ejercicio para la validación de postura (L6): qué clave
# del info dict trae el ángulo principal, en qué dirección se valida el
# mínimo/máximo de postura inicial (de pie/brazos extendidos para
# sentadilla y flexión; sentado con cadera flexionada para sit-to-stand,
# justo al revés), y qué landmarks deben estar visibles para considerar la
# detección confiable.
_ANGULO_PRINCIPAL_KEY = {
    "squat": "angulo_cadera",
    "pushup": "angulo_codo",
    "sit_to_stand": "angulo_cadera",
    "knee_extension": "angulo_rodilla",
}
_POSTURA_VALIDA_FN = {
    "squat": lambda a: a >= POSTURA_INICIAL_SQUAT_MIN_GRADOS,
    "pushup": lambda a: a >= POSTURA_INICIAL_PUSHUP_MIN_GRADOS,
    "sit_to_stand": lambda a: a <= POSTURA_INICIAL_SIT_TO_STAND_MAX_GRADOS,
    "knee_extension": lambda a: a <= POSTURA_INICIAL_KNEE_EXTENSION_MAX_GRADOS,
}
# Pares izquierda/derecha de cada articulación requerida. Se exige que al
# menos UN lado de cada par sea visible (no ambos): en vista lateral/de perfil
# —la que se usa para medir los ángulos sagitales de sentadilla y flexión— el
# lado más lejano queda ocluido, así que exigir ambos lados haría que la
# postura nunca se validara. (Bug detectado al calibrar Aporte A sobre
# squat2.mp4: la rodilla/tobillo del lado lejano casi nunca superan el umbral
# de visibilidad, y la sesión nunca armaba.)
_LANDMARKS_REQUERIDOS = {
    # sentadilla: hombros, caderas, rodillas y tobillos
    "squat": [(11, 12), (23, 24), (25, 26), (27, 28)],
    # flexión: hombros, codos y muñecas
    "pushup": [(11, 12), (13, 14), (15, 16)],
    # sit-to-stand: mismos landmarks que sentadilla (mismo ángulo de cadera)
    "sit_to_stand": [(11, 12), (23, 24), (25, 26), (27, 28)],
    # extensión de rodilla: no necesita hombros, solo cadera-rodilla-tobillo
    "knee_extension": [(23, 24), (25, 26), (27, 28)],
}
# Los perfiles de Otago (app/vision_perfiles.py) se registran en las mismas tablas.
for _p in VP.PERFILES.values():
    _ANGULO_PRINCIPAL_KEY[_p.clave] = "angulo_principal"
    # Los que se arman con solo verse (posturas sostenidas, vueltas, caminata libre) no exigen partir de un reposo.
    _POSTURA_VALIDA_FN[_p.clave] = _p.en_reposo if _p.armado == "reposo" else (lambda _valor: True)
    _LANDMARKS_REQUERIDOS[_p.clave] = _p.puntos_requeridos
# Mensajes para la UI según el estado de sesión (se muestran al kinesiólogo).
_MENSAJES_UI = {
    ESTADO_SIN_PERSONA: "No se detecta a nadie en cuadro",
    ESTADO_VALIDANDO_POSTURA: "Colocate en la posicion inicial y mantente firme",
    ESTADO_CONTANDO: "",
    ESTADO_PERSONA_PERDIDA: "Se perdio el seguimiento, vuelve a colocarte en cuadro",
}


# APORTE DE VISIÓN COMPUTACIONAL (Aporte A — detección de errores de forma):
# más allá de contar (L1) y medir calidad (L2/L3), detectar ejecuciones
# potencialmente riesgosas para el adulto mayor y avisar. Diseño: cada error
# es una función pura y testeable que recibe los landmarks ya suavizados y
# devuelve {nombre, valor, alerta, mensaje} o None si no es confiable (baja
# visibilidad). Un registro por ejercicio lista qué chequeos aplican, y
# EjercicioSession los evalúa y dibuja (no se tocan los procesadores).
#
# Umbrales heurísticos, calibrados midiendo la métrica sobre los videos de
# reps correctas del repo (ver scripts/ablacion_filtro.py / docs/ablacion):
# se ponen por encima del máximo observado en una ejecución correcta para no
# marcar como error el movimiento normal.
#
# Alcance de esta primera tanda: solo reglas robustas en vista lateral (la de
# los videos). Valgo de rodilla (vista frontal) y rodilla-sobre-punta (vista
# sagital estricta) quedan como extensión futura, dependen del plano de la
# cámara (lo resolverían los ángulos 3D / world landmarks).
# Umbrales calibrados sobre los videos de reps correctas (solo frames
# armados), puestos por encima del máximo observado en ejecución correcta
# para no marcar el movimiento normal como error:
#   - squat2: inclinación de tronco máx correcta 35.9° (p95 34.5°) -> umbral 50°
#   - push1: desviación de alineación máx correcta 34.6° (p95 18.3°) -> umbral 40°
INCLINACION_TRONCO_UMBRAL_GRADOS = 50.0   # squat: tronco vs vertical
ALINEACION_CUERPO_UMBRAL_GRADOS = 40.0    # pushup: desviación de 180° hombro-cadera-tobillo


def _angulo_ley_cosenos(lado_a, lado_b, lado_opuesto):
    """Ángulo (grados) opuesto a `lado_opuesto` en el triángulo formado con
    los lados adyacentes `lado_a`/`lado_b`, vía ley de cosenos.

    FIX: el código original no protegía esta cuenta. Con landmarks casi
    coincidentes tras truncarlos a píxel entero (más probable ahora que
    socket_events.py reduce todo frame a 640px de ancho) `lado_a*lado_b`
    puede dar 0 (ZeroDivisionError), y el ruido de punto flotante puede
    empujar el coseno levemente fuera de [-1, 1] (ValueError: math domain
    error en acos). Cualquiera de las dos rompía `on_frame` sin capturar
    (ver socket_events.py), congelando la sesión del cliente en silencio."""
    denominador = 2 * lado_a * lado_b
    if denominador < 1e-6:
        return 0.0
    cos_angulo = (lado_a ** 2 + lado_b ** 2 - lado_opuesto ** 2) / denominador
    cos_angulo = max(-1.0, min(1.0, cos_angulo))
    return degrees(acos(cos_angulo))


def _direccion_sugerida(punto_partida_confirmado, punto_llegada_alcanzado,
                         cue_hacia_llegada="bajar", cue_hacia_partida="subir"):
    """Cue de dirección para la flecha guía del navegador ("bajar"/"subir"),
    a partir de los dos flags de la máquina de conteo de cada procesador.

    FIX: unifica la semántica para el frontend. En el código heredado el
    significado de `estado["up"]`/`estado["down"]` está invertido entre
    sentadilla y flexión (en sentadilla `down=True` marca "arriba,
    confirmado", en flexión ese mismo significado lo marca `up=True`) —
    evaluacion.js asumía un significado único para ambos ejercicios y por eso
    mostraba la flecha al revés (o ninguna) durante buena parte de la
    repetición. Cada procesador pasa acá sus propios flags ya traducidos a
    "punto de partida confirmado" / "punto de llegada alcanzado", sin
    ambigüedad.

    Generalizada para sit-to-stand: ahí el punto de partida es "sentado"
    (no "arriba") y el de llegada es "de pie", así que el sentido literal
    bajar/subir se invierte respecto a sentadilla/flexión — se pasa
    explícito con `cue_hacia_llegada`/`cue_hacia_partida` en vez de
    asumirlo fijo (los defaults reproducen el comportamiento previo de
    sentadilla/flexión sin cambios)."""
    if not punto_partida_confirmado:
        return None
    return cue_hacia_partida if punto_llegada_alcanzado else cue_hacia_llegada


def _punto_medio_px(landmarks, i, j, width, height):
    """Punto medio (en píxeles) entre dos landmarks; se trabaja en píxeles y
    no en coords normalizadas para no distorsionar los ángulos por el aspect
    ratio de la imagen."""
    ax, ay = landmarks[i].x * width, landmarks[i].y * height
    bx, by = landmarks[j].x * width, landmarks[j].y * height
    return (ax + bx) / 2.0, (ay + by) / 2.0


def _pares_visibles(landmarks, pares):
    """True si, para cada par (izq, der), al menos uno de los dos landmarks
    supera el umbral de visibilidad. Apropiado para vista de perfil, donde un
    lado del cuerpo queda ocluido (ver _LANDMARKS_REQUERIDOS)."""
    return all(
        landmarks[a].visibility >= VISIBILIDAD_MINIMA or landmarks[b].visibility >= VISIBILIDAD_MINIMA
        for a, b in pares
    )


def _error_inclinacion_tronco(landmarks, width, height):
    """Squat: inclinación del tronco (línea hombros→caderas) respecto a la
    vertical. 0° = tronco vertical; 90° = tronco horizontal. Una inclinación
    excesiva sugiere colapso hacia adelante (riesgo lumbar)."""
    if not _pares_visibles(landmarks, [(11, 12), (23, 24)]):
        return None
    sx, sy = _punto_medio_px(landmarks, 11, 12, width, height)
    hx, hy = _punto_medio_px(landmarks, 23, 24, width, height)
    dx, dy = sx - hx, sy - hy
    inclinacion = degrees(atan2(abs(dx), abs(dy))) if (dx or dy) else 0.0
    return {
        "nombre": "inclinacion_tronco",
        "valor": round(inclinacion, 1),
        "alerta": inclinacion > INCLINACION_TRONCO_UMBRAL_GRADOS,
        "mensaje": "Tronco muy inclinado",
    }


def _error_alineacion_cuerpo(landmarks, width, height):
    """Pushup: alineación del cuerpo. En una flexión correcta hombro, cadera
    y tobillo forman casi una línea recta (~180°); la cadera hundida o
    elevada baja ese ángulo. Se reporta la desviación respecto a 180°."""
    if not _pares_visibles(landmarks, [(11, 12), (23, 24), (27, 28)]):
        return None
    sx, sy = _punto_medio_px(landmarks, 11, 12, width, height)
    hx, hy = _punto_medio_px(landmarks, 23, 24, width, height)
    ax, ay = _punto_medio_px(landmarks, 27, 28, width, height)
    v1 = (sx - hx, sy - hy)
    v2 = (ax - hx, ay - hy)
    n1, n2 = hypot(*v1), hypot(*v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return None
    cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    cos = max(-1.0, min(1.0, cos))   # clamp por seguridad numérica de acos
    desviacion = 180.0 - degrees(acos(cos))
    return {
        "nombre": "alineacion_cuerpo",
        "valor": round(desviacion, 1),
        "alerta": desviacion > ALINEACION_CUERPO_UMBRAL_GRADOS,
        "mensaje": "Cuerpo no alineado (cadera)",
    }


# Qué chequeos de forma aplica cada ejercicio.
_ERRORES_FORMA = {
    "squat": [_error_inclinacion_tronco],
    "pushup": [_error_alineacion_cuerpo],
}


def _evaluar_errores_forma(tipo, landmarks, width, height):
    """Corre los chequeos de forma del ejercicio y devuelve la lista de
    resultados (descarta los None por baja visibilidad)."""
    resultados = []
    for chequeo in _ERRORES_FORMA.get(tipo, ()):
        r = chequeo(landmarks, width, height)
        if r is not None:
            resultados.append(r)
    return resultados


def _crear_landmarker():
    """Instancia un PoseLandmarker en modo VIDEO (procesamiento síncrono
    frame a frame con timestamp creciente), equivalente al `with
    mp_pose.Pose(...) as pose:` de la API legacy."""
    base_options = mp_python.BaseOptions(model_asset_path=_MODEL_PATH)
    options = mp_vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=mp_vision.RunningMode.VIDEO,
        # OPTIMIZACIÓN DE FLUIDEZ (2026-07-28): num_poses=2 (para el aviso de
        # L5 "más de una persona en cuadro") casi duplica el costo de
        # inferencia de MediaPipe aunque solo haya una persona real presente
        # — medido: 93.5ms/frame con num_poses=2 vs 53.5ms con num_poses=1
        # sobre el mismo frame (10.7 vs 18.7 fps sostenibles). Decisión de
        # Juan: priorizar fluidez y bajar a num_poses=1. Efecto: el aviso de
        # "más de una persona" de L5 queda deshabilitado (`multiples_personas`
        # nunca da True porque `poses` nunca trae más de un elemento); la
        # selección de la persona más cercana (`_seleccionar_persona`) sigue
        # funcionando igual sobre el único elemento de la lista.
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return mp_vision.PoseLandmarker.create_from_options(options)


def _detectar_personas(landmarker, frame_bgr, timestamp_ms):
    """Corre la detección sobre un frame BGR de OpenCV. Devuelve la lista de
    personas detectadas (cada una es su propia lista de 33 landmarks), o una
    lista vacía si no se detectó a nadie. Con num_poses=1 (ver
    _crear_landmarker) nunca trae más de un elemento; `_seleccionar_persona`
    igual se deja como está por si num_poses vuelve a subir más adelante."""
    frame_rgb = cv.cvtColor(frame_bgr, cv.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
    result = landmarker.detect_for_video(mp_image, timestamp_ms)
    return result.pose_landmarks or []


def _serializar_landmarks(landmarks):
    """Landmarks normalizados (0-1) listos para que el navegador dibuje el
    overlay sin recibir la imagen anotada.

    Se redondea a 4 decimales a propósito: sobre coordenadas normalizadas eso
    equivale a ~0.06 px en un frame de 640 de ancho, muy por debajo del ruido
    del propio detector, y mantiene el JSON en ~1 KB por frame contra los
    ~148 KB que pesaba el JPEG anotado que se enviaba antes."""
    return [[round(lm.x, 4), round(lm.y, 4), round(lm.visibility, 2)] for lm in landmarks]


def _area_bounding_box(landmarks):
    """Área normalizada (0-1) del rectángulo que encierra a la persona.
    Proxy de cercanía a la cámara: cuanto más grande, más cerca está."""
    xs = [lm.x for lm in landmarks]
    ys = [lm.y for lm in landmarks]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def _seleccionar_persona(poses):
    """L5: cuando hay más de una persona en cuadro (p. ej. el kinesiólogo
    asistiendo al paciente), se evalúa a la más cercana a la cámara, que es
    la del bounding box más grande. Es determinista: no depende del orden en
    que MediaPipe devuelva las poses."""
    return max(poses, key=_area_bounding_box)


def _procesar_dibujar_articulaciones(frame, landmarks, width, height, estado, timestamp_ms, contar=True):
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

    # MEJORA VISUAL: el ángulo ya no se dibuja en el frame; viaja en
    # info["angulo_codo"] y se muestra como HTML en el navegador.

    for a, b in POSE_CONNECTIONS:
        pa, pb = landmarks[a], landmarks[b]
        cv.line(frame, (int(pa.x * width), int(pa.y * height)),
                (int(pb.x * width), int(pb.y * height)), (0, 255, 0), 2)
    for lm in landmarks:
        cv.circle(frame, (int(lm.x * width), int(lm.y * height)), 3, (0, 0, 255), -1)

    return {"angulo_codo": round(angle_degrees, 1), "count": 0}


def _procesar_squat(frame, landmarks, width, height, estado, timestamp_ms, contar=True):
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
    angle1 = _angulo_ley_cosenos(l1, l3, l2)
    angle2 = _angulo_ley_cosenos(l4, l6, l5)

    angle3 = _angulo_ley_cosenos(l7, l3, l9)
    angle4 = _angulo_ley_cosenos(l8, l6, l10)

    angleHip = (angle3 + angle4) / 2

    # APORTE DE CV (L3): asimetría izquierda/derecha del ángulo de cadera.
    # angle3 = ángulo de cadera izquierda, angle4 = ángulo de cadera derecha
    # (ver cálculo arriba). No se toca angleHip: la máquina de estados de
    # conteo más abajo sigue usando el promedio, igual que el código
    # original.
    asimetria_cadera = abs(angle3 - angle4)
    alerta_asimetria = asimetria_cadera > ASIMETRIA_UMBRAL_GRADOS

    # APORTE DE CV (L2): rango de movimiento y velocidad angular. Se
    # actualiza cada frame; el rango de la repetición se cierra más abajo,
    # justo cuando el contador incrementa (mismo punto que la lógica
    # heredada, sin modificarla).
    velocidad_angular = _actualizar_calidad(estado, angleHip, timestamp_ms)
    movimiento_brusco = abs(velocidad_angular) > VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG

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

    # MEJORA VISUAL (frontend): el conteo, el ángulo de cadera y los ángulos
    # de rodilla que aquí se dibujaban con cv.putText (fuente bitmap sin
    # antialiasing, "quemados" en el JPEG) se movieron a HTML/CSS en el
    # navegador — count y angulo_cadera ya viajaban en el `info` dict; se
    # dejan de mostrar los ángulos de rodilla individuales (angle1/angle2)
    # por pantalla, redundantes con angulo_cadera_izq/der (asimetría) que sí
    # se muestran. El resto del dibujo heredado (joints, líneas, flechas,
    # halos) no se toca.

    #Contar la repetición de una sentadilla válida
    # L6/L5: el bloque de conteo (máquina de estados up/down + incremento)
    # solo corre cuando la sesión está "armada" (contar=True): postura
    # inicial validada y persona presente. EjercicioSession pasa contar=False
    # mientras valida la postura o tras perder el seguimiento. El cálculo de
    # ángulos, el dibujo del esqueleto y las métricas de calidad NO se gatean:
    # siguen dando feedback siempre.
    if contar:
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
            _finalizar_repeticion_calidad(estado, angleHip, RANGO_MINIMO_CADERA_GRADOS)

    # FIX: cue de dirección para la flecha del navegador. En sentadilla
    # "down" es el flag que confirma la postura de arriba (ver comentario
    # de _direccion_sugerida), así que va primero.
    direccion_sugerida = _direccion_sugerida(estado["down"], estado["up"]) if contar else None

    #Dibujar el arco del área del ángulo
    cv.ellipse(frame, (lhw, lhh), (50, 50), 0, 360 - angle1 / 2, 360 + angle1 / 2, (0, 0, 255), -1)
    cv.ellipse(frame, (rhw, rhh), (50, 50), 0, 180 - angle2 / 2, 180 + angle2 / 2, (0, 0, 255), -1)
    cv.ellipse(frame, (lkw, lkh), (50, 50), 0, 360 - angle1 / 2, 360 + angle1 / 2, (0, 0, 255), -1)
    cv.ellipse(frame, (rkw, rkh), (50, 50), 0, 180 - angle2 / 2, 180 + angle2 / 2, (0, 0, 255), -1)

    # MEJORA VISUAL: las alertas de asimetría y movimiento brusco se dejaron
    # de quemar en el frame; ya viajan en el `info` dict
    # (asimetria_cadera/alerta_asimetria, movimiento_brusco) y se muestran
    # como HTML en el navegador.

    return {
        "angulo_cadera": round(angleHip, 1),
        "angulo_cadera_izq": round(angle3, 1),
        "angulo_cadera_der": round(angle4, 1),
        "asimetria_cadera": round(asimetria_cadera, 1),
        "alerta_asimetria": alerta_asimetria,
        "velocidad_angular": round(velocidad_angular, 1),
        "movimiento_brusco": movimiento_brusco,
        "rango_movimiento": round(estado.get("_ultimo_rango_movimiento", 0.0), 1),
        "repeticion_incompleta": estado.get("_ultima_repeticion_incompleta", False),
        "direccion_sugerida": direccion_sugerida,
        "count": estado["count"],
    }


def _procesar_pushup(frame, landmarks, width, height, estado, timestamp_ms, contar=True):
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
    angle1 = _angulo_ley_cosenos(l1, l2, l3)
    angle2 = _angulo_ley_cosenos(l4, l5, l6)

    angleElbow = (angle1 + angle2)/2

    # APORTE DE CV (L3): asimetría izquierda/derecha del ángulo de codo.
    # angle1 = codo izquierdo, angle2 = codo derecho. No se toca
    # angleElbow: la máquina de estados de conteo más abajo sigue usando
    # el promedio, igual que el código original.
    asimetria_codo = abs(angle1 - angle2)
    alerta_asimetria = asimetria_codo > ASIMETRIA_UMBRAL_GRADOS

    # APORTE DE CV (L2): rango de movimiento y velocidad angular (ver
    # _procesar_squat para la explicación completa).
    velocidad_angular = _actualizar_calidad(estado, angleElbow, timestamp_ms)
    movimiento_brusco = abs(velocidad_angular) > VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG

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

    # MEJORA VISUAL (frontend): count/angleElbow/ángulos de codo por lado ya
    # no se dibujan con cv.putText (ver comentario equivalente en
    # _procesar_squat); count y angulo_codo ya viajan en `info`, y
    # angulo_codo_izq/der (asimetría) también. El semáforo de círculos de
    # colores por codo (más abajo) no se toca.

    #contar la repetición de una flexión válida
    # L6/L5: ver comentario equivalente en _procesar_squat. El bloque de
    # conteo solo corre con la sesión armada (contar=True); el resto del
    # feedback (ángulos, dibujo, semáforo de codos) corre siempre.
    if contar:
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
            _finalizar_repeticion_calidad(estado, angleElbow, RANGO_MINIMO_CODO_GRADOS)

    # FIX: cue de dirección para la flecha del navegador. En flexión "up" es
    # el flag que confirma la postura de arriba (brazos extendidos) — al
    # revés que en sentadilla, ver comentario de _direccion_sugerida.
    direccion_sugerida = _direccion_sugerida(estado["up"], estado["down"]) if contar else None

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

    # MEJORA VISUAL: alertas de asimetría/movimiento brusco ya no se queman
    # en el frame (ver comentario equivalente en _procesar_squat).

    return {
        "angulo_codo": round(angleElbow, 1),
        "angulo_codo_izq": round(angle1, 1),
        "angulo_codo_der": round(angle2, 1),
        "asimetria_codo": round(asimetria_codo, 1),
        "alerta_asimetria": alerta_asimetria,
        "velocidad_angular": round(velocidad_angular, 1),
        "movimiento_brusco": movimiento_brusco,
        "rango_movimiento": round(estado.get("_ultimo_rango_movimiento", 0.0), 1),
        "repeticion_incompleta": estado.get("_ultima_repeticion_incompleta", False),
        "direccion_sugerida": direccion_sugerida,
        "count": estado["count"],
    }


def _procesar_sit_to_stand(frame, landmarks, width, height, estado, timestamp_ms, contar=True):
    """Sentarse y pararse ("sit-to-stand") — ver la justificación clínica y
    bibliográfica completa en el comentario junto a
    POSTURA_INICIAL_SIT_TO_STAND_MAX_GRADOS. Reusa EXACTAMENTE el mismo
    ángulo de cadera (ley de cosenos sobre hombro-cadera-rodilla-tobillo)
    que _procesar_squat: es el mismo movimiento articular, medido igual,
    solo que el ciclo de conteo arranca sentado (cadera muy flexionada) en
    vez de de pie.

    IMPORTANTE (para no repetir el bug de la flecha de dirección, ver
    _direccion_sugerida): acá "sentado"/"de_pie" tienen nombre explícito en
    vez de reusar "down"/"up" con un significado distinto por ejercicio."""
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

    #Cálculo de ángulos en base al triángulo formado por los joints
    angle3 = _angulo_ley_cosenos(l7, l3, l9)
    angle4 = _angulo_ley_cosenos(l8, l6, l10)

    angleHip = (angle3 + angle4) / 2

    # Asimetría izquierda/derecha (mismo criterio L3 que sentadilla).
    asimetria_cadera = abs(angle3 - angle4)
    alerta_asimetria = asimetria_cadera > ASIMETRIA_UMBRAL_GRADOS

    # Calidad de repetición (mismo criterio L2 que sentadilla/flexión).
    velocidad_angular = _actualizar_calidad(estado, angleHip, timestamp_ms)
    movimiento_brusco = abs(velocidad_angular) > VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG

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

    # Contar la repetición de un ciclo sentado -> de pie -> sentado válido.
    # L6/L5: igual que en sentadilla/flexión, el bloque de conteo solo corre
    # con la sesión armada (contar=True). A diferencia de sentadilla, acá el
    # ciclo ARRANCA en el extremo de ángulo bajo (sentado) y no en el alto
    # (de pie) — por eso las comparaciones van al revés que en
    # _procesar_squat, no es un error de tipeo.
    if contar:
        if angleHip <= POSTURA_INICIAL_SIT_TO_STAND_MAX_GRADOS:  # sentado
            arrow_length = 100
            arrow_thickness = 3
            arrow_color = (0, 0, 255)  # rojo: toca subir (levantarse)
            x_start = frame.shape[1] - arrow_length
            y_start = arrow_length * 2
            x_end = frame.shape[1] - arrow_length
            y_end = arrow_length
            cv.arrowedLine(frame, (x_start, y_start), (x_end, y_end), arrow_color, thickness=arrow_thickness, tipLength=0.3)
            estado["sentado"] = True
        if estado.get("sentado") and not estado.get("de_pie") and angleHip >= SIT_TO_STAND_DE_PIE_GRADOS:  # de pie
            arrow_length = 100
            arrow_thickness = 3
            arrow_color = (0, 255, 0)  # verde: toca bajar (sentarse)
            cv.arrowedLine(frame, (width - arrow_length, arrow_length), (width - arrow_length, arrow_length * 2), arrow_color, thickness=arrow_thickness, tipLength=0.3)
            estado["de_pie"] = True
        if estado.get("de_pie") and estado.get("sentado") and angleHip <= POSTURA_INICIAL_SIT_TO_STAND_MAX_GRADOS:
            estado["count"] += 1
            estado["sentado"] = False
            estado["de_pie"] = False
            _finalizar_repeticion_calidad(estado, angleHip, RANGO_MINIMO_SIT_TO_STAND_GRADOS)

    # Cue de dirección para la flecha guía del navegador. Literal: "subir"
    # para ponerse de pie, "bajar" para volver a sentarse — mismas palabras
    # que sentadilla/flexión (no hace falta vocabulario nuevo ni tocar
    # evaluacion.js), solo que acá el punto de partida es "sentado".
    direccion_sugerida = (
        _direccion_sugerida(estado.get("sentado", False), estado.get("de_pie", False), "subir", "bajar")
        if contar else None
    )

    return {
        "angulo_cadera": round(angleHip, 1),
        "angulo_cadera_izq": round(angle3, 1),
        "angulo_cadera_der": round(angle4, 1),
        "asimetria_cadera": round(asimetria_cadera, 1),
        "alerta_asimetria": alerta_asimetria,
        "velocidad_angular": round(velocidad_angular, 1),
        "movimiento_brusco": movimiento_brusco,
        "rango_movimiento": round(estado.get("_ultimo_rango_movimiento", 0.0), 1),
        "repeticion_incompleta": estado.get("_ultima_repeticion_incompleta", False),
        "direccion_sugerida": direccion_sugerida,
        "count": estado["count"],
    }


def _procesar_knee_extension(frame, landmarks, width, height, estado, timestamp_ms, contar=True):
    """Extensión de rodilla sentado ("knee extension") — ver la
    justificación clínica y bibliográfica completa en el comentario junto a
    POSTURA_INICIAL_KNEE_EXTENSION_MAX_GRADOS. Reusa el ángulo de RODILLA
    (cadera-rodilla-tobillo, ley de cosenos) que `_procesar_squat` ya
    calculaba internamente pero descartaba (solo lo usaba para dibujar);
    acá pasa a ser el dato principal. No necesita landmarks de hombro.

    UNILATERAL por diseño clínico (Otago se hace una pierna a la vez): se
    sigue la rodilla más extendida en cada frame (`max`), y a propósito NO
    se calcula una alerta de asimetría — con este ejercicio una pierna
    extendida y la otra flexionada es la ejecución correcta, no una señal
    de compensación (al revés que en sentadilla/sit-to-stand)."""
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

    # Ángulo en la rodilla (entre rodilla-cadera y rodilla-tobillo), mismo
    # cálculo que angle1/angle2 en _procesar_squat (ahí solo se usaba para
    # dibujar los óvalos decorativos).
    angulo_rodilla_izq = _angulo_ley_cosenos(l1, l3, l2)
    angulo_rodilla_der = _angulo_ley_cosenos(l4, l6, l5)

    # Se sigue la rodilla MÁS extendida (ver docstring): así no hace falta
    # que el kinesiólogo indique de antemano qué pierna está trabajando.
    angulo_rodilla = max(angulo_rodilla_izq, angulo_rodilla_der)

    # Calidad de repetición (mismo criterio L2 que el resto). Sin alerta de
    # asimetría (L3) a propósito, ver docstring.
    velocidad_angular = _actualizar_calidad(estado, angulo_rodilla, timestamp_ms)
    movimiento_brusco = abs(velocidad_angular) > VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG

    #Dibujado de joints
    cv.circle(frame, (lhw, lhh), 6, (0,0,255), 4)
    cv.circle(frame, (lkw, lkh), 6, (255,0,0), 6)
    cv.circle(frame, (rhw, rhh), 6, (0,0,255), 4)
    cv.circle(frame, (rkw, rkh), 6, (255,0,0), 6)
    cv.circle(frame, (raw, rah), 6, (0,0,255), 4)
    cv.circle(frame, (law, lah), 6, (0,0,255), 4)

    #Dibujado de lineas entre los joints (muslo y pantorrilla, ambos lados)
    cv.line(frame, (lhw, lhh), (lkw, lkh), (255,0,0), 20)
    cv.line(frame, (rhw, rhh), (rkw, rkh), (255,0,0), 20)
    cv.line(frame, (lkw, lkh), (law, lah), (0,0,255), 5)
    cv.line(frame, (rkw, rkh), (raw, rah), (0,0,255), 5)

    # Contar la repetición de una extensión de rodilla válida. L6/L5: igual
    # que en el resto de ejercicios, el bloque de conteo solo corre con la
    # sesión armada (contar=True). Igual que sit-to-stand, el ciclo ARRANCA
    # en el ángulo bajo (rodilla flexionada) y no en el alto (extendida).
    if contar:
        if angulo_rodilla <= POSTURA_INICIAL_KNEE_EXTENSION_MAX_GRADOS:  # flexionada
            arrow_length = 100
            arrow_thickness = 3
            arrow_color = (0, 0, 255)  # rojo: toca extender (subir)
            x_start = frame.shape[1] - arrow_length
            y_start = arrow_length * 2
            x_end = frame.shape[1] - arrow_length
            y_end = arrow_length
            cv.arrowedLine(frame, (x_start, y_start), (x_end, y_end), arrow_color, thickness=arrow_thickness, tipLength=0.3)
            estado["flexionada"] = True
        if estado.get("flexionada") and not estado.get("extendida") and angulo_rodilla >= KNEE_EXTENSION_EXTENDIDA_GRADOS:  # extendida
            arrow_length = 100
            arrow_thickness = 3
            arrow_color = (0, 255, 0)  # verde: toca flexionar (bajar)
            cv.arrowedLine(frame, (width - arrow_length, arrow_length), (width - arrow_length, arrow_length * 2), arrow_color, thickness=arrow_thickness, tipLength=0.3)
            estado["extendida"] = True
        if estado.get("extendida") and estado.get("flexionada") and angulo_rodilla <= POSTURA_INICIAL_KNEE_EXTENSION_MAX_GRADOS:
            estado["count"] += 1
            estado["flexionada"] = False
            estado["extendida"] = False
            _finalizar_repeticion_calidad(estado, angulo_rodilla, RANGO_MINIMO_KNEE_EXTENSION_GRADOS)

    direccion_sugerida = (
        _direccion_sugerida(estado.get("flexionada", False), estado.get("extendida", False), "subir", "bajar")
        if contar else None
    )

    return {
        "angulo_rodilla": round(angulo_rodilla, 1),
        "angulo_rodilla_izq": round(angulo_rodilla_izq, 1),
        "angulo_rodilla_der": round(angulo_rodilla_der, 1),
        "velocidad_angular": round(velocidad_angular, 1),
        "movimiento_brusco": movimiento_brusco,
        "rango_movimiento": round(estado.get("_ultimo_rango_movimiento", 0.0), 1),
        "repeticion_incompleta": estado.get("_ultima_repeticion_incompleta", False),
        "direccion_sugerida": direccion_sugerida,
        "count": estado["count"],
    }


def _crear_procesador_perfil(perfil):
    """Procesador de un ejercicio descrito por un `VP.Perfil` (ver app/vision_perfiles.py): mide el valor del perfil en cada cuadro y
    cuenta una repetición cuando va del reposo a la llegada y vuelve. Misma interfaz y mismas señales que los procesadores propios
    (calidad L2, `direccion_sugerida`, `count`), y la misma máquina de dos banderas (`flexionada` = reposo confirmado,
    `extendida` = llegada alcanzada) que `_procesar_knee_extension`, así que `EjercicioSession._reset_transiente` la reinicia igual.

    Es UNILATERAL por diseño (se sigue el lado que corresponde a `perfil.agregacion`) y no calcula asimetría ni errores de forma:
    ningún ejercicio de esta tabla los define todavía.

    Además de las repeticiones (`perfil.modo == "repeticion"`) hay tres modos en que `count` significa otra cosa (`perfil.cuenta`):
    segundos en una postura (`sostenida`), pasos o vueltas por cambios de lado del valor (`alternancia`) y minutos con pasos
    (`actividad`). En todos `count` solo sube y sobrevive a perder a la persona, igual que las repeticiones."""
    def procesar(frame, landmarks, width, height, estado, timestamp_ms, contar=True):
        valor, por_lado = VP.medir(perfil, landmarks, width, height)
        if valor is None:      # no se ve ningún lado: no hay nada que medir ni contar en este cuadro
            return {"angulo_principal": None, perfil.clave_info: None, "count": estado["count"], "direccion_sugerida": None,
                    "repeticion_incompleta": estado.get("_ultima_repeticion_incompleta", False), "movimiento_brusco": False}

        velocidad_angular = _actualizar_calidad(estado, valor, timestamp_ms)
        # El umbral de «brusco» es una velocidad angular: solo tiene sentido en repeticiones medidas en grados.
        movimiento_brusco = (perfil.modo == "repeticion" and perfil.unidad == "°"
                             and abs(velocidad_angular) > VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG)

        if perfil.modo != "repeticion":
            return _procesar_modo_continuo(perfil, frame, landmarks, width, height, estado, timestamp_ms, contar, valor)

        for a, b in perfil.segmentos():     # los segmentos del ejercicio, solo donde se ven los dos extremos
            if landmarks[a].visibility >= VISIBILIDAD_MINIMA and landmarks[b].visibility >= VISIBILIDAD_MINIMA:
                cv.line(frame, (int(landmarks[a].x * width), int(landmarks[a].y * height)),
                        (int(landmarks[b].x * width), int(landmarks[b].y * height)), (255, 0, 0), 5)

        if contar:
            if perfil.en_reposo(valor):
                estado["flexionada"] = True
            if estado.get("flexionada") and not estado.get("extendida") and perfil.en_llegada(valor):
                estado["extendida"] = True
            if estado.get("extendida") and estado.get("flexionada") and perfil.en_reposo(valor):
                estado["count"] += 1
                estado["flexionada"] = False
                estado["extendida"] = False
                _finalizar_repeticion_calidad(estado, valor, perfil.rango_minimo)

        direccion_sugerida = (
            _direccion_sugerida(estado.get("flexionada", False), estado.get("extendida", False), perfil.cue_llegada, perfil.cue_reposo)
            if contar else None
        )
        return {
            "angulo_principal": round(valor, 1),
            perfil.clave_info: round(valor, 1),
            "valor_lado_a": None if por_lado[0] is None else round(por_lado[0], 1),
            "valor_lado_b": None if por_lado[1] is None else round(por_lado[1], 1),
            "velocidad_angular": round(velocidad_angular, 1),
            "movimiento_brusco": movimiento_brusco,
            "rango_movimiento": round(estado.get("_ultimo_rango_movimiento", 0.0), 1),
            "repeticion_incompleta": estado.get("_ultima_repeticion_incompleta", False),
            "direccion_sugerida": direccion_sugerida,
            "calibrado": perfil.calibrado,
            "unidad_cuenta": perfil.cuenta,
            "count": estado["count"],
        }
    return procesar


def _dibujar_segmentos(perfil, frame, landmarks, width, height):
    for a, b in perfil.segmentos():     # los segmentos del ejercicio, solo donde se ven los dos extremos
        if landmarks[a].visibility >= VISIBILIDAD_MINIMA and landmarks[b].visibility >= VISIBILIDAD_MINIMA:
            cv.line(frame, (int(landmarks[a].x * width), int(landmarks[a].y * height)),
                    (int(landmarks[b].x * width), int(landmarks[b].y * height)), (255, 0, 0), 5)


def _procesar_modo_continuo(perfil, frame, landmarks, width, height, estado, timestamp_ms, contar, valor):
    """Modos `sostenida`, `alternancia` y `actividad` de un perfil (ver `_crear_procesador_perfil`).

    Estado propio (prefijo `_p_`): los acumulados (`_p_ms`, `_p_cambios`) sobreviven a un corte de seguimiento, como `count`; lo
    transitorio (`_p_sosteniendo`, `_p_lado`, `_p_t_prev`, `_p_t_cambio`) lo reinicia `EjercicioSession._reset_transiente`."""
    _dibujar_segmentos(perfil, frame, landmarks, width, height)
    direccion = None
    if contar:
        previo = estado.get("_p_t_prev")
        paso_ms = 0 if previo is None else min(max(timestamp_ms - previo, 0), VP.SALTO_MAXIMO_MS)
        estado["_p_t_prev"] = timestamp_ms
        if perfil.modo == "sostenida":
            if perfil.en_llegada(valor):
                estado["_p_sosteniendo"] = True
            elif perfil.en_reposo(valor):
                estado["_p_sosteniendo"] = False
            if estado.get("_p_sosteniendo"):
                estado["_p_ms"] = estado.get("_p_ms", 0) + paso_ms
            estado["count"] = max(estado["count"], int(estado.get("_p_ms", 0) // 1000) // perfil.por_cuenta)
            direccion = perfil.cue_reposo if estado.get("_p_sosteniendo") else perfil.cue_llegada
        else:
            lado = perfil.lado_de(valor)
            if lado is not None and lado != estado.get("_p_lado"):
                # Partiendo quieto (armado «reposo») el primer paso ya cuenta; si no se sabe desde dónde partió, el primer lado
                # visto solo fija la referencia.
                if estado.get("_p_lado") is not None or perfil.armado == "reposo":
                    estado["_p_cambios"] = estado.get("_p_cambios", 0) + 1
                    estado["_p_t_cambio"] = timestamp_ms
                estado["_p_lado"] = lado
            if perfil.modo == "alternancia":
                estado["count"] = max(estado["count"], estado.get("_p_cambios", 0) // perfil.por_cuenta)
            else:   # actividad: tiempo con pasos recientes
                ultimo = estado.get("_p_t_cambio")
                if ultimo is not None and timestamp_ms - ultimo <= VP.VENTANA_ACTIVIDAD_MS:
                    estado["_p_ms"] = estado.get("_p_ms", 0) + paso_ms
                estado["count"] = max(estado["count"], int(estado.get("_p_ms", 0) // 1000) // perfil.por_cuenta)
    return {
        "angulo_principal": round(valor, 1),
        perfil.clave_info: round(valor, 1),
        "valor_lado_a": None, "valor_lado_b": None,
        "velocidad_angular": 0.0,
        "movimiento_brusco": False,
        "rango_movimiento": 0.0,
        "repeticion_incompleta": False,
        "direccion_sugerida": direccion,
        "calibrado": perfil.calibrado,
        "unidad_cuenta": perfil.cuenta,
        "segundos_medidos": round(estado.get("_p_ms", 0) / 1000.0, 1),
        "sosteniendo": bool(estado.get("_p_sosteniendo")),
        "count": estado["count"],
    }


_PROCESADORES = {
    "squat": _procesar_squat,
    "pushup": _procesar_pushup,
    "sit_to_stand": _procesar_sit_to_stand,
    "knee_extension": _procesar_knee_extension,
    "dibujar_articulaciones": _procesar_dibujar_articulaciones,
    **{_p.clave: _crear_procesador_perfil(_p) for _p in VP.PERFILES.values()},
}


class EjercicioSession:
    """Mantiene el estado de una evaluación de ejercicio (landmarker de
    mediapipe, contador de repeticiones, timestamp) entre llamadas
    sucesivas a `procesar()`, una instancia por cliente conectado por
    WebSocket (ver app/socket_events.py)."""

    def __init__(self, tipo_ejercicio: str, usar_filtro: bool = True,
                 incluir_landmarks: bool = False):
        if tipo_ejercicio not in EJERCICIOS_VALIDOS:
            raise ValueError(f"Ejercicio no soportado: {tipo_ejercicio}")
        self.tipo = tipo_ejercicio
        # MODO OVERLAY: cuando está activo, `procesar()` agrega al `info` dict
        # los landmarks normalizados para que el navegador dibuje el esqueleto
        # sobre el <video> local, y el backend deja de devolver el JPEG
        # anotado (ver app/socket_events.py). Por defecto False para no
        # cambiar el comportamiento de los scripts de ablación offline.
        self.incluir_landmarks = incluir_landmarks
        self.landmarker = _crear_landmarker()
        self._t0 = time.time()
        self.estado = {"up": False, "down": False, "count": 0}
        # APORTE DE CV: suavizado temporal OneEuro sobre los landmarks
        # (ver app/vision_filters.py). Se puede activar/desactivar en vivo
        # con set_filtro() — usado por el toggle de la UI para comparar
        # con/sin filtro (estudio de ablación).
        self.usar_filtro = usar_filtro
        self.smoother = LandmarkSmoother() if usar_filtro else None

        # APORTE DE CV (L5 + L6): máquina de estados de sesión. Solo aplica a
        # ejercicios que cuentan repeticiones; el modo de depuración
        # (dibujar_articulaciones) no valida postura ni gatea nada.
        self._cuenta_reps = tipo_ejercicio in ("squat", "pushup", "sit_to_stand", "knee_extension") or tipo_ejercicio in VP.PERFILES
        self.estado_sesion = ESTADO_SIN_PERSONA
        self._frames_postura_ok = 0        # frames seguidos en postura inicial válida (L6)
        self._frames_sin_persona = 0       # frames seguidos sin detectar a nadie (L5)
        self._ultimo_angulo_principal = None  # ángulo del frame anterior, para gatear el actual

    def set_filtro(self, activo: bool):
        self.usar_filtro = activo
        if activo and self.smoother is None:
            self.smoother = LandmarkSmoother()
        elif not activo:
            self.smoother = None

    # --- L5 + L6: máquina de estados de sesión --------------------------

    def _reset_transiente(self):
        """Reinicia el estado que NO debe sobrevivir a un corte de
        seguimiento ni a una re-validación de postura: la máquina de fases
        de la repetición (up/down en sentadilla y flexión; sentado/de_pie
        en sit-to-stand; flexionada/extendida en extensión de rodilla — ver
        _procesar_sit_to_stand/_procesar_knee_extension), las ventanas de
        calidad (L2) y el filtro OneEuro (L1). El contador de repeticiones
        (count) se preserva a propósito."""
        self.estado["up"] = False
        self.estado["down"] = False
        self.estado["sentado"] = False
        self.estado["de_pie"] = False
        self.estado["flexionada"] = False
        self.estado["extendida"] = False
        for k in ("_calidad_min", "_calidad_max", "_calidad_tiempo_ms", "_calidad_angulo_prev"):
            self.estado[k] = None
        # Modos continuos de los perfiles (ver _procesar_modo_continuo): se olvida la postura o el paso a medias, no lo acumulado.
        self.estado["_p_sosteniendo"] = False
        for k in ("_p_lado", "_p_t_prev", "_p_t_cambio"):
            self.estado[k] = None
        if self.smoother is not None:
            self.smoother.reset()
        self._ultimo_angulo_principal = None

    def _postura_valida(self, landmarks, angulo):
        """L6: la postura inicial es válida si los landmarks clave del
        ejercicio son visibles (no ocluidos) y el ángulo principal está en
        el rango de 'postura de partida' (de pie / brazos extendidos)."""
        if angulo is None:
            return False
        if not _pares_visibles(landmarks, _LANDMARKS_REQUERIDOS[self.tipo]):
            return False
        return _POSTURA_VALIDA_FN[self.tipo](angulo)

    def _on_sin_persona(self):
        """L5: transición cuando no se detecta a nadie en el frame."""
        if self.estado_sesion in (ESTADO_CONTANDO, ESTADO_VALIDANDO_POSTURA):
            # Se estaba contando/validando y se perdió el target: se pausa,
            # se descarta la repetición a medias (reset transiente) y se
            # conserva el contador acumulado.
            self.estado_sesion = ESTADO_PERSONA_PERDIDA
            self._frames_sin_persona = 1
            self._frames_postura_ok = 0
            self._reset_transiente()
        elif self.estado_sesion == ESTADO_PERSONA_PERDIDA:
            self._frames_sin_persona += 1
            if self._frames_sin_persona > PERSONA_PERDIDA_FRAMES_GRACIA:
                self.estado_sesion = ESTADO_SIN_PERSONA
        # ESTADO_SIN_PERSONA: se mantiene

    def _avanzar_estado_sesion(self, landmarks, angulo):
        """Avanza la máquina de estados con el frame actual (ya hay persona
        detectada). El conteo del frame en curso ya se decidió antes de
        llamar al procesador; los cambios de estado acá arman/desarman el
        conteo a partir del frame siguiente (lag de 1 frame, imperceptible)."""
        self._frames_sin_persona = 0

        if self.estado_sesion in (ESTADO_SIN_PERSONA, ESTADO_PERSONA_PERDIDA):
            # La persona (re)aparece: hay que validar la postura desde cero
            # antes de (re)armar el conteo (L6).
            self.estado_sesion = ESTADO_VALIDANDO_POSTURA
            self._frames_postura_ok = 0
            self._reset_transiente()
            self._ultimo_angulo_principal = angulo
            return

        if self.estado_sesion == ESTADO_VALIDANDO_POSTURA:
            if self._postura_valida(landmarks, angulo):
                self._frames_postura_ok += 1
                if self._frames_postura_ok >= POSTURA_FRAMES_ESTABLES:
                    self.estado_sesion = ESTADO_CONTANDO
                    # ventanas de calidad limpias para la primera repetición
                    self._reset_transiente()
            else:
                self._frames_postura_ok = 0
            self._ultimo_angulo_principal = angulo
            return

        # ESTADO_CONTANDO: sigue contando
        self._ultimo_angulo_principal = angulo

    def procesar(self, frame_bgr, timestamp_ms=None):
        """Procesa un frame BGR y devuelve (frame_anotado, info_dict).
        info_dict siempre trae al menos {"count": int, "detectado": bool}.

        `timestamp_ms` opcional: si se omite (caso normal, streaming en vivo)
        se usa el reloj de pared. Se puede inyectar un timestamp derivado del
        video (frame / fps) para reprocesar un archivo de forma determinista
        y repetible — lo usa el harness de ablación del filtro (ver
        scripts/ablacion_filtro.py)."""
        height, width, _ = frame_bgr.shape
        if timestamp_ms is None:
            timestamp_ms = int((time.time() - self._t0) * 1000)
        poses = _detectar_personas(self.landmarker, frame_bgr, timestamp_ms)

        # Modo depuración (dibujar_articulaciones): sin conteo ni gating de
        # sesión, solo dibuja el esqueleto y el ángulo del codo.
        if not self._cuenta_reps:
            if not poses:
                return frame_bgr, {"count": 0, "detectado": False}
            landmarks = _seleccionar_persona(poses)
            if self.smoother is not None:
                landmarks = self.smoother.suavizar(landmarks, timestamp_ms)
            info = _PROCESADORES[self.tipo](frame_bgr, landmarks, width, height, self.estado, timestamp_ms)
            info["detectado"] = True
            if self.incluir_landmarks:
                info["landmarks"] = _serializar_landmarks(landmarks)
            return frame_bgr, info

        # --- Ejercicios con conteo: máquina de estados de sesión (L5 + L6) ---
        if not poses:
            self._on_sin_persona()
            return frame_bgr, {
                "count": self.estado["count"],
                "detectado": False,
                "estado_sesion": self.estado_sesion,
                "multiples_personas": False,
                "mensaje": _MENSAJES_UI[self.estado_sesion],
            }

        multiples = len(poses) > 1
        landmarks = _seleccionar_persona(poses)   # L5: la más cercana a la cámara
        if self.smoother is not None:
            landmarks = self.smoother.suavizar(landmarks, timestamp_ms)

        # El conteo solo se habilita si la sesión ya está armada (L6). En
        # cualquier otro estado el procesador dibuja y calcula ángulos, pero
        # no incrementa el contador.
        contar = self.estado_sesion == ESTADO_CONTANDO
        info = _PROCESADORES[self.tipo](
            frame_bgr, landmarks, width, height, self.estado, timestamp_ms, contar
        )

        # Se avanza la máquina de estados con el ángulo recién calculado.
        angulo = info.get(_ANGULO_PRINCIPAL_KEY[self.tipo])
        self._avanzar_estado_sesion(landmarks, angulo)

        # Aporte A: detección de errores de forma sobre los landmarks
        # suavizados. Se evalúa SOLO cuando la sesión está armada (contar):
        # la calidad de forma es sobre la ejecución del ejercicio; durante la
        # preparación (persona acomodándose) la métrica no tiene sentido y
        # daría falsas alarmas (verificado al calibrar sobre push1.mp4).
        errores_forma = _evaluar_errores_forma(self.tipo, landmarks, width, height) if contar else []

        # MEJORA VISUAL (frontend): el mensaje de estado, el aviso de
        # múltiples personas y las alertas de errores de forma se dejaron de
        # quemar en el frame con cv.putText; se muestran como HTML en el
        # navegador usando los campos que ya se agregan al `info` dict abajo.
        info["detectado"] = True
        info["estado_sesion"] = self.estado_sesion
        info["multiples_personas"] = multiples
        info["mensaje"] = _MENSAJES_UI[self.estado_sesion]
        info["errores_forma"] = errores_forma
        info["alerta_forma"] = any(e["alerta"] for e in errores_forma)
        if self.incluir_landmarks:
            info["landmarks"] = _serializar_landmarks(landmarks)
        return frame_bgr, info

    def cerrar(self):
        self.landmarker.close()
