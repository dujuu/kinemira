"""
Harness de ablación del filtro OneEuro (L1) — offline, determinista.

APORTE DE VISIÓN COMPUTACIONAL (verificación de L1): pasa un video fijo por
`EjercicioSession` dos veces, una con el filtro OneEuro activo y otra sin él,
usando timestamps derivados del propio video (frame / fps) para que ambas
corridas sean idénticas y comparables. Mide sobre el ángulo principal:

  - jitter (desviación estándar de la diferencia frame a frame del ángulo):
    el ruido de MediaPipe es alta frecuencia, así que el filtro debería
    bajar este número sin achatar el movimiento real.
  - conteo final de repeticiones: el jitter con umbrales duros produce
    falsos conteos; el filtro debería estabilizarlo.

Para aislar el efecto de L1, el conteo se fuerza (se saltea el gating de
postura/persona de L5+L6, que es ortogonal a este experimento). Los
resultados por frame se guardan en CSV para el informe.

Uso:
    venv/bin/python -m scripts.ablacion_filtro                 # todos los videos
    venv/bin/python -m scripts.ablacion_filtro --max-frames 60 # prueba rápida
"""
import argparse
import csv
import os
import statistics

import cv2 as cv

import app.functions as F

# Qué procesador aplica a cada video del repo (reps de una persona real).
VIDEOS = [
    ("app/static/videos/squat2.mp4", "squat"),
    ("app/static/videos/push1.mp4", "pushup"),
]

CAMPOS_CSV = [
    "frame", "timestamp_ms", "detectado", "estado_sesion",
    "angulo", "asimetria", "velocidad_angular", "rango_movimiento", "count",
]


def _clave_asimetria(tipo):
    return "asimetria_cadera" if tipo == "squat" else "asimetria_codo"


def correr(video_path, tipo, usar_filtro, max_frames=None, forzar_conteo=True):
    """Reprocesa el video y devuelve (filas, fps). Cada fila es un dict con
    las métricas de ese frame."""
    cap = cv.VideoCapture(video_path)
    if not cap.isOpened():
        raise FileNotFoundError(f"No se pudo abrir el video: {video_path}")
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0

    sesion = F.EjercicioSession(tipo, usar_filtro=usar_filtro)
    key_ang = F._ANGULO_PRINCIPAL_KEY[tipo]
    key_asim = _clave_asimetria(tipo)

    filas = []
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if max_frames is not None and idx >= max_frames:
            break
        timestamp_ms = int(idx * 1000.0 / fps)
        # Aísla L1: se fuerza el estado CONTANDO para no depender del gating
        # de postura/persona (L5+L6), ortogonal a este experimento.
        if forzar_conteo:
            sesion.estado_sesion = F.ESTADO_CONTANDO
        _, info = sesion.procesar(frame, timestamp_ms=timestamp_ms)
        filas.append({
            "frame": idx,
            "timestamp_ms": timestamp_ms,
            "detectado": info.get("detectado", False),
            "estado_sesion": info.get("estado_sesion", ""),
            "angulo": info.get(key_ang),
            "asimetria": info.get(key_asim),
            "velocidad_angular": info.get("velocidad_angular"),
            "rango_movimiento": info.get("rango_movimiento"),
            "count": info.get("count", 0),
        })
        idx += 1

    cap.release()
    sesion.cerrar()
    return filas, fps


def resumen(filas):
    """Métricas agregadas sobre los frames con persona detectada."""
    angs = [f["angulo"] for f in filas if f["detectado"] and f["angulo"] is not None]
    difs = [abs(angs[i] - angs[i - 1]) for i in range(1, len(angs))]
    count_final = filas[-1]["count"] if filas else 0
    return {
        "frames": len(filas),
        "detectados": len(angs),
        "count_final": count_final,
        "std_angulo": statistics.pstdev(angs) if len(angs) > 1 else 0.0,
        "jitter_std_dif": statistics.pstdev(difs) if len(difs) > 1 else 0.0,
        "jitter_media_dif": statistics.fmean(difs) if difs else 0.0,
    }


def guardar_csv(filas, ruta):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS_CSV)
        w.writeheader()
        w.writerows(filas)


def main():
    parser = argparse.ArgumentParser(description="Ablación del filtro OneEuro (L1)")
    parser.add_argument("--max-frames", type=int, default=None,
                        help="limita la cantidad de frames (para pruebas rápidas)")
    parser.add_argument("--salida", default="docs/ablacion",
                        help="carpeta de salida de los CSV")
    args = parser.parse_args()

    for video_path, tipo in VIDEOS:
        nombre = os.path.splitext(os.path.basename(video_path))[0]
        print(f"\n=== {nombre} ({tipo}) ===")
        if not os.path.exists(video_path):
            print(f"  (saltado: no existe {video_path})")
            continue

        resultados = {}
        for usar_filtro in (False, True):
            etiqueta = "con_filtro" if usar_filtro else "sin_filtro"
            filas, fps = correr(video_path, tipo, usar_filtro, max_frames=args.max_frames)
            guardar_csv(filas, os.path.join(args.salida, f"{nombre}_{etiqueta}.csv"))
            resultados[usar_filtro] = resumen(filas)
            resultados[usar_filtro]["fps"] = fps

        s_off = resultados[False]
        s_on = resultados[True]
        print(f"  fps={s_off['fps']:.1f}  frames={s_off['frames']}  detectados={s_off['detectados']}")
        print(f"  {'métrica':<22}{'SIN filtro':>14}{'CON filtro':>14}{'Δ':>12}")
        for k, etiqueta in [
            ("jitter_std_dif", "jitter std(Δang)"),
            ("jitter_media_dif", "jitter media|Δang|"),
            ("std_angulo", "std ángulo"),
            ("count_final", "conteo reps"),
        ]:
            off, on = s_off[k], s_on[k]
            delta = on - off
            print(f"  {etiqueta:<22}{off:>14.3f}{on:>14.3f}{delta:>+12.3f}")

    print(f"\nCSV por frame guardados en: {args.salida}/")


if __name__ == "__main__":
    main()
