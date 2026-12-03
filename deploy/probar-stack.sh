#!/usr/bin/env bash
# Levanta el stack desde cero en un proyecto desechable y comprueba que sirve. Borra solo SUS volúmenes.
#   deploy/probar-stack.sh            comprueba y limpia
#   DEJAR=1 deploy/probar-stack.sh    lo deja arriba (muestra cómo apagarlo)
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
export ENV_FILE="$tmp/.env" PUERTO_PRUEBA=${PUERTO_PRUEBA:-55999}
deploy/generar-env.sh "$ENV_FILE" >/dev/null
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
