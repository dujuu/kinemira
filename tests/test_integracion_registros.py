"""HU-04 contra Postgres real (Supabase local): registros de evaluacion.

Requiere `supabase start` y SUPABASE_ANON_KEY + SUPABASE_TEST_SERVICE_KEY en el
entorno (el CI las entrega); si faltan, se saltan.
"""

import os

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
                                              "nombre_completo": "Paciente HU-04"}).json()[0]
    rutina = api("POST", "Rutinas", json={"fk_id_paciente": paciente["id_paciente"], "titulo": "Rutina HU-04"}).json()[0]
    ejercicio = api("POST", "Ejercicios", json={"nombre": "Ejercicio HU-04"}).json()[0]
    yield {"paciente": paciente["id_paciente"], "rutina": rutina["id"], "ejercicio": ejercicio["id"]}
    api("DELETE", f"Pacientes?id_paciente=eq.{paciente['id_paciente']}")   # cascada: rutinas e items
    api("DELETE", f"Ejercicios?id=eq.{ejercicio['id']}")


SESION = "22222222-2222-4222-8222-222222222222"


def registro(e, **extra):
    datos = {"fk_id_paciente": e["paciente"], "fk_id_rutina": e["rutina"], "fk_id_ejercicio": e["ejercicio"],
             "sesion_camara": SESION, "repeticiones": 5, "motivo_fin": "finalizada"}
    return api("POST", "Registros", json={**datos, **extra})


def test_la_misma_sesion_de_camara_no_se_guarda_dos_veces(escenario):
    assert registro(escenario).status_code == 201
    repetido = registro(escenario)
    assert repetido.status_code == 409 and "23505" in repetido.text


def test_motivo_de_fin_desconocido_se_rechaza(escenario):
    assert registro(escenario, motivo_fin="otro").status_code == 400


def test_borrar_el_paciente_borra_sus_registros(escenario):
    registro(escenario)
    api("DELETE", f"Pacientes?id_paciente=eq.{escenario['paciente']}")
    assert api("GET", f"Registros?sesion_camara=eq.{SESION}").json() == []
