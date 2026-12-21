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


# ---------------------------------------------------------------- IDs y filtros fuera de rango
GIGANTE = "99999999999999999999"


def test_ids_gigantes_o_raros_en_la_url_de_usuarios_dan_404_y_no_500(admin):
    for ruta in (f"/usuarios/{GIGANTE}/editar", "/usuarios/-1/editar", "/usuarios/abc/editar"):
        assert admin.get(ruta).status_code == 404
    for accion in ("desactivar", "reactivar", "restablecer"):
        assert admin.post(f"/usuarios/{GIGANTE}/{accion}").status_code == 404


def test_auditoria_ignora_filtros_fuera_de_rango_sin_error(admin):
    for q in (f"usuario={GIGANTE}", f"paciente={GIGANTE}", f"pagina={GIGANTE}", "desde=0001-01-01",
              "hasta=9999-12-31", "desde=9999-12-31&hasta=9999-12-31", "desde=2026-13-45", "usuario=-5"):
        assert admin.get(f"/auditoria?{q}").status_code == 200, q


def test_parametros_de_auditoria_descartan_lo_que_la_base_no_puede_atender():
    from app.services.auditoria import ParametrosAuditoria
    p = ParametrosAuditoria.desde_args({"usuario": GIGANTE, "paciente": GIGANTE, "pagina": GIGANTE,
                                        "desde": "0001-01-01", "hasta": "9999-12-31"})
    assert (p.usuario, p.paciente, p.pagina, p.desde, p.hasta) == (None, None, 1, None, None)
