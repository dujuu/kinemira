"""Catalogo de ejercicios (solo Administrador): alta, edicion y baja."""

from tests.conftest import ADMIN, texto

EJERCICIO = {"fkIdUsuario": "999", "fkIdLimitacion": "2", "tipo": "fuerza", "dificultad": "media",
             "equipamiento": "silla", "grupoMuscular": "piernas", "descripcion": "Levantarse",
             "linkVideo": "https://ejemplo.cl/v", "nombre": "Sentarse y pararse"}


def test_listar_muestra_el_catalogo(admin):
    r = admin.get("/listar_ejercicios")
    assert r.status_code == 200 and "Sentadilla" in texto(r)


def test_kinesiologo_no_entra(kine_a):
    assert kine_a.get("/listar_ejercicios").status_code == 403
    assert kine_a.post("/listar_ejercicios", data=EJERCICIO).status_code == 403


def test_alta_guarda_con_el_usuario_en_sesion(admin, fake_db):
    r = admin.post("/listar_ejercicios", data=EJERCICIO)
    assert r.status_code == 302
    nuevo = fake_db.rows("Ejercicios")[-1]
    assert nuevo["nombre"] == "Sentarse y pararse" and nuevo["grupo_muscular"] == "piernas"
    assert nuevo["fk_id_limitacion"] == "2"
    assert nuevo["fk_id_usuario"] == ADMIN  # el 999 del formulario se ignora


def test_alta_sin_nombre_no_guarda(admin, fake_db):
    antes = len(fake_db.rows("Ejercicios"))
    r = admin.post("/listar_ejercicios", data={**EJERCICIO, "nombre": "  "}, follow_redirects=True)
    assert len(fake_db.rows("Ejercicios")) == antes
    assert "Ingresa el nombre del ejercicio." in texto(r)


def test_edicion_conserva_al_autor(admin, fake_db):
    r = admin.post("/editar_ejercicio/9", data={**EJERCICIO, "nombre": "Sentadilla guiada"})
    assert r.status_code == 302
    fila = next(e for e in fake_db.rows("Ejercicios") if e["id"] == 9)
    assert fila["nombre"] == "Sentadilla guiada" and fila["fk_id_usuario"] == 1


def test_editar_inexistente_da_404(admin):
    assert admin.get("/editar_ejercicio/12345").status_code == 404


def test_eliminar(admin, fake_db):
    r = admin.post("/eliminar_ejercicio/9")
    assert r.status_code == 302
    assert all(e["id"] != 9 for e in fake_db.rows("Ejercicios"))
