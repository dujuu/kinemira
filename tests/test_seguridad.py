"""Regresiones de seguridad de configuracion y de acceso a datos."""

import os
import subprocess
import sys

import httpx
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLAS = ["Usuarios", "Pacientes", "Ejercicios", "Sesiones", "Rutinas", "Registros", "Limitaciones"]


def test_config_con_clave_en_codigo_no_existe():
    assert not os.path.exists(os.path.join(RAIZ, "config.py"))


def test_socketio_no_acepta_cualquier_origen():
    from app.extensions import socketio
    assert socketio.server.eio.cors_allowed_origins != "*"


def test_origenes_extra_se_leen_del_entorno(monkeypatch):
    from app.extensions import origenes_permitidos
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    assert origenes_permitidos() is None
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.cl, https://b.cl")
    assert origenes_permitidos() == ["https://a.cl", "https://b.cl"]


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
