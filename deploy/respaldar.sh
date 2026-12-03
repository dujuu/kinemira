#!/usr/bin/env bash
# Respaldo de la base (formato de pg_dump -Fc) en $DEPLOY_PATH/respaldos. Borra solo los de más de 14 días, y nunca los 10 más nuevos.
# Los videos no se respaldan: se borran solos a los 14 días.
set -euo pipefail
: "${DEPLOY_PATH:?define DEPLOY_PATH}"
umask 077
mkdir -p "$DEPLOY_PATH/respaldos"
destino="$DEPLOY_PATH/respaldos/$(date +%Y%m%d-%H%M%S-%N).dump"
if ! "$DEPLOY_PATH/dc" exec -T db pg_dump -U postgres -h 127.0.0.1 -Fc postgres > "$destino.parcial"; then
  rm -f "$destino.parcial"; echo "ERROR: falló el respaldo" >&2; exit 1
fi
mv "$destino.parcial" "$destino"
ls -1t "$DEPLOY_PATH"/respaldos/*.dump | tail -n +11 | while read -r viejo; do
  find "$viejo" -mtime +14 -delete
done
echo "Respaldo: $destino"
