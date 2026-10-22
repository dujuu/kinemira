#!/usr/bin/env bash
# Descarga el modelo oficial de MediaPipe Tasks API (Pose Landmarker, variante
# "lite") usado por app/functions.py. No se versiona en git por su tamaño (~5.6MB).
#
# POLÍTICA DE REPRODUCIBILIDAD (2026-09-08): este script apuntaba antes a la
# ruta `/latest/` del repositorio de modelos de Google, es decir, cada build
# descargaba lo que estuviera publicado ese día. Un modelo distinto produce
# landmarks distintos, y los umbrales clínicos de app/functions.py (rango
# mínimo de movimiento, velocidad angular máxima, corte de asimetría,
# validación de postura inicial) están calibrados contra un modelo concreto:
# el detector podía cambiar solo, sin que nadie tocara una línea de código.
#
# Ahora se fija la versión explícita del modelo y se verifica su checksum. Si
# el archivo descargado no es el esperado, el build FALLA en vez de continuar
# en silencio con un detector distinto al validado.
set -euo pipefail
cd "$(dirname "$0")"

ARCHIVO="pose_landmarker_lite.task"

# Versión explícita del modelo (antes: "latest").
URL="https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task"

# Checksum del modelo con el que se calibraron los umbrales y se corrieron las
# mediciones de la etapa de Visión Computacional (verificado el 2026-09-08
# contra el que corre en la imagen del contenedor y en el entorno local).
SHA256_ESPERADO="59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"

curl -sL -o "$ARCHIVO" "$URL"

SHA256_OBTENIDO="$(sha256sum "$ARCHIVO" | cut -d' ' -f1)"

if [ "$SHA256_OBTENIDO" != "$SHA256_ESPERADO" ]; then
    echo "ERROR: el modelo descargado no es el validado." >&2
    echo "  esperado: $SHA256_ESPERADO" >&2
    echo "  obtenido: $SHA256_OBTENIDO" >&2
    echo "" >&2
    echo "Google publicó un modelo distinto en esa ruta. Antes de aceptarlo hay" >&2
    echo "que volver a validar el conteo de repeticiones y los umbrales de" >&2
    echo "calidad con la batería de pruebas del motor, y recién entonces" >&2
    echo "actualizar SHA256_ESPERADO en este script." >&2
    rm -f "$ARCHIVO"
    exit 1
fi

echo "Modelo verificado ($SHA256_OBTENIDO) en $(pwd)/$ARCHIVO"
