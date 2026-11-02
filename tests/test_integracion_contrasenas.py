"""HU-29 contra Postgres real: la base rechaza contrasenas que no sean valores derivados.

Requiere `supabase start` y SUPABASE_ANON_KEY + SUPABASE_TEST_SERVICE_KEY en el entorno (el CI las entrega).
"""

import os

import httpx
import pytest

from app.auth import hash_password

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
CLAVE = os.environ.get("SUPABASE_TEST_SERVICE_KEY")


def _disponible():
    if not (CLAVE and os.environ.get("SUPABASE_ANON_KEY")):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": CLAVE}, timeout=2)
    except httpx.HTTPError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local no disponible")

CAB = {"apikey": CLAVE or "", "Authorization": f"Bearer {CLAVE}", "Content-Type": "application/json",
       "Prefer": "return=representation"}


def crear(username, password):
    return httpx.post(f"{URL}/rest/v1/Usuarios", headers=CAB, timeout=10,
                      json={"username": username, "password": password, "rol": "Kinesiologo", "nombre_completo": "Prueba HU29"})


def borrar(username):
    httpx.delete(f"{URL}/rest/v1/Usuarios?username=eq.{username}", headers=CAB, timeout=10)


def test_la_base_rechaza_texto_plano_y_acepta_un_valor_derivado():
    try:
        r = crear("hu29_plano", "clave-en-texto-plano")
        assert r.status_code == 400 and "usuarios_password_derivada" in r.text
        r = crear("hu29_hash", hash_password("clave12345"))
        assert r.status_code == 201
    finally:
        borrar("hu29_plano")
        borrar("hu29_hash")


def test_la_base_rechaza_pasar_una_clave_derivada_a_texto_plano():
    try:
        crear("hu29_upd", hash_password("clave12345"))
        r = httpx.patch(f"{URL}/rest/v1/Usuarios?username=eq.hu29_upd", headers=CAB, timeout=10, json={"password": "plano"})
        assert r.status_code == 400
    finally:
        borrar("hu29_upd")
