#!/usr/bin/env bash
# Instala o actualiza Kinemira completa en Docker (aplicación, base de datos, videos, HTTPS, respaldos). Guía: INSTALACION.md
#
#   sudo ./instalar.sh <dominio>                                   el certificado lo pide solo (dominio público, puertos 80 y 443)
#   sudo ./instalar.sh <dominio> --certificado cert.pem clave.pem  con el certificado que entrega la institución
#   sudo ./instalar.sh <dominio> --proxy <IP o red>                detrás de un proxy que ya pone el HTTPS
#   sudo ./instalar.sh <dominio o IP> --interno                    certificado propio: red interna o pruebas (el navegador avisa)
#   sudo ./instalar.sh                                             actualizar conservando la configuración
#
# Opciones: --carpeta /opt/kinemira   --puertos 80 443
# Se puede repetir sin riesgo: nunca borra datos ni cambia las claves ya creadas.
set -euo pipefail
cd "$(dirname "$0")"
error() { echo "ERROR: $*" >&2; exit 1; }

carpeta=/opt/kinemira dominio="" modo="" cert="" clave="" red="" http="" https=""
while [ $# -gt 0 ]; do
  case $1 in
    --certificado) modo=certificado; cert=${2:-}; clave=${3:-}; [ -f "$cert" ] && [ -f "$clave" ] || error "--certificado necesita dos archivos: certificado y clave"; shift 3 ;;
    --proxy) modo=proxy; red=${2:-}; [ -n "$red" ] || error "--proxy necesita la IP o red del proxy"; shift 2 ;;
    --interno) modo=interno; shift ;;
    --carpeta) carpeta=${2:?--carpeta necesita una ruta}; shift 2 ;;
    --puertos) http=${2:?--puertos necesita dos números}; https=${3:?--puertos necesita dos números}; shift 3 ;;
    -h|--help) sed -n '2,12p' "$0" | cut -c3-; exit 0 ;;
    -*) error "opción desconocida: $1 (ver --help)" ;;
    *) [ -z "$dominio" ] || error "sobra «$1»"; dominio=$1; shift ;;
  esac
done
[[ $carpeta == /* ]] || carpeta="$PWD/$carpeta"
[[ -z $dominio || $dominio =~ ^[A-Za-z0-9.-]+$ ]] || error "escribe solo el dominio, sin https:// ni barras"

echo "1/5 Revisando el equipo"
for programa in docker curl openssl flock; do command -v $programa >/dev/null || error "falta instalar «$programa»"; done
docker info >/dev/null 2>&1 || error "Docker no responde: ¿está iniciado? ¿ejecutaste con sudo?"
v=$(docker compose version --short 2>/dev/null | tr -d v) || true
[ -n "$v" ] && [ "$(printf '2.20\n%s\n' "$v" | sort -V | head -1)" = 2.20 ] || error "se necesita Docker Compose 2.20 o más nuevo (hay: ${v:-ninguno})"
mkdir -p "$carpeta" 2>/dev/null && [ -w "$carpeta" ] || error "no se puede escribir en $carpeta (usa sudo o --carpeta)"
env_file="$carpeta/.env"
[ -f "$env_file" ] || [ -n "$dominio" ] || error "la primera vez hay que decir el dominio: ./instalar.sh kinemira.ejemplo.cl"

leer() { [ ! -f "$env_file" ] || grep "^$1=" "$env_file" | tail -1 | cut -d= -f2- || true; }
proyecto=${PROYECTO:-kinemira}
# Volúmenes de antes sin su .env: con claves nuevas la base no abriría. Se avisa en vez de tocar datos que pueden ser reales.
if [ ! -f "$env_file" ] && docker volume inspect "${proyecto}_db_data" >/dev/null 2>&1; then
  error "ya hay una base de datos de una instalación anterior, pero falta $env_file con sus claves. Repón ese archivo desde tu copia y repite."
fi
# Los puertos deben estar libres, salvo que los use la propia Kinemira.
if [ -z "$(docker ps -q --filter "label=com.docker.compose.project=$proyecto" --filter label=com.docker.compose.service=proxy --filter status=running)" ]; then
  p1=${http:-$(leer PUERTO_HTTP)}; p2=${https:-$(leer PUERTO_HTTPS)}
  for p in "${p1:-80}" "${p2:-443}"; do
    if (exec 3<>"/dev/tcp/127.0.0.1/${p##*:}") 2>/dev/null; then error "el puerto ${p##*:} ya lo usa otro programa. Detenlo (sudo ss -ltnp | grep ':${p##*:} ' dice cuál) o elige otros con --puertos"; fi
  done
fi
if [ "$modo" = certificado ]; then
  openssl x509 -in "$cert" -noout 2>/dev/null || error "«$cert» no es un certificado en formato PEM (debe empezar con -----BEGIN CERTIFICATE-----). ¿Están en orden? Primero el certificado y después la clave"
  publica=$(openssl pkey -in "$clave" -passin pass: -pubout 2>/dev/null) || error "no se puede leer la clave «$clave»: debe estar en formato PEM y sin contraseña"
  [ "$(openssl x509 -in "$cert" -noout -pubkey)" = "$publica" ] || error "la clave no corresponde a ese certificado. Si el archivo trae varios, el del sitio debe ir primero"
  openssl x509 -in "$cert" -noout -checkend 0 >/dev/null || error "el certificado está vencido ($(openssl x509 -in "$cert" -noout -enddate | cut -d= -f2))"
  [ -z "$dominio" ] || openssl x509 -in "$cert" -noout -checkhost "$dominio" | grep -q 'does match' || error "el certificado no es para $dominio"
  [ "$(grep -c 'BEGIN CERTIFICATE' "$cert")" -gt 1 ] || echo "    AVISO: el archivo trae un solo certificado. Si faltan los intermedios, algunos teléfonos lo rechazarán (ver INSTALACION.md)"
fi

echo "2/5 Preparando la imagen"
export IMAGEN=${IMAGEN:-kinemira}
version=$(cat VERSION 2>/dev/null || git rev-parse --short HEAD 2>/dev/null || echo local)
if [ -f imagenes.tar.gz ]; then
  docker image inspect "$IMAGEN:$version" >/dev/null 2>&1 || { echo "    Cargando las imágenes incluidas (unos minutos)"; docker load -q -i imagenes.tar.gz >/dev/null; }
fi
docker image inspect "$IMAGEN:$version" >/dev/null 2>&1 || { echo "    Construyendo (necesita internet, entre 5 y 15 minutos)"; docker build -t "$IMAGEN:$version" .; }

echo "3/5 Configuración en $env_file"
[ -f "$env_file" ] || deploy/generar-env.sh "$env_file" "$dominio" >/dev/null
poner() {   # cambia o agrega una línea, sin interpretar el valor
  local tmp; tmp=$(mktemp "$carpeta/.env.XXXXXX")
  grep -v "^$1=" "$env_file" > "$tmp" || true
  printf '%s=%s\n' "$1" "$2" >> "$tmp"; chmod 600 "$tmp"; mv "$tmp" "$env_file"
}
[ -z "$http" ] || { poner PUERTO_HTTP "$http"; poner PUERTO_HTTPS "$https"; }
if [ -n "$dominio" ]; then
  poner DOMINIO "$dominio"
  # Una dirección IP o «localhost» no puede tener un certificado público.
  [ -n "$modo" ] || ! [[ $dominio =~ ^[0-9.]+$ || $dominio == localhost ]] || modo=interno
  sitio=$dominio tls="" confiables=127.0.0.1/32
  case $modo in
    certificado)
      mkdir -p "$carpeta/certificados"
      install -m 644 "$cert" "$carpeta/certificados/sitio.crt"; install -m 600 "$clave" "$carpeta/certificados/sitio.key"
      tls="tls /certificados/sitio.crt /certificados/sitio.key" ;;
    proxy) sitio=:80 confiables=$red ;;
    interno) tls="tls internal" ;;
  esac
  poner PROXY_SITIO "$sitio"; poner PROXY_TLS "$tls"; poner PROXY_REDES_CONFIABLES "$confiables"
elif [ -n "$modo" ]; then error "para cambiar el certificado o el proxy escribe también el dominio"
fi
puerto=$(leer PUERTO_HTTPS); puerto=${puerto##*:}
if [ "$puerto" = 443 ] || [ "$(leer PROXY_SITIO)" = :80 ]; then url="https://$(leer DOMINIO)"; else url="https://$(leer DOMINIO):$puerto"; fi
poner URL_PUBLICA "$url"

echo "4/5 Levantando los servicios (la primera vez tarda un par de minutos)"
export DEPLOY_PATH=$carpeta
registro="$carpeta/instalacion.log"
install -m 600 /dev/null "$registro"
if ! deploy/desplegar.sh "$version" > "$registro" 2>&1; then
  grep -E 'ERROR|error|denied|already' "$registro" | tail -15 >&2
  if [ ! -f "$carpeta/version-actual" ]; then
    echo "Corrige el problema y repite el mismo comando. Si vuelve a fallar en la base de datos (se cortó la primera instalación)" >&2
    echo "y todavía NO hay datos que conservar, se puede empezar de cero: ver «Empezar de cero» en INSTALACION.md" >&2
  fi
  error "la instalación no terminó. Detalle completo en $registro"
fi
# Un certificado reemplazado por otro con el mismo nombre no recrea el contenedor.
[ "$modo" != certificado ] || "$carpeta/dc" restart proxy >/dev/null 2>&1

echo "5/5 Primer administrador"
admins=$("$carpeta/dc" exec -T db psql -U postgres -d postgres -tA -c "select count(*) from \"Usuarios\" where rol = 'Administrador'")
if [ "$admins" = 0 ]; then
  DC="$carpeta/dc" deploy/crear-admin.sh admin
  echo "Anota la clave: no se vuelve a mostrar, y se pide cambiarla al entrar."
else echo "    Ya existe; no se cambia."; fi
echo
echo "Listo: $url"
echo "Estado: $carpeta/dc ps     Registros: $carpeta/dc logs --tail 100"
