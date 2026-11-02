"""Recorridos globales: url_map, plantillas y reglas del layout."""

import os
import re

import pytest
from flask import url_for

from tests.conftest import RAIZ

PLANTILLAS = os.path.join(RAIZ, "app", "templates")

# Valores de ejemplo por argumento de ruta (existen en el fake y pertenecen al kine A).
EJEMPLOS = {"id_paciente": 1, "id_sesion": 1, "id_rutina": 1, "id_kinesiologo": 2,
            "id_usuario": 2, "id_ejercicio": 9, "id_item": 1, "id_capsula": 1, "id_asignacion": 1, "codigo": "ABCDEFGHJK", "filename": "css/base.css"}


def reglas(metodo=None):
    from app import app as flask_app
    return [r for r in flask_app.url_map.iter_rules() if not metodo or metodo in r.methods]


def ejemplo(regla):
    return {a: EJEMPLOS[a] for a in regla.arguments}


def plantillas():
    out = []
    for base, _, archivos in os.walk(PLANTILLAS):
        for a in archivos:
            if a.endswith(".html"):
                out.append(os.path.relpath(os.path.join(base, a), PLANTILLAS).replace(os.sep, "/"))
    return sorted(out)


def _get_rutas():
    return sorted((r for r in reglas("GET") if r.endpoint != "static"), key=lambda r: r.endpoint)


def test_hay_plantillas():
    assert len(plantillas()) >= 30


@pytest.mark.parametrize("regla", sorted(reglas(), key=lambda r: r.endpoint), ids=lambda r: r.endpoint)
def test_url_for_no_falla_para_ningun_endpoint(app, regla):
    for arg in regla.arguments:
        assert arg in EJEMPLOS, f"falta ejemplo para el argumento {arg!r} de {regla.endpoint}"
    with app.test_request_context():
        url = url_for(regla.endpoint, **ejemplo(regla))
    assert url.startswith("/")


def test_endpoints_referenciados_en_plantillas_existen(app):
    """Busca url_for('x') en el AST de Jinja (no con regex: ignora comentarios)."""
    from jinja2 import nodes
    existentes = {r.endpoint for r in reglas()}
    faltan = set()
    for nombre in plantillas():
        fuente = app.jinja_env.loader.get_source(app.jinja_env, nombre)[0]
        ast = app.jinja_env.parse(fuente)
        for call in ast.find_all(nodes.Call):
            if getattr(call.node, "name", None) == "url_for" and call.args and isinstance(call.args[0], nodes.Const):
                if call.args[0].value not in existentes:
                    faltan.add((nombre, call.args[0].value))
    assert not faltan, faltan


# Rutas que solo abre quien trae un secreto valido (el enlace personal de la persona mayor).
SOLO_CON_SECRETO = {"ingreso.enlace"}


@pytest.mark.parametrize("regla", _get_rutas(), ids=lambda r: r.endpoint)
def test_get_no_responde_500_para_ningun_rol(app, login_as, regla):
    """GET sin 500 ni 404 para kine, admin y anonimo; al menos un rol puede entrar."""
    with app.test_request_context():
        url = url_for(regla.endpoint, **ejemplo(regla))
    estados = {}
    for usuario in ("kinea", "admin", "paciente", None):
        c = login_as(usuario) if usuario else app.test_client()
        r = c.get(url)
        estados[usuario] = r.status_code
        assert r.status_code < 500, (usuario, url, r.status_code)
        assert r.status_code != 404, (usuario, url)
    if regla.endpoint in SOLO_CON_SECRETO:
        # Con un codigo valido muestra el saludo (200) y sin el, 401; la persona mayor, que ya tiene sesion, vuelve a su
        # inicio (302). Depende de si la prueba ya creo el acceso, por eso se aceptan ambos.
        assert estados["paciente"] == 302 and {e for u, e in estados.items() if u != "paciente"} <= {200, 401}, (url, estados)
        return
    assert any(e in (200, 302) for e in estados.values()), (url, estados)


@pytest.mark.parametrize("nombre", plantillas())
def test_plantilla_compila(app, nombre):
    assert app.jinja_env.get_template(nombre) is not None


def _archivos_de(carpeta):
    base = os.path.join(PLANTILLAS, carpeta)
    return sorted(os.path.join(base, f) for f in os.listdir(base) if f.endswith(".html"))


@pytest.mark.parametrize("ruta", _archivos_de("layouts") + _archivos_de("components"),
                         ids=lambda p: os.path.relpath(p, PLANTILLAS))
def test_layouts_y_components_sin_estilos_en_linea(ruta):
    with open(ruta, encoding="utf-8") as f:
        contenido = f.read()
    # Se ignoran los comentarios Jinja ({# ... #}) y HTML (<!-- ... -->).
    contenido = re.sub(r"\{#.*?#\}", "", contenido, flags=re.S)
    contenido = re.sub(r"<!--.*?-->", "", contenido, flags=re.S)
    assert not re.search(r"\sstyle\s*=", contenido), "atributo style= en linea"
    assert "<style" not in contenido.lower(), "bloque <style>"


def test_base_html_lang_es_y_sin_user_scalable():
    with open(os.path.join(PLANTILLAS, "layouts", "base.html"), encoding="utf-8") as f:
        contenido = f.read()
    assert 'lang="es"' in contenido
    assert "user-scalable" not in contenido.lower()


def test_pagina_renderizada_tiene_lang_es(kine_a):
    t = kine_a.get("/pacientes").get_data(as_text=True)
    assert '<html lang="es"' in t and "user-scalable" not in t


@pytest.mark.parametrize("usuario", ["kinea", "admin"])
def test_navbar_enlaza_perfil_y_cierre_de_sesion_a_rutas_reales(login_as, usuario):
    """Regresion: `safe_url('logout')` y `safe_url('perfil')` apuntaban a rutas que no existen y la navbar caia en '#'."""
    from app import app as flask_app
    cliente = login_as(usuario)
    html = cliente.get("/", follow_redirects=True).get_data(as_text=True)
    with flask_app.test_request_context():
        perfil, salir = url_for("perfil.ver"), url_for("auth.logout")
    assert f'href="{perfil}"' in html
    assert f'action="{salir}"' in html
    assert 'href="#"' not in html
