"""
Comparación por efectividad de métodos de suavizado temporal sobre la señal de
ángulo articular (complemento del estudio de ablación de L1).

Motivación (rúbrica del ramo): además de mostrar que el filtro OneEuro mejora el
tracking, se compara contra otras técnicas clásicas de suavizado 1D aplicadas a
la MISMA señal de ángulo cruda, para justificar con una tabla de efectividad por
qué se eligió OneEuro.

Métodos comparados sobre la señal de ángulo (grados) por frame:
  - Sin filtro (crudo)
  - Media móvil (ventana w)
  - Mediana móvil (ventana w)      -> robusta a outliers
  - EMA / pasa-bajos exponencial   -> alpha fijo
  - OneEuro (adaptativo)           -> el elegido

Métricas:
  - jitter std(Δang): desviación estándar de la diferencia frame a frame (ruido).
  - reducción de jitter respecto del crudo (%).
  - error de conteo: |conteo - ground truth| con la misma máquina de estados de
    histéresis usada en verificar_conteo.py.
  - lag (frames): retardo estimado por correlación cruzada respecto del crudo
    (penaliza el suavizado que "atrasa" el movimiento).

Los datos se leen de los CSV ya generados en docs/ablacion/ (no re-corre
MediaPipe): *_sin_filtro.csv provee el ángulo crudo + timestamps.

Uso:
    python -m scripts.comparar_metodos
"""
import csv
import math
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "ablacion")
DIR = os.path.abspath(DIR)

# ground truth verificado visualmente (ver docs/ablacion/resultados.md)
CASOS = {
    "squat2":  {"tipo": "squat",  "gt": 8, "up_th": 115, "down_th": 110},
    "push1":   {"tipo": "pushup", "gt": 4, "up_th": 150, "down_th": 90},
}


# ---------- carga ----------
def cargar(nombre, sufijo="sin_filtro"):
    frames, ts, angs = [], [], []
    with open(os.path.join(DIR, f"{nombre}_{sufijo}.csv")) as fh:
        for fila in csv.DictReader(fh):
            a = fila["angulo"]
            if a in ("", "None", None):
                continue
            frames.append(int(fila["frame"]))
            ts.append(float(fila["timestamp_ms"]))
            angs.append(float(a))
    return np.array(frames), np.array(ts), np.array(angs)


# ---------- métodos de suavizado ----------
def media_movil(x, w=5):
    k = np.ones(w) / w
    return np.convolve(x, k, mode="same")


def mediana_movil(x, w=5):
    r = w // 2
    out = np.empty_like(x)
    for i in range(len(x)):
        out[i] = np.median(x[max(0, i - r):i + r + 1])
    return out


def ema(x, alpha=0.35):
    out = np.empty_like(x)
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
    return out


def one_euro(x, ts, min_cutoff=1.0, beta=0.007, d_cutoff=1.0):
    def alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
    out = np.empty_like(x)
    out[0] = x[0]
    x_prev, dx_prev = x[0], 0.0
    for i in range(1, len(x)):
        dt = max((ts[i] - ts[i - 1]) / 1000.0, 1e-3)
        dx = (x[i] - x_prev) / dt
        a_d = alpha(d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * dx_prev
        cutoff = min_cutoff + beta * abs(dx_hat)
        a = alpha(cutoff, dt)
        x_hat = a * x[i] + (1 - a) * x_prev
        out[i] = x_hat
        x_prev, dx_prev = x_hat, dx_hat
    return out


# ---------- conteo (histéresis, igual que verificar_conteo.py) ----------
def contar(frames, angs, up_th, down_th):
    estado, valle, n = "up", np.inf, 0
    for a in angs:
        if estado == "up":
            if a <= down_th:
                estado, valle = "down", a
        else:
            valle = min(valle, a)
            if a >= up_th:
                n += 1
                estado, valle = "up", np.inf
    return n


# ---------- métricas ----------
def jitter_std(x):
    return float(np.std(np.diff(x)))


def lag_frames(x_raw, x_smooth, maxlag=12):
    """Retardo estimado por correlación cruzada (frames). >0 = el suavizado
    va atrasado respecto del crudo."""
    a = x_raw - x_raw.mean()
    b = x_smooth - x_smooth.mean()
    best_l, best_c = 0, -np.inf
    for l in range(0, maxlag + 1):
        if l == 0:
            c = np.dot(a, b)
        else:
            c = np.dot(a[:-l], b[l:])
        if c > best_c:
            best_c, best_l = c, l
    return best_l


def evaluar(nombre, cfg):
    frames, ts, crudo = cargar(nombre)
    # OneEuro aplicado a nivel de LANDMARKS (lo implementado): se lee del CSV
    # con_filtro, cuya columna de ángulo ya proviene de landmarks suavizados.
    _, _, oneeuro_landmarks = cargar(nombre, "con_filtro")
    metodos = {
        "Sin filtro (crudo)": crudo,
        "Media móvil (w=5)":  media_movil(crudo, 5),
        "Mediana (w=5)":      mediana_movil(crudo, 5),
        "EMA (α=0.35)":       ema(crudo, 0.35),
        "OneEuro sobre ángulo": one_euro(crudo, ts),
        "OneEuro sobre landmarks ★": oneeuro_landmarks,
    }
    j0 = jitter_std(crudo)
    filas = []
    for nom, sig in metodos.items():
        j = jitter_std(sig)
        red = 100.0 * (j0 - j) / j0
        cnt = contar(frames, sig, cfg["up_th"], cfg["down_th"])
        err = abs(cnt - cfg["gt"])
        if "crudo" in nom.lower():
            lag = 0
        else:
            n = min(len(crudo), len(sig))
            lag = lag_frames(crudo[:n], sig[:n])
        filas.append((nom, j, red, cnt, err, lag))
    return frames, metodos, filas


def imprimir_tabla(nombre, cfg, filas):
    print(f"\n=== {nombre} ({cfg['tipo']}, ground truth = {cfg['gt']} reps) ===")
    print(f"{'Método':<22}{'jitter':>9}{'red.%':>8}{'conteo':>8}{'err':>5}{'lag':>5}")
    for nom, j, red, cnt, err, lag in filas:
        print(f"{nom:<22}{j:>9.3f}{red:>7.1f}%{cnt:>8}{err:>5}{lag:>5}")


def figura(nombre, metodos, salida):
    """Zoom de una ventana para ver crudo vs métodos suavizados."""
    x = np.arange(len(metodos["Sin filtro (crudo)"]))
    a, b = 200, 320
    plt.figure(figsize=(9, 3.6))
    plt.plot(x[a:b], metodos["Sin filtro (crudo)"][a:b], color="#b9b0a0", lw=1.0, label="crudo")
    plt.plot(x[a:b], metodos["Media móvil (w=5)"][a:b], color="#8A6A16", lw=1.6, label="media móvil")
    plt.plot(x[a:b], metodos["EMA (α=0.35)"][a:b], color="#3D5A4C", lw=1.6, label="EMA")
    ol = metodos["OneEuro sobre landmarks ★"]
    plt.plot(x[a:b], ol[a:min(b, len(ol))], color="#A63B24", lw=2.2, label="OneEuro (landmarks)")
    plt.xlabel("frame"); plt.ylabel("ángulo (grados)")
    plt.title("Comparación de métodos de suavizado (ventana ampliada)")
    plt.legend(ncol=4, fontsize=8, loc="upper center")
    plt.grid(alpha=0.25); plt.tight_layout()
    plt.savefig(salida, dpi=130); plt.close()
    print(f"  figura -> {salida}")


def main():
    for nombre, cfg in CASOS.items():
        frames, metodos, filas = evaluar(nombre, cfg)
        imprimir_tabla(nombre, cfg, filas)
        figura(nombre, metodos, os.path.join(DIR, f"{nombre}_metodos.png"))


if __name__ == "__main__":
    main()
