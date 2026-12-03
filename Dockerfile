# Kinemira / GerontoApp-Modular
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
#
# REPRODUCIBILIDAD (2026-09-08): la imagen base se fija por digest y no solo
# por etiqueta. La etiqueta `3.12-slim` es móvil — Docker la reapunta a una
# imagen nueva en cada actualización de seguridad de Debian o de Python —, de
# modo que dos builds separados en el tiempo partían de bases distintas. El
# digest identifica un contenido exacto. Corresponde a Python 3.12.13, que es
# la versión sobre la que se verificó el sistema.
# ETAPA DE COMPILACION DEL FRONT (2026-11-02): Vue + Vite generan app/static/dist/sesion.js. Node solo existe en esta
# etapa: la imagen final sigue siendo Python y no lleva ni Node ni node_modules. Imagen fijada por digest (Node 22.23.4).
FROM node:22-slim@sha256:4b150b48b4116e2a22f2c39cc27025fbf4f153e2078fd3b14d159fdb5c7279da AS front
WORKDIR /front
COPY front/package.json front/package-lock.json ./
RUN npm ci --ignore-scripts
COPY front/ ./
RUN npm run build

FROM python:3.12-slim@sha256:423ed6ab25b1921a477529254bfeeabf5855151dc2c3141699a1bfc852199fbf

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

# Solo lo que se ejecuta: ni el código fuente del front, ni pruebas, ni archivos de despliegue.
COPY app.py ./
COPY app/ app/
# Lo compilado en la etapa anterior (la carpeta app/static/dist no se versiona).
COPY --from=front /app/static/dist app/static/dist

# El modelo de MediaPipe no se versiona en git por su tamaño (~5.6MB);
# se descarga durante el build de la imagen (ver app/models/descargar_modelo.sh).
RUN bash app/models/descargar_modelo.sh

# Sin privilegios: el código queda de root (solo lectura para el proceso) y la app corre como UID 10001.
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin kinemira
USER 10001

EXPOSE 5000

# gunicorn con hilos: un solo worker, porque las sesiones de camara viven en
# memoria del proceso (app/socket_events.py); los hilos dan la concurrencia y
# simple-websocket el transporte WebSocket.
ENV APP_HOST=0.0.0.0
CMD ["gunicorn", "--worker-class", "gthread", "--workers", "1", "--threads", "50", \
     "--bind", "0.0.0.0:5000", "app:app"]
