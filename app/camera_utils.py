"""
Apertura de cámara portable entre sistemas operativos.

ADAPTACIÓN: el código original abría la cámara con
`cv.VideoCapture(0, cv.CAP_MSMF)`, forzando el backend Media Foundation de
Windows. Esto hacía que la aplicación no funcionara en ningún otro sistema
operativo (Linux, macOS). Aquí se elige el backend nativo según el SO
detectado, con reintento automático si ese backend específico no logra
abrir la cámara (por ejemplo, hardware o drivers distintos).
"""
import platform

import cv2 as cv


def open_camera(index: int = 0) -> cv.VideoCapture:
    """Abre la cámara `index` con el backend más apropiado para el SO actual.

    - Windows: CAP_DSHOW (DirectShow; más estable y rápido que MSMF en la
      mayoría de las webcams).
    - Linux: CAP_V4L2 (Video4Linux2, el backend estándar en distros como
      Manjaro, CachyOS, Ubuntu, etc.).
    - macOS: CAP_AVFOUNDATION.
    - Cualquier otro caso: backend automático de OpenCV (CAP_ANY).

    Si el backend específico no logra abrir el dispositivo, se reintenta
    con CAP_ANY antes de rendirse.
    """
    system = platform.system()
    backend = {
        "Windows": cv.CAP_DSHOW,
        "Linux": cv.CAP_V4L2,
        "Darwin": cv.CAP_AVFOUNDATION,
    }.get(system, cv.CAP_ANY)

    cap = cv.VideoCapture(index, backend)
    if not cap.isOpened():
        cap.release()
        cap = cv.VideoCapture(index, cv.CAP_ANY)
    return cap
