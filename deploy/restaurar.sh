#!/usr/bin/env bash
# Repone los DATOS de un respaldo de respaldar.sh sobre el esquema que está en marcha. Borra los datos actuales.
#   DEPLOY_PATH=/opt/kinemira deploy/restaurar.sh /opt/kinemira/respaldos/AAAAMMDD-HHMMSS.dump
# Todo ocurre en una transacción: si falla, la base queda como estaba. Los videos no están en el respaldo.
set -euo pipefail
: "${DEPLOY_PATH:?define DEPLOY_PATH}"
volcado=${1:?uso: restaurar.sh <archivo.dump>}
[ -f "$volcado" ] || { echo "ERROR: no existe $volcado" >&2; exit 1; }
dc="$DEPLOY_PATH/dc"
fuente=$(cd "$(dirname "$0")" && pwd)

exec 9>"$DEPLOY_PATH/.candado"
flock -n 9 || { echo "ERROR: hay un despliegue en curso; reintenta después" >&2; exit 1; }
# Antes de borrar nada, respaldo de lo actual (por si el archivo elegido no era el correcto).
# Se copia primero el volcado pedido: la limpieza de respaldos no debe llevárselo.
elegido=$(mktemp); cp "$volcado" "$elegido"
DEPLOY_PATH=$DEPLOY_PATH bash "$fuente/respaldar.sh"

"$dc" stop kinemira
trap 'rm -f "$elegido"; "$dc" start kinemira >/dev/null' EXIT
"$dc" exec -T db sh -c '
  set -eu
  export PGPASSWORD="$POSTGRES_PASSWORD"
  trabajo=$(mktemp -d); trap "rm -rf $trabajo" EXIT
  cat > "$trabajo/volcado"
  {
    echo "set session_replication_role = replica;"
    echo "do \$\$ declare t text; begin for t in select format(\$f\$%I.%I\$f\$, schemaname, tablename) from pg_tables where schemaname = \$s\$public\$s\$ loop execute \$q\$truncate \$q\$ || t || \$q\$ cascade\$q\$; end loop; end \$\$;"
    echo "truncate storage.objects cascade;"
    pg_restore --data-only -n public -f - "$trabajo/volcado"
    pg_restore --data-only -n storage -t objects -f - "$trabajo/volcado"
  } > "$trabajo/restauracion.sql"
  psql -h 127.0.0.1 -U supabase_admin -d postgres --no-psqlrc -q -v ON_ERROR_STOP=1 -1 -f "$trabajo/restauracion.sql" >/dev/null
' < "$elegido"
echo "Restaurado desde $volcado"
