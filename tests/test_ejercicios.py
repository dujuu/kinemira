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
    fake_db.db["RutinaEjercicios"] = []
    r = admin.post("/eliminar_ejercicio/9")
    assert r.status_code == 302
    assert all(e["id"] != 9 for e in fake_db.rows("Ejercicios"))


# ------------------------------------------------ rediseño (sistema de diseño)
def test_las_tres_pantallas_tienen_un_solo_h1(admin):
    for ruta in ("/listar_ejercicios", "/editar_ejercicio/9", "/video_template"):
        assert texto(admin.get(ruta)).count("<h1") == 1, ruta


def test_alta_invalida_marca_el_campo_y_conserva_lo_escrito(admin, fake_db):
    antes = len(fake_db.rows("Ejercicios"))
    r = admin.post("/listar_ejercicios", data={**EJERCICIO, "nombre": " ", "descripcion": "texto que no se pierde"})
    html = texto(r)
    assert r.status_code == 200 and len(fake_db.rows("Ejercicios")) == antes
    assert 'aria-invalid="true"' in html and "Ingresa el nombre del ejercicio." in html
    assert "texto que no se pierde" in html


def test_alta_correcta_avisa_con_mensaje_de_exito(admin):
    r = admin.post("/listar_ejercicios", data=EJERCICIO, follow_redirects=True)
    assert "creado" in texto(r)


def test_editar_conserva_la_limitacion_y_valores_fuera_del_catalogo(admin, fake_db):
    fila = next(e for e in fake_db.rows("Ejercicios") if e["id"] == 9)
    fila["fk_id_limitacion"] = 2
    html = texto(admin.get("/editar_ejercicio/9"))
    assert 'name="fkIdLimitacion" value="2"' in html          # antes se reiniciaba a 1
    assert '<option value="fuerza" selected>fuerza</option>' in html  # dato antiguo: no se pierde


def test_el_formulario_ya_no_envia_el_autor(admin):
    assert "fkIdUsuario" not in texto(admin.get("/listar_ejercicios"))


def test_eliminar_avisa_con_exito_y_no_con_alerta_roja(admin, fake_db):
    fake_db.db["RutinaEjercicios"] = []
    r = admin.post("/eliminar_ejercicio/9", follow_redirects=True)
    assert "Ejercicio eliminado." in texto(r) and "alert-danger" not in texto(r).split("Ejercicio eliminado.")[0][-300:]


def test_camara_controles_con_etiqueta_y_sin_layouts_heredados(login_as):
    html = texto(login_as("kinea").get("/video_template"))
    for campo in ("selectorEjercicio", "selectorCamara", "checkboxFiltro", "checkboxOverlay", "checkboxVoz"):
        assert f'for="{campo}"' in html, campo
    assert 'aria-label="Pantalla completa' in html
    assert "fondo" not in html.split("<body")[1].split(">")[0]


def test_ya_no_existen_los_layouts_ni_estilos_heredados():
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for ruta in ("templates/layouts/kineLayout.html", "templates/layouts/adminLayout.html",
                 "static/css/styles.css", "static/css/404.css", "static/css/footer.css"):
        assert not os.path.exists(os.path.join(raiz, "app", ruta)), ruta


def test_no_se_puede_eliminar_un_ejercicio_que_esta_en_rutinas(admin, fake_db):
    r = admin.post("/eliminar_ejercicio/9", follow_redirects=True)
    assert any(e["id"] == 9 for e in fake_db.rows("Ejercicios"))
    assert "está en 2 rutinas" in texto(r)  # rutina 1 (dos veces) y rutina 2
