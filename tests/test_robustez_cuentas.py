"""Pruebas de usuario caotico sobre cuentas, perfil y auditoria: nunca un 500, siempre un mensaje claro."""

from app.forms import limpiar


def test_limpiar_quita_el_nul_y_otros_caracteres_de_control():
    assert limpiar("  Ana\x00 Perez\x07 ") == "Ana Perez"
    assert limpiar("linea\tuno\ndos") == "linea\tuno\ndos"
    assert limpiar(None) is None


def test_perfil_con_nombre_nul_no_da_500(kine_a, fake_db):
    assert kine_a.post("/perfil", data={"nombre_completo": "\x00"}).status_code == 400
    assert kine_a.post("/perfil", data={"nombre_completo": "Ana\x00"}).status_code == 302
    assert fake_db.usuario("kinea")["nombre_completo"] == "Ana"
