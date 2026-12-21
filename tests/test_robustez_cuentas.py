"""Pruebas de usuario caotico sobre cuentas, perfil y auditoria: nunca un 500, siempre un mensaje claro."""

from app.forms import limpiar
from tests.conftest import KINE_A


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


def test_alta_duplicada_por_doble_clic_dice_que_el_usuario_ya_existe(admin, monkeypatch):
    """La segunda alta casi simultanea pasa la revision previa y choca con la unicidad de la base: antes daba 500."""
    from app.repositories import get_repo

    repo_cls = type(get_repo())
    original_existe = repo_cls.username_existe
    llamadas = []

    def existe(self, username):
        llamadas.append(username)
        return False if len(llamadas) == 1 else original_existe(self, username)

    def crear(self, *a, **k):
        raise RuntimeError('duplicate key value violates unique constraint "Usuarios_username_key"')

    monkeypatch.setattr(repo_cls, "username_existe", existe)
    monkeypatch.setattr(repo_cls, "crear_usuario", crear)
    # el usuario «kinea» ya existe en la base falsa; la primera revision dice que no (la carrera)
    r = admin.post("/usuarios/nuevo", data={"nombre_completo": "Otra Persona", "username": "kinea", "rol": "Kinesiologo"})
    assert r.status_code == 400
    assert "Ese usuario ya existe" in r.get_data(as_text=True)


# ------------------------------------- kinesiologo con pacientes a cargo (kinea tiene 2 fichas activas)
def _avisos(client):
    with client.session_transaction() as s:
        return [m for _, m in s.get("_flashes", [])]


def test_no_se_cambia_el_rol_de_un_kinesiologo_con_pacientes(admin, fake_db):
    r = admin.post(f"/usuarios/{KINE_A}/editar", data={"nombre_completo": "Kiko A", "rol": "Administrador"})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/usuarios/{KINE_A}/editar")
    assert fake_db.usuario("kinea")["rol"] == "Kinesiologo"
    assert any("2 pacientes a su cargo" in m for m in _avisos(admin))


def test_el_nombre_se_puede_editar_aunque_tenga_pacientes(admin, fake_db):
    r = admin.post(f"/usuarios/{KINE_A}/editar", data={"nombre_completo": "Kiko Nuevo", "rol": "Kinesiologo"})
    assert r.status_code == 302 and fake_db.usuario("kinea")["nombre_completo"] == "Kiko Nuevo"


def test_desactivar_a_un_kinesiologo_con_pacientes_avisa_de_las_fichas_a_su_cargo(admin, fake_db):
    admin.post(f"/usuarios/{KINE_A}/desactivar")
    assert fake_db.usuario("kinea")["activo"] is False
    assert any("2 pacientes a su cargo" in m for m in _avisos(admin))
