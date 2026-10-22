"""Regresiones de accesibilidad (WCAG 2.1 AA) sobre el HTML y el CSS renderizados."""

import os
import re

from tests.conftest import RAIZ, crear_usuario, texto

PACIENTE_OK = {"nombrePaciente": "Nueva Persona", "fechaNacimiento": "1950-02-02", "genero": "femenino",
               "fkIdLimitacion": "1", "peso": "61,5", "estatura": "1,60"}


def _etiqueta_input(html, nombre):
    m = re.search(r'<(?:input|select|textarea)[^>]*\bname="%s"[^>]*>' % re.escape(nombre), html)
    assert m, nombre
    return m.group(0)


def _css(nombre):
    with open(os.path.join(RAIZ, "app", "static", "css", nombre), encoding="utf-8") as f:
        return f.read()


def _sin_comentarios(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


# F1: foco y estado de error tras un POST invalido
def test_alta_usuario_invalida_marca_campo_y_sin_autofocus_en_nombre(admin):
    r = admin.post("/usuarios/nuevo", data={"nombre_completo": "Persona Valida", "username": "A!", "rol": "Kinesiologo"})
    assert r.status_code == 400
    html = texto(r)
    assert 'aria-invalid="true"' in _etiqueta_input(html, "username")
    assert "autofocus" not in _etiqueta_input(html, "nombre_completo")


def test_alta_usuario_sin_errores_conserva_autofocus_en_nombre(admin):
    html = texto(admin.get("/usuarios/nuevo"))
    assert "autofocus" in _etiqueta_input(html, "nombre_completo")
    assert 'aria-invalid="true"' not in html


def test_alta_paciente_invalida_tiene_aria_invalid(kine_a):
    r = kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, "peso": "5"})
    assert r.status_code == 400
    assert 'aria-invalid="true"' in texto(r)


def test_rol_invalido_marca_los_radios(admin):
    r = admin.post("/usuarios/nuevo", data={"nombre_completo": "Persona", "username": "persona1", "rol": ""})
    assert r.status_code == 400
    assert 'type="radio"' in texto(r) and 'aria-invalid="true"' in _etiqueta_input(texto(r), "rol")


def test_ui_js_enfoca_primer_campo_invalido():
    with open(os.path.join(RAIZ, "app", "static", "js", "ui.js"), encoding="utf-8") as f:
        js = f.read()
    assert "[aria-invalid=\"true\"]" in js and ".focus()" in js


# F8: titulo de la ficha con la pestana
def test_titulo_de_la_ficha_incluye_la_pestana(kine_a):
    esperados = {"": "Datos", "?pestana=datos": "Datos", "?pestana=sesiones": "Sesiones", "?pestana=rutinas": "Rutinas"}
    for query, etiqueta in esperados.items():
        html = texto(kine_a.get("/paciente/1" + query))
        m = re.search(r"<title>(.*?)</title>", html, flags=re.S)
        assert m and "María González: %s" % etiqueta in m.group(1), (query, m and m.group(1))


# F10: el nombre del boton de contrasena es estable y solo aria-pressed cambia
def test_toggle_de_contrasena_no_combina_pressed_con_label_variable(kine_a):
    html = texto(kine_a.get("/perfil"))
    botones = re.findall(r"<button[^>]*data-toggle-password=[^>]*>", html)
    assert len(botones) == 3
    for b in botones:
        assert 'aria-pressed="false"' in b and 'aria-label="Mostrar contraseña"' in b
    with open(os.path.join(RAIZ, "app", "static", "js", "ui.js"), encoding="utf-8") as f:
        js = f.read()
    assert "Ocultar contraseña" not in js


# F9: requisitos asociados al campo
def test_requisitos_de_contrasena_asociados_al_campo_nueva(kine_a):
    html = texto(kine_a.get("/perfil"))
    campo = _etiqueta_input(html, "password_nueva")
    assert campo.count("aria-describedby=") == 1
    assert "requisitos-lista" in campo and 'id="requisitos-lista"' in html and 'role="list"' in html


def test_describedby_se_fusiona_con_el_error(kine_a):
    r = kine_a.post("/perfil/contrasena", data={"password_actual": "kinea12345", "password_nueva": "a",
                                                 "password_repite": "a"})
    campo = _etiqueta_input(texto(r), "password_nueva")
    assert campo.count("aria-describedby=") == 1
    assert "requisitos-lista" in campo and "password_nueva-error" in campo


# F12 / F14: paginacion y contador
def test_paginacion_deshabilitada_lleva_aria_disabled(admin, fake_db):
    for i in range(12):
        crear_usuario(fake_db, "extra%d" % i)
    html = texto(admin.get("/usuarios"))
    assert '<span class="page-link" aria-disabled="true">Anterior</span>' in html
    html2 = texto(admin.get("/usuarios?pagina=2"))
    assert '<span class="page-link" aria-disabled="true">Siguiente</span>' in html2


def test_contadores_estaticos_sin_aria_live(admin, kine_a):
    assert "aria-live" not in re.search(r'<p[^>]*>Mostrando[^<]*</p>', texto(admin.get("/usuarios"))).group(0)
    assert "aria-live" not in re.search(r'<p[^>]*>Mostrando[^<]*</p>', texto(kine_a.get("/pacientes"))).group(0)


# F7: autodescarte del flash success
def test_flash_success_se_autodescarta_a_los_10_segundos(admin):
    r = admin.post("/usuarios/nuevo", data={"nombre_completo": "Persona Nueva", "username": "persona.nueva", "rol": "Kinesiologo"})
    assert 'data-autodismiss="10000"' in texto(r)


# CSS: tokens y desbordamiento
def test_css_sin_colores_literales():
    for nombre in ("components.css", "paciente.css"):
        assert not re.findall(r"#[0-9a-fA-F]{3,6}\b", _sin_comentarios(_css(nombre))), nombre


def test_tabla_no_recorta_acciones():
    css = _sin_comentarios(_css("components.css"))
    base = re.search(r"\.gt-table-wrap\s*\{([^}]*)\}", css).group(1)
    assert "overflow-x: auto" in base and "overflow: hidden" not in base
    assert "display: flex" not in re.search(r"\.gt-table__actions\s*\{([^}]*)\}", css).group(1)


# F12: la paginacion usa los tokens del sistema, no el azul por defecto de Bootstrap
def test_paginacion_usa_tokens_y_objetivos_tactiles():
    css = _sin_comentarios(_css("components.css"))
    bloque = re.search(r"\.pagination\s*\{([^}]*)\}", css).group(1)
    assert "--bs-pagination-color: var(--gt-text-link)" in bloque
    assert "--bs-pagination-active-color" in bloque
    assert re.search(r"\.pagination \.page-link\s*\{[^}]*min-height: var\(--gt-target-min\)", css)
