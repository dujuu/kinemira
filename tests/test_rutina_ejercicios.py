"""HU-01: ejercicios dentro de una rutina (agregar, quitar, ordenar, cascada, permisos)."""

import pytest

from app.services.rutinas import PASO, orden_siguiente, plan_mover
from tests.conftest import texto


def items(fake_db, rutina=1):
    return sorted((i for i in fake_db.rows("RutinaEjercicios") if i["fk_id_rutina"] == rutina),
                  key=lambda i: (i["orden"], i["id"]))


def ids(fake_db, rutina=1):
    return [i["id"] for i in items(fake_db, rutina)]


@pytest.fixture
def kine(login_as):
    return login_as("kinea")


# ------------------------------------------------------- servicio de orden (puro)
def _it(*ordenes):
    return [{"id": n, "orden": o} for n, o in enumerate(ordenes, start=1)]


def test_orden_siguiente_va_al_final_en_pasos_de_10():
    assert orden_siguiente([]) == PASO
    assert orden_siguiente(_it(10, 20, 30)) == 40


def test_subir_con_hueco_solo_cambia_un_item():
    assert plan_mover(_it(10, 20, 30), 3, "arriba") == ("fijar", 3, 15)


def test_bajar_con_hueco_solo_cambia_un_item():
    assert plan_mover(_it(10, 20, 30), 1, "abajo") == ("fijar", 1, 25)


def test_sin_hueco_entre_vecinos_se_renumera_toda_la_rutina():
    assert plan_mover(_it(10, 11, 12), 3, "arriba") == ("renumerar", [1, 3, 2])


def test_extremos_y_ids_desconocidos_no_hacen_nada():
    assert plan_mover(_it(10, 20), 1, "arriba") is None
    assert plan_mover(_it(10, 20), 2, "abajo") is None
    assert plan_mover(_it(10, 20), 99, "arriba") is None
    assert plan_mover(_it(10, 20), 1, "izquierda") is None


def test_mover_respeta_el_orden_aunque_la_lista_venga_desordenada():
    desordenada = [{"id": 2, "orden": 20}, {"id": 1, "orden": 10}, {"id": 3, "orden": 30}]
    assert plan_mover(desordenada, 3, "arriba") == ("fijar", 3, 15)


# ----------------------------------------------------------------- agregar
def test_agregar_guarda_al_final_con_la_siguiente_posicion(kine, fake_db):
    r = kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/seleccionar_ejercicio/1")
    nuevo = items(fake_db)[-1]
    assert (nuevo["fk_id_ejercicio"], nuevo["orden"]) == (9, 30)


def test_el_mismo_ejercicio_puede_estar_dos_veces_sin_romper_el_orden(kine, fake_db):
    kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"})
    assert [i["fk_id_ejercicio"] for i in items(fake_db)] == [9, 9, 9]
    assert [i["orden"] for i in items(fake_db)] == [10, 20, 30]


def test_la_asociacion_persiste_al_reabrir_y_se_ve_en_orden(kine, fake_db):
    fake_db.rows("Ejercicios").append({"id": 10, "nombre": "Flexion en pared", "tipo": "fuerza", "dificultad": "baja"})
    kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "10"})
    html = texto(kine.get("/seleccionar_ejercicio/1"))
    assert "En esta rutina (3)" in html
    lista = html.split("En esta rutina")[1].split("Biblioteca de ejercicios")[0]  # sin el aviso ni el catalogo
    assert lista.index("Sentadilla") < lista.index("Flexion en pared")
    assert lista.count("Sentadilla") >= 2


def test_agregar_valida_el_formulario_antes_de_tocar_la_base(kine, fake_db):
    antes = len(fake_db.rows("RutinaEjercicios"))
    for malo in ("", "abc", "-1", "0", "9; drop table"):
        kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": malo})
    assert len(fake_db.rows("RutinaEjercicios")) == antes


def test_agregar_un_ejercicio_inexistente_avisa_y_no_guarda(kine, fake_db):
    antes = len(fake_db.rows("RutinaEjercicios"))
    r = kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "999"}, follow_redirects=True)
    assert len(fake_db.rows("RutinaEjercicios")) == antes and "ya no está en la biblioteca" in texto(r)


def test_no_se_puede_agregar_a_la_rutina_de_otro_kinesiologo(kine, fake_db):
    antes = len(fake_db.rows("RutinaEjercicios"))
    assert kine.post("/rutina/2/ejercicios", data={"fkIdEjercicio": "9"}).status_code == 403
    assert len(fake_db.rows("RutinaEjercicios")) == antes


def test_rutina_inexistente_da_404(kine):
    assert kine.post("/rutina/999/ejercicios", data={"fkIdEjercicio": "9"}).status_code == 404


def test_el_administrador_no_arma_rutinas(login_as):
    assert login_as("admin").post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"}).status_code == 403


# ------------------------------------------------------------------ quitar
def test_quitar_borra_solo_esa_aparicion(kine, fake_db):
    r = kine.post("/rutina/1/ejercicios/1/quitar")
    assert r.status_code == 302 and ids(fake_db) == [2]


def test_quitar_un_item_de_otra_rutina_da_404_aunque_la_rutina_sea_mia(kine, fake_db):
    assert kine.post("/rutina/1/ejercicios/3/quitar").status_code == 404  # el item 3 es de la rutina 2
    assert ids(fake_db, 2) == [3]


def test_no_se_puede_quitar_de_la_rutina_de_otro_kinesiologo(kine, fake_db):
    assert kine.post("/rutina/2/ejercicios/3/quitar").status_code == 403
    assert ids(fake_db, 2) == [3]


# ------------------------------------------------------------------- mover
def test_subir_y_bajar_cambian_el_orden_y_persisten(kine, fake_db):
    kine.post("/rutina/1/ejercicios/2/mover", data={"direccion": "arriba"})
    assert ids(fake_db) == [2, 1]
    kine.post("/rutina/1/ejercicios/2/mover", data={"direccion": "abajo"})
    assert ids(fake_db) == [1, 2]


def test_mover_en_el_extremo_no_cambia_nada(kine, fake_db):
    antes = [dict(i) for i in items(fake_db)]
    kine.post("/rutina/1/ejercicios/1/mover", data={"direccion": "arriba"})
    assert [dict(i) for i in items(fake_db)] == antes


def test_mover_con_direccion_invalida_da_400(kine):
    assert kine.post("/rutina/1/ejercicios/1/mover", data={"direccion": "diagonal"}).status_code == 400


def test_mover_varias_veces_mantiene_posiciones_unicas(kine, fake_db):
    for _ in range(3):
        kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"})
    for _ in range(6):
        kine.post("/rutina/1/ejercicios/5/mover", data={"direccion": "arriba"})
    ordenes = [i["orden"] for i in items(fake_db)]
    assert len(set(ordenes)) == len(ordenes) and ordenes == sorted(ordenes)
    assert ids(fake_db)[0] == 5


# ----------------------------------------------------------------- cascada
def test_eliminar_la_rutina_no_deja_filas_huerfanas(kine, fake_db):
    kine.post("/rutina/1/eliminar")
    assert ids(fake_db, 1) == [] and ids(fake_db, 2) == [3]


def test_dar_de_baja_al_paciente_conserva_los_ejercicios_de_sus_rutinas(kine, fake_db):
    kine.post("/paciente/1/eliminar")
    assert ids(fake_db, 1) == [1, 2]   # el historial clinico se conserva


# ------------------------------------------------------------ ficha y auditoria
def test_la_ficha_muestra_cuantos_ejercicios_tiene_cada_rutina(kine):
    assert "Ejercicios (2)" in texto(kine.get("/paciente/1?pestana=rutinas"))


def test_las_acciones_quedan_auditadas_con_el_paciente(kine, fake_db):
    kine.post("/rutina/1/ejercicios", data={"fkIdEjercicio": "9"})
    kine.post("/rutina/1/ejercicios/1/mover", data={"direccion": "abajo"})
    kine.post("/rutina/1/ejercicios/1/quitar")
    eventos = {e["accion"]: e for e in fake_db.db["Auditoria"]}
    for accion in ("rutinas.agregar_ejercicio", "rutinas.mover_ejercicio", "rutinas.quitar_ejercicio"):
        assert eventos[accion]["paciente_id"] == 1 and eventos[accion]["resultado"] == "ok", accion


def test_los_botones_tienen_nombre_accesible_con_el_ejercicio_y_la_posicion(kine):
    html = texto(kine.get("/seleccionar_ejercicio/1"))
    assert 'aria-label="Subir Sentadilla (posición 2)"' in html
    assert 'aria-label="Quitar Sentadilla de la rutina (posición 1)"' in html
    assert 'aria-label="Agregar Sentadilla a la rutina"' in html
