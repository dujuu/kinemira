#!/usr/bin/env bash
# Crea un administrador con clave temporal (se le obliga a cambiarla al entrar). Para el primer arranque.
#   deploy/crear-admin.sh <usuario> ["Nombre completo"]
# Usa DC si está definido (otro proyecto o .env), p. ej. DC="docker compose --env-file /opt/kinemira/.env".
set -euo pipefail
cd "$(dirname "$0")/.."
usuario=${1:?uso: crear-admin.sh <usuario> [nombre completo]}
nombre=${2:-Administrador}
${DC:-docker compose} exec -T kinemira python - "$usuario" "$nombre" <<'PY'
import secrets, sys
from app.auth import hash_password
from app.repositories import get_repo

usuario, nombre = sys.argv[1], sys.argv[2]
clave = secrets.token_urlsafe(12)
get_repo().como_servicio().crear_usuario(usuario, hash_password(clave), "Administrador", nombre, debe_cambiar_password=True)
print(f"Usuario: {usuario}\nClave temporal: {clave}")
PY
