# Adult-Trainer / GerontoApp-Modular
#
# ADAPTACIÓN (arquitectura): la cámara se captura en el navegador del
# cliente (getUserMedia), no dentro de este contenedor — por eso no hace
# falta pasar /dev/video* ni resolver el passthrough USB de Docker en
# Windows (soporte todavía inmaduro a mediados de 2026). El contenedor
# solo necesita red (puerto 5000) y CPU para correr Flask + MediaPipe.
#
# Se fija Python 3.12 explícitamente: evita la "guerra de wheels" que
# se dio al desarrollar en Python 3.14 (ver docs/registro_cambios.md),
# ya que mediapipe y el resto del stack tienen wheels maduros para 3.12
# en cualquier sistema operativo donde corra este contenedor.
FROM python:3.12-slim

WORKDIR /app

# libgl1/libglib2.0-0: dependencias nativas de opencv-python en modo
# headless (sin X11); no se necesita ningún servidor gráfico porque las
# imágenes solo se codifican a JPEG y se envían por WebSocket.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libgles2 \
        libegl1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# El modelo de MediaPipe no se versiona en git por su tamaño (~5.6MB);
# se descarga durante el build de la imagen (ver app/models/descargar_modelo.sh).
RUN chmod +x app/models/descargar_modelo.sh && app/models/descargar_modelo.sh

EXPOSE 5000

CMD ["python", "app.py"]
