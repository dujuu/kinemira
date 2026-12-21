"""Entrada y pantallas de la persona mayor usadas «como lo haria alguien perdido» (hallazgos del 21/12/2026)."""

import pytest

from tests.conftest import CODIGO_PACIENTE, dar_acceso_al_paciente, datos_de_pagina, texto

CODIGO_B = "BCDEFGHJKM"


@pytest.fixture
def dos_pacientes(app, fake_db):
    """Dos personas mayores con su codigo: María (paciente 1) y la segunda ficha de la base de pruebas."""
    dar_acceso_al_paciente(fake_db)
    otra = fake_db.rows("Pacientes")[1]["id_paciente"]
    dar_acceso_al_paciente(fake_db, id_paciente=otra, codigo=CODIGO_B, id_usuario=7)
    return fake_db, otra


def _nombre_en_inicio(c):
    return datos_de_pagina(c.get("/mi"))["props"]["nombre"]


def test_el_enlace_de_otra_persona_estando_dentro_no_muestra_en_silencio_la_cuenta_anterior(app, dos_pacientes):
    c = app.test_client()
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    assert _nombre_en_inicio(c) == "María"
    r = c.get(f"/ingreso/{CODIGO_B}")                                   # abre el enlace de OTRA persona
    assert r.status_code == 200 and datos_de_pagina(r)["componente"] == "ConfirmarIngreso"
    assert datos_de_pagina(r)["props"]["nombre"] != "María"
    assert _nombre_en_inicio(c) == "María"                              # mirar el saludo no cambia nada
    assert c.post(f"/ingreso/{CODIGO_B}").status_code == 302            # al pulsar el boton, entra ella
    assert _nombre_en_inicio(c) != "María"


def test_escribir_el_codigo_de_otra_persona_estando_dentro_cambia_de_cuenta_sin_mezclar(app, dos_pacientes):
    c = app.test_client()
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    assert c.post("/ingreso", data={"codigo": CODIGO_B}).status_code == 302
    assert _nombre_en_inicio(c) != "María"


def test_el_enlace_propio_estando_dentro_lleva_directo_al_inicio(app, dos_pacientes):
    c = app.test_client()
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    r = c.get(f"/ingreso/{CODIGO_PACIENTE}")
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi")


def test_un_enlace_muerto_estando_dentro_lo_dice_en_vez_de_callar(app, dos_pacientes):
    c = app.test_client()
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    r = c.get("/ingreso/ZZZZZZZZZZ")
    assert r.status_code == 401 and "pídele uno nuevo a tu kinesiólogo" in texto(r)


# ------------------------------------------------- el codigo cambia mientras la persona esta dentro
def _entrar(app, fake_db, codigo=CODIGO_PACIENTE):
    dar_acceso_al_paciente(fake_db)
    c = app.test_client()
    assert c.post("/ingreso", data={"codigo": codigo}).status_code == 302
    assert c.get("/mi").status_code == 200
    return c


def _fila_acceso(fake_db):
    return fake_db.rows("AccesosPaciente")[0]


def test_revocar_el_codigo_cierra_la_sesion_que_ya_estaba_abierta(app, fake_db):
    c = _entrar(app, fake_db)
    _fila_acceso(fake_db)["revocado_en"] = "2026-12-21T10:00:00+00:00"
    r = c.get("/mi")
    assert r.status_code == 302 and r.headers["Location"].endswith("/ingreso")
    r = c.get("/ingreso")
    assert "pídele uno nuevo a tu kinesiólogo" in texto(r)               # y la pantalla de entrada se lo explica


def test_regenerar_el_codigo_deja_sin_efecto_la_sesion_con_el_anterior(app, fake_db):
    c = _entrar(app, fake_db)
    _fila_acceso(fake_db)["revocado_en"] = "2026-12-21T10:00:00+00:00"
    dar_acceso_al_paciente(fake_db, codigo="CDEFGHJKMN")                   # el kinesiologo genero otro
    assert c.get("/mi").status_code == 302
    assert c.post("/ingreso", data={"codigo": "CDEFGHJKMN"}).status_code == 302
    assert c.get("/mi").status_code == 200                                 # con el codigo nuevo vuelve a entrar


def test_un_codigo_vencido_mientras_estaba_dentro_cierra_la_sesion(app, fake_db):
    c = _entrar(app, fake_db)
    _fila_acceso(fake_db)["expira_en"] = "2026-01-01T00:00:00+00:00"
    assert c.get("/mi").status_code == 302


def test_con_la_sesion_perdida_las_llamadas_del_ejercicio_reciben_json_claro_y_no_una_pagina(app, fake_db):
    c = _entrar(app, fake_db)
    _fila_acceso(fake_db)["revocado_en"] = "2026-12-21T10:00:00+00:00"
    for ruta in ("/mi/sesion/token", "/mi/sesion/paso"):
        r = c.post(ruta, json={})
        assert r.status_code == 401 and "pídele uno nuevo a tu kinesiólogo" in r.get_json()["mensaje"]


def test_salir_dos_veces_seguidas_no_falla_ni_muestra_json(app, fake_db):
    c = _entrar(app, fake_db)
    assert c.post("/mi/salir").status_code == 302
    r = c.post("/mi/salir")
    assert r.status_code == 302 and r.headers["Location"].endswith("/ingreso")
