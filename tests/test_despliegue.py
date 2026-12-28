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


def servicios(compose):
    """{nombre: bloque} de la seccion services del compose, sin depender de una biblioteca de YAML."""
    cuerpo = re.search(r"^services:\n(.*?)(?=^\S)", compose, re.M | re.S).group(1)
    partes = re.split(r"^  (\w[\w-]*):\n", cuerpo, flags=re.M)
    return dict(zip(partes[1::2], partes[2::2]))


def test_el_proxy_apunta_al_servicio_de_la_app_y_solo_el_proxy_publica_puertos():
    caddy, compose = leer("deploy", "Caddyfile"), leer("docker-compose.yml")
    assert "{$PROXY_SITIO}" in caddy and "reverse_proxy kinemira:5000" in caddy
    todos = servicios(compose)
    assert {"kinemira", "proxy", "db"} <= set(todos)
    assert [n for n, bloque in todos.items() if re.search(r"^    ports:", bloque, re.M)] == ["proxy"]
    assert "caddy_data:/data" in todos["proxy"] and ":80" in todos["proxy"] and ":443" in todos["proxy"]


def test_la_imagen_no_corre_como_root_ni_se_lleva_los_env():
    usuarios = re.findall(r"^USER\s+(\S+)", leer("Dockerfile"), re.M)
    assert usuarios and usuarios[-1] not in ("root", "0")
    ignorados = leer(".dockerignore").splitlines()
    assert ".env" in ignorados and ".env.*" in ignorados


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


def test_el_compose_trae_las_tareas_diarias_y_su_propio_chequeo_de_respaldo():
    compose = leer("docker-compose.yml")
    assert "purgar-grabaciones" in compose and "/respaldo-diario.sh" in compose
    # Sin uno propio, heredaría el chequeo de la imagen de Postgres y nunca quedaría sano.
    assert "find /respaldos -name '*.dump'" in compose


def test_el_instalador_rechaza_lo_que_no_entiende_antes_de_tocar_nada(tmp_path):
    for argumentos in (["https://sitio.cl/"], ["sitio.cl", "--certificado", "no-existe.pem", "x"], ["sitio.cl", "--certificado", "x"], ["--inventada"], ["a.cl", "b.cl"]):
        r = subprocess.run(["bash", os.path.join(RAIZ, "instalar.sh"), "--carpeta", str(tmp_path / "k"), *argumentos], capture_output=True, text=True, timeout=20)
        assert r.returncode == 1 and "ERROR" in r.stderr, argumentos
    assert not (tmp_path / "k").exists()
