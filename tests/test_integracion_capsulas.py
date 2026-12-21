"""HU-08/09/10 contra Postgres real (Supabase local): capsulas, guardado atomico y asignaciones.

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


ANON = os.environ.get("SUPABASE_ANON_KEY", "")


@pytest.fixture
def escenario():
    """Un kinesiologo, un paciente y dos ejercicios de Otago; borra todo lo que crea al terminar."""
    kine = api("GET", "Usuarios?rol=eq.Kinesiologo&limit=1").json()[0]["id"]
    otro = api("GET", "Usuarios?rol=eq.Administrador&limit=1").json()[0]["id"]
    ninguna = api("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    paciente = api("POST", "Pacientes", json={"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna,
                                              "nombre_completo": "Paciente CAPSULA"}).json()[0]["id_paciente"]
    ids = {e["nombre"]: e["id"] for e in api("GET", "Ejercicios?nombre=in.(Sentarse y pararse,Pararse sobre una pierna)").json()}
    yield {"kine": kine, "otro": otro, "paciente": paciente, "sentarse": ids["Sentarse y pararse"],
           "una_pierna": ids["Pararse sobre una pierna"]}
    api("DELETE", f"Pacientes?id_paciente=eq.{paciente}")                     # cascada: asignaciones
    api("DELETE", f"Capsulas?fk_id_usuario=eq.{kine}&nombre=like.*CAPSULA*")   # cascada: ejercicios de la capsula


def item(e, nombre="sentarse", **extra):
    return {"fk_id_ejercicio": e[nombre], "series": 2, "cantidad": 10, "descanso_seg": 60, "nivel": "B",
            "apoyo": "con_apoyo", "tobillera_kg": None, **extra}


def guardar(e, items, nombre="Capsula CAPSULA", id_=None, usuario=None, objetivo="equilibrio", notas="n"):
    return api("POST", "rpc/guardar_capsula", json={"p_id": id_, "p_usuario": usuario or e["kine"], "p_nombre": nombre,
                                                    "p_objetivo": objetivo, "p_notas": notas, "p_items": items})


def filas(id_):
    return api("GET", f"CapsulaEjercicios?fk_id_capsula=eq.{id_}&order=orden").json()


def asignar(e, capsula, inicio, termino, frecuencia=3):
    return api("POST", "AsignacionesCapsula", json={"fk_id_capsula": capsula, "fk_id_paciente": e["paciente"],
                                                    "fecha_inicio": inicio, "fecha_termino": termino,
                                                    "frecuencia_semanal": frecuencia})


# ------------------------------------------------------------------ HU-08: guardado atomico
def test_guardar_crea_la_capsula_con_sus_ejercicios_en_el_orden_dado(escenario):
    r = guardar(escenario, [item(escenario, "una_pierna", series=1), item(escenario, "sentarse")])
    assert r.status_code == 200
    f = filas(r.json())
    assert [x["fk_id_ejercicio"] for x in f] == [escenario["una_pierna"], escenario["sentarse"]]
    assert [x["orden"] for x in f] == [10, 20] and f[1]["nivel"] == "B" and f[1]["apoyo"] == "con_apoyo"


def test_una_capsula_incompleta_no_deja_datos_a_medias(escenario):
    antes = len(api("GET", f"Capsulas?fk_id_usuario=eq.{escenario['kine']}").json())
    r = guardar(escenario, [item(escenario), item(escenario, "una_pierna", series=0)])   # el 2.º ejercicio es invalido
    assert r.status_code == 400 and "23514" in r.text
    assert len(api("GET", f"Capsulas?fk_id_usuario=eq.{escenario['kine']}").json()) == antes   # ni cabecera ni ejercicios


def test_una_edicion_fallida_deja_la_capsula_como_estaba(escenario):
    id_ = guardar(escenario, [item(escenario)]).json()
    r = guardar(escenario, [item(escenario, "una_pierna"), item(escenario, cantidad=0)], nombre="Cambiada CAPSULA", id_=id_)
    assert r.status_code == 400
    capsula = api("GET", f"Capsulas?id=eq.{id_}").json()[0]
    assert capsula["nombre"] == "Capsula CAPSULA" and [x["fk_id_ejercicio"] for x in filas(id_)] == [escenario["sentarse"]]


def test_editar_reemplaza_la_secuencia_completa(escenario):
    id_ = guardar(escenario, [item(escenario), item(escenario, "una_pierna")]).json()
    assert guardar(escenario, [item(escenario, "una_pierna", cantidad=30)], nombre="Nueva CAPSULA", id_=id_).json() == id_
    f = filas(id_)
    assert len(f) == 1 and f[0]["cantidad"] == 30 and api("GET", f"Capsulas?id=eq.{id_}").json()[0]["nombre"] == "Nueva CAPSULA"


def test_editar_conserva_el_id_de_los_ejercicios_que_siguen(escenario):
    """Migracion 20261221110000: editar no debe cambiar el id de los ejercicios (los resultados apuntan a ellos)."""
    id_ = guardar(escenario, [item(escenario), item(escenario, "una_pierna"), item(escenario)]).json()
    antes = {(x["fk_id_ejercicio"], x["orden"]): x["id"] for x in filas(id_)}
    assert guardar(escenario, [item(escenario, "una_pierna", cantidad=20), item(escenario), item(escenario), item(escenario, "una_pierna")],
                   id_=id_).status_code == 200
    f = filas(id_)
    assert [x["fk_id_ejercicio"] for x in f] == [escenario["una_pierna"], escenario["sentarse"], escenario["sentarse"], escenario["una_pierna"]]
    assert [x["id"] for x in f][:3] == [antes[(escenario["una_pierna"], 20)], antes[(escenario["sentarse"], 10)], antes[(escenario["sentarse"], 30)]]
    assert f[0]["cantidad"] == 20


@pytest.mark.parametrize("items, codigo", [([], "22023"), (None, "22023")])
def test_una_capsula_sin_ejercicios_se_rechaza(escenario, items, codigo):
    r = guardar(escenario, items)
    assert r.status_code == 400 and codigo in r.text


def test_no_se_puede_editar_la_capsula_de_otro_usuario(escenario):
    id_ = guardar(escenario, [item(escenario)]).json()
    r = guardar(escenario, [item(escenario)], nombre="Robada CAPSULA", id_=id_, usuario=escenario["otro"])
    assert r.status_code >= 400 and "P0002" in r.text
    assert api("GET", f"Capsulas?id=eq.{id_}").json()[0]["nombre"] == "Capsula CAPSULA"


@pytest.mark.parametrize("campo, valor", [("series", 11), ("cantidad", 1000), ("descanso_seg", 601), ("nivel", "E"),
                                          ("apoyo", "volando"), ("tobillera_kg", 25)])
def test_las_restricciones_de_la_tabla_son_la_segunda_barrera(escenario, campo, valor):
    r = guardar(escenario, [item(escenario, **{campo: valor})])
    assert r.status_code == 400 and "23514" in r.text


def test_mas_de_treinta_ejercicios_se_rechaza(escenario):
    assert guardar(escenario, [item(escenario) for _ in range(31)]).status_code == 400


# --------------------------------------------------------------- HU-10: duplicar
def test_duplicar_copia_la_secuencia_y_editar_la_copia_no_toca_la_original(escenario):
    original = guardar(escenario, [item(escenario), item(escenario, "una_pierna", cantidad=30)]).json()
    copia = api("POST", "rpc/duplicar_capsula", json={"p_id": original, "p_usuario": escenario["kine"], "p_nombre": None}).json()
    assert copia != original
    assert api("GET", f"Capsulas?id=eq.{copia}").json()[0]["nombre"] == "Capsula CAPSULA (copia)"
    assert [(x["fk_id_ejercicio"], x["cantidad"], x["orden"]) for x in filas(copia)] == \
           [(x["fk_id_ejercicio"], x["cantidad"], x["orden"]) for x in filas(original)]
    guardar(escenario, [item(escenario, cantidad=5)], nombre="Editada CAPSULA", id_=copia)
    assert len(filas(original)) == 2 and api("GET", f"Capsulas?id=eq.{original}").json()[0]["nombre"] == "Capsula CAPSULA"


def test_la_copia_nace_sin_paciente_asignado(escenario):
    original = guardar(escenario, [item(escenario)]).json()
    assert asignar(escenario, original, "2026-11-01", "2026-12-01").status_code == 201
    copia = api("POST", "rpc/duplicar_capsula", json={"p_id": original, "p_usuario": escenario["kine"], "p_nombre": "Otra CAPSULA"}).json()
    assert api("GET", f"AsignacionesCapsula?fk_id_capsula=eq.{copia}").json() == []


def test_no_se_puede_duplicar_la_capsula_de_otro(escenario):
    original = guardar(escenario, [item(escenario)]).json()
    r = api("POST", "rpc/duplicar_capsula", json={"p_id": original, "p_usuario": escenario["otro"], "p_nombre": None})
    assert r.status_code >= 400 and "P0002" in r.text


# --------------------------------------------------------------- HU-09: asignaciones
def test_dos_capsulas_con_fechas_solapadas_para_el_mismo_paciente_se_rechazan(escenario):
    a = guardar(escenario, [item(escenario)]).json()
    b = guardar(escenario, [item(escenario, "una_pierna")], nombre="B CAPSULA").json()
    assert asignar(escenario, a, "2026-11-01", "2026-11-30").status_code == 201
    r = asignar(escenario, b, "2026-11-30", "2026-12-31")           # comparten el 30 de noviembre
    assert r.status_code in (400, 409) and "23P01" in r.text
    assert asignar(escenario, b, "2026-12-01", "2026-12-31").status_code == 201   # contiguas: permitido


def test_el_termino_no_puede_ser_anterior_al_inicio_ni_la_frecuencia_absurda(escenario):
    a = guardar(escenario, [item(escenario)]).json()
    assert asignar(escenario, a, "2026-11-10", "2026-11-01").status_code == 400
    assert asignar(escenario, a, "2026-11-01", "2026-11-10", frecuencia=8).status_code == 400


def test_una_capsula_asignada_no_se_puede_borrar(escenario):
    a = guardar(escenario, [item(escenario)]).json()
    asignar(escenario, a, "2026-11-01", "2026-11-30")
    r = api("DELETE", f"Capsulas?id=eq.{a}")
    assert r.status_code == 409 and "23503" in r.text


def test_un_ejercicio_en_una_capsula_no_se_puede_borrar(escenario):
    guardar(escenario, [item(escenario)])
    assert api("DELETE", f"Ejercicios?id=eq.{escenario['sentarse']}").status_code == 409


# ------------------------------------------------------------------ permisos
def test_solo_el_servicio_puede_ejecutar_las_funciones_y_leer_las_tablas(escenario):
    anonimo = {"apikey": ANON, "Authorization": f"Bearer {ANON}", "Content-Type": "application/json"}
    r = httpx.post(f"{URL}/rest/v1/rpc/guardar_capsula", headers=anonimo, timeout=10,
                   json={"p_id": None, "p_usuario": escenario["kine"], "p_nombre": "x", "p_objetivo": None,
                         "p_notas": None, "p_items": [item(escenario)]})
    assert r.status_code in (401, 403, 404)
    assert httpx.get(f"{URL}/rest/v1/Capsulas", headers=anonimo, timeout=10).status_code in (401, 403)


def test_la_consulta_de_capsula_vigente_filtra_por_rango_y_trae_el_nombre(escenario):
    a = guardar(escenario, [item(escenario)], nombre="Vigente CAPSULA").json()
    asignar(escenario, a, "2026-11-01", "2026-11-30")
    consulta = (f"AsignacionesCapsula?fk_id_paciente=eq.{escenario['paciente']}&fecha_inicio=lte.{{d}}"
                "&fecha_termino=gte.{d}&select=*,Capsulas(nombre,objetivo)&limit=1")
    dentro = api("GET", consulta.format(d="2026-11-15")).json()
    assert [f["Capsulas"]["nombre"] for f in dentro] == ["Vigente CAPSULA"]
    assert api("GET", consulta.format(d="2026-12-01")).json() == []      # un dia despues del termino
