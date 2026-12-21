"""Catalogo de ejercicios (solo Administrador): alta, edicion y baja."""

import pytest

from tests.conftest import ADMIN, texto

EJERCICIO = {"fkIdUsuario": "999", "tipo": "equilibrio", "unidadDosis": "repeticiones", "cantidadBase": "10",
             "equipamiento": "silla", "grupoMuscular": "piernas", "descripcion": "Levantarse con cuidado.",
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
    fake_db.db["CapsulaEjercicios"] = []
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


def test_editar_precarga_categoria_dosis_e_instrucciones(admin, fake_db):
    html = texto(admin.get("/editar_ejercicio/9"))
    assert '<option value="fortalecimiento" selected>' in html and 'value="10"' in html
    assert "fkIdLimitacion" not in html                      # el valor fijo de limitacion ya no existe


def test_el_formulario_ya_no_envia_el_autor(admin):
    assert "fkIdUsuario" not in texto(admin.get("/listar_ejercicios"))


def test_eliminar_avisa_con_exito_y_no_con_alerta_roja(admin, fake_db):
    fake_db.db["RutinaEjercicios"] = []
    fake_db.db["CapsulaEjercicios"] = []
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


def test_no_se_puede_eliminar_un_ejercicio_que_esta_en_una_capsula(admin, fake_db):
    fake_db.rows("Ejercicios").append({"id": 77, "nombre": "[T4] solo en capsula", "tipo": "fortalecimiento", "fk_id_usuario": 1})
    fake_db.rows("CapsulaEjercicios").append({"id": 50, "fk_id_capsula": 1, "fk_id_ejercicio": 77, "orden": 20, "series": 1,
                                              "cantidad": 5, "descanso_seg": 0})
    r = admin.post("/eliminar_ejercicio/77", follow_redirects=True)
    assert r.status_code == 200
    assert any(e["id"] == 77 for e in fake_db.rows("Ejercicios"))
    assert "está en 1 cápsula" in texto(r)


def test_no_se_puede_eliminar_un_ejercicio_con_videos_guardados(admin, fake_db):
    fake_db.rows("Ejercicios").append({"id": 78, "nombre": "[T4] con video", "tipo": "fortalecimiento", "fk_id_usuario": 1})
    fake_db.rows("Grabaciones").append({"id": 1, "fk_id_paciente": 1, "fk_id_ejercicio": 78})
    r = admin.post("/eliminar_ejercicio/78", follow_redirects=True)
    assert any(e["id"] == 78 for e in fake_db.rows("Ejercicios"))
    assert "videos de sesiones" in texto(r)


# ------------------------------------------------ HU-37: alta con categoria e instrucciones
def test_el_alta_guarda_categoria_dosis_y_marcas(admin, fake_db):
    r = admin.post("/listar_ejercicios", data={**EJERCICIO, "tipo": "fortalecimiento", "unidadDosis": "segundos",
                                                "cantidadBase": "30", "porLado": "y", "usaTobillera": "y"})
    assert r.status_code == 302
    nuevo = fake_db.rows("Ejercicios")[-1]
    assert (nuevo["tipo"], nuevo["unidad_dosis"], nuevo["cantidad_base"]) == ("fortalecimiento", "segundos", 30)
    assert nuevo["por_lado"] is True and nuevo["usa_tobillera"] is True and "fk_id_limitacion" not in nuevo


def test_las_casillas_sin_marcar_guardan_falso(admin, fake_db):
    admin.post("/listar_ejercicios", data=EJERCICIO)
    nuevo = fake_db.rows("Ejercicios")[-1]
    assert nuevo["por_lado"] is False and nuevo["usa_tobillera"] is False





@pytest.mark.parametrize("cambio, mensaje", [
    ({"tipo": ""}, "Elige la categoría del ejercicio."),
    ({"tipo": "aerobico"}, "Elige una categoría de la lista."),
    ({"descripcion": "  "}, "Escribe las instrucciones del ejercicio."),
    ({"unidadDosis": "kilos"}, "Elige una unidad de la lista."),
    ({"cantidadBase": "0"}, "La cantidad debe ser un número entre 1 y 999."),
    ({"cantidadBase": "diez"}, "La cantidad debe ser un número entre 1 y 999."),
])
def test_el_alta_rechaza_datos_incompletos_con_un_mensaje_comprensible(admin, fake_db, cambio, mensaje):
    antes = len(fake_db.rows("Ejercicios"))
    r = admin.post("/listar_ejercicios", data={**EJERCICIO, **cambio})
    assert len(fake_db.rows("Ejercicios")) == antes and mensaje in texto(r)


def test_un_ejercicio_sin_movimiento_se_marca_como_no_evaluable_por_camara(admin, fake_db):
    admin.post("/listar_ejercicios", data=EJERCICIO)
    t = texto(admin.get("/listar_ejercicios"))
    assert "No evaluable por cámara" in t
    fake_db.rows("Ejercicios")[-1]["tipo_evaluacion"] = "sit_to_stand"
    assert "Evaluable por cámara" in texto(admin.get("/listar_ejercicios"))


# --------------------------------------------- HU-07: buscar y filtrar la biblioteca
@pytest.fixture
def biblioteca(fake_db):
    base = {"unidad_dosis": "repeticiones", "cantidad_base": 10, "por_lado": False, "usa_tobillera": False,
            "descripcion": "x", "equipamiento": "", "link_video": "", "fk_id_usuario": 1, "tipo_evaluacion": None}
    fake_db.rows("Ejercicios").extend([
        {**base, "id": 10, "nombre": "Elevación de talón", "tipo": "fortalecimiento", "grupo_muscular": "Pantorrillas"},
        {**base, "id": 11, "nombre": "Pararse sobre una pierna", "tipo": "equilibrio", "grupo_muscular": "Equilibrio"},
        {**base, "id": 12, "nombre": "Movimientos del tobillo", "tipo": "flexibilidad", "grupo_muscular": "Tobillo"},
    ])
    return fake_db


def nombres(r):
    t = texto(r)
    return [n for n in ("Sentadilla", "Elevación de talón", "Pararse sobre una pierna", "Movimientos del tobillo")
            if f"<strong>{n}</strong>" in t]


def test_filtra_por_categoria(admin, biblioteca):
    assert nombres(admin.get("/listar_ejercicios?categoria=equilibrio")) == ["Pararse sobre una pierna"]


def test_busca_sin_importar_mayusculas_ni_tildes(admin, biblioteca):
    for q in ("ELEVACION", "elevación", "Elevacion DE talon"):
        assert nombres(admin.get(f"/listar_ejercicios?q={q}")) == ["Elevación de talón"]


def test_la_busqueda_tambien_mira_el_grupo_muscular(admin, biblioteca):
    assert nombres(admin.get("/listar_ejercicios?q=pantorrillas")) == ["Elevación de talón"]


def test_los_filtros_se_combinan(admin, biblioteca):
    assert nombres(admin.get("/listar_ejercicios?q=talon&categoria=equilibrio")) == []
    assert nombres(admin.get("/listar_ejercicios?q=pierna&categoria=equilibrio")) == ["Pararse sobre una pierna"]
    assert nombres(admin.get("/listar_ejercicios?q=pierna&categoria=flexibilidad")) == []


def test_una_categoria_invalida_se_ignora_y_sin_resultados_hay_mensaje(admin, biblioteca):
    assert len(nombres(admin.get("/listar_ejercicios?categoria=inventada"))) == 4
    r = admin.get("/listar_ejercicios?q=zzzz")
    assert "No hay ejercicios que coincidan" in texto(r) and "Limpiar filtros" in texto(r)


def test_el_kinesiologo_tambien_filtra_la_biblioteca_al_armar_una_rutina(kine_a, biblioteca):
    t = texto(kine_a.get("/seleccionar_ejercicio/1?categoria=equilibrio"))
    assert "Pararse sobre una pierna" in t and "Elevación de talón" not in t


def test_un_caracter_nul_en_el_formulario_no_rompe_el_guardado(admin, fake_db):
    """Postgres no guarda NUL en un texto: se descarta en vez de dar un 500."""
    r = admin.post("/listar_ejercicios", data={**EJERCICIO, "nombre": "[T4] a\x00b", "descripcion": "x\x00y"})
    assert r.status_code == 302
    nuevo = fake_db.rows("Ejercicios")[-1]
    assert nuevo["nombre"] == "[T4] ab" and nuevo["descripcion"] == "xy"
