"""Estima el costo de cada alternativa de transporte y si el conteo se mantiene (HT-27).

Sobre squat2.mp4 (8 sentadillas reales) reproduce cada variante como la recibiría el servidor y
cuenta con el motor SIN modificarlo:
  base        JPEG calidad 0.7 del cuadro completo a 640 (lo que hace hoy el navegador)
  calidad N   mismo cuadro con menos calidad JPEG
  reducido    cuadro de 480 de ancho (el servidor lo reescala a 640 antes de procesar)
  recorte     solo la región alrededor de la persona; el servidor la vuelve a poner en su lugar
              sobre un fondo negro de 640x480, así el motor ve las mismas coordenadas
  fps N       un cuadro de cada N (lo que pasa cuando la red no da más)
  video       VP8 / H.264 a distintos CRF: el bitrate sale del archivo codificado
Uso: python scripts/estimar_alternativas_caudal.py [video] [ejercicio]
"""

import os
import subprocess
import sys
import tempfile

import cv2 as cv
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import functions as F  # noqa: E402

RAIZ = os.path.join(os.path.dirname(__file__), "..")
VIDEO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "app", "static", "videos", "squat2.mp4")
TIPO = sys.argv[2] if len(sys.argv) > 2 else "squat"
ANCHO = 640


def cuadros(ruta):
    cap = cv.VideoCapture(ruta)
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        yield cv.resize(f, (ANCHO, round(f.shape[0] * ANCHO / f.shape[1]))), fps
    cap.release()


def jpeg(frame, calidad):
    ok, b = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, calidad])
    return b if ok else None


def contar(generador):
    """Cuenta repeticiones con el motor real; ``generador`` da (cuadro_para_el_motor, bytes_enviados, t_ms)."""
    sesion = F.EjercicioSession(TIPO, incluir_landmarks=True)
    n_bytes = n = 0
    ultimo_t = 0
    for frame, enviados, t_ms in generador:
        _, info = sesion.procesar(frame, timestamp_ms=t_ms)
        n_bytes += enviados
        n += 1
        ultimo_t = t_ms
    cuenta = sesion.estado["count"]
    sesion.cerrar()
    segundos = max(ultimo_t / 1000, 1e-6)
    return cuenta, n_bytes / max(n, 1) / 1024, n_bytes * 8 / 1000 / segundos, n


def variante_jpeg(calidad, ancho=ANCHO, cada=1):
    for i, (f, fps) in enumerate(cuadros(VIDEO)):
        if i % cada:
            continue
        envio = f if ancho == ANCHO else cv.resize(f, (ancho, round(f.shape[0] * ancho / ANCHO)))
        b = jpeg(envio, calidad)
        recibido = cv.imdecode(b, cv.IMREAD_COLOR)
        if ancho != ANCHO:
            recibido = cv.resize(recibido, (ANCHO, f.shape[0]))
        yield recibido, len(b), int(i * 1000 / fps)


def variante_recorte(calidad, margen=0.25):
    """El cliente recorta alrededor de la persona del cuadro anterior (+margen) y manda recorte y
    posición; el servidor lo pega en un lienzo negro del tamaño original."""
    sesion_previa = F.EjercicioSession(TIPO, incluir_landmarks=True)
    caja = None
    for i, (f, fps) in enumerate(cuadros(VIDEO)):
        t_ms = int(i * 1000 / fps)
        if caja is None:
            envio, lienzo = f, f
            bytes_ = len(jpeg(f, calidad))
        else:
            x0, y0, x1, y1 = caja
            corte = f[y0:y1, x0:x1]
            b = jpeg(corte, calidad)
            bytes_ = len(b) + 8                     # + posición del recorte
            lienzo = np.zeros_like(f)
            lienzo[y0:y1, x0:x1] = cv.imdecode(b, cv.IMREAD_COLOR)
        _, info = sesion_previa.procesar(lienzo, timestamp_ms=t_ms)
        lm = info.get("landmarks")
        if lm:
            xs = [p[0] for p in lm if p[2] > 0.3]
            ys = [p[1] for p in lm if p[2] > 0.3]
            if xs:
                h, w = f.shape[:2]
                ax, ay = (max(xs) - min(xs)) * margen, (max(ys) - min(ys)) * margen
                caja = (max(int((min(xs) - ax) * w), 0), max(int((min(ys) - ay) * h), 0),
                        min(int((max(xs) + ax) * w), w), min(int((max(ys) + ay) * h), h))
        else:
            caja = None                              # persona perdida: vuelve a mandar el cuadro completo
        yield lienzo, bytes_, t_ms
    sesion_previa.cerrar()


def variante_video(codec, crf):
    """Codifica el video completo con ffmpeg: el bitrate real del flujo comprimido."""
    ext, args = {"vp8": ("webm", ["-c:v", "libvpx", "-b:v", "0", "-crf", str(crf), "-deadline", "realtime", "-cpu-used", "8"]),
                 "h264": ("mp4", ["-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-crf", str(crf)])}[codec]
    with tempfile.TemporaryDirectory() as d:
        salida = os.path.join(d, f"v.{ext}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", VIDEO, "-vf", f"scale={ANCHO}:-2", *args, "-an", salida], check=True)
        tam = os.path.getsize(salida)
        n = sum(1 for _ in cuadros(salida))
        for i, (f, fps) in enumerate(cuadros(salida)):
            yield f, tam / max(1, n), int(i * 1000 / fps)


def main():
    pruebas = [
        ("base (JPEG 0.7, 640)", lambda: variante_jpeg(70)),
        ("calidad 0.5", lambda: variante_jpeg(50)),
        ("calidad 0.3", lambda: variante_jpeg(30)),
        ("ancho 480", lambda: variante_jpeg(70, ancho=480)),
        ("ancho 320", lambda: variante_jpeg(70, ancho=320)),
        ("recorte a la persona (0.7)", lambda: variante_recorte(70)),
        ("recorte + calidad 0.5", lambda: variante_recorte(50)),
        ("1 de cada 2 cuadros", lambda: variante_jpeg(70, cada=2)),
        ("1 de cada 3 cuadros", lambda: variante_jpeg(70, cada=3)),
        ("1 de cada 5 cuadros", lambda: variante_jpeg(70, cada=5)),
        ("video VP8 crf 30", lambda: variante_video("vp8", 30)),
        ("video H.264 crf 28", lambda: variante_video("h264", 28)),
    ]
    print(f"{VIDEO.split(os.sep)[-1]} ({TIPO}); caudal calculado sobre el ritmo del propio video\n")
    print(f"{'variante':<30}{'cuenta':>7}{'KB/cuadro':>11}{'kbit/s':>9}{'cuadros':>9}")
    for nombre, hacer in pruebas:
        cuenta, kb, kbit, n = contar(hacer())
        print(f"{nombre:<30}{cuenta:>7}{kb:>11.1f}{kbit:>9.0f}{n:>9}", flush=True)


if __name__ == "__main__":
    main()
