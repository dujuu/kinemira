#!/usr/bin/env bash
# Descarga el modelo oficial de MediaPipe Tasks API (Pose Landmarker, variante
# "lite") usado por app/functions.py. No se versiona en git por su tamaño (~5.6MB).
set -euo pipefail
cd "$(dirname "$0")"
curl -sL -o pose_landmarker_lite.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task
echo "Modelo descargado en $(pwd)/pose_landmarker_lite.task"
