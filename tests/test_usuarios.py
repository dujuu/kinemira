"""Perfil, administracion de usuarios y rutas de ejercicios (solo admin)."""

import re

import pytest

from app import auth
from tests.conftest import ADMIN, CLAVES, INACTIVO, KINE_A, crear_usuario, login, texto


def flashes(client):
    """Mensajes flash pendientes de la sesion del cliente (sin consumirlos)."""
    with client.session_transaction() as s:
        return [m for _, m in s.get("_flashes", [])]


def clave_mostrada(html):
    m = re.search(r"<span[^>]*data-secret[^>]*>([^<]+)</span>", html)
    return m.group(1).strip() if m else None


# --------------------------------------------------------------------- perfil
def test_perfil_get_autenticado(kine_a):
    r = kine_a.get("/perfil")
    assert r.status_code == 200 and "Kiko A" in texto(r)


def test_perfil_anonimo_redirige_a_login(client):
    r = client.get("/perfil")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert client.post("/perfil", data={"nombre_completo": "x"}).status_code == 302
    assert client.post("/perfil/contrasena", data={}).status_code == 302


def test_perfil_editar_nombre(kine_a, fake_db):
    r = kine_a.post("/perfil", data={"nombre_completo": "  Kiko Nuevo  "})
    assert r.status_code == 302 and r.headers["Location"].endswith("/perfil")
    assert fake_db.usuario("kinea")["nombre_completo"] == "Kiko Nuevo"
    assert "Tus datos se guardaron." in flashes(kine_a)


def test_perfil_nombre_vacio_o_largo_400(kine_a, fake_db):
    for nombre in ("", "   ", "x" * 101):
        r = kine_a.post("/perfil", data={"nombre_completo": nombre})
        assert r.status_code == 400
    assert fake_db.usuario("kinea")["nombre_completo"] == "Kiko A"


def test_perfil_no_permite_cambiar_rol_ni_username(kine_a, fake_db):
    kine_a.post("/perfil", data={"nombre_completo": "Otro", "rol": "Administrador", "username": "hack"})
    f = fake_db.usuario("kinea")
    assert f is not None and f["rol"] == "Kinesiologo"


def cambiar(c, actual, nueva, repite=None):
    return c.post("/perfil/contrasena", data={
        "password_actual": actual, "password_nueva": nueva,
        "password_repite": nueva if repite is None else repite})


def test_cambiar_password_exito(kine_a, fake_db):
    r = cambiar(kine_a, CLAVES["kinea"], "nuevaClave99")
    assert r.status_code == 302
    guardado = fake_db.usuario("kinea")["password"]
    assert auth.check_password(guardado, "nuevaClave99")
    assert "Tu contraseña se cambió correctamente." in flashes(kine_a)
    # Puede iniciar sesion con la nueva clave y no con la vieja.
    assert login_ok(fake_db, "kinea", "nuevaClave99") and not login_ok(fake_db, "kinea", CLAVES["kinea"])


def login_ok(fake_db, usuario, clave):
    from app import app as flask_app
    return login(flask_app.test_client(), usuario, clave).status_code == 302


def test_cambiar_password_actual_incorrecta(kine_a, fake_db):
    antes = fake_db.usuario("kinea")["password"]
    r = cambiar(kine_a, "mala", "nuevaClave99")
    assert r.status_code == 400 and "La contraseña actual no es correcta." in texto(r)
    assert fake_db.usuario("kinea")["password"] == antes


@pytest.mark.parametrize("nueva", ["corta1", "sinnumeros", "12345678", "xkinea1234x"])
def test_cambiar_password_incumple_politica(kine_a, fake_db, nueva):
    antes = fake_db.usuario("kinea")["password"]
    r = cambiar(kine_a, CLAVES["kinea"], nueva)
    assert r.status_code == 400 and "La nueva contraseña no cumple los requisitos." in texto(r)
    assert fake_db.usuario("kinea")["password"] == antes


def test_cambiar_password_misma_que_la_actual_se_rechaza(app, fake_db):
    crear_usuario(fake_db, "otro", "claveBuena1")
    c = app.test_client()
    login(c, "otro", "claveBuena1")
    r = cambiar(c, "claveBuena1", "claveBuena1")
    assert r.status_code == 400 and "debe ser distinta de la actual" in texto(r)


def test_cambiar_password_confirmacion_distinta(kine_a, fake_db):
    antes = fake_db.usuario("kinea")["password"]
    r = cambiar(kine_a, CLAVES["kinea"], "nuevaClave99", repite="otraClave99")
    assert r.status_code == 400 and "Las contraseñas no coinciden." in texto(r)
    assert fake_db.usuario("kinea")["password"] == antes


def test_cambiar_password_limpia_debe_cambiar(app, fake_db):
    crear_usuario(fake_db, "temporal", "temp12345", debe_cambiar_password=True)
    c = app.test_client()
    login(c, "temporal", "temp12345")
    assert cambiar(c, "temp12345", "definitiva77").status_code == 302
    assert fake_db.usuario("temporal")["debe_cambiar_password"] is False
    assert c.get("/kinesiologo_main").status_code == 200


# ------------------------------------------------------ administracion: acceso
@pytest.mark.parametrize("ruta", ["/usuarios", "/usuarios/nuevo", "/usuarios/2/editar", "/administrador_main",
                                  "/listar_usuarios", "/listar_ejercicios", "/editar_ejercicio/9"])
def test_kine_recibe_403_en_rutas_de_admin(kine_a, ruta):
    assert kine_a.get(ruta).status_code == 403


@pytest.mark.parametrize("ruta", ["/usuarios/2/desactivar", "/usuarios/2/reactivar", "/usuarios/2/restablecer",
                                  "/usuarios/nuevo", "/eliminar_ejercicio/9"])
def test_kine_no_puede_ejecutar_acciones_de_admin(kine_a, fake_db, ruta):
    antes = [dict(u) for u in fake_db.rows("Usuarios")]
    assert kine_a.post(ruta, data={"nombre_completo": "x", "username": "zzz", "rol": "Administrador"}).status_code == 403
    assert fake_db.rows("Usuarios") == antes and len(fake_db.rows("Ejercicios")) == 1


@pytest.mark.parametrize("ruta", ["/usuarios", "/usuarios/nuevo", "/administrador_main", "/listar_ejercicios"])
def test_anonimo_redirige_en_rutas_de_admin(client, ruta):
    r = client.get(ruta)
    assert r.status_code == 302 and "/login" in r.headers["Location"]


@pytest.mark.parametrize("ruta", ["/usuarios", "/usuarios/nuevo", "/usuarios/2/editar", "/administrador_main",
                                  "/listar_ejercicios", "/editar_ejercicio/9"])
def test_admin_accede(admin, ruta):
    assert admin.get(ruta).status_code == 200


def test_listar_usuarios_legado_redirige(admin):
    r = admin.get("/listar_usuarios")
    assert r.status_code == 302 and r.headers["Location"].endswith("/usuarios")


def test_listado_filtros_y_busqueda(admin):
    t = texto(admin.get("/usuarios"))
    assert all(n in t for n in ("Ana Admin", "Kiko A", "Beto B", "Ines Inactiva"))
    t = texto(admin.get("/usuarios?q=BETO"))
    assert "Beto B" in t and "Kiko A" not in t
    t = texto(admin.get("/usuarios?estado=inactivo"))
    assert "Ines Inactiva" in t and "Kiko A" not in t
    t = texto(admin.get("/usuarios?rol=administrador"))
    assert "Ana Admin" in t and "Kiko A" not in t
    # parametros basura no rompen
    assert admin.get("/usuarios?pagina=abc&orden=zzz&rol=x&estado=y").status_code == 200


def test_listado_no_expone_hashes(admin):
    t = texto(admin.get("/usuarios"))
    assert "scrypt:" not in t and "legado123" not in t


# ----------------------------------------------------------------------- alta
def alta(c, **kw):
    datos = {"nombre_completo": "Nuevo Kine", "username": "nuevok", "rol": "Kinesiologo"}
    datos.update(kw)
    return c.post("/usuarios/nuevo", data=datos)


def test_alta_username_duplicado(admin, fake_db):
    n = len(fake_db.rows("Usuarios"))
    r = alta(admin, username="kinea")
    assert r.status_code == 400 and "Ese usuario ya existe. Elige otro." in texto(r)
    assert len(fake_db.rows("Usuarios")) == n


def test_alta_duplicado_ignora_mayusculas(admin, fake_db):
    assert alta(admin, username="KINEA").status_code == 400


@pytest.mark.parametrize("cambios", [
    {"nombre_completo": ""}, {"username": ""}, {"username": "ab"}, {"username": "con espacio"},
    {"username": "x" * 31}, {"rol": ""}, {"rol": "Superman"}, {"nombre_completo": "n" * 101},
])
def test_alta_invalida_400_y_no_guarda(admin, fake_db, cambios):
    n = len(fake_db.rows("Usuarios"))
    assert alta(admin, **cambios).status_code == 400
    assert len(fake_db.rows("Usuarios")) == n


def test_alta_valida_muestra_clave_una_sola_vez_y_no_cachea(admin, fake_db, app):
    r = alta(admin)
    assert r.status_code == 200
    assert "no-store" in r.headers["Cache-Control"]
    clave = clave_mostrada(texto(r))
    assert clave and len(clave) == 12 and auth.validate_password_policy(clave) == []
    fila = fake_db.usuario("nuevok")
    assert fila["rol"] == "Kinesiologo" and fila["debe_cambiar_password"] is True
    assert auth.is_hashed(fila["password"]) and auth.check_password(fila["password"], clave)
    assert clave not in str(fila.values()).replace(fila["password"], "")
    # Una segunda carga del listado ya no la muestra.
    r2 = admin.get("/usuarios")
    assert clave not in texto(r2) and clave_mostrada(texto(r2)) is None
    # El usuario nuevo entra y debe cambiar la clave.
    c = app.test_client()
    r3 = login(c, "nuevok", clave)
    assert r3.status_code == 302 and r3.headers["Location"].endswith("/perfil")


def test_alta_normaliza_username_a_minusculas(admin, fake_db):
    alta(admin, username="  NuevoK  ")
    assert fake_db.usuario("nuevok") is not None


def test_alta_get_200(admin):
    assert admin.get("/usuarios/nuevo").status_code == 200


# --------------------------------------------------------------------- editar
def test_editar_nombre_y_rol(admin, fake_db):
    # Un kinesiologo SIN pacientes a su cargo (con pacientes el rol no se cambia: ver test_robustez_cuentas.py).
    nuevo = crear_usuario(fake_db, "sinpacientes", rol="Kinesiologo", nombre="Sin Pacientes")
    r = admin.post(f"/usuarios/{nuevo['id']}/editar", data={"nombre_completo": "Kiko Editado", "rol": "Administrador"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/usuarios")
    f = fake_db.usuario("sinpacientes")
    assert f["nombre_completo"] == "Kiko Editado" and f["rol"] == "Administrador"
    assert "Cambios guardados." in flashes(admin)


def test_editar_username_no_es_editable(admin, fake_db):
    admin.post(f"/usuarios/{KINE_A}/editar", data={"nombre_completo": "X Y", "rol": "Kinesiologo", "username": "hack"})
    assert fake_db.usuario("kinea") is not None and fake_db.usuario("hack") is None


def test_editar_rol_invalido_rechazado(admin, fake_db):
    r = admin.post(f"/usuarios/{KINE_A}/editar", data={"nombre_completo": "X Y", "rol": "Root"})
    assert r.status_code == 400 and fake_db.usuario("kinea")["rol"] == "Kinesiologo"


def test_editar_nombre_vacio_400(admin, fake_db):
    r = admin.post(f"/usuarios/{KINE_A}/editar", data={"nombre_completo": " ", "rol": "Kinesiologo"})
    assert r.status_code == 400 and fake_db.usuario("kinea")["nombre_completo"] == "Kiko A"


def test_editar_inexistente_redirige_con_aviso(admin):
    r = admin.get("/usuarios/999/editar")
    assert r.status_code == 302 and r.headers["Location"].endswith("/usuarios")
    assert "No encontramos a ese usuario." in flashes(admin)


def test_editar_no_toca_la_clave(admin, fake_db):
    antes = fake_db.usuario("kinea")["password"]
    admin.post(f"/usuarios/{KINE_A}/editar", data={"nombre_completo": "Z Z", "rol": "Kinesiologo", "password": "hack12345"})
    assert fake_db.usuario("kinea")["password"] == antes


# --------------------------------------------------------- desactivar/reactivar
def test_desactivar_y_reactivar(admin, fake_db):
    r = admin.post(f"/usuarios/{KINE_A}/desactivar")
    assert r.status_code == 302 and fake_db.usuario("kinea")["activo"] is False
    assert "Usuario desactivado: Kiko A." in flashes(admin)
    r = admin.post(f"/usuarios/{KINE_A}/reactivar")
    assert r.status_code == 302 and fake_db.usuario("kinea")["activo"] is True
    assert "Usuario reactivado: Kiko A." in flashes(admin)


def test_reactivar_inactivo_permite_login(admin, app):
    assert login(app.test_client(), "inactivo", CLAVES["inactivo"]).status_code == 200
    admin.post(f"/usuarios/{INACTIVO}/reactivar")
    assert login(app.test_client(), "inactivo", CLAVES["inactivo"]).status_code == 302


def test_desactivado_pierde_la_sesion_abierta(admin, kine_a):
    assert kine_a.get("/pacientes").status_code == 200
    admin.post(f"/usuarios/{KINE_A}/desactivar")
    assert kine_a.get("/pacientes").status_code == 302


def test_desactivar_requiere_post(admin, fake_db):
    assert admin.get(f"/usuarios/{KINE_A}/desactivar").status_code == 405
    assert fake_db.usuario("kinea")["activo"] is True


def test_admin_no_se_desactiva_a_si_mismo(admin, fake_db):
    r = admin.post(f"/usuarios/{ADMIN}/desactivar")
    assert r.status_code == 302 and fake_db.usuario("admin")["activo"] is True
    assert "No puedes desactivar tu propia cuenta." in flashes(admin)


def test_admin_no_se_desactiva_a_si_mismo_aunque_haya_otro_admin(admin, fake_db):
    crear_usuario(fake_db, "admin2", rol="Administrador")
    admin.post(f"/usuarios/{ADMIN}/desactivar")
    assert fake_db.usuario("admin")["activo"] is True


def test_no_se_degrada_al_ultimo_admin_activo(admin, fake_db):
    r = admin.post(f"/usuarios/{ADMIN}/editar", data={"nombre_completo": "Ana Admin", "rol": "Kinesiologo"})
    assert r.status_code == 302
    assert fake_db.usuario("admin")["rol"] == "Administrador"
    assert "Debe quedar al menos un administrador activo." in flashes(admin)
    assert admin.get("/administrador_main").status_code == 200


def test_admin_puede_degradarse_si_hay_otro_admin_activo(admin, fake_db):
    crear_usuario(fake_db, "admin2", rol="Administrador")
    r = admin.post(f"/usuarios/{ADMIN}/editar", data={"nombre_completo": "Ana Admin", "rol": "Kinesiologo"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/perfil")
    assert fake_db.usuario("admin")["rol"] == "Kinesiologo"


def test_admin_unico_protege_al_ultimo_admin_activo(app, fake_db):
    """Un admin activo distinto del actor no puede ser el ultimo; se verifica la guarda directamente."""
    from app.repositories import get_repo
    from app.services.usuarios import es_admin_unico
    with app.test_request_context():
        assert es_admin_unico(get_repo(), fake_db.usuario("admin")) is True
        crear_usuario(fake_db, "admin2", rol="Administrador")
        assert es_admin_unico(get_repo(), fake_db.usuario("admin")) is False
        fake_db.usuario("admin2")["activo"] = False
        assert es_admin_unico(get_repo(), fake_db.usuario("admin")) is True


def test_desactivar_inexistente_no_falla(admin):
    r = admin.post("/usuarios/999/desactivar")
    assert r.status_code == 302 and "No encontramos a ese usuario." in flashes(admin)


# ------------------------------------------------------------------ restablecer
def test_restablecer_muestra_clave_temporal_una_vez(admin, fake_db, app):
    antes = fake_db.usuario("kinea")["password"]
    r = admin.post(f"/usuarios/{KINE_A}/restablecer")
    assert r.status_code == 200 and "no-store" in r.headers["Cache-Control"]
    clave = clave_mostrada(texto(r))
    f = fake_db.usuario("kinea")
    assert clave and f["password"] != antes and auth.check_password(f["password"], clave)
    assert f["debe_cambiar_password"] is True
    assert clave_mostrada(texto(admin.get("/usuarios"))) is None
    c = app.test_client()
    assert login(c, "kinea", CLAVES["kinea"]).status_code == 200      # la vieja ya no sirve
    assert login(c, "kinea", clave).headers["Location"].endswith("/perfil")


def test_restablecer_a_si_mismo_se_rechaza(admin, fake_db):
    antes = fake_db.usuario("admin")["password"]
    r = admin.post(f"/usuarios/{ADMIN}/restablecer")
    assert r.status_code == 302 and fake_db.usuario("admin")["password"] == antes
    assert "Para cambiar tu contraseña ve a Mi perfil." in flashes(admin)


def test_restablecer_requiere_post(admin):
    assert admin.get(f"/usuarios/{KINE_A}/restablecer").status_code == 405


# ------------------------------------------------------------------ ejercicios
def test_eliminar_ejercicio_por_get_es_405(admin, fake_db):
    assert admin.get("/eliminar_ejercicio/9").status_code == 405
    assert len(fake_db.rows("Ejercicios")) == 1


def test_eliminar_ejercicio_por_post_admin(admin, fake_db):
    fake_db.db["RutinaEjercicios"] = []  # sin rutinas ni cápsulas que lo usen (si no, se bloquea: ver test_ejercicios)
    fake_db.db["CapsulaEjercicios"] = []
    r = admin.post("/eliminar_ejercicio/9")
    assert r.status_code == 302 and fake_db.rows("Ejercicios") == []


def test_eliminar_ejercicio_por_get_kine_no_elimina(kine_a, fake_db):
    assert kine_a.get("/eliminar_ejercicio/9").status_code in (403, 405)
    assert len(fake_db.rows("Ejercicios")) == 1
