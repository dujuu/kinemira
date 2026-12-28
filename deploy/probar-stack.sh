#!/usr/bin/env bash
# Levanta el stack desde cero en un proyecto desechable y comprueba que sirve. Borra solo SUS volúmenes.
#   deploy/probar-stack.sh            comprueba y limpia
#   DEJAR=1 deploy/probar-stack.sh    lo deja arriba (muestra cómo apagarlo)
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
export ENV_FILE="$tmp/.env" PUERTO_PRUEBA=${PUERTO_PRUEBA:-55999} VERSION=prueba RESPALDOS="$tmp/respaldos" CERTIFICADOS="$tmp/certificados"
mkdir -p "$RESPALDOS" "$CERTIFICADOS"
deploy/generar-env.sh "$ENV_FILE" >/dev/null
sed -i 's/^PUERTO_HTTP=.*/PUERTO_HTTP=58080/; s/^PUERTO_HTTPS=.*/PUERTO_HTTPS=58443/; s|^URL_PUBLICA=.*|URL_PUBLICA=https://localhost:58443|' "$ENV_FILE"
dc() { docker compose -p kinemira-prueba --env-file "$ENV_FILE" -f docker-compose.yml -f deploy/compose.prueba.yml "$@"; }
limpiar() {
  local rc=$?
  [ $rc -ne 0 ] && dc logs --tail 40 || true
  if [ -n "${DEJAR:-}" ]; then echo "Arriba. ENV_FILE=$ENV_FILE ; apagar: docker compose -p kinemira-prueba down -v";
  else dc down -v >/dev/null 2>&1 || true; rm -rf "$tmp"; fi
}
trap limpiar EXIT
falla() { echo "FALLA: $*" >&2; exit 1; }
sql() { dc exec -T db psql -U postgres -d postgres -tA -c "$1"; }
leer() { grep "^$1=" "$ENV_FILE" | cut -d= -f2-; }

dc up -d --wait pasarela
api="http://127.0.0.1:$PUERTO_PRUEBA/rest/v1"

[ "$(sql "select id from storage.buckets where id='grabaciones'")" = grabaciones ] || falla "(a) no existe el bucket grabaciones"
[ "$(sql 'select count(*) from "Usuarios"')" = 0 ] || falla "(b) hay usuarios: se aplicó el seed"
servicio=$(leer SUPABASE_SERVICE_ROLE_KEY) anon=$(leer SUPABASE_ANON_KEY)
codigo=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $servicio" "$api/Ejercicios?limit=1")
[ "$codigo" = 200 ] || falla "(c) service_role por la pasarela: $codigo"
codigo=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $anon" "$api/Pacientes?limit=1")
case $codigo in 401|403) ;; *) falla "(d) anon pudo consultar Pacientes: $codigo";; esac
dc run --rm migrate | grep -q 'Migraciones aplicadas: 0' || falla "(e) la segunda corrida volvió a migrar"
echo "OK: stack de datos"

# --- aplicación y proxy ---
dc up -d --build --wait proxy
web=https://localhost:58443
[ "$(dc exec -T kinemira id -u)" = 10001 ] || falla "la app no corre como UID 10001"
dc exec -T kinemira python -c "from app.functions import EjercicioSession; EjercicioSession('squat').cerrar()" || falla "el motor de visión no carga"
salida=$(DC="docker compose -p kinemira-prueba --env-file $ENV_FILE -f docker-compose.yml -f deploy/compose.prueba.yml" deploy/crear-admin.sh jefa)
clave=$(printf '%s\n' "$salida" | sed -n 's/^Clave temporal: //p')
j="$tmp/cookies"
csrf=$(curl -ksf -c "$j" -b "$j" "$web/login" | grep -o 'csrf[_-]token[^>]*' | grep -oE '[A-Za-z0-9._-]{40,}' | head -1)
[ -n "$csrf" ] || falla "no se pudo leer el token CSRF de /login"
codigo=$(curl -ks -c "$j" -b "$j" -o /dev/null -w '%{http_code}' -H "Referer: $web/login" --data-urlencode "csrf_token=$csrf" --data-urlencode nombreUsuario=jefa --data-urlencode "password=$clave" "$web/login")
[ "$codigo" = 302 ] || falla "inicio de sesión: $codigo"
curl -ks "$web/socket.io/?EIO=4&transport=polling" | grep -q '"sid"' || falla "socket.io por el proxy"
codigo=$(curl -ksI -o /dev/null -w '%{http_code}' http://localhost:58080/login)
case $codigo in 301|308) ;; *) falla "http no redirige a https: $codigo";; esac
head -c 4194304 /dev/zero > "$tmp/4mb"
codigo=$(curl -ks -o /dev/null -w '%{http_code}' --data-binary "@$tmp/4mb" "$web/login")
[ "$codigo" = 413 ] || falla "4 MB a /login: $codigo (se esperaba 413)"

# --- tareas diarias ---
dc up -d --wait tareas respaldos
for _ in $(seq 1 30); do ls "$RESPALDOS"/*.dump >/dev/null 2>&1 && break; sleep 2; done
ls "$RESPALDOS"/*.dump >/dev/null 2>&1 || falla "no se creó el respaldo diario"
for _ in $(seq 1 30); do dc logs tareas 2>&1 | grep -q "Borradas" && break; sleep 2; done
dc logs tareas 2>&1 | grep -q "Fallidas: 0" || falla "la purga diaria no terminó bien"
[ "$(stat -c %u "$(ls "$RESPALDOS"/*.dump | head -1)")" = "$(id -u)" ] || falla "el respaldo no quedó a nombre de quien instala"

# --- persistencia ---
objeto="http://127.0.0.1:$PUERTO_PRUEBA/storage/v1/object/grabaciones/prueba/video.webm"
printf 'video-de-prueba' > "$tmp/v.webm"
curl -sf -o /dev/null -H "Authorization: Bearer $servicio" -H "apikey: $servicio" -H 'Content-Type: video/webm' --data-binary "@$tmp/v.webm" "$objeto" || falla "subida al almacenamiento"
dc down >/dev/null
dc up -d --wait proxy pasarela
[ "$(sql "select count(*) from \"Usuarios\" where username='jefa'")" = 1 ] || falla "se perdió el usuario al reiniciar"
[ "$(curl -sf -H "Authorization: Bearer $servicio" -H "apikey: $servicio" "$objeto")" = video-de-prueba ] || falla "se perdió el video al reiniciar"
echo "OK: aplicación, proxy y persistencia"
