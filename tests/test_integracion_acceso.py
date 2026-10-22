"""HU-12 contra Postgres real (Supabase local): cuenta y codigo de acceso de la persona mayor.

Requiere `supabase start` y SUPABASE_ANON_KEY + SUPABASE_TEST_SERVICE_KEY en el
entorno (el CI las entrega); si faltan, se saltan.
"""

import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.auth import hash_password

CLAVE_DERIVADA = hash_password("no-se-usa-12345")      # la base solo admite valores derivados (HU-29)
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


def api(metodo, tabla, **kw):
    return httpx.request(metodo, f"{URL}/rest/v1/{tabla}", headers=CAB, timeout=10, **kw)


HUELLA = "a" * 64


@pytest.fixture
def escenario():
    kine = api("GET", "Usuarios?rol=eq.Kinesiologo&limit=1").json()[0]["id"]
    ninguna = api("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    pacientes = [api("POST", "Pacientes", json={"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna,
                                                "nombre_completo": f"Paciente ACCESO {i}"}).json()[0]["id_paciente"] for i in (1, 2)]
    yield {"kine": kine, "p1": pacientes[0], "p2": pacientes[1]}
    for p in pacientes:
        api("DELETE", f"Pacientes?id_paciente=eq.{p}")        # cascada: cuenta y codigos


def usuario(e, paciente, **extra):
    return api("POST", "Usuarios", json={"username": f"acceso-test-{paciente}", "password": CLAVE_DERIVADA, "rol": "Paciente",
                                         "nombre_completo": "Persona", "fk_id_paciente": paciente, **extra})


def acceso(e, paciente, huella=HUELLA, dias=180, **extra):
    expira = (datetime.now(timezone.utc) + timedelta(days=dias)).isoformat()
    return api("POST", "AccesosPaciente", json={"fk_id_paciente": paciente, "huella": huella, "expira_en": expira, **extra})


def test_una_cuenta_con_rol_paciente_exige_su_ficha_y_viceversa(escenario):
    assert usuario(escenario, escenario["p1"]).status_code == 201
    sin_ficha = api("POST", "Usuarios", json={"username": "acceso-sin-ficha", "password": CLAVE_DERIVADA, "rol": "Paciente", "nombre_completo": "X"})
    assert sin_ficha.status_code == 400 and "23514" in sin_ficha.text
    con_ficha = api("POST", "Usuarios", json={"username": "acceso-kine-con-ficha", "password": CLAVE_DERIVADA, "rol": "Kinesiologo",
                                              "nombre_completo": "X", "fk_id_paciente": escenario["p1"]})
    assert con_ficha.status_code == 400


def test_un_paciente_tiene_una_sola_cuenta(escenario):
    usuario(escenario, escenario["p1"])
    repetida = api("POST", "Usuarios", json={"username": "acceso-otra", "password": CLAVE_DERIVADA, "rol": "Paciente",
                                             "nombre_completo": "X", "fk_id_paciente": escenario["p1"]})
    assert repetida.status_code == 409 and "23505" in repetida.text


def test_solo_hay_un_codigo_activo_por_paciente_y_regenerar_revoca_el_anterior(escenario):
    assert acceso(escenario, escenario["p1"]).status_code == 201
    segundo = acceso(escenario, escenario["p1"], huella="b" * 64)
    assert segundo.status_code == 409 and "23505" in segundo.text            # ya hay uno activo
    api("PATCH", f"AccesosPaciente?fk_id_paciente=eq.{escenario['p1']}&revocado_en=is.null",
        json={"revocado_en": datetime.now(timezone.utc).isoformat()})
    assert acceso(escenario, escenario["p1"], huella="b" * 64).status_code == 201


def test_la_huella_es_unica_y_de_64_caracteres(escenario):
    assert acceso(escenario, escenario["p1"]).status_code == 201
    assert acceso(escenario, escenario["p2"]).status_code == 409              # misma huella en otro paciente
    assert acceso(escenario, escenario["p2"], huella="corta").status_code == 400


def test_un_codigo_no_puede_caducar_antes_de_crearse(escenario):
    assert acceso(escenario, escenario["p1"], dias=-1).status_code == 400


def test_borrar_la_ficha_borra_su_cuenta_y_sus_codigos(escenario):
    usuario(escenario, escenario["p1"])
    acceso(escenario, escenario["p1"])
    api("DELETE", f"Pacientes?id_paciente=eq.{escenario['p1']}")
    assert api("GET", f"Usuarios?fk_id_paciente=eq.{escenario['p1']}").json() == []
    assert api("GET", f"AccesosPaciente?fk_id_paciente=eq.{escenario['p1']}").json() == []


def test_las_tablas_de_accesos_estan_cerradas_al_anonimo(escenario):
    anonimo = {"apikey": os.environ.get("SUPABASE_ANON_KEY", ""), "Authorization": f"Bearer {os.environ.get('SUPABASE_ANON_KEY', '')}"}
    assert httpx.get(f"{URL}/rest/v1/AccesosPaciente", headers=anonimo, timeout=10).status_code in (401, 403)
