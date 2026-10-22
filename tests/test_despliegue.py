"""HU-31: la configuracion de publicacion con certificado es coherente y la app se comporta bien detras del proxy.

No emite ningun certificado (eso requiere un dominio real: ver docs/despliegue.md); comprueba lo que si se puede comprobar aqui."""

import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer(*ruta):
    with open(os.path.join(RAIZ, *ruta), encoding="utf-8") as f:
        return f.read()


def test_el_proxy_apunta_al_servicio_de_la_app_y_solo_el_proxy_publica_puertos():
    caddy, compose = leer("deploy", "Caddyfile"), leer("deploy", "docker-compose.prod.yml")
    assert "{$DOMINIO}" in caddy and "reverse_proxy kinemira:5000" in caddy
    servicio_app = compose.split("  caddy:")[0]
    assert re.search(r"^  kinemira:", servicio_app, re.M) and "ports:" not in servicio_app          # la app no se publica
    assert '"80:80"' in compose and '"443:443"' in compose and "caddy_data:/data" in compose        # certificados persistentes


def test_detras_del_proxy_la_app_fuerza_https_sin_bucle_y_marca_las_cookies():
    codigo = """
import os, sys
sys.path.insert(0, %r)
from app import app
app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
c = app.test_client()
# El proxy avisa con X-Forwarded-Proto que el cliente llego por https: debe responder (sin redirigir otra vez).
r = c.get("/login", headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "kinemira.example.cl"})
print(r.status_code, "Strict-Transport-Security" in r.headers)
# Si llegara por http, lo manda a https.
r = c.get("/login", headers={"X-Forwarded-Proto": "http", "X-Forwarded-Host": "kinemira.example.cl"})
print(r.status_code, r.headers.get("Location", "").startswith("https://kinemira.example.cl"))
print(app.config["SESSION_COOKIE_SECURE"], app.config["REMEMBER_COOKIE_SECURE"])
""" % RAIZ
    entorno = {**os.environ, "FORZAR_HTTPS": "true", "PROXIES_CONFIABLES": "1", "URL_PUBLICA": "https://kinemira.example.cl"}
    r = subprocess.run([sys.executable, "-I", "-c", codigo], capture_output=True, text=True, env=entorno, timeout=60, cwd=RAIZ)
    assert r.returncode == 0, r.stderr[-1500:]
    ultimas = r.stdout.strip().splitlines()[-3:]
    assert ultimas == ["200 True", "302 True", "True True"], ultimas


def test_la_documentacion_de_despliegue_lista_lo_que_falta_hacer_con_el_dominio():
    doc = leer("docs", "despliegue.md")
    for clave in ("DOMINIO", "URL_PUBLICA", "FORZAR_HTTPS", "80", "443", "renueva", "SUPABASE_JWT_SECRET", "migrar-contrasenas", "[PENDIENTE"):
        assert clave in doc, clave
