"""Recorridos globales: url_map, pantallas Vue y reglas del layout."""

import os
import re

import pytest
from flask import url_for

from tests.conftest import RAIZ

FRONT = os.path.join(RAIZ, "front", "src")
PLANTILLAS = os.path.join(RAIZ, "app", "templates")

# Valores de ejemplo por argumento de ruta (existen en el fake y pertenecen al kine A).
EJEMPLOS = {"id_paciente": 1, "id_sesion": 1, "id_rutina": 1, "id_kinesiologo": 2,
            "id_usuario": 2, "id_ejercicio": 9, "id_item": 1, "id_capsula": 1, "id_asignacion": 1, "id_grabacion": 1, "id_observacion": 1, "id_registro": 1,
            "codigo": "ABCDEFGHJK", "filename": "css/base.css"}


def reglas(metodo=None):
    from app import app as flask_app
    return [r for r in flask_app.url_map.iter_rules() if not metodo or metodo in r.methods]


def ejemplo(regla):
    return {a: EJEMPLOS[a] for a in regla.arguments}


def fuentes_vue():
    """Rutas (relativas a front/src) de todos los componentes y módulos de las pantallas."""
    out = []
    for base, _, archivos in os.walk(FRONT):
        for a in archivos:
            if a.endswith((".vue", ".js")):
                out.append(os.path.relpath(os.path.join(base, a), FRONT).replace(os.sep, "/"))
    return sorted(out)


def paginas():
    return [f for f in fuentes_vue() if f.startswith("paginas/")]


def _get_rutas():
    return sorted((r for r in reglas("GET") if r.endpoint != "static"), key=lambda r: r.endpoint)


def test_hay_pantallas():
    assert len(paginas()) >= 25


@pytest.mark.parametrize("regla", sorted(reglas(), key=lambda r: r.endpoint), ids=lambda r: r.endpoint)
def test_url_for_no_falla_para_ningun_endpoint(app, regla):
    for arg in regla.arguments:
        assert arg in EJEMPLOS, f"falta ejemplo para el argumento {arg!r} de {regla.endpoint}"
    with app.test_request_context():
        url = url_for(regla.endpoint, **ejemplo(regla))
    assert url.startswith("/")


def test_endpoints_referenciados_en_las_pantallas_existen(app):
    """Todo `urlFor('x')` de las pantallas Vue apunta a un endpoint que existe (en las plantillas era `url_for`)."""
    existentes = {r.endpoint for r in reglas()}
    faltan = set()
    for nombre in fuentes_vue():
        with open(os.path.join(FRONT, nombre), encoding="utf-8") as f:
            for endpoint in re.findall(r"""urlFor\(\s*["']([\w.]+)["']""", f.read()):
                if endpoint not in existentes:
                    faltan.add((nombre, endpoint))
    assert not faltan, faltan


def test_cada_pantalla_que_piden_las_rutas_existe(app):
    """Todo `pagina("X", ...)` del servidor tiene su componente front/src/paginas/X.vue."""
    existentes = {os.path.basename(p)[:-4] for p in paginas() if p.endswith(".vue")}
    pedidas = set()
    for base, _, archivos in os.walk(os.path.join(RAIZ, "app")):
        for a in archivos:
            if a.endswith(".py") and a != "pagina.py":
                with open(os.path.join(base, a), encoding="utf-8") as f:
                    pedidas |= set(re.findall(r"""\bpagina\(\s*["'](\w+)["']""", f.read()))
                    f.seek(0)
                    pedidas |= set(re.findall(r"""\b_pagina\(\s*["'](\w+)["']""", f.read()))
    assert pedidas and pedidas <= existentes | {"_"}, pedidas - existentes


# Rutas que solo abre quien trae un secreto valido (el enlace personal de la persona mayor).
SOLO_CON_SECRETO = {"ingreso.enlace"}
# Rutas que solo abre el kinesiologo DEL PACIENTE: todo otro rol recibe 404 a proposito (no se confirma que el video existe).
SOLO_SU_KINESIOLOGO = {"grabaciones.ver", "grabaciones.archivo", "grabaciones.descargar"}


@pytest.mark.parametrize("regla", _get_rutas(), ids=lambda r: r.endpoint)
def test_get_no_responde_500_para_ningun_rol(app, login_as, regla, fake_db, almacen_fake):
    """GET sin 500 ni 404 para kine, admin y anonimo; al menos un rol puede entrar."""
    with app.test_request_context():
        url = url_for(regla.endpoint, **ejemplo(regla))
    if regla.endpoint in SOLO_SU_KINESIOLOGO:
        from tests.test_ver_grabaciones import _sembrar
        _sembrar(fake_db, almacen_fake)
        estados = {u: (login_as(u) if u else app.test_client()).get(url).status_code for u in ("kinea", "kineb", "admin", "paciente", None)}
        assert estados == {"kinea": 200, "kineb": 404, "admin": 404, "paciente": 302, None: 302}, (url, estados)
        return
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


@pytest.mark.parametrize("ruta", [p for p in fuentes_vue() if p.endswith(".vue")])
def test_pantallas_sin_estilos_en_linea(ruta):
    """La CSP no admite estilos en línea: ni `style="..."` fijo ni bloques <style> (el enlace `:style` de Vue usa el CSSOM y sí vale)."""
    with open(os.path.join(FRONT, ruta), encoding="utf-8") as f:
        contenido = f.read()
    contenido = re.sub(r"<!--.*?-->", "", contenido, flags=re.S)
    assert not re.search(r"""\sstyle\s*=""", contenido), "atributo style= en línea"
    assert "<style" not in contenido.lower(), "bloque <style>"


def test_el_cascaron_es_html_en_espanol_y_sin_user_scalable():
    with open(os.path.join(PLANTILLAS, "layouts", "pagina.html"), encoding="utf-8") as f:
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


def test_un_id_enorme_en_la_direccion_es_404_y_no_500(app, login_as):
    """/paciente/99999999999999999999 desbordaba el bigint de Postgres y daba 500: ningun <int:...> pasa de 2**63-1."""
    c = login_as("kinea")
    for ruta in ("/paciente/99999999999999999999", "/paciente/9223372036854775808", "/capsulas/99999999999999999999/editar",
                 "/sesion/99999999999999999999/editar", "/rutina/99999999999999999999/editar"):
        assert c.get(ruta).status_code == 404, ruta
    assert c.post("/paciente/99999999999999999999/eliminar").status_code in (404, 400)
    assert c.get("/paciente/9223372036854775807").status_code == 404      # el limite exacto sigue siendo un id valido que no existe


def test_ninguna_ruta_acepta_un_entero_mayor_que_el_bigint(app):
    """Con la base falsa un id enorme tambien da 404, asi que se comprueba el enrutador: ni una regla con <int:...> lo recibe."""
    from werkzeug.exceptions import NotFound
    enrutador = app.url_map.bind("localhost")
    con_entero = [r for r in app.url_map.iter_rules() if any(a for a in r.arguments) and "<int" in r.rule]
    assert con_entero
    for regla in con_entero:
        ruta = regla.rule
        for a in regla.arguments:
            ruta = re.sub(r"<[^>]*:%s>" % a, "99999999999999999999" if a == "id_paciente" or True else "1", ruta)
        try:
            enrutador.match(ruta, method="GET" if "GET" in regla.methods else "POST")
        except NotFound:
            continue
        except Exception:
            continue       # 405 u otra regla que no admite el metodo: lo que importa es que no case con el entero enorme
        raise AssertionError(f"{regla.rule} acepta un entero fuera del bigint")
