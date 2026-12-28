#!/usr/bin/env bash
# Arma en paquete/ un único archivo con todo lo necesario para instalar SIN internet: scripts, migraciones e imágenes Docker.
#   deploy/empaquetar.sh        (usa el último commit; se niega si hay cambios sin guardar)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "ERROR: hay cambios sin guardar en git" >&2; exit 1; }
version=$(git rev-parse --short=7 HEAD)
nombre=kinemira-$version
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/$nombre" paquete
docker build --platform linux/amd64 -q -t "kinemira:$version" . >/dev/null
# Solo lo versionado: así no se cuela ningún .env ni respaldo.
git archive HEAD instalar.sh INSTALACION.md DEPLOYMENT.md docker-compose.yml deploy supabase/migrations | tar -x -C "$tmp/$nombre"
echo "$version" > "$tmp/$nombre/VERSION"
mapfile -t imagenes < <(sed -n 's/^    image: \([a-z][^"$ ]*\)$/\1/p' docker-compose.yml | sort -u)
for i in "${imagenes[@]}"; do docker image inspect "$i" >/dev/null 2>&1 || docker pull -q --platform linux/amd64 "$i" >/dev/null; done
docker save --platform linux/amd64 "kinemira:$version" "${imagenes[@]}" | gzip -1 > "$tmp/$nombre/imagenes.tar.gz"
tar -cf "paquete/$nombre.tar" -C "$tmp" "$nombre"
( cd paquete && sha256sum "$nombre.tar" > "$nombre.tar.sha256" )
ls -lh "paquete/$nombre.tar"; cat "paquete/$nombre.tar.sha256"
