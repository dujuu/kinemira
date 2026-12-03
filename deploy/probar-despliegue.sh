#!/usr/bin/env bash
# Ensaya desplegar.sh en un proyecto desechable: primer despliegue y los tres fallos que importan.
# Necesita la imagen kinemira:prueba (la construye si falta).
set -euo pipefail
cd "$(dirname "$0")/.."
repo=$PWD
tmp=$(mktemp -d)
export DEPLOY_PATH="$tmp/destino" PROYECTO=kinemira-despliegue IMAGEN=kinemira
mkdir -p "$DEPLOY_PATH"
deploy/generar-env.sh "$DEPLOY_PATH/.env" >/dev/null
sed -i 's/^PUERTO_HTTP=.*/PUERTO_HTTP=58080/; s/^PUERTO_HTTPS=.*/PUERTO_HTTPS=58443/; s|^URL_PUBLICA=.*|URL_PUBLICA=https://localhost:58443|' "$DEPLOY_PATH/.env"
limpiar() {
  [ -x "$DEPLOY_PATH/dc" ] && "$DEPLOY_PATH/dc" down -v >/dev/null 2>&1 || true
  docker rmi kinemira:rota kinemira:segunda >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap limpiar EXIT
falla() { echo "FALLA: $*" >&2; tail -30 "$tmp/log" >&2; exit 1; }
sana() { [ "$(curl -ks -o /dev/null -w '%{http_code}' https://localhost:58443/login)" = 200 ]; }
sql() { "$DEPLOY_PATH/dc" exec -T db psql -U postgres -d postgres -tA -c "$1"; }
id_app() { "$DEPLOY_PATH/dc" ps -q kinemira; }

docker image inspect kinemira:prueba >/dev/null 2>&1 || docker build -q -t kinemira:prueba . >/dev/null
deploy/desplegar.sh prueba >"$tmp/log" 2>&1 || falla "primer despliegue"
sana || falla "no responde tras el primer despliegue"
[ "$(cat "$DEPLOY_PATH/version-actual")" = prueba ] || falla "no anotó la versión"

docker tag kinemira:prueba kinemira:segunda
deploy/desplegar.sh segunda >"$tmp/log" 2>&1 || falla "segundo despliegue"
ls "$DEPLOY_PATH"/respaldos/*.dump >/dev/null 2>&1 || falla "no respaldó antes de actualizar"
[ "$(stat -c %a "$DEPLOY_PATH"/respaldos/*.dump | head -1)" = 600 ] || falla "el respaldo no quedó 600"

# restauración de un respaldo
sql "insert into \"Usuarios\" (username, password, rol, nombre_completo) values ('marca', 'scrypt:x', 'Administrador', 'Marca')" >/dev/null
total=$(sql 'select count(*) from "Ejercicios"')
bash deploy/respaldar.sh >"$tmp/log" 2>&1 || falla "respaldo"
volcado=$(ls -1t "$DEPLOY_PATH"/respaldos/*.dump | head -1)
sql "delete from \"Usuarios\" where username='marca'" >/dev/null
bash deploy/restaurar.sh "$volcado" >"$tmp/log" 2>&1 || falla "restauración"
[ "$(sql "select count(*) from \"Usuarios\" where username='marca'")" = 1 ] || falla "no recuperó el usuario"
[ "$(sql 'select count(*) from "Ejercicios"')" = "$total" ] || falla "duplicó o perdió el catálogo"
sana || falla "no responde tras restaurar"

# (1) .env incompleto
cp "$DEPLOY_PATH/.env" "$tmp/env.bueno"
antes=$(id_app)
sed -i '/^FLASK_SECRET_KEY=/d' "$DEPLOY_PATH/.env"
deploy/desplegar.sh prueba >"$tmp/log" 2>&1 && falla "(1) aceptó un .env incompleto"
grep -q FLASK_SECRET_KEY "$tmp/log" || falla "(1) no nombra la variable"
cp "$tmp/env.bueno" "$DEPLOY_PATH/.env"
[ "$(id_app)" = "$antes" ] || falla "(1) recreó contenedores"

# (2) imagen que no queda sana
printf 'FROM caddy:2.10-alpine\nCMD ["sleep","600"]\n' | docker build -q -t kinemira:rota - >/dev/null
ESPERA=60 deploy/desplegar.sh rota >"$tmp/log" 2>&1 && falla "(2) dio por buena una imagen rota"
sana || falla "(2) no volvió a la versión anterior"
[ "$(cat "$DEPLOY_PATH/version-actual")" = segunda ] || falla "(2) cambió la versión anotada"

# (3) migración con error
mkdir "$tmp/fuente" && git -C "$repo" ls-files -z docker-compose.yml deploy supabase/migrations | (cd "$repo" && xargs -0 -I{} cp --parents {} "$tmp/fuente/")
cp "$repo"/deploy/*.sh "$tmp/fuente/deploy/"
printf 'create table public.a_medias (id int);\nselect 1/0;\n' > "$tmp/fuente/supabase/migrations/99999999999999_mala.sql"
"$tmp/fuente/deploy/desplegar.sh" prueba >"$tmp/log" 2>&1 && falla "(3) siguió pese a la migración fallida"
sana || falla "(3) la versión anterior dejó de servir"
[ -z "$(sql "select to_regclass('public.a_medias')")" ] || falla "(3) quedó un cambio a medias"
[ ! -e "$DEPLOY_PATH/app/supabase/migrations/99999999999999_mala.sql" ] || falla "(3) no restauró los archivos anteriores"
echo "OK: despliegue, respaldo y vuelta atrás"
