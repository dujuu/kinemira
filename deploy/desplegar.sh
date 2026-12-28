#!/usr/bin/env bash
# Despliega la versión <version> con los archivos de esta copia del repositorio.
#   DEPLOY_PATH=/opt/kinemira deploy/desplegar.sh <version>
# DEPLOY_PATH contiene: .env (lo creas tú, nunca se sobrescribe), app/, anterior/, respaldos/, version-actual y dc.
# Variables opcionales: IMAGEN (repositorio de la imagen), PROYECTO (nombre de Compose), ESPERA (segundos).
# No es sin cortes: al recrear la app se interrumpen las sesiones de cámara en curso.
set -euo pipefail
version=${1:?uso: desplegar.sh <version>}
: "${DEPLOY_PATH:?define DEPLOY_PATH}"
IMAGEN=${IMAGEN:-ghcr.io/dujuu/kinemira}
PROYECTO=${PROYECTO:-kinemira}
ESPERA=${ESPERA:-240}
fuente=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$DEPLOY_PATH/respaldos" "$DEPLOY_PATH/certificados"      # si los creara Docker quedarían de root
chmod 700 "$DEPLOY_PATH/respaldos"
env_file="$DEPLOY_PATH/.env"
[ -f "$env_file" ] || { echo "ERROR: falta $env_file (ver DEPLOYMENT.md)" >&2; exit 1; }
leer() { grep "^$1=" "$env_file" | tail -1 | cut -d= -f2- || true; }

exec 9>"$DEPLOY_PATH/.candado"
flock -n 9 || { echo "ERROR: ya hay otro despliegue en curso" >&2; exit 1; }
anterior=$(cat "$DEPLOY_PATH/version-actual" 2>/dev/null || true)
# La comprobación final entra por DOMINIO: si no coincide con el sitio que sirve Caddy, se avisa antes de tocar nada.
sitio_env=$(leer PROXY_SITIO)
if [[ $sitio_env != :* && $(leer DOMINIO) != "$sitio_env" ]]; then
  echo "ERROR: en el .env, DOMINIO debe ser igual a PROXY_SITIO (o PROXY_SITIO=:80 si el HTTPS lo pone otro proxy)." >&2
  exit 1
fi

copiar() {   # solo lo que Compose necesita en el servidor
  rm -rf "$2"; mkdir -p "$2/supabase"
  cp "$1/docker-compose.yml" "$2/"
  cp -r "$1/deploy" "$2/deploy"
  cp -r "$1/supabase/migrations" "$2/supabase/migrations"
  # Los leen usuarios sin privilegios dentro de los contenedores; no traen secretos (el .env queda fuera).
  chmod -R u=rwX,go=rX "$2"
}

# El envoltorio `dc` deja a mano el compose de la versión en marcha (logs, ps, exec...).
escribir_dc() {
  cat > "$DEPLOY_PATH/dc" <<FIN
#!/usr/bin/env bash
export IMAGEN='$IMAGEN' VERSION='$1' ENV_FILE='$env_file'
export RESPALDOS='$DEPLOY_PATH/respaldos' CERTIFICADOS='$DEPLOY_PATH/certificados'
# Si cambia la configuración de un proxy, su etiqueta cambia y Compose lo recrea.
export HUELLA_PROXY=\$(sha256sum '$DEPLOY_PATH/app/deploy/Caddyfile' | cut -c1-16)
export HUELLA_PASARELA=\$(sha256sum '$DEPLOY_PATH/app/deploy/pasarela.Caddyfile' | cut -c1-16)
exec docker compose -p '$PROYECTO' --project-directory '$DEPLOY_PATH/app' -f '$DEPLOY_PATH/app/docker-compose.yml' --env-file '$env_file' "\$@"
FIN
  chmod 700 "$DEPLOY_PATH/dc"
}

responde() {
  local dominio http https sitio codigo
  sitio=$(leer PROXY_SITIO); http=$(leer PUERTO_HTTP); https=$(leer PUERTO_HTTPS); dominio=$(leer DOMINIO)
  http=${http##*:}; https=${https##*:}      # admiten la forma 127.0.0.1:8080
  for _ in $(seq 1 15); do
    if [[ $sitio == :* ]]; then
      codigo=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${http:-80}/login" || true)
      [[ $codigo =~ ^(200|301|302)$ ]] && return 0
    else
      codigo=$(curl -ks -o /dev/null -w '%{http_code}' --resolve "$dominio:${https:-443}:127.0.0.1" "https://$dominio:${https:-443}/login" || true)
      [ "$codigo" = 200 ] && return 0
    fi
    sleep 2
  done
  echo "ERROR: /login por el proxy respondió $codigo" >&2
  return 1
}

# 1. Validar ANTES de tocar nada
copiar "$fuente" "$DEPLOY_PATH/nueva"
IMAGEN=$IMAGEN VERSION=$version ENV_FILE=$env_file docker compose --project-directory "$DEPLOY_PATH/nueva" \
  -f "$DEPLOY_PATH/nueva/docker-compose.yml" --env-file "$env_file" config -q

# 2. Tener la imagen
docker image inspect "$IMAGEN:$version" >/dev/null 2>&1 || docker pull "$IMAGEN:$version"

# 3. Respaldar (si ya hay una base en marcha)
if [ -x "$DEPLOY_PATH/dc" ] && [ -n "$("$DEPLOY_PATH/dc" ps -q --status running db 2>/dev/null)" ]; then
  DEPLOY_PATH=$DEPLOY_PATH bash "$fuente/deploy/respaldar.sh"
fi

# 4. Cambiar los archivos, guardando los anteriores
rm -rf "$DEPLOY_PATH/anterior"
[ -d "$DEPLOY_PATH/app" ] && cp -r "$DEPLOY_PATH/app" "$DEPLOY_PATH/anterior"
rm -rf "$DEPLOY_PATH/app"; mv "$DEPLOY_PATH/nueva" "$DEPLOY_PATH/app"
escribir_dc "$version"

restaurar_archivos() {
  [ -d "$DEPLOY_PATH/anterior" ] || return 0
  rm -rf "$DEPLOY_PATH/app"; cp -r "$DEPLOY_PATH/anterior" "$DEPLOY_PATH/app"
  escribir_dc "$anterior"
}

# 5. Migrar. Si falla, la app anterior sigue sirviendo sin que se la haya tocado.
if ! "$DEPLOY_PATH/dc" run --rm migrate; then
  echo "ERROR: falló una migración; no se actualizó la aplicación." >&2
  restaurar_archivos
  exit 1
fi

# 6. Levantar y comprobar; si no queda sana, volver a la anterior
if "$DEPLOY_PATH/dc" up -d --no-build --remove-orphans --wait --wait-timeout "$ESPERA" && responde; then
  echo "$version" > "$DEPLOY_PATH/version-actual"
  echo "Desplegada la versión $version"
  exit 0
fi
echo "ERROR: la versión $version no quedó sana." >&2
# Los logs traen usuarios e IP: se quedan en el servidor, no van a la salida del CI.
( umask 077; "$DEPLOY_PATH/dc" logs --tail 200 kinemira proxy > "$DEPLOY_PATH/ultimo-fallo.log" 2>&1 ) || true
echo "Detalle en $DEPLOY_PATH/ultimo-fallo.log" >&2
if [ -n "$anterior" ]; then
  echo "Volviendo a $anterior (la base NO se revierte: ver DEPLOYMENT.md)." >&2
  restaurar_archivos
  "$DEPLOY_PATH/dc" up -d --no-build --remove-orphans --wait --wait-timeout "$ESPERA" && responde && echo "Restaurada $anterior" >&2
fi
exit 1
