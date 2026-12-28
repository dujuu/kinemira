#!/usr/bin/env bash
# Ensaya desplegar.sh en un proyecto desechable: primer despliegue y los tres fallos que importan.
# Necesita la imagen kinemira:prueba (la construye si falta).
set -euo pipefail
umask 077      # como en un servidor endurecido: los contenedores deben poder leer igual su configuración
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
grep -q 'Respaldo:' "$tmp/log" || falla "restaurar no respaldó lo actual antes de borrar"
( exec 8>"$DEPLOY_PATH/.candado"; flock 8; bash deploy/restaurar.sh "$volcado" >"$tmp/log" 2>&1 ) && falla "restauró con un despliegue en curso"

# retención: no se borran respaldos recientes por muchos que sean; sí los viejos que sobran
for i in $(seq -w 1 12); do touch "$DEPLOY_PATH/respaldos/20000101-0000$i.dump"; done
touch -d '40 days ago' "$DEPLOY_PATH/respaldos/19990101-000000.dump"
bash deploy/respaldar.sh >"$tmp/log" 2>&1 || falla "respaldo con retención"
[ -e "$DEPLOY_PATH/respaldos/20000101-000001.dump" ] || falla "borró un respaldo reciente"
[ ! -e "$DEPLOY_PATH/respaldos/19990101-000000.dump" ] || falla "no borró uno de hace 40 días"
rm -f "$DEPLOY_PATH"/respaldos/2000*.dump

# DOMINIO que no coincide con PROXY_SITIO: debe fallar antes de tocar nada
cp "$DEPLOY_PATH/.env" "$tmp/env.bueno"; antes=$(id_app)
sed -i '/^DOMINIO=/d' "$DEPLOY_PATH/.env"
deploy/desplegar.sh prueba >"$tmp/log" 2>&1 && falla "aceptó un .env sin DOMINIO"
grep -q DOMINIO "$tmp/log" || falla "no nombra DOMINIO"
cp "$tmp/env.bueno" "$DEPLOY_PATH/.env"
[ "$(id_app)" = "$antes" ] || falla "recreó contenedores por un .env sin DOMINIO"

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
grep -qE '^(kinemira|proxy)-1 +\|' "$tmp/log" && falla "(2) volcó logs de la app (datos personales) a la salida del CI"
[ "$(cat "$DEPLOY_PATH/version-actual")" = segunda ] || falla "(2) cambió la versión anotada"

# (3) migración con error
mkdir "$tmp/fuente" && git -C "$repo" ls-files -z docker-compose.yml deploy supabase/migrations | (cd "$repo" && xargs -0 -I{} cp --parents {} "$tmp/fuente/")
cp "$repo"/deploy/*.sh "$tmp/fuente/deploy/"
printf 'create table public.a_medias (id int);\nselect 1/0;\n' > "$tmp/fuente/supabase/migrations/99999999999999_mala.sql"
"$tmp/fuente/deploy/desplegar.sh" prueba >"$tmp/log" 2>&1 && falla "(3) siguió pese a la migración fallida"
sana || falla "(3) la versión anterior dejó de servir"
[ -z "$(sql "select to_regclass('public.a_medias')")" ] || falla "(3) quedó un cambio a medias"
[ ! -e "$DEPLOY_PATH/app/supabase/migrations/99999999999999_mala.sql" ] || falla "(3) no restauró los archivos anteriores"
# detrás de un túnel o proxy en el mismo equipo: puerto atado a 127.0.0.1
sed -i 's/^PROXY_SITIO=.*/PROXY_SITIO=:80/; s/^PUERTO_HTTP=.*/PUERTO_HTTP=127.0.0.1:58080/; s/^PROXY_REDES_CONFIABLES=.*/PROXY_REDES_CONFIABLES=private_ranges/' "$DEPLOY_PATH/.env"
deploy/desplegar.sh prueba >"$tmp/log" 2>&1 || falla "puerto atado a 127.0.0.1"
[ "$(curl -s -o /dev/null -w '%{http_code}' -H 'X-Forwarded-Proto: https' http://127.0.0.1:58080/login)" = 200 ] || falla "con X-Forwarded-Proto del proxy no responde 200"
echo "OK: despliegue, respaldo y vuelta atrás"
