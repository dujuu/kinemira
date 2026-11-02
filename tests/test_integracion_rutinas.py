"""HU-01 contra Postgres real (Supabase local): cascada, restriccion y repositorio.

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
                                              "nombre_completo": "Paciente HU-01"}).json()[0]
    rutina = api("POST", "Rutinas", json={"fk_id_paciente": paciente["id_paciente"], "titulo": "Rutina HU-01"}).json()[0]
    ejercicio = api("POST", "Ejercicios", json={"nombre": "Ejercicio HU-01"}).json()[0]
    yield {"paciente": paciente["id_paciente"], "rutina": rutina["id"], "ejercicio": ejercicio["id"]}
    api("DELETE", f"Pacientes?id_paciente=eq.{paciente['id_paciente']}")   # cascada: rutinas e items
    api("DELETE", f"Ejercicios?id=eq.{ejercicio['id']}")


def item(e, orden, ejercicio=None):
    return api("POST", "RutinaEjercicios", json={"fk_id_rutina": e["rutina"],
                                                 "fk_id_ejercicio": ejercicio or e["ejercicio"], "orden": orden})


def test_el_mismo_ejercicio_puede_repetirse_en_la_rutina(escenario):
    assert item(escenario, 10).status_code == 201
    assert item(escenario, 20).status_code == 201
    filas = api("GET", f"RutinaEjercicios?fk_id_rutina=eq.{escenario['rutina']}").json()
    assert len(filas) == 2


def test_borrar_la_rutina_borra_sus_items(escenario):
    item(escenario, 10), item(escenario, 20)
    api("DELETE", f"Rutinas?id=eq.{escenario['rutina']}")
    assert api("GET", f"RutinaEjercicios?fk_id_rutina=eq.{escenario['rutina']}").json() == []


def test_borrar_el_paciente_borra_rutinas_e_items(escenario):
    item(escenario, 10)
    api("DELETE", f"Pacientes?id_paciente=eq.{escenario['paciente']}")
    assert api("GET", f"RutinaEjercicios?fk_id_rutina=eq.{escenario['rutina']}").json() == []


def test_la_base_rechaza_borrar_un_ejercicio_que_esta_en_una_rutina(escenario):
    item(escenario, 10)
    r = api("DELETE", f"Ejercicios?id=eq.{escenario['ejercicio']}")
    assert r.status_code == 409, r.text                      # 23503: foreign key violation
    assert api("GET", f"Ejercicios?id=eq.{escenario['ejercicio']}").json() != []


def test_la_base_rechaza_un_orden_no_positivo_o_un_ejercicio_inexistente(escenario):
    assert item(escenario, 0).status_code == 400
    assert item(escenario, 10, ejercicio=999999999).status_code == 409


def test_el_repositorio_funciona_con_el_cliente_real(escenario):
    from supabase import create_client

    from app.repositories import Repositorio
    from app.services.rutinas import plan_mover
    repo = Repositorio(create_client(URL, CLAVE))
    r, ej = escenario["rutina"], escenario["ejercicio"]
    a = repo.agregar_ejercicio_a_rutina(r, ej)
    b = repo.agregar_ejercicio_a_rutina(r, ej)
    assert (a["orden"], b["orden"]) == (10, 20)
    assert [i["id"] for i in repo.listar_ejercicios_de_rutina(r)] == [a["id"], b["id"]]
    assert repo.listar_ejercicios_de_rutina(r)[0]["ejercicio"]["nombre"] == "Ejercicio HU-01"

    plan = plan_mover(repo.listar_ejercicios_de_rutina(r), b["id"], "arriba")
    assert plan == ("fijar", b["id"], 5)     # hay hueco antes del primero: cambia una sola fila
    repo.fijar_orden_de_item(plan[1], plan[2])
    assert [i["id"] for i in repo.listar_ejercicios_de_rutina(r)] == [b["id"], a["id"]]
    repo.renumerar_rutina(r, [a["id"], b["id"]])   # renumerar reescribe 10, 20 en el orden dado
    assert [(i["id"], i["orden"]) for i in repo.listar_ejercicios_de_rutina(r)] == [(a["id"], 10), (b["id"], 20)]

    assert repo.contar_ejercicios_por_rutina([r]) == {r: 2}
    assert repo.contar_rutinas_con_ejercicio(ej) == 1
    repo.quitar_ejercicio_de_rutina(a["id"])
    assert repo.contar_ejercicios_por_rutina([r]) == {r: 1}
    assert repo.contar_ejercicios_por_rutina([]) == {}


def test_la_base_solo_acepta_movimientos_del_motor_en_tipo_evaluacion(escenario):
    ok = api("PATCH", f"Ejercicios?id=eq.{escenario['ejercicio']}", json={"tipo_evaluacion": "pushup"})
    assert ok.status_code == 200 and ok.json()[0]["tipo_evaluacion"] == "pushup"
    malo = api("PATCH", f"Ejercicios?id=eq.{escenario['ejercicio']}", json={"tipo_evaluacion": "moonwalk"})
    assert malo.status_code == 400, malo.text                  # check constraint
    nulo = api("PATCH", f"Ejercicios?id=eq.{escenario['ejercicio']}", json={"tipo_evaluacion": None})
    assert nulo.status_code == 200


def test_los_ejercicios_de_otago_evaluables_por_camara_quedaron_asociados_a_su_movimiento():
    nombres = "(Sentarse y pararse,Fortalecimiento del frente de la rodilla)"
    filas = {e["nombre"]: e["tipo_evaluacion"] for e in api("GET", f"Ejercicios?nombre=in.{nombres}").json()}
    assert filas == {"Sentarse y pararse": "sit_to_stand", "Fortalecimiento del frente de la rodilla": "knee_extension"}


def test_los_ejercicios_de_otago_con_perfil_de_camara_quedaron_asociados_a_su_movimiento():
    """Migración 20261029100000: cada perfil de app/vision_perfiles.py está en su ejercicio de la biblioteca."""
    from app import vision_perfiles as VP
    nombres = "(" + ",".join(p.nombre for p in VP.PERFILES.values()) + ")"
    filas = {e["nombre"]: e["tipo_evaluacion"] for e in api("GET", f"Ejercicios?nombre=in.{nombres}").json()}
    assert filas == {p.nombre: p.clave for p in VP.PERFILES.values()}


def test_la_base_admite_cada_movimiento_del_motor_y_ninguno_mas(escenario):
    """La restricción de la columna y EJERCICIOS_VALIDOS (sin la de depuración) tienen la misma lista."""
    from app.functions import EJERCICIOS_VALIDOS
    for clave in (c for c in EJERCICIOS_VALIDOS if c != "dibujar_articulaciones"):
        r = api("PATCH", f"Ejercicios?id=eq.{escenario['ejercicio']}", json={"tipo_evaluacion": clave})
        assert r.status_code == 200, (clave, r.text)
    assert api("PATCH", f"Ejercicios?id=eq.{escenario['ejercicio']}", json={"tipo_evaluacion": "dibujar_articulaciones"}).status_code == 400
    api("PATCH", f"Ejercicios?id=eq.{escenario['ejercicio']}", json={"tipo_evaluacion": None})
