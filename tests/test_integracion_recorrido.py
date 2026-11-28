"""HU-13/15/17 contra Postgres real (Supabase local): resultados por capsula, modo y tipo de medicion.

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
                                              "nombre_completo": "Paciente RECORRIDO"}).json()[0]
    rutina = api("POST", "Rutinas", json={"fk_id_paciente": paciente["id_paciente"], "titulo": "Rutina RECORRIDO"}).json()[0]
    ejercicio = api("POST", "Ejercicios", json={"nombre": "Ejercicio RECORRIDO"}).json()[0]
    yield {"paciente": paciente["id_paciente"], "rutina": rutina["id"], "ejercicio": ejercicio["id"]}
    api("DELETE", f"Pacientes?id_paciente=eq.{paciente['id_paciente']}")   # cascada: rutinas e items
    api("DELETE", f"Ejercicios?id=eq.{ejercicio['id']}")


def registro(e, **extra):
    return api("POST", "Registros", json={"fk_id_paciente": e["paciente"], "fk_id_ejercicio": e["ejercicio"], "repeticiones": 5, **extra})


@pytest.mark.parametrize("campo, valor", [("modo", "volando"), ("medicion", "adivinada"), ("serie", 11), ("serie", 0)])
def test_modo_medicion_y_serie_solo_admiten_valores_validos(escenario, campo, valor):
    r = registro(escenario, **{campo: valor})
    assert r.status_code == 400 and "23514" in r.text


@pytest.mark.parametrize("modo", ["rutina", "autoguiado", "supervisado", "presencial"])      # «presencial»: migración 20261128110000
@pytest.mark.parametrize("medicion", ["camara", "tiempo", "declarada"])
def test_todas_las_combinaciones_validas_se_guardan(escenario, modo, medicion):
    assert registro(escenario, modo=modo, medicion=medicion, serie=2).status_code == 201


def test_borrar_la_capsula_no_borra_el_historial_clinico(escenario):
    kine = api("GET", f"Pacientes?id_paciente=eq.{escenario['paciente']}").json()[0]["fk_id_kinesiologo"]
    capsula = api("POST", "rpc/guardar_capsula", json={"p_id": None, "p_usuario": kine, "p_nombre": "Capsula RECORRIDO", "p_objetivo": None,
                  "p_notas": None, "p_items": [{"fk_id_ejercicio": escenario["ejercicio"], "series": 1, "cantidad": 5}]}).json()
    item = api("GET", f"CapsulaEjercicios?fk_id_capsula=eq.{capsula}").json()[0]["id"]
    registro(escenario, fk_id_capsula=capsula, fk_id_item_capsula=item, modo="autoguiado", medicion="declarada", serie=1)
    api("DELETE", f"Capsulas?id=eq.{capsula}")
    (fila,) = api("GET", f"Registros?fk_id_paciente=eq.{escenario['paciente']}").json()
    assert fila["fk_id_capsula"] is None and fila["fk_id_item_capsula"] is None and fila["repeticiones"] == 5
