#!/bin/sh
# Aplica, en orden, las migraciones que falten. Cada archivo y su anotación van en una sola transacción.
# El seed (supabase/seed.sql) es solo de desarrollo y NO se aplica.
set -eu
q() { psql -v ON_ERROR_STOP=1 --no-psqlrc -q "$@"; }
q -c "create schema if not exists despliegue" \
  -c "create table if not exists despliegue.migraciones (nombre text primary key, aplicada_en timestamptz not null default now())"
n=0
for archivo in /migraciones/*.sql; do
  nombre=$(basename "$archivo")
  [ -n "$(q -tA -c "select 1 from despliegue.migraciones where nombre = '$nombre'")" ] && continue
  echo "Aplicando $nombre"
  q -1 -f "$archivo" -c "insert into despliegue.migraciones (nombre) values ('$nombre')"
  n=$((n + 1))
done
q -c "notify pgrst, 'reload schema'"
echo "Migraciones aplicadas: $n"
