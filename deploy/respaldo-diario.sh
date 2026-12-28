#!/usr/bin/env bash
# Corre dentro del contenedor `respaldos`: un respaldo de la base al día en /respaldos (carpeta del servidor), con el mismo formato y la
# misma limpieza que respaldar.sh (borra los de más de 14 días, nunca los 10 más nuevos). Se repone con restaurar.sh.
set -uo pipefail
umask 077
while :; do
  if [ -z "$(find /respaldos -name '*.dump' -mmin -1200 -print -quit)" ]; then
    destino="/respaldos/$(date +%Y%m%d-%H%M%S).dump"
    if pg_dump -Fc > "$destino.parcial"; then
      chown "$(stat -c %u:%g /respaldos)" "$destino.parcial"      # que lo pueda leer quien administra el servidor
      mv "$destino.parcial" "$destino" && echo "Respaldo: $(basename "$destino")"
      ls -1t /respaldos/*.dump | tail -n +11 | while read -r viejo; do find "$viejo" -mtime +14 -delete; done
    else
      rm -f "$destino.parcial"; echo "ERROR: falló el respaldo; se reintenta en una hora" >&2
    fi
  fi
  sleep 3600
done
