"""Autenticacion: unitarios de app/auth.py e integracion del login/logout."""

import importlib

import pytest

from app import auth
from tests.conftest import CLAVES, INACTIVO, KINE_A, crear_usuario, login, texto

MSG = "Usuario o contraseña incorrectos."


# ------------------------------------------------------------------ unitarios
def test_hash_y_check_password():
    h = auth.hash_password("secreta123")
    assert h != "secreta123" and auth.is_hashed(h)
    assert auth.check_password(h, "secreta123") is True
    assert auth.check_password(h, "otra") is False


def test_check_password_nunca_acepta_texto_plano_ni_tipos_raros():
    assert auth.check_password("secreta123", "secreta123") is False
    assert auth.check_password(None, "x") is False
    assert auth.check_password(auth.hash_password("x1"), None) is False


def test_verify_and_upgrade_legado_correcta():
    ok, nuevo = auth.verify_and_upgrade("legado123", "legado123")
    assert ok is True and auth.is_hashed(nuevo) and auth.check_password(nuevo, "legado123")


def test_verify_and_upgrade_legado_incorrecta():
    assert auth.verify_and_upgrade("legado123", "mala") == (False, None)


def test_verify_and_upgrade_ya_hash_no_rehace():
    h = auth.hash_password("abc12345")
    assert auth.verify_and_upgrade(h, "abc12345") == (True, None)
    assert auth.verify_and_upgrade(h, "mala") == (False, None)


def test_verify_and_upgrade_vacios():
    assert auth.verify_and_upgrade("", "x") == (False, None)
    assert auth.verify_and_upgrade(None, "x") == (False, None)
    assert auth.verify_and_upgrade("legado123", None) == (False, None)


def test_verify_and_upgrade_hash_de_metodo_anterior_se_rehace():
    from werkzeug.security import generate_password_hash
    viejo = generate_password_hash("abc12345", method="pbkdf2:sha256")
    ok, nuevo = auth.verify_and_upgrade(viejo, "abc12345")
    assert ok and nuevo.startswith("scrypt:")


@pytest.mark.parametrize("clave,fragmento", [
    ("abc1234", "al menos 8"),          # 7 caracteres
    ("12345678", "al menos una letra"),
    ("abcdefgh", "al menos un número"),
])
def test_politica_rechaza_en_el_limite(clave, fragmento):
    errores = auth.validate_password_policy(clave)
    assert any(fragmento in e for e in errores), errores


def test_politica_acepta_exactamente_8_con_letra_y_numero():
    assert auth.validate_password_policy("abcdefg1") == []


def test_politica_vacia_o_none():
    assert len(auth.validate_password_policy("")) == 3
    assert len(auth.validate_password_policy(None)) == 3


def test_politica_no_contiene_username_sin_distinguir_mayusculas():
    errores = auth.validate_password_policy("xxJuan123xx", username="juan")
    assert any("nombre de usuario" in e for e in errores)


def test_politica_distinta_de_la_actual():
    actual = auth.hash_password("claveActual1")
    assert any("distinta" in e for e in auth.validate_password_policy("claveActual1", current_hash=actual))
    assert auth.validate_password_policy("claveNueva1", current_hash=actual) == []


def test_password_temporal_cumple_politica_y_es_distinta():
    claves = {auth.generate_temporary_password() for _ in range(50)}
    assert len(claves) > 40
    for c in claves:
        assert len(c) == auth.LARGO_PASSWORD_TEMPORAL == 12
        assert auth.validate_password_policy(c) == []
        assert not set(c) & set("0OIl1")


@pytest.mark.parametrize("destino", ["/perfil", "/pacientes?q=a", "/paciente/3/editar"])
def test_safe_next_url_acepta_rutas_internas(destino):
    assert auth.safe_next_url(destino) == destino


@pytest.mark.parametrize("destino", [
    "//evil.com", "http://x", "https://evil.com/x", "\\evil", "/\\evil", None, "perfil", "",
    "/ok\nSet-Cookie: a=b", "javascript:alert(1)", 5,
])
def test_safe_next_url_rechaza(destino):
    assert auth.safe_next_url(destino) is None


# ---------------------------------------------------------------- integracion
def test_login_get_200(client):
    assert client.get("/login").status_code == 200


@pytest.mark.parametrize("usuario,destino", [("admin", "/administrador_main"), ("kinea", "/kinesiologo_main")])
def test_login_correcto_redirige_a_home_por_rol(client, usuario, destino):
    r = login(client, usuario, CLAVES[usuario])
    assert r.status_code == 302 and r.headers["Location"].endswith(destino)


def test_login_registra_ultimo_acceso(client, fake_db):
    assert fake_db.usuario("kinea")["ultimo_acceso"] is None
    login(client, "kinea", CLAVES["kinea"])
    assert fake_db.usuario("kinea")["ultimo_acceso"]


def test_login_con_sesion_iniciada_redirige_a_home(kine_a):
    r = kine_a.get("/login")
    assert r.status_code == 302 and r.headers["Location"].endswith("/kinesiologo_main")


def test_cuenta_legada_queda_hasheada_tras_login(client, fake_db):
    assert fake_db.usuario("legado")["password"] == "legado123"
    r = login(client, "legado", "legado123")
    assert r.status_code == 302
    guardado = fake_db.usuario("legado")["password"]
    assert auth.is_hashed(guardado) and auth.check_password(guardado, "legado123")


def test_cuenta_legada_con_clave_mala_no_se_modifica(client, fake_db):
    r = login(client, "legado", "mala")
    assert r.status_code == 200 and MSG in texto(r)
    assert fake_db.usuario("legado")["password"] == "legado123"


def test_credenciales_incorrectas_mismo_mensaje_usuario_inexistente_o_clave_mala(app, fake_db):
    r1 = login(app.test_client(), "noexiste", "loquesea1")
    r2 = login(app.test_client(), "kinea", "claveMala1")
    assert r1.status_code == r2.status_code == 200
    assert MSG in texto(r1) and MSG in texto(r2)
    # No filtra si el usuario existe: ninguna de las dos menciona otra causa.
    for t in (texto(r1), texto(r2)):
        assert "no existe" not in t.lower() and "desactivada" not in t.lower()


def test_login_campos_vacios_pide_usuario_y_clave(client):
    r = login(client, "", "")
    assert r.status_code == 200
    t = texto(r)
    assert "Ingresa tu usuario." in t and "Ingresa tu contraseña." in t


def test_cuenta_inactiva_con_credenciales_correctas(client):
    r = login(client, "inactivo", CLAVES["inactivo"])
    assert r.status_code == 200
    assert "Tu cuenta está desactivada. Contacta a un administrador." in texto(r)
    assert client.get("/pacientes").status_code == 302  # sin sesion


def test_cuenta_inactiva_con_clave_mala_no_revela_estado(client):
    r = login(client, "inactivo", "mala")
    assert MSG in texto(r) and "desactivada" not in texto(r)


def test_rol_invalido_no_inicia_sesion(client, fake_db):
    crear_usuario(fake_db, "raro", "raro12345", rol="Otro")
    r = login(client, "raro", "raro12345")
    assert r.status_code == 200 and "no tiene un rol válido" in texto(r)


@pytest.mark.parametrize("malicioso", ["//evil.com", "http://evil.com", "\\evil", "/\\evil", "perfil"])
def test_next_malicioso_se_ignora(client, malicioso):
    r = login(client, "kinea", CLAVES["kinea"], next=malicioso)
    assert r.status_code == 302
    loc = r.headers["Location"]
    assert "evil" not in loc and loc.endswith("/kinesiologo_main")


def test_next_interno_se_respeta(client):
    r = login(client, "kinea", CLAVES["kinea"], next="/pacientes")
    assert r.headers["Location"].endswith("/pacientes")


def test_acceso_anonimo_redirige_a_login_con_next(client):
    r = client.get("/pacientes")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_logout_solo_post(kine_a):
    r = kine_a.get("/logout")
    assert r.status_code == 405
    # La sesion sigue activa.
    assert kine_a.get("/pacientes").status_code == 200
    r = kine_a.post("/logout")
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    assert kine_a.get("/pacientes").status_code == 302


def test_debe_cambiar_password_redirige_a_perfil(app, fake_db):
    crear_usuario(fake_db, "temporal", "temp12345", debe_cambiar_password=True)
    c = app.test_client()
    r = login(c, "temporal", "temp12345")
    assert r.status_code == 302 and r.headers["Location"].endswith("/perfil")
    for ruta in ("/pacientes", "/kinesiologo_main", "/video_template"):
        r = c.get(ruta)
        assert r.status_code == 302 and r.headers["Location"].endswith("/perfil"), ruta
    r = c.get("/perfil")
    assert r.status_code == 200 and "Tu contraseña es temporal. Cámbiala para continuar." in texto(r)


def test_debe_cambiar_password_permite_logout(app, fake_db):
    crear_usuario(fake_db, "temporal", "temp12345", debe_cambiar_password=True)
    c = app.test_client()
    login(c, "temporal", "temp12345")
    r = c.post("/logout")
    assert r.headers["Location"].endswith("/login")


def test_legado_con_debe_cambiar_conserva_la_marca(app, fake_db):
    crear_usuario(fake_db, "leg2", "leg212345", legado=True, debe_cambiar_password=True)
    c = app.test_client()
    r = login(c, "leg2", "leg212345")
    assert r.headers["Location"].endswith("/perfil")
    fila = fake_db.usuario("leg2")
    assert auth.is_hashed(fila["password"]) and fila["debe_cambiar_password"] is True


def test_load_user(app):
    models = importlib.import_module("app.models")
    with app.test_request_context():
        u = models.load_user(str(KINE_A))
        assert u is not None and u.username == "kinea" and u.get_id() == str(KINE_A)
        assert not hasattr(u, "password")
        assert models.load_user("9999") is None          # inexistente
        assert models.load_user(str(INACTIVO)) is None   # inactivo
        assert models.load_user("abc") is None           # id invalido
        assert models.load_user(None) is None


def test_sesion_se_invalida_si_la_cuenta_se_desactiva(kine_a, fake_db):
    assert kine_a.get("/pacientes").status_code == 200
    fake_db.usuario("kinea")["activo"] = False
    assert kine_a.get("/pacientes").status_code == 302
