"""Regresiones de seguridad de configuracion y de acceso a datos."""

import os
import re
import subprocess
import sys

import httpx
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLAS = ["Usuarios", "Pacientes", "Ejercicios", "Sesiones", "Rutinas", "Registros", "Limitaciones", "Auditoria", "RutinaEjercicios"]


def test_config_con_clave_en_codigo_no_existe():
    assert not os.path.exists(os.path.join(RAIZ, "config.py"))


def test_socketio_no_acepta_cualquier_origen():
    from app.extensions import socketio
    assert socketio.server.eio.cors_allowed_origins != "*"


def test_origenes_extra_se_leen_del_entorno(monkeypatch):
    from app.settings import Settings
    base = {"_env_file": None, "flask_secret_key": "x" * 40, "supabase_url": "http://x",
            "supabase_service_role_key": "k"}
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    assert Settings(**base).allowed_origins == []
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.cl, https://b.cl")
    assert Settings(**base).allowed_origins == ["https://a.cl", "https://b.cl"]


def test_punto_de_entrada_no_activa_depurador_por_defecto():
    codigo = f"""
import os, runpy, sys
from unittest import mock
sys.path.insert(0, {RAIZ!r})
os.environ.pop("FLASK_DEBUG", None)
import app as paquete
with mock.patch.object(paquete.socketio, "run") as run:
    runpy.run_path({os.path.join(RAIZ, "app.py")!r}, run_name="__main__")
    kw = run.call_args.kwargs
    print(kw["host"], kw["debug"], kw["allow_unsafe_werkzeug"])
"""
    salida = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, text=True, cwd=RAIZ, check=False
    )
    assert salida.stdout.split()[-3:] == ["127.0.0.1", "False", "False"], salida.stderr[-500:]


def _supabase_local():
    url, anon = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_ANON_KEY")
    if not (url and anon):
        return None
    try:
        httpx.get(f"{url}/rest/v1/", headers={"apikey": anon}, timeout=2)
    except httpx.HTTPError:
        return None
    return url, anon


@pytest.mark.parametrize("tabla", TABLAS)
def test_anon_key_no_lee_ni_escribe_datos(tabla):
    """Integracion: requiere `supabase start` y SUPABASE_ANON_KEY en el entorno."""
    base = _supabase_local()
    if base is None:
        pytest.skip("Supabase local no disponible (definir SUPABASE_ANON_KEY)")
    url, anon = base
    cab = {"apikey": anon, "Authorization": f"Bearer {anon}", "Content-Type": "application/json"}
    lectura = httpx.get(f"{url}/rest/v1/{tabla}?select=*&limit=1", headers=cab)
    escritura = httpx.post(f"{url}/rest/v1/{tabla}", headers=cab, json={})
    assert lectura.status_code in (401, 403), lectura.text
    assert escritura.status_code in (401, 403), escritura.text


# ----------------------------------------------------------------- Limiter
def _intentar(client, usuario="kinea", clave="mala-clave1", **cab):
    return client.post("/login", data={"nombreUsuario": usuario, "password": clave}, **cab)


def test_login_se_bloquea_tras_demasiados_intentos_por_ip(con_limite, client):
    codigos = [_intentar(client).status_code for _ in range(7)]
    assert codigos[:5] == [200] * 5
    assert codigos[5] == 429


def test_login_bloqueado_incluso_con_la_clave_correcta(con_limite, client):
    for _ in range(6):
        _intentar(client)
    assert _intentar(client, clave="kinea12345").status_code == 429


def test_bloqueo_responde_con_retry_after_y_pagina_en_espanol(con_limite, client):
    for _ in range(5):
        _intentar(client)
    r = _intentar(client)
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0
    assert "Demasiados intentos" in r.get_data(as_text=True)


def test_limite_por_usuario_frena_ataque_desde_varias_ips(con_limite, client):
    for i in range(20):
        r = _intentar(client, environ_overrides={"REMOTE_ADDR": f"10.0.{i // 250}.{i % 250 + 1}"})
        assert r.status_code == 200
    r = _intentar(client, environ_overrides={"REMOTE_ADDR": "10.9.9.9"})
    assert r.status_code == 429


def test_usuarios_distintos_no_se_bloquean_entre_si(con_limite, client):
    for _ in range(5):
        _intentar(client, "kinea")
    assert _intentar(client, "kineb", environ_overrides={"REMOTE_ADDR": "10.1.1.1"}).status_code == 200


def test_archivos_estaticos_no_cuentan_para_el_limite(con_limite, client):
    for _ in range(5):
        _intentar(client)
    assert client.get("/static/css/tokens.css").status_code == 200


# ---------------------------------------------------------------- Talisman
def test_cabeceras_de_seguridad_en_el_login(client):
    r = client.get("/login")
    h = r.headers
    assert h["X-Frame-Options"] == "DENY"
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=(self)" in h["Permissions-Policy"]
    assert "microphone=()" in h["Permissions-Policy"]
    assert "Strict-Transport-Security" not in h  # solo con FORZAR_HTTPS


def test_csp_restringe_scripts_y_prohibe_embeber(client):
    csp = client.get("/login").headers["Content-Security-Policy"]
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "base-uri 'self'" in csp
    script = next(d for d in csp.split(";") if d.strip().startswith("script-src"))
    assert "'unsafe-inline'" not in script and "'unsafe-eval'" not in script
    assert "'nonce-" in script


def test_la_pagina_de_la_camara_ya_no_tiene_scripts_en_linea(login_as):
    from flask import url_for

    from app import app as flask_app
    with flask_app.test_request_context():
        url = url_for("vision.camara")
    r = login_as("kinea").get(url)
    html = r.get_data(as_text=True)
    # La lógica de la pantalla es un módulo servido desde el propio sitio (Vue compilado): no hace falta ningún script en línea.
    # (el bloque de datos de la pantalla es application/json: el navegador no lo ejecuta)
    assert not [s for s in re.findall(r"<script\b([^>]*)>", html) if "src=" not in s and 'type="application/json"' not in s]
    assert '<script type="module" src="/static/dist/app.js' in html
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]


def test_paginas_con_sesion_no_se_guardan_en_cache(login_as):
    r = login_as("kinea").get("/perfil")
    assert r.headers["Cache-Control"] == "no-store"


def test_cookie_de_sesion_httponly_samesite(client):
    r = client.post("/login", data={"nombreUsuario": "kinea", "password": "kinea12345"})
    cookie = next(c for c in r.headers.getlist("Set-Cookie") if c.startswith("session="))
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


# ---------------------------------------------------------------- Settings
def test_settings_rechaza_clave_secreta_corta():
    from pydantic import ValidationError

    from app.settings import Settings
    with pytest.raises(ValidationError):
        Settings(_env_file=None, flask_secret_key="corta", supabase_url="http://x", supabase_service_role_key="k")


def test_settings_exige_la_clave_de_servicio(monkeypatch):
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY")
    from pydantic import ValidationError

    from app.settings import Settings
    with pytest.raises(ValidationError):
        Settings(_env_file=None, flask_secret_key="x" * 40, supabase_url="http://x")


def test_settings_no_expone_secretos_en_repr():
    from app.settings import get_settings
    assert get_settings().flask_secret_key.get_secret_value() not in repr(get_settings())


# --------------------------------------------- CSP estricta (sin estilos en linea)
def _archivos(base, extensiones):
    # `base` es relativa a app/, salvo «front/src» (las pantallas Vue), que está junto a app/.
    raiz = os.path.join(RAIZ, base) if base.startswith("front") else os.path.join(RAIZ, "app", base)
    for carpeta, _, nombres in os.walk(raiz):
        if os.sep + "vendor" in carpeta:
            continue
        for nombre in nombres:
            if nombre.endswith(extensiones):
                yield os.path.join(carpeta, nombre)


def test_csp_no_permite_estilos_en_linea_ni_origenes_externos(client):
    csp = client.get("/login").headers["Content-Security-Policy"]
    assert "'unsafe-inline'" not in csp and "'unsafe-eval'" not in csp
    assert "http" not in csp  # ningun CDN: todo sale de 'self'


def test_plantillas_sin_atributos_style_ni_bloques_style():
    infractores = []
    for ruta in [*_archivos("templates", (".html",)), *_archivos("front/src", (".vue",))]:
        texto = re.sub(r"<!--.*?-->", "", open(ruta, encoding="utf-8").read(), flags=re.S)
        if re.search(r"""\sstyle\s*=""", texto) or "<style" in texto:
            infractores.append(os.path.relpath(ruta, RAIZ))
    assert not infractores, f"Estilos en linea (los bloquea la CSP): {infractores}"


def test_javascript_no_escribe_estilos_que_la_csp_bloquea():
    infractores = []
    for ruta in _archivos("static/js", (".js",)):
        if ruta.endswith(".min.js"):
            continue
        texto = open(ruta, encoding="utf-8").read()
        if re.search(r"setAttribute\(\s*['\"]style|\.style\.cssText|style\s*=\s*['\"]", texto):
            infractores.append(os.path.relpath(ruta, RAIZ))
    assert not infractores, infractores


def test_plantillas_y_css_no_cargan_recursos_externos():
    externos = []
    patron = re.compile(r"(?:src|href)=\"https?://|url\(\s*['\"]?https?://|@import\s+url\(\s*['\"]?https?://")
    for ruta in [*_archivos("templates", (".html",)), *_archivos("front/src", (".vue", ".js")), *_archivos("static/css", (".css",))]:
        if patron.search(open(ruta, encoding="utf-8").read()):
            externos.append(os.path.relpath(ruta, RAIZ))
    assert not externos, externos


def test_bibliotecas_de_terceros_se_sirven_localmente(client):
    html = client.get("/login").get_data(as_text=True)
    for ruta in ("vendor/bootstrap/bootstrap.min.css", "vendor/fontawesome/css/all.min.css",
                 "vendor/bootstrap/bootstrap.bundle.min.js"):
        assert ruta in html
        assert client.get(f"/static/{ruta}").status_code == 200
    assert client.get("/static/vendor/fontawesome/webfonts/fa-solid-900.woff2").status_code == 200


# ------------------------------------------- Auditoria: tabla de solo agregar
def _clave_servicio():
    return os.environ.get("SUPABASE_TEST_SERVICE_KEY")


@pytest.fixture
def api_servicio():
    """Cliente HTTP con la clave de servicio REAL (la de tests/conftest.py es ficticia)."""
    base, clave = _supabase_local(), _clave_servicio()
    if base is None or not clave:
        pytest.skip("Supabase local no disponible (definir SUPABASE_ANON_KEY y SUPABASE_TEST_SERVICE_KEY)")
    url = f"{base[0]}/rest/v1/Auditoria"
    cab = {"apikey": clave, "Authorization": f"Bearer {clave}", "Content-Type": "application/json"}
    return url, cab


def test_auditoria_acepta_insertar_y_leer(api_servicio):
    url, cab = api_servicio
    r = httpx.post(url, headers=cab, json={"accion": "prueba.integracion", "resultado": "ok"})
    assert r.status_code == 201, r.text
    assert httpx.get(f"{url}?accion=eq.prueba.integracion&limit=1", headers=cab).status_code == 200


def test_auditoria_no_se_puede_modificar_ni_borrar_ni_con_la_clave_de_servicio(api_servicio):
    url, cab = api_servicio
    httpx.post(url, headers=cab, json={"accion": "prueba.inmutable", "resultado": "ok"})
    cambio = httpx.patch(f"{url}?accion=eq.prueba.inmutable", headers=cab, json={"username": "alterado"})
    borrado = httpx.delete(f"{url}?accion=eq.prueba.inmutable", headers=cab)
    assert cambio.status_code in (401, 403), cambio.text
    assert borrado.status_code in (401, 403), borrado.text


def test_auditoria_rechaza_resultados_fuera_del_catalogo(api_servicio):
    url, cab = api_servicio
    r = httpx.post(url, headers=cab, json={"accion": "x", "resultado": "inventado"})
    assert r.status_code == 400, r.text


def test_un_caracter_nulo_en_un_formulario_se_descarta_y_no_da_500(kine_a, fake_db):
    """Postgres no guarda NUL: un nombre con \\x00 daba 500. Ahora se guarda sin el."""
    from flask import request
    from app import app as flask_app
    with flask_app.test_request_context("/x", method="POST", data={"nombrePaciente": "[T8] a\x00b", "otro": "ok"}):
        assert request.form["nombrePaciente"] == "[T8] ab" and request.form["otro"] == "ok"
    with flask_app.test_request_context("/x", method="POST", data={"a": "1", "a2": "2"}):
        assert request.form.getlist("a") == ["1"]
