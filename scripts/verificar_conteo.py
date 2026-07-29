"""
Verificación de ground truth del conteo de repeticiones (complemento de la
ablación de L1, ver scripts/ablacion_filtro.py y docs/ablacion/).

Para confirmar que la caída de conteo con el filtro (p. ej. 14 -> 4 en
push1.mp4) se debe a eliminar falsos positivos y no a perder repeticiones
reales, hace tres cosas sobre los CSV ya generados:

  1. Conteo robusto independiente sobre la señal suavizada, con barrido de
     umbrales, para ver si el número es estable (robusto) o depende del
     umbral elegido.
  2. Extrae los frames de los "fondos" de cada flexión detectada y arma un
     montaje, para poder CONTAR VISUALMENTE las repeticiones reales.
  3. Grafica el ángulo crudo vs filtrado en el tiempo (figura para el
     informe: muestra el jitter y su reducción).

Uso:
    venv/bin/python -m scripts.verificar_conteo --video app/static/videos/push1.mp4 --tipo pushup
"""
import argparse
import csv
import os

import cv2 as cv
import numpy as np
import matplotlib
matplotlib.use("Agg")  # sin display, guarda a archivo
import matplotlib.pyplot as plt


def cargar_csv(ruta):
    frames, angs = [], []
    with open(ruta) as fh:
        for fila in csv.DictReader(fh):
            frames.append(int(fila["frame"]))
            a = fila["angulo"]
            angs.append(float(a) if a not in ("", "None", None) else np.nan)
    return np.array(frames), np.array(angs, dtype=float)


def detectar_valles(frames, angs, up_th, down_th):
    """Máquina de estados con histéresis sobre la señal: cuenta un ciclo
    up->down->up y devuelve el frame del fondo (mínimo) de cada ciclo."""
    estado = "up"
    valle_idx, valle_val = None, np.inf
    valles = []
    for i, a in enumerate(angs):
        if np.isnan(a):
            continue
        if estado == "up":
            if a <= down_th:
                estado, valle_idx, valle_val = "down", frames[i], a
        else:
            if a < valle_val:
                valle_idx, valle_val = frames[i], a
            if a >= up_th:
                valles.append(int(valle_idx))
                estado = "up"
    return valles


def barrido_umbrales(frames, angs, up_th=150):
    print(f"  Conteo robusto (up_th={up_th}), barriendo down_th:")
    print(f"    {'down_th':>8}{'conteo':>10}")
    conteos = {}
    for down_th in (80, 85, 90, 95, 100):
        n = len(detectar_valles(frames, angs, up_th, down_th))
        conteos[down_th] = n
        print(f"    {down_th:>8}{n:>10}")
    return conteos


def montaje_valles(video_path, valles, salida, cols=5, alto=180):
    cap = cv.VideoCapture(video_path)
    imgs = []
    for idx in valles:
        cap.set(cv.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            continue
        h, w = frame.shape[:2]
        ancho = int(w * alto / h)
        img = cv.resize(frame, (ancho, alto))
        cv.putText(img, f"#{idx}", (6, 24), cv.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        imgs.append(img)
    cap.release()
    if not imgs:
        print("  (no se pudieron extraer frames para el montaje)")
        return
    ancho_col = max(i.shape[1] for i in imgs)
    filas = []
    for r in range(0, len(imgs), cols):
        fila_imgs = imgs[r:r + cols]
        fila_imgs = [cv.copyMakeBorder(i, 2, 2, 2, 2, cv.BORDER_CONSTANT, value=(0, 0, 0)) for i in fila_imgs]
        # padear a igual ancho
        fila_imgs = [cv.copyMakeBorder(i, 0, 0, 0, max(0, (ancho_col + 4) - i.shape[1]), cv.BORDER_CONSTANT, value=(0, 0, 0)) for i in fila_imgs]
        while len(fila_imgs) < cols:
            fila_imgs.append(np.zeros_like(fila_imgs[0]))
        filas.append(np.hstack(fila_imgs))
    montaje = np.vstack(filas)
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    cv.imwrite(salida, montaje)
    print(f"  Montaje de {len(imgs)} fondos de flexión -> {salida}")


def grafico(frames_off, angs_off, frames_on, angs_on, salida, ventana=None):
    if ventana:
        m_off = frames_off < ventana
        m_on = frames_on < ventana
        frames_off, angs_off = frames_off[m_off], angs_off[m_off]
        frames_on, angs_on = frames_on[m_on], angs_on[m_on]
    plt.figure(figsize=(12, 4))
    plt.plot(frames_off, angs_off, color="#c0392b", lw=0.8, alpha=0.7, label="crudo (sin filtro)")
    plt.plot(frames_on, angs_on, color="#2471a3", lw=1.4, label="filtrado (OneEuro)")
    plt.xlabel("frame")
    plt.ylabel("ángulo del codo (grados)")
    plt.title("Ángulo principal: crudo vs filtrado (jitter reducido por OneEuro)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    plt.savefig(salida, dpi=120)
    plt.close()
    print(f"  Gráfico crudo vs filtrado -> {salida}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", default="app/static/videos/push1.mp4")
    parser.add_argument("--tipo", default="pushup", choices=["squat", "pushup"])
    parser.add_argument("--dir", default="docs/ablacion")
    parser.add_argument("--ventana", type=int, default=300,
                        help="frames a mostrar en el gráfico (para que se vea el jitter)")
    args = parser.parse_args()

    nombre = os.path.splitext(os.path.basename(args.video))[0]
    csv_off = os.path.join(args.dir, f"{nombre}_sin_filtro.csv")
    csv_on = os.path.join(args.dir, f"{nombre}_con_filtro.csv")
    frames_off, angs_off = cargar_csv(csv_off)
    frames_on, angs_on = cargar_csv(csv_on)

    up_th = 150 if args.tipo == "pushup" else 115

    print(f"=== Verificación de conteo: {nombre} ({args.tipo}) ===")
    print(" SIN filtro (señal cruda):")
    barrido_umbrales(frames_off, angs_off, up_th)
    print(" CON filtro (señal suavizada):")
    conteos_on = barrido_umbrales(frames_on, angs_on, up_th)

    # fondos detectados con el umbral central, para el montaje visual
    down_central = 90 if args.tipo == "pushup" else 110
    valles = detectar_valles(frames_on, angs_on, up_th, down_central)
    print(f" Fondos detectados (down_th={down_central}) en frames: {valles}")
    montaje_valles(args.video, valles, os.path.join(args.dir, f"{nombre}_fondos.png"))
    grafico(frames_off, angs_off, frames_on, angs_on,
            os.path.join(args.dir, f"{nombre}_crudo_vs_filtrado.png"), ventana=args.ventana)


if __name__ == "__main__":
    main()
