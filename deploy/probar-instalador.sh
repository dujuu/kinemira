#!/usr/bin/env bash
# Instala el paquete de deploy/empaquetar.sh en un Docker limpio y SIN red, como en un servidor recién preparado.
#   deploy/probar-instalador.sh paquete/kinemira-<versión>.tar
set -euo pipefail
paquete=$(realpath "${1:?uso: probar-instalador.sh <paquete.tar>}")
c=kinemira-servidor-prueba
trap 'docker rm -fv $c >/dev/null 2>&1 || true' EXIT
falla() { echo "FALLA: $*" >&2; exit 1; }
en() { docker exec -w /srv/kinemira "$c" bash -c "$1"; }
codigo() { en "curl -ks -o /dev/null -w '%{http_code}' $1"; }

docker run -d --privileged --name $c -v "$paquete:/paquete.tar:ro" docker:29-dind >/dev/null
docker exec $c apk add -q bash curl openssl flock coreutils
for red in $(docker inspect -f '{{range $n, $_ := .NetworkSettings.Networks}}{{$n}} {{end}}' $c); do docker network disconnect "$red" $c; done
for _ in $(seq 1 30); do docker exec $c docker info >/dev/null 2>&1 && break; sleep 1; done
docker exec $c sh -c 'mkdir -p /srv/kinemira && tar xf /paquete.tar -C /srv/kinemira --strip-components 1'

echo "--- primera instalación, sin dominio ni internet"
salida=$(en "./instalar.sh localhost --interno") || { echo "$salida"; en "tail -40 /opt/kinemira/instalacion.log"; falla "primera instalación"; }
printf '%s\n' "$salida" | sed 's/^Clave temporal: .*/Clave temporal: (oculta)/'
[ "$(codigo https://localhost/login)" = 200 ] || falla "/login no responde"

echo "--- actualización sin argumentos: conserva datos y claves"
antes=$(en "grep -E 'PASSWORD|SECRET|KEY' /opt/kinemira/.env | sha256sum")
en "./instalar.sh" | grep -q "Ya existe" || falla "la segunda pasada creó otro administrador"
[ "$antes" = "$(en "grep -E 'PASSWORD|SECRET|KEY' /opt/kinemira/.env | sha256sum")" ] || falla "cambió las claves"

echo "--- certificado entregado en archivos"
en "openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=kinemira.prueba.cl -addext subjectAltName=DNS:kinemira.prueba.cl -keyout /tmp/k.pem -out /tmp/c.pem 2>/dev/null
    ./instalar.sh kinemira.prueba.cl --certificado /tmp/c.pem /tmp/k.pem >/dev/null" || falla "instalación con certificado"
for _ in $(seq 1 15); do
  r=$(en "curl -s --cacert /tmp/c.pem --resolve kinemira.prueba.cl:443:127.0.0.1 -o /dev/null -w '%{http_code}' https://kinemira.prueba.cl/login" || true); [ "$r" = 200 ] && break; sleep 1
done
[ "$r" = 200 ] || falla "no sirve el certificado entregado ($r)"

echo "--- detrás de un proxy institucional"
en "./instalar.sh kinemira.prueba.cl --proxy private_ranges >/dev/null" || falla "instalación con proxy"
[ "$(codigo "-H 'X-Forwarded-Proto: https' http://127.0.0.1/login")" = 200 ] || falla "con proxy no responde"

echo "--- servicios"
en "/opt/kinemira/dc ps --format '{{.Service}} {{.Status}}'"
[ "$(en "ls /opt/kinemira/respaldos/*.dump | wc -l")" -ge 1 ] || falla "sin respaldos"
echo "OK: instalador"
