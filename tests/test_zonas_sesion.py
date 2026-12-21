"""Kinesiologo y persona mayor en el MISMO navegador: cada uno con su cookie de sesion y sin pisarse (app/zonas.py).

Regresion del hallazgo del 21/12/2026: estando dentro como kinesiologo, abrir el enlace de un paciente en el mismo navegador
cerraba la sesion del kinesiologo (una sola cookie) y despues ``/login`` lo mandaba a ``/mi``.
"""

import pytest

from app.zonas import COOKIE_PACIENTE, ZONA_PACIENTE, ZONA_PERSONAL, rol_permitido_en_la_zona, zona_de
from tests.conftest import CODIGO_PACIENTE, CLAVES, dar_acceso_al_paciente, login


class _Peticion:
    def __init__(self, path, **args):
        self.path, self.args = path, args


@pytest.mark.parametrize("ruta, args, esperada", [
    ("/mi", {}, ZONA_PACIENTE), ("/mi/sesion", {}, ZONA_PACIENTE), ("/ingreso", {}, ZONA_PACIENTE),
    ("/ingreso/ABCDEFGHJK", {}, ZONA_PACIENTE),
    ("/socket.io/", {"zona": "paciente"}, ZONA_PACIENTE), ("/grabaciones/subir", {"zona": "paciente"}, ZONA_PACIENTE),
    ("/socket.io/", {}, ZONA_PERSONAL), ("/grabaciones/subir", {}, ZONA_PERSONAL),
    ("/kinesiologo_main", {}, ZONA_PERSONAL), ("/login", {}, ZONA_PERSONAL),
    ("/miembros", {}, ZONA_PERSONAL),                                   # «/mi» es un prefijo de ruta, no de texto
    ("/paciente/1", {"zona": "paciente"}, ZONA_PERSONAL),               # el parametro solo vale en los dos canales compartidos
])
def test_la_zona_sale_de_la_ruta_y_solo_los_canales_compartidos_aceptan_el_parametro(ruta, args, esperada):
    assert zona_de(_Peticion(ruta, **args)) == esperada


def test_cada_cuenta_solo_vale_en_su_zona():
    assert rol_permitido_en_la_zona("Paciente", _Peticion("/mi"))
    assert not rol_permitido_en_la_zona("Kinesiologo", _Peticion("/mi"))
    assert rol_permitido_en_la_zona("Kinesiologo", _Peticion("/kinesiologo_main"))
    assert not rol_permitido_en_la_zona("Paciente", _Peticion("/kinesiologo_main"))


@pytest.fixture
def navegador_con_kine(app, fake_db):
    """Un solo cliente (= un navegador) con el kinesiologo dentro y un enlace de paciente listo."""
    dar_acceso_al_paciente(fake_db)
    c = app.test_client()
    assert login(c, "kinea", CLAVES["kinea"]).status_code == 302
    assert c.get("/kinesiologo_main").status_code == 200
    return c


def test_abrir_el_enlace_del_paciente_no_cierra_la_sesion_del_kinesiologo(navegador_con_kine):
    c = navegador_con_kine
    assert c.get(f"/ingreso/{CODIGO_PACIENTE}").status_code == 200           # saludo con un boton
    r = c.post(f"/ingreso/{CODIGO_PACIENTE}")
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi")
    assert c.get("/mi").status_code == 200                                   # el paciente esta dentro...
    assert c.get("/kinesiologo_main").status_code == 200                     # ...y el kinesiologo tambien
    assert c.get("/login").status_code == 302 and c.get("/login").headers["Location"].endswith("/kinesiologo_main")


def test_el_ingreso_con_el_formulario_tampoco_pisa_al_kinesiologo(navegador_con_kine):
    c = navegador_con_kine
    assert c.post("/ingreso", data={"codigo": CODIGO_PACIENTE}).status_code == 302
    assert c.get("/mi").status_code == 200 and c.get("/kinesiologo_main").status_code == 200


def test_salir_en_una_zona_no_cierra_la_otra(navegador_con_kine):
    c = navegador_con_kine
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    c.post("/mi/salir")
    assert c.get("/mi").status_code in (302, 401)
    assert c.get("/kinesiologo_main").status_code == 200
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    c.post("/logout")
    assert c.get("/kinesiologo_main").status_code in (302, 401)
    assert c.get("/mi").status_code == 200


def test_la_sesion_de_un_tipo_de_cuenta_no_abre_la_zona_del_otro(navegador_con_kine, app):
    solo_kine = navegador_con_kine
    assert solo_kine.get("/mi").status_code in (302, 401, 403)               # el kine no entra a la pantalla del paciente
    solo_paciente = app.test_client()
    solo_paciente.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    assert solo_paciente.get("/kinesiologo_main").status_code in (302, 401, 403)


def test_cada_zona_usa_su_cookie_y_la_del_paciente_dura_30_dias(navegador_con_kine):
    c = navegador_con_kine
    r = c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    paciente = [h for h in r.headers.getlist("Set-Cookie") if h.startswith(COOKIE_PACIENTE + "=")]
    assert paciente and "Expires=" in paciente[0]                           # persistente: no vuelve a escribir su codigo cada dia
    assert not [h for h in r.headers.getlist("Set-Cookie") if h.startswith("session=")]   # no toca la del personal
    assert not [h for h in r.headers.getlist("Set-Cookie") if h.startswith("remember_token=")]
    kine = c.get("/kinesiologo_main")
    assert not [h for h in kine.headers.getlist("Set-Cookie") if h.startswith(COOKIE_PACIENTE)]


def test_dos_pacientes_en_dos_navegadores_y_el_kinesiologo_en_un_tercero_no_se_cruzan(app, fake_db):
    dar_acceso_al_paciente(fake_db)
    k, p1, p2 = app.test_client(), app.test_client(), app.test_client()
    login(k, "kinea", CLAVES["kinea"])
    p1.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    p2.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    p1.post("/mi/salir")
    assert p1.get("/mi").status_code in (302, 401)
    assert p2.get("/mi").status_code == 200 and k.get("/kinesiologo_main").status_code == 200
