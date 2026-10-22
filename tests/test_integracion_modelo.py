"""HT-06 contra Postgres real (Supabase local): trazabilidad e integridad del modelo de datos.

Requiere `supabase start` y SUPABASE_ANON_KEY + SUPABASE_TEST_SERVICE_KEY en el
entorno (el CI las entrega); si faltan, se saltan.
"""

import os
import time

import httpx
import pytest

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


@pytest.fixture
def escenario():
    """Un kinesiologo existente, un paciente, una rutina y un ejercicio; se limpia al terminar."""
    kine = api("GET", "Usuarios?rol=eq.Kinesiologo&limit=1").json()[0]["id"]
    ninguna = api("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    paciente = api("POST", "Pacientes", json={"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna,
                                              "nombre_completo": "Paciente HT-06"}).json()[0]
    rutina = api("POST", "Rutinas", json={"fk_id_paciente": paciente["id_paciente"], "titulo": "Rutina HT-06"}).json()[0]
    ejercicio = api("POST", "Ejercicios", json={"nombre": "Ejercicio HT-06"}).json()[0]
    yield {"paciente": paciente["id_paciente"], "rutina": rutina["id"], "ejercicio": ejercicio["id"]}
    api("DELETE", f"Pacientes?id_paciente=eq.{paciente['id_paciente']}")   # cascada: rutinas e items
    api("DELETE", f"Ejercicios?id=eq.{ejercicio['id']}")



def test_las_tablas_clinicas_registran_creacion_y_modificacion(escenario):
    pac = api("GET", f"Pacientes?id_paciente=eq.{escenario['paciente']}").json()[0]
    assert pac["creado_en"] and pac["modificado_en"] and pac["activo"] is True
    time.sleep(0.05)
    api("PATCH", f"Pacientes?id_paciente=eq.{escenario['paciente']}", json={"nombre_completo": "Otro nombre"})
    despues = api("GET", f"Pacientes?id_paciente=eq.{escenario['paciente']}").json()[0]
    assert despues["modificado_en"] > pac["modificado_en"] and despues["creado_en"] == pac["creado_en"]


def test_no_se_puede_dar_de_baja_sin_fecha(escenario):
    r = api("PATCH", f"Pacientes?id_paciente=eq.{escenario['paciente']}", json={"activo": False})
    assert r.status_code == 400   # check pacientes_inactivacion_chk


def test_un_usuario_con_pacientes_no_se_puede_borrar(escenario):
    kine = api("GET", f"Pacientes?id_paciente=eq.{escenario['paciente']}").json()[0]["fk_id_kinesiologo"]
    r = api("DELETE", f"Usuarios?id=eq.{kine}")
    assert r.status_code == 409 and "23503" in r.text


def test_un_ejercicio_con_registros_no_se_puede_borrar(escenario):
    api("POST", "Registros", json={"fk_id_paciente": escenario["paciente"], "fk_id_ejercicio": escenario["ejercicio"],
                                   "repeticiones": 3})
    r = api("DELETE", f"Ejercicios?id=eq.{escenario['ejercicio']}")
    assert r.status_code == 409 and "23503" in r.text
    api("DELETE", f"Pacientes?id_paciente=eq.{escenario['paciente']}")   # limpieza (cascada), luego el ejercicio


def test_el_catalogo_de_limitaciones_se_amplia_con_una_fila_sin_tocar_el_esquema():
    api("DELETE", "Limitaciones?nombre=ilike.*HU-06*")
    nueva = api("POST", "Limitaciones", json={"nombre": "Usa andador HU-06", "descripcion": "Prueba"})
    try:
        assert nueva.status_code == 201
        repetida = api("POST", "Limitaciones", json={"nombre": "USA ANDADOR HU-06"})
        assert repetida.status_code == 409          # nombre unico sin distinguir mayusculas
    finally:
        api("DELETE", "Limitaciones?nombre=ilike.*HU-06*")


def test_todo_paciente_exige_una_limitacion(escenario):
    r = api("PATCH", f"Pacientes?id_paciente=eq.{escenario['paciente']}", json={"fk_id_limitacion": None})
    assert r.status_code == 400 and "23502" in r.text
