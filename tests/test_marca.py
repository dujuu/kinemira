"""La marca visible es la del cliente de Proyecto 4 (Hogar de Cristo), no la de 2023."""

import pytest

from app.context import BRAND_DEFAULT


def test_marca_por_defecto_es_hogar_de_cristo():
    assert "Hogar de Cristo" in BRAND_DEFAULT["pie"]["titulo"]
    assert BRAND_DEFAULT["sitio_url"].startswith("https://www.hogardecristo.cl")


@pytest.mark.parametrize("ruta", ["/login"])
def test_ninguna_pagina_publica_nombra_a_senama(client, ruta):
    assert "senama" not in client.get(ruta).get_data(as_text=True).lower()


def test_paginas_con_sesion_muestran_la_marca_del_cliente(login_as):
    html = login_as("kinea").get("/kinesiologo_main").get_data(as_text=True)
    assert "Hogar de Cristo" in html
    assert "senama" not in html.lower()
