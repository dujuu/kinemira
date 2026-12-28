#!/usr/bin/env bash
# Crea un .env de producción con secretos aleatorios. Nunca sobrescribe uno existente.
#   deploy/generar-env.sh /ruta/.env [dominio]
set -euo pipefail
destino=${1:?uso: generar-env.sh <destino> [dominio]}
dominio=${2:-localhost}
if [ -e "$destino" ]; then echo "ERROR: $destino ya existe; no se sobrescribe." >&2; exit 1; fi

b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
secreto() { openssl rand -hex 32; }
jwt_secreto=$(secreto)
llave() {   # JWT HS256 con el rol dado, válido 5 años
  local ahora cabecera cuerpo
  ahora=$(date +%s)
  cabecera=$(printf '{"alg":"HS256","typ":"JWT"}' | b64url)
  cuerpo=$(printf '{"role":"%s","iss":"kinemira","iat":%d,"exp":%d}' "$1" "$ahora" $((ahora + 157680000)) | b64url)
  printf '%s.%s.%s' "$cabecera" "$cuerpo" "$(printf '%s.%s' "$cabecera" "$cuerpo" | openssl dgst -sha256 -hmac "$jwt_secreto" -binary | b64url)"
}
umask 077
cat > "$destino" <<FIN
# Generado por deploy/generar-env.sh. NO subir al repositorio. Guardar una copia fuera del servidor.
POSTGRES_PASSWORD=$(secreto)
FLASK_SECRET_KEY=$(secreto)
SUPABASE_JWT_SECRET=$jwt_secreto
SUPABASE_ANON_KEY=$(llave anon)
SUPABASE_SERVICE_ROLE_KEY=$(llave service_role)

# Publicación (ver DEPLOYMENT.md)
DOMINIO=$dominio
URL_PUBLICA=https://$dominio
PROXY_SITIO=$dominio
PROXY_TLS=
PUERTO_HTTP=80
PUERTO_HTTPS=443
PROXIES_CONFIABLES=1
PROXY_REDES_CONFIABLES=127.0.0.1/32
FIN
echo "Creado $destino"
