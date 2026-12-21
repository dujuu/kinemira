"""HU-11: advertir (sin bloquear) cuando se incluye un ejercicio no apto para la limitacion del paciente."""

from app.services import compatibilidad
from tests.conftest import texto
from tests.test_programa import con_capsulas, dia, guardar  # noqa: F401  (fixture y ayudas del programa)

CATALOGO = {9: {"id": 9, "nombre": "Sentadilla"}, 10: {"id": 10, "nombre": "Marcha"}}


def inc(ejercicio, motivo=None, limitacion=7):
    return {"fk_id_ejercicio": ejercicio, "fk_id_limitacion": limitacion, "motivo": motivo}


# ------------------------------------------------------------------------------------------ reglas puras
def test_solo_advierte_de_los_ejercicios_marcados_como_no_aptos():
    a = compatibilidad.advertencias([9, 10], [inc(9, "carga sobre las rodillas")], CATALOGO)
    assert a == [{"id_ejercicio": 9, "nombre": "Sentadilla", "motivo": "carga sobre las rodillas"}]


def test_sin_incompatibilidades_definidas_no_advierte_nada():
    assert compatibilidad.advertencias([9, 10], [], CATALOGO) == []
    assert compatibilidad.mensaje([], "Silla de ruedas") == ""


def test_no_repite_el_mismo_ejercicio():
    assert len(compatibilidad.advertencias([9, 9, 9], [inc(9)], CATALOGO)) == 1


def test_el_mensaje_informa_que_se_guardo_y_que_decide_el_profesional():
    m = compatibilidad.mensaje(compatibilidad.advertencias([9], [inc(9, "no puede ponerse de pie")], CATALOGO), "Silla de ruedas")
    assert "Sentadilla" in m and "no puede ponerse de pie" in m and "Silla de ruedas" in m
    assert "Se guardó igual" in m and "la decisión es tuya" in m
    varios = compatibilidad.mensaje(compatibilidad.advertencias([9, 10], [inc(9), inc(10)], CATALOGO), "Silla de ruedas")
    assert "figuran como no aptos" in varios and "Se guardaron igual" in varios


# -------------------------------------------------------------------------------------- rutina del paciente
def test_al_agregar_un_ejercicio_incompatible_avisa_pero_lo_agrega(kine_a, fake_db):
    fake_db.rows("EjercicioIncompatibilidades").append(inc(9, "carga sobre las rodillas"))          # paciente 1: Silla de ruedas (7)
    r = kine_a.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"}, follow_redirects=True)
    t = texto(r)
    assert "agregado a la rutina" in t and "Atención" in t and "carga sobre las rodillas" in t and "la decisión es tuya" in t
    assert any(i["fk_id_ejercicio"] == 9 for i in fake_db.rows("RutinaEjercicios"))                 # se guardo igual


def test_un_ejercicio_marcado_para_otra_limitacion_no_avisa(kine_a, fake_db):
    fake_db.rows("EjercicioIncompatibilidades").append(inc(9, "x", limitacion=1))
    assert "Atención" not in texto(kine_a.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"}, follow_redirects=True))


def test_si_falla_la_consulta_de_compatibilidad_igual_se_guarda(kine_a, fake_db, monkeypatch):
    from app.repositories import Repositorio
    monkeypatch.setattr(Repositorio, "listar_incompatibilidades_de_limitacion", lambda *a: (_ for _ in ()).throw(RuntimeError("caida")))
    t = texto(kine_a.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"}, follow_redirects=True))
    assert "agregado a la rutina" in t and "Atención" not in t


# ------------------------------------------------------------------------------------------- cápsula
def test_al_asignar_una_capsula_con_un_ejercicio_incompatible_avisa_pero_asigna(kine_a, con_capsulas):
    con_capsulas.rows("CapsulaEjercicios").append({"id": 1, "fk_id_capsula": 2, "fk_id_ejercicio": 9, "orden": 10, "series": 1, "cantidad": 5})
    con_capsulas.rows("EjercicioIncompatibilidades").append(inc(9, "carga sobre las rodillas"))
    r = kine_a.post("/paciente/1/programa", data={"fkIdCapsula": "2", "fechaInicio": dia(0), "fechaTermino": dia(30), "frecuenciaSemanal": "3"},
                    follow_redirects=True)
    t = texto(r)
    assert "asignada" in t and "Atención" in t and "carga sobre las rodillas" in t
    assert len(con_capsulas.rows("AsignacionesCapsula")) == 1


def test_la_pestana_programa_mantiene_la_advertencia_de_la_capsula_vigente(kine_a, con_capsulas):
    con_capsulas.rows("CapsulaEjercicios").append({"id": 1, "fk_id_capsula": 2, "fk_id_ejercicio": 9, "orden": 10, "series": 1, "cantidad": 5})
    guardar(con_capsulas, 2, dia(-1), dia(10), id_=1)
    assert "Atención" not in texto(kine_a.get("/paciente/1?pestana=programa"))
    con_capsulas.rows("EjercicioIncompatibilidades").append(inc(9))
    assert "Atención" in texto(kine_a.get("/paciente/1?pestana=programa"))


# ------------------------------------------------------------------------- define el administrador (el cliente)
def test_el_administrador_marca_para_que_limitaciones_no_es_apto_un_ejercicio(login_as, fake_db):
    admin = login_as("admin")
    t = texto(admin.get("/editar_ejercicio/9"))
    assert "No apto para" in t and "Silla de ruedas" in t and "Antigua" not in t                  # solo limitaciones vigentes
    r = admin.post("/editar_ejercicio/9/incompatibilidades", data={"lim_7": "1", "motivo_7": "  No puede ponerse de pie  ", "lim_999": "1"})
    assert r.status_code == 302
    assert fake_db.rows("EjercicioIncompatibilidades") == [
        {"fk_id_ejercicio": 9, "fk_id_limitacion": 7, "motivo": "No puede ponerse de pie", "definido_por": 1}]     # el 999 no existe: se ignora
    assert 'value="No puede ponerse de pie"' in texto(admin.get("/editar_ejercicio/9"))
    admin.post("/editar_ejercicio/9/incompatibilidades", data={})
    assert fake_db.rows("EjercicioIncompatibilidades") == []


def test_solo_el_administrador_define_incompatibilidades(login_as, fake_db):
    for quien, estado in (("kinea", 403), ("paciente", 302)):      # la persona mayor no tiene sesion en la zona del personal: va al login
        assert login_as(quien).post("/editar_ejercicio/9/incompatibilidades", data={"lim_7": "1"}).status_code == estado
    assert fake_db.rows("EjercicioIncompatibilidades") == []
    assert login_as("admin").post("/editar_ejercicio/9999/incompatibilidades", data={}).status_code == 404


def test_la_tabla_nace_vacia_el_equipo_no_inventa_incompatibilidades():
    import os
    with open(os.path.join(os.path.dirname(__file__), "..", "supabase", "migrations", "20261027100000_incompatibilidades.sql"), encoding="utf-8") as f:
        sql = f.read().lower()
    assert "insert into \"ejercicioincompatibilidades\"" not in sql and "values" not in sql.split("definir_incompatibilidades")[0]
