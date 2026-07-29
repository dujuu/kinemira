"""
Comparación de métodos de detección/seguimiento del punto de interés
articular: técnicas clásicas de visión vs. estimación de pose profunda.

APORTE DE VISIÓN COMPUTACIONAL (complementa la ablación de L1, ver
scripts/ablacion_filtro.py): la rúbrica del curso pide aplicar técnicas
preliminares de visión (filtro, gradiente, magnitud, bordes, contornos) y
compararlas por efectividad. Este script implementa un pipeline clásico
completo:

    grises -> desenfoque gaussiano (filtro) -> gradiente de Sobel
    (magnitud) -> bordes de Canny -> contorno más grande (silueta de la
    persona) -> puntos de interés de Shi-Tomasi dentro de esa silueta,
    seguidos cuadro a cuadro con flujo óptico de Lucas-Kanade.

El punto clásico seguido es el más cercano al landmark articular de
interés en el primer cuadro (codo derecho en la flexión, cadera derecha en
la sentadilla), para que sea comparable con lo que ya mide la app:

  A. Contornos+LK:    Canny + contornos + Shi-Tomasi + Lucas-Kanade
  B. ORB + matching:  puntos clave ORB emparejados por descriptor entre
                       cuadros consecutivos (BFMatcher, distancia Hamming);
                       a diferencia de Lucas-Kanade, no asume desplazamiento
                       chico: reencuentra el punto por parecido del
                       descriptor, no por posición.
  C. MediaPipe crudo: BlazePose (aprendizaje profundo), sin filtro
  D. MediaPipe + L1:  BlazePose + filtro temporal OneEuro (aporte propio)

Métrica común: jitter en píxeles = desviación estándar del desplazamiento
cuadro a cuadro del punto (con la persona en movimiento real, no estática,
así que un jitter más bajo sin perder el movimiento real es lo deseable,
igual que en la ablación de L1). También se registra robustez (fracción de
cuadros donde el método logra seguir el punto) y costo (ms/cuadro), porque
la efectividad de un método de tracking no es solo precisión: un método
clásico puede ser más liviano pero menos robusto a oclusión que uno
profundo, y eso es justamente lo que esta tabla debe mostrar.

Uso:
    venv/bin/python -m scripts.comparacion_metodos_deteccion
    venv/bin/python -m scripts.comparacion_metodos_deteccion --max-frames 60
"""
import argparse
import csv
import os
import statistics
import time

import cv2 as cv
import numpy as np

import app.functions as F
from app.vision_filters import LandmarkSmoother

VIDEOS = [
    ("app/static/videos/squat2.mp4", "squat", 24),   # cadera derecha
    ("app/static/videos/push1.mp4", "pushup", 14),    # codo derecho
]

DIR_SALIDA = "docs/comparacion_metodos"

# Parámetros del pipeline clásico
GAUSS_KSIZE = (5, 5)
CANNY_LO, CANNY_HI = 60, 150
SHI_TOMASI_PARAMS = dict(maxCorners=50, qualityLevel=0.05, minDistance=7, blockSize=7)
LK_PARAMS = dict(
    winSize=(21, 21), maxLevel=3,
    criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 30, 0.01),
)
ORB_N_FEATURES = 500
ORB_RADIO_BUSQUEDA_PX = 60  # solo aceptar el match si cae cerca de donde estaba


def _pipeline_clasico_frame(frame_bgr):
    """Aplica filtro -> gradiente/magnitud -> bordes -> contornos sobre un
    cuadro. Devuelve (mascara_persona, contorno_mayor, imagenes_intermedias)
    para poder ilustrar cada paso en el paper/ppt."""
    gris = cv.cvtColor(frame_bgr, cv.COLOR_BGR2GRAY)
    borroso = cv.GaussianBlur(gris, GAUSS_KSIZE, 0)  # filtro

    sobel_x = cv.Sobel(borroso, cv.CV_64F, 1, 0, ksize=3)
    sobel_y = cv.Sobel(borroso, cv.CV_64F, 0, 1, ksize=3)
    magnitud = cv.magnitude(sobel_x, sobel_y)  # gradiente / magnitud
    magnitud_u8 = cv.normalize(magnitud, None, 0, 255, cv.NORM_MINMAX).astype("uint8")

    bordes = cv.Canny(borroso, CANNY_LO, CANNY_HI)  # bordes
    bordes = cv.dilate(bordes, np.ones((3, 3), np.uint8), iterations=1)

    contornos, _ = cv.findContours(bordes, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    contorno_mayor = max(contornos, key=cv.contourArea) if contornos else None

    return {
        "gris": gris,
        "borroso": borroso,
        "magnitud": magnitud_u8,
        "bordes": bordes,
        "contorno_mayor": contorno_mayor,
    }


def _punto_interes_inicial(frame_bgr, contorno, punto_referencia_px):
    """Detecta esquinas de Shi-Tomasi dentro de la silueta (bbox del
    contorno mayor) y devuelve la más cercana al punto de referencia (el
    landmark de MediaPipe en el primer cuadro), para arrancar el flujo
    óptico siguiendo el mismo punto articular que se compara."""
    gris = cv.cvtColor(frame_bgr, cv.COLOR_BGR2GRAY)
    mascara = np.zeros(gris.shape, dtype=np.uint8)
    if contorno is not None:
        cv.drawContours(mascara, [contorno], -1, 255, thickness=cv.FILLED)
    else:
        mascara[:] = 255

    esquinas = cv.goodFeaturesToTrack(gris, mask=mascara, **SHI_TOMASI_PARAMS)
    if esquinas is None or len(esquinas) == 0:
        return None

    rx, ry = punto_referencia_px
    esquinas = esquinas.reshape(-1, 2)
    dists = np.linalg.norm(esquinas - np.array([rx, ry]), axis=1)
    return esquinas[np.argmin(dists)].reshape(1, 2).astype(np.float32)


def _correr_clasico(video_path, landmark_idx, max_frames=None):
    """Método A: silueta por contornos + punto de interés por Shi-Tomasi,
    seguido con Lucas-Kanade. Se reinicializa el punto (nueva detección de
    esquinas dentro de la silueta) cada vez que el flujo óptico lo pierde,
    igual que L5 re-detecta cuando MediaPipe pierde a la persona."""
    cap = cv.VideoCapture(video_path)
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0

    landmarker = F._crear_landmarker()
    puntos = []  # (x, y) por cuadro, o None si no se pudo seguir
    tiempos_ms = []
    prev_gris = None
    p0 = None
    idx = 0

    while True:
        ok, frame = cap.read()
        if not ok or (max_frames is not None and idx >= max_frames):
            break
        t0 = time.perf_counter()
        gris = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)

        if p0 is None:
            # Necesita un punto de referencia para arrancar: usa el
            # landmark de MediaPipe en pixeles solo como semilla del primer
            # cuadro (o al reinicializar), igual que un operador humano
            # marcaría el punto la primera vez en un método clásico puro.
            timestamp_ms = int(idx * 1000.0 / fps)
            poses = F._detectar_personas(landmarker, frame, timestamp_ms)
            persona = F._seleccionar_persona(poses) if poses else None
            if persona is not None:
                h, w = frame.shape[:2]
                ref = (persona[landmark_idx].x * w, persona[landmark_idx].y * h)
                pasos = _pipeline_clasico_frame(frame)
                p0 = _punto_interes_inicial(frame, pasos["contorno_mayor"], ref)

        if p0 is not None and prev_gris is not None:
            p1, st, _ = cv.calcOpticalFlowPyrLK(prev_gris, gris, p0, None, **LK_PARAMS)
            if st is not None and st[0][0] == 1:
                p0 = p1
            else:
                p0 = None  # se perdió: se re-detecta el próximo cuadro

        tiempos_ms.append((time.perf_counter() - t0) * 1000.0)
        puntos.append(tuple(p0.ravel()) if p0 is not None else None)
        prev_gris = gris
        idx += 1

    cap.release()
    landmarker.close()
    return puntos, tiempos_ms, fps


GAUSS_KSIZE_MOVIMIENTO = (9, 9)
UMBRAL_DIFERENCIA_MOVIMIENTO = 70   # nivel de gris mínimo para considerar "cambió"
APERTURA_MASCARA_MOVIMIENTO = (7, 7)
DILATACION_MASCARA_MOVIMIENTO = (15, 15)


def _mascara_movimiento(gris_actual, gris_previo):
    """Máscara binaria de la región que se mueve entre dos cuadros: filtro
    gaussiano (reduce ruido) -> diferencia absoluta entre cuadros
    consecutivos (gradiente temporal) -> umbral -> apertura morfológica
    (elimina motas sueltas: el follaje del fondo "titila" por compresión de
    video y genera falsos positivos dispersos, muy distintos en tamaño al
    bloque compacto que deja la persona real) -> dilatación para cubrir el
    cuerpo completo, no solo su borde. El fondo real (árboles, subtítulo
    del video) queda mayormente fuera de la máscara aunque tenga mucha
    textura; la persona en movimiento queda dentro. Es la misma idea de
    "restringir la búsqueda a la silueta" del método de contornos, pero con
    una silueta que no depende de que el fondo sea liso ni estático."""
    a = cv.GaussianBlur(gris_actual, GAUSS_KSIZE_MOVIMIENTO, 0)
    b = cv.GaussianBlur(gris_previo, GAUSS_KSIZE_MOVIMIENTO, 0)
    diferencia = cv.absdiff(a, b)
    _, mascara = cv.threshold(diferencia, UMBRAL_DIFERENCIA_MOVIMIENTO, 255, cv.THRESH_BINARY)
    mascara = cv.morphologyEx(mascara, cv.MORPH_OPEN, np.ones(APERTURA_MASCARA_MOVIMIENTO, np.uint8))
    mascara = cv.dilate(mascara, np.ones(DILATACION_MASCARA_MOVIMIENTO, np.uint8), iterations=2)
    return mascara


def _correr_orb_matching(video_path, landmark_idx, max_frames=None):
    """Método B: se guarda el descriptor ORB del punto de interés y, en
    cada cuadro siguiente, se busca el keypoint más parecido por descriptor
    (distancia de Hamming) DENTRO de la máscara de movimiento (ver
    _mascara_movimiento), no en todo el cuadro. Sin esa máscara, ORB
    encuentra sus mejores esquinas en el fondo estático (más textura que la
    piel/ropa) y el matching converge ahí, no en la persona — es la falla
    que se veía en la primera versión de este experimento. A diferencia de
    Lucas-Kanade (que sigue una posición asumiendo desplazamiento chico
    entre cuadros), este método reencuentra el punto por parecido visual
    del descriptor, no por cercanía — la definición real de "matching"."""
    UMBRAL_DISTANCIA_HAMMING = 64  # ORB: distancia máxima posible es 256

    cap = cv.VideoCapture(video_path)
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0
    landmarker = F._crear_landmarker()
    orb = cv.ORB_create(nfeatures=ORB_N_FEATURES)
    matcher = cv.BFMatcher(cv.NORM_HAMMING)

    puntos = []
    tiempos_ms = []
    punto_actual = None
    descriptor_actual = None
    gris_previo = None
    idx = 0

    while True:
        ok, frame = cap.read()
        if not ok or (max_frames is not None and idx >= max_frames):
            break
        t0 = time.perf_counter()
        gris = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)

        mascara = _mascara_movimiento(gris, gris_previo) if gris_previo is not None else None
        kp, des = orb.detectAndCompute(gris, mascara)

        if descriptor_actual is None:
            # Semilla inicial: igual que el método de contornos, se ancla
            # al landmark de MediaPipe la primera vez (o al reinicializar),
            # y se guarda el descriptor del keypoint ORB más cercano.
            timestamp_ms = int(idx * 1000.0 / fps)
            poses = F._detectar_personas(landmarker, frame, timestamp_ms)
            persona = F._seleccionar_persona(poses) if poses else None
            if persona is not None and kp:
                h, w = frame.shape[:2]
                ref = np.array([persona[landmark_idx].x * w, persona[landmark_idx].y * h])
                dists = [np.linalg.norm(np.array(k.pt) - ref) for k in kp]
                i_min = int(np.argmin(dists))
                if dists[i_min] <= ORB_RADIO_BUSQUEDA_PX:
                    punto_actual = kp[i_min].pt
                    descriptor_actual = des[i_min:i_min + 1]
        elif des is not None and len(des) > 0:
            matches = matcher.match(descriptor_actual, des)
            mejor = min(matches, key=lambda m: m.distance) if matches else None
            if mejor is not None and mejor.distance <= UMBRAL_DISTANCIA_HAMMING:
                punto_actual = kp[mejor.trainIdx].pt
                descriptor_actual = des[mejor.trainIdx:mejor.trainIdx + 1]
            else:
                punto_actual, descriptor_actual = None, None  # se perdió

        tiempos_ms.append((time.perf_counter() - t0) * 1000.0)
        puntos.append(tuple(punto_actual) if punto_actual is not None else None)
        gris_previo = gris
        idx += 1

    cap.release()
    landmarker.close()
    return puntos, tiempos_ms, fps


def _correr_mediapipe(video_path, landmark_idx, usar_filtro, max_frames=None):
    """Método B/C: landmark de MediaPipe (crudo o con el filtro OneEuro de
    L1), en las mismas coordenadas de píxel que el método clásico."""
    cap = cv.VideoCapture(video_path)
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0
    landmarker = F._crear_landmarker()
    smoother = LandmarkSmoother() if usar_filtro else None

    puntos = []
    tiempos_ms = []
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok or (max_frames is not None and idx >= max_frames):
            break
        t0 = time.perf_counter()
        timestamp_ms = int(idx * 1000.0 / fps)
        poses = F._detectar_personas(landmarker, frame, timestamp_ms)
        persona = F._seleccionar_persona(poses) if poses else None
        punto = None
        if persona is not None:
            if smoother is not None:
                persona = smoother.suavizar(persona, timestamp_ms)
            h, w = frame.shape[:2]
            punto = (persona[landmark_idx].x * w, persona[landmark_idx].y * h)
        tiempos_ms.append((time.perf_counter() - t0) * 1000.0)
        puntos.append(punto)
        idx += 1

    cap.release()
    landmarker.close()
    return puntos, tiempos_ms, fps


def _guardar_matches_orb(video_path, out_path, indice_a=30, salto=8, n_matches=40):
    """Visualización clásica de 'matching': dos fotogramas reales del mismo
    video con líneas conectando los puntos ORB que el descriptor emparejó
    entre uno y otro (cv.drawMatches). Muestra literalmente cómo el método
    B (ORB + BFMatcher) 'une' puntos de un cuadro con el siguiente, incluso
    cuando la unión es errónea (línea que salta a otra zona de la imagen:
    la falla que explica su jitter alto en la tabla)."""
    cap = cv.VideoCapture(video_path)
    frames = {}
    idx = 0
    objetivo = {indice_a, indice_a + salto}
    while objetivo:
        ok, frame = cap.read()
        if not ok:
            break
        if idx in objetivo:
            frames[idx] = frame.copy()
            objetivo.discard(idx)
        idx += 1
    cap.release()
    if indice_a not in frames or (indice_a + salto) not in frames:
        return

    gris_a = cv.cvtColor(frames[indice_a], cv.COLOR_BGR2GRAY)
    gris_b = cv.cvtColor(frames[indice_a + salto], cv.COLOR_BGR2GRAY)

    # Máscara de movimiento entre ambos cuadros: restringe ORB a la región
    # donde algo cambió (la persona), descartando el fondo estático aunque
    # tenga más textura (árboles, subtítulo del video).
    mascara = _mascara_movimiento(gris_b, gris_a)

    orb = cv.ORB_create(nfeatures=ORB_N_FEATURES)
    kp_a, des_a = orb.detectAndCompute(gris_a, mascara)
    kp_b, des_b = orb.detectAndCompute(gris_b, mascara)

    matcher = cv.BFMatcher(cv.NORM_HAMMING, crossCheck=True)
    matches = matcher.match(des_a, des_b)
    matches = sorted(matches, key=lambda m: m.distance)[:n_matches]

    dibujo = cv.drawMatches(
        frames[indice_a], kp_a, frames[indice_a + salto], kp_b, matches, None,
        flags=cv.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS,
    )
    dibujo_rgb = cv.cvtColor(dibujo, cv.COLOR_BGR2RGB)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.imshow(dibujo_rgb)
    ax.set_title(
        f"ORB + BFMatcher: los {len(matches)} mejores matches entre el cuadro "
        f"{indice_a} y el {indice_a + salto} (líneas = correspondencia por descriptor)",
        fontsize=11,
    )
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _metricas(puntos, tiempos_ms):
    """jitter (std del desplazamiento cuadro a cuadro, en px), robustez
    (fracción de cuadros donde se siguió el punto) y costo (ms/cuadro)."""
    desplazamientos = []
    for a, b in zip(puntos, puntos[1:]):
        if a is not None and b is not None:
            desplazamientos.append(float(np.linalg.norm(np.array(b) - np.array(a))))
    detectados = sum(1 for p in puntos if p is not None)
    return {
        "jitter_px": round(statistics.pstdev(desplazamientos), 2) if len(desplazamientos) > 1 else None,
        "desplazamiento_medio_px": round(statistics.fmean(desplazamientos), 2) if desplazamientos else None,
        "robustez": round(detectados / len(puntos), 3) if puntos else 0.0,
        "ms_por_cuadro": round(statistics.fmean(tiempos_ms), 2) if tiempos_ms else None,
    }


def _guardar_figura_pipeline(video_path, out_path):
    """Guarda una figura con los pasos intermedios del pipeline clásico
    sobre un cuadro representativo, para ilustrar en el paper/ppt."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cap = cv.VideoCapture(video_path)
    for _ in range(30):
        ok, frame = cap.read()
    cap.release()
    if not ok:
        return

    pasos = _pipeline_clasico_frame(frame)
    frame_contorno = frame.copy()
    if pasos["contorno_mayor"] is not None:
        cv.drawContours(frame_contorno, [pasos["contorno_mayor"]], -1, (0, 255, 0), 2)

    imagenes = [
        (cv.cvtColor(frame, cv.COLOR_BGR2RGB), "Original"),
        (pasos["borroso"], "Filtro gaussiano"),
        (pasos["magnitud"], "Gradiente (magnitud Sobel)"),
        (pasos["bordes"], "Bordes (Canny)"),
        (cv.cvtColor(frame_contorno, cv.COLOR_BGR2RGB), "Contorno mayor (silueta)"),
    ]
    fig, axs = plt.subplots(1, len(imagenes), figsize=(4 * len(imagenes), 4))
    for ax, (img, titulo) in zip(axs, imagenes):
        cmap = "gray" if img.ndim == 2 else None
        ax.imshow(img, cmap=cmap)
        ax.set_title(titulo, fontsize=10)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


_COLOR_METODO = {
    "clasico": ((255, 0, 0), "Contornos + Shi-Tomasi + LK"),            # azul (BGR)
    "orb": ((0, 255, 255), "ORB + matching (BFMatcher)"),                # amarillo
    "crudo": ((0, 165, 255), "MediaPipe crudo"),                        # naranja
    "l1": ((0, 255, 0), "MediaPipe + OneEuro (L1)"),                    # verde
}


def _guardar_trayectoria(puntos_por_metodo, fps, out_path, titulo):
    """Grafica la coordenada y (vertical) del punto seguido cuadro a cuadro
    para los 3 métodos: la evidencia directa del jitter, no solo el número
    agregado. Un método ruidoso se ve como una línea dentada."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 4))
    for clave, puntos in puntos_por_metodo.items():
        color, etiqueta = _COLOR_METODO[clave]
        color_mpl = tuple(c / 255 for c in reversed(color))  # BGR->RGB 0-1
        xs = [i / fps for i, p in enumerate(puntos) if p is not None]
        ys = [p[1] for p in puntos if p is not None]
        ax.plot(xs, ys, label=etiqueta, color=color_mpl, linewidth=1.2)
    ax.set_xlabel("tiempo (s)")
    ax.set_ylabel("coordenada Y del punto seguido (px)")
    ax.set_title(f"Trayectoria del punto de interés — {titulo} (evidencia de jitter)")
    ax.invert_yaxis()  # y de imagen crece hacia abajo
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _guardar_seguimiento_frames(video_path, puntos_por_metodo, indices, out_path, titulo):
    """Dibuja, sobre fotogramas reales muestreados, el punto que cada
    método está siguiendo en ese instante. Evidencia visual directa:
    permite ver si el punto clásico se fue al fondo (falla de contorno) o
    si sigue la articulación real."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cap = cv.VideoCapture(video_path)
    frames = {}
    idx = 0
    objetivo = set(indices)
    while objetivo:
        ok, frame = cap.read()
        if not ok:
            break
        if idx in objetivo:
            frames[idx] = frame.copy()
            objetivo.discard(idx)
        idx += 1
    cap.release()

    fig, axs = plt.subplots(1, len(indices), figsize=(4.5 * len(indices), 4.5))
    if len(indices) == 1:
        axs = [axs]
    for ax, i in zip(axs, indices):
        frame = frames.get(i)
        if frame is None:
            continue
        dibujo = frame.copy()
        for clave, puntos in puntos_por_metodo.items():
            if i < len(puntos) and puntos[i] is not None:
                color, _ = _COLOR_METODO[clave]
                x, y = puntos[i]
                cv.circle(dibujo, (int(x), int(y)), 8, color, -1)
                cv.circle(dibujo, (int(x), int(y)), 9, (0, 0, 0), 2)
        ax.imshow(cv.cvtColor(dibujo, cv.COLOR_BGR2RGB))
        ax.set_title(f"cuadro {i}", fontsize=10)
        ax.axis("off")

    handles = [
        plt.Line2D([0], [0], marker="o", color="w",
                   markerfacecolor=tuple(c / 255 for c in reversed(color)),
                   markersize=10, label=etiqueta)
        for color, etiqueta in _COLOR_METODO.values()
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=9)
    fig.suptitle(f"Punto seguido por cada método — {titulo}", fontsize=12)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-frames", type=int, default=None)
    args = parser.parse_args()

    os.makedirs(DIR_SALIDA, exist_ok=True)
    filas_resumen = []

    for video_path, tipo, landmark_idx in VIDEOS:
        nombre = os.path.basename(video_path)
        print(f"\n=== {nombre} ({tipo}) ===")

        pts_clasico, t_clasico, fps = _correr_clasico(video_path, landmark_idx, args.max_frames)
        pts_orb, t_orb, _ = _correr_orb_matching(video_path, landmark_idx, args.max_frames)
        pts_crudo, t_crudo, _ = _correr_mediapipe(video_path, landmark_idx, usar_filtro=False, max_frames=args.max_frames)
        pts_l1, t_l1, _ = _correr_mediapipe(video_path, landmark_idx, usar_filtro=True, max_frames=args.max_frames)

        metodos = {
            "Contornos + Shi-Tomasi + Lucas-Kanade": _metricas(pts_clasico, t_clasico),
            "ORB + matching (BFMatcher)": _metricas(pts_orb, t_orb),
            "MediaPipe crudo (deep learning, sin filtro)": _metricas(pts_crudo, t_crudo),
            "MediaPipe + OneEuro (deep learning + L1)": _metricas(pts_l1, t_l1),
        }

        for metodo, m in metodos.items():
            print(f"  {metodo}: {m}")
            filas_resumen.append({"video": nombre, "metodo": metodo, **m})

        fig_path = os.path.join(DIR_SALIDA, f"pipeline_{tipo}.png")
        _guardar_figura_pipeline(video_path, fig_path)
        print(f"  Figura de pipeline guardada en {fig_path}")

        puntos_por_metodo = {"clasico": pts_clasico, "orb": pts_orb, "crudo": pts_crudo, "l1": pts_l1}

        trayectoria_path = os.path.join(DIR_SALIDA, f"trayectoria_{tipo}.png")
        _guardar_trayectoria(puntos_por_metodo, fps, trayectoria_path, tipo)
        print(f"  Trayectoria (evidencia de jitter) guardada en {trayectoria_path}")

        n_frames = len(pts_l1)
        indices_muestra = sorted(set(
            max(0, min(n_frames - 1, int(n_frames * frac)))
            for frac in (0.15, 0.4, 0.65, 0.9)
        ))
        seguimiento_path = os.path.join(DIR_SALIDA, f"seguimiento_{tipo}.png")
        _guardar_seguimiento_frames(video_path, puntos_por_metodo, indices_muestra, seguimiento_path, tipo)
        print(f"  Fotogramas con punto seguido guardados en {seguimiento_path}")

        matches_path = os.path.join(DIR_SALIDA, f"orb_matches_{tipo}.png")
        _guardar_matches_orb(video_path, matches_path)
        print(f"  Visualización de matches ORB guardada en {matches_path}")

    csv_path = os.path.join(DIR_SALIDA, "comparacion_metodos.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(filas_resumen[0].keys()))
        writer.writeheader()
        writer.writerows(filas_resumen)
    print(f"\nResumen guardado en {csv_path}")


if __name__ == "__main__":
    main()
