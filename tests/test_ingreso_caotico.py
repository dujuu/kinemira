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
