"""Proteccion CSRF real: la app con WTF_CSRF_ENABLED=True (fixtures app_csrf/client_csrf).

Las pruebas sin token envian datos VALIDOS: si una ruta no validara CSRF, la
peticion tendria exito (302/200) y cambiaria fake_db, por lo que fallarian el
status 400, el mensaje de la pagina de error y la comparacion de estado.
Las pruebas con token lo extraen del HTML de la pagina real: si una plantilla
pierde su ``csrf_token``, ``token_de`` falla.
"""

import copy
import re

import pytest
from flask import url_for

from tests.conftest import CLAVES, texto

_TOKEN_RE = (
    re.compile(r'name="csrf_token"\s+value="([^"]+)"'),
    re.compile(r'<meta\s+name="csrf-token"\s+content="([^"]+)"'),
)

PACIENTE = {"nombrePaciente": "Paciente Nuevo", "fechaNacimiento": "1950-01-01", "genero": "femenino",
            "fkIdLimitacion": "1"}
SESION = {"fecha": "2026-09-30", "objetivo": "Marcha", "evaluacion": "No logrado", "comentarios": ""}
RUTINA = {"tituloRutina": "Rutina nueva", "objetivoRutina": "salud", "tiempoRutina": "30", "notasRutina": ""}
EJERCICIO = {"fkIdUsuario": "1", "fkIdLimitacion": "1", "tipo": "fuerza", "dificultad": "baja",
             "equipamiento": "ninguno", "grupoMuscular": "piernas", "descripcion": "d",
             "linkVideo": "", "nombre": "Ejercicio nuevo"}

# (endpoint, kwargs de url_for, usuario que inicia sesion o None, datos validos del formulario)
CASOS = [
    ("auth.login", {}, None, {"nombreUsuario": "admin", "password": CLAVES["admin"]}),
    ("auth.logout", {}, "kinea", {}),
    ("perfil.ver", {}, "kinea", {"nombre_completo": "Otro Nombre"}),
    ("perfil.cambiar_password", {}, "kinea",
     {"password_actual": CLAVES["kinea"], "password_nueva": "nuevaClave99", "password_repite": "nuevaClave99"}),
    ("usuarios.nuevo", {}, "admin", {"nombre_completo": "Nueva Persona", "username": "nueva.persona", "rol": "Kinesiologo"}),
    ("usuarios.editar", {"id_usuario": 3}, "admin", {"nombre_completo": "Beto Editado", "rol": "Kinesiologo"}),
    ("usuarios.desactivar", {"id_usuario": 3}, "admin", {}),
    ("usuarios.reactivar", {"id_usuario": 4}, "admin", {}),
    ("usuarios.restablecer", {"id_usuario": 3}, "admin", {}),
    ("legacy.listar_usuarios", {}, "admin", {}),
    ("pacientes.nuevo", {}, "kinea", PACIENTE),
    ("pacientes.editar", {"id_paciente": 1}, "kinea", PACIENTE),
    ("pacientes.eliminar", {"id_paciente": 1}, "kinea", {}),
    ("sesiones.nueva", {"id_paciente": 1}, "kinea", SESION),
    ("sesiones.editar", {"id_sesion": 1}, "kinea", SESION),
    ("sesiones.eliminar", {"id_sesion": 1}, "kinea", {}),
    ("rutinas.nueva", {"id_paciente": 1}, "kinea", RUTINA),
    ("rutinas.editar", {"id_rutina": 1}, "kinea", RUTINA),
    ("rutinas.eliminar", {"id_rutina": 1}, "kinea", {}),
    ("rutinas.agregar_ejercicio", {"id_rutina": 1}, "kinea", {"fkIdEjercicio": "9"}),
    ("rutinas.quitar_ejercicio", {"id_rutina": 1, "id_item": 1}, "kinea", {}),
    ("rutinas.mover_ejercicio", {"id_rutina": 1, "id_item": 2}, "kinea", {"direccion": "arriba"}),
    ("ejercicios.eliminar", {"id_ejercicio": 9}, "admin", {}),
    ("ejercicios.listar", {}, "admin", EJERCICIO),
    ("ejercicios.editar", {"id_ejercicio": 9}, "admin", EJERCICIO),
    ("programa.asignar", {"id_paciente": 1}, "kinea", {}),
    ("programa.finalizar", {"id_paciente": 1, "id_asignacion": 1}, "kinea", {}),
    ("programa.quitar", {"id_paciente": 1, "id_asignacion": 1}, "kinea", {}),
    ("programa.generar_acceso", {"id_paciente": 1}, "kinea", {}),
    ("programa.revocar_acceso", {"id_paciente": 1}, "kinea", {}),
    ("programa.voz", {"id_paciente": 1}, "kinea", {"activa": "0"}),
    ("ejercicios.incompatibilidades", {"id_ejercicio": 9}, "admin", {"lim_1": "1"}),
    ("seguimiento.observar", {"id_paciente": 1}, "kinea", {"texto": "Mejor equilibrio"}),
    ("seguimiento.anular_observacion", {"id_paciente": 1, "id_observacion": 1}, "kinea", {"motivo": "Era de otro paciente"}),
    ("seguimiento.anular_registro", {"id_paciente": 1, "id_registro": 1}, "kinea", {"motivo": "Era de otro paciente"}),
    ("seguimiento.ajustar", {"id_paciente": 1}, "kinea", {}),
    ("ingreso.formulario", {}, None, {"codigo": "ABCDE-FGHJK"}),
    ("ingreso.enlace", {"codigo": "ABCDEFGHJK"}, None, {}),
    ("mi.salir", {}, None, {}),
    ("mi.token", {}, None, {"indice": 0}),
    ("mi.paso", {}, None, {"token": "x"}),
    ("programa.supervisada_token", {"id_paciente": 1}, "kinea", {"indice": 0}),
    ("programa.supervisada_paso", {"id_paciente": 1}, "kinea", {"token": "x"}),
    ("capsulas.nueva", {}, "kinea", {}),
    ("capsulas.editar", {"id_capsula": 1}, "kinea", {}),
    ("capsulas.duplicar", {"id_capsula": 1}, "kinea", {}),
    ("capsulas.eliminar", {"id_capsula": 1}, "kinea", {}),
    ("vision.camara", {}, "kinea", {}),
    ("vision.sesion_asignada", {}, "kinea", {"id_paciente": "1", "tipo": "squat"}),
    ("grabaciones.subir", {}, "kinea", {"ticket": "x", "duracion": "10"}),
]


def token_de(client, url):
    """Token CSRF del HTML real de ``url`` (input oculto o meta); falla si la pagina no lo trae."""
    r = client.get(url)
    assert r.status_code == 200, (url, r.status_code)
    html = texto(r)
    for patron in _TOKEN_RE:
        m = patron.search(html)
        if m:
            return m.group(1)
    pytest.fail(f"{url} no incluye csrf_token en su HTML")


def entrar(app, client, username):
    """Inicia sesion con el flujo real: GET /login, token del formulario, POST."""
    r = client.post("/login", data={"nombreUsuario": username, "password": CLAVES[username],
                                    "csrf_token": token_de(client, "/login")})
    assert r.status_code == 302, (username, r.status_code)
    return client


def url_de(app, endpoint, kwargs):
    with app.test_request_context():
        return url_for(endpoint, **kwargs)


def con_sesion(client):
    return client.get("/perfil").status_code == 200


def sin_auditoria(db):
    """La auditoria registra hasta los intentos rechazados; los datos de negocio no deben cambiar."""
    return {tabla: filas for tabla, filas in db.items() if tabla != "Auditoria"}


# ------------------------------------------------------------ (a) sin token -> 400
@pytest.mark.parametrize("endpoint,kwargs,usuario,datos", CASOS, ids=[c[0] for c in CASOS])
def test_post_sin_token_da_400_y_no_cambia_nada(app_csrf, client_csrf, fake_db, endpoint, kwargs, usuario, datos):
    if usuario:
        entrar(app_csrf, client_csrf, usuario)
    url = url_de(app_csrf, endpoint, kwargs)
    antes = copy.deepcopy(sin_auditoria(fake_db.db))

    r = client_csrf.post(url, data=datos)

    assert r.status_code == 400, (endpoint, r.status_code)
    assert "La página caducó" in texto(r)
    assert sin_auditoria(fake_db.db) == antes
    auditados = [e for e in fake_db.db.get("Auditoria", []) if e["accion"] == endpoint and e["estado_http"] == 400]
    assert not auditados or auditados[-1]["resultado"] == "fallido"
    assert con_sesion(client_csrf) is bool(usuario)


def test_todas_las_rutas_con_post_estan_cubiertas(app_csrf):
    con_post = {r.endpoint for r in app_csrf.url_map.iter_rules() if "POST" in r.methods}
    assert con_post <= {c[0] for c in CASOS}, sorted(con_post - {c[0] for c in CASOS})


def test_token_invalido_da_400(app_csrf, client_csrf, fake_db):
    antes = copy.deepcopy(sin_auditoria(fake_db.db))
    r = client_csrf.post("/login", data={"nombreUsuario": "admin", "password": CLAVES["admin"],
                                         "csrf_token": "token-falso"})
    assert r.status_code == 400 and "La página caducó" in texto(r)
    assert sin_auditoria(fake_db.db) == antes


def test_pagina_400_sin_sesion_enlaza_al_login(client_csrf):
    r = client_csrf.post("/login", data={})
    html = texto(r)
    assert r.status_code == 400 and "Ir a iniciar sesión" in html and "No se guardó nada" in html


def test_pagina_400_con_sesion_enlaza_al_inicio(app_csrf, client_csrf):
    entrar(app_csrf, client_csrf, "kinea")
    r = client_csrf.post("/pacientes/nuevo", data=PACIENTE)
    assert r.status_code == 400 and "Ir al inicio" in texto(r)


def test_validacion_de_formulario_no_pasa_por_el_manejador_400(app_csrf, client_csrf):
    entrar(app_csrf, client_csrf, "kinea")
    r = client_csrf.post("/pacientes/nuevo", data={"csrf_token": token_de(client_csrf, "/pacientes/nuevo")})
    assert r.status_code == 400
    assert "La página caducó" not in texto(r) and "Ingresa el nombre del paciente." in texto(r)


# --------------------------------------------------- (b) con token del HTML real
def test_login_con_token(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "admin")
    assert client_csrf.get("/administrador_main").status_code == 200
    assert fake_db.usuario("admin")["ultimo_acceso"] is not None


def test_perfil_con_token(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "kinea")
    r = client_csrf.post("/perfil", data={"nombre_completo": "Kiko Renombrado",
                                          "csrf_token": token_de(client_csrf, "/perfil")})
    assert r.status_code == 302
    assert fake_db.usuario("kinea")["nombre_completo"] == "Kiko Renombrado"


def test_cambiar_password_con_token(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "kinea")
    anterior = fake_db.usuario("kinea")["password"]
    r = client_csrf.post("/perfil/contrasena", data={
        "password_actual": CLAVES["kinea"], "password_nueva": "nuevaClave99", "password_repite": "nuevaClave99",
        "csrf_token": token_de(client_csrf, "/perfil")})
    assert r.status_code == 302
    assert fake_db.usuario("kinea")["password"] != anterior


def test_usuario_nuevo_con_token(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "admin")
    r = client_csrf.post("/usuarios/nuevo", data={
        "nombre_completo": "Nueva Persona", "username": "nueva.persona", "rol": "Kinesiologo",
        "csrf_token": token_de(client_csrf, "/usuarios/nuevo")})
    assert r.status_code == 200 and "Contraseña temporal" in texto(r)
    assert fake_db.usuario("nueva.persona") is not None


def test_paciente_nuevo_con_token(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "kinea")
    r = client_csrf.post("/pacientes/nuevo", data={**PACIENTE, "csrf_token": token_de(client_csrf, "/pacientes/nuevo")})
    assert r.status_code == 302
    assert "Paciente Nuevo" in [p["nombre_completo"] for p in fake_db.rows("Pacientes")]


def test_paciente_eliminar_con_token_del_modal(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "kinea")
    r = client_csrf.post("/paciente/1/eliminar", data={"csrf_token": token_de(client_csrf, "/paciente/1")})
    assert r.status_code == 302
    assert next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)["activo"] is False


def test_usuario_desactivar_con_token_del_modal(app_csrf, client_csrf, fake_db):
    entrar(app_csrf, client_csrf, "admin")
    r = client_csrf.post("/usuarios/3/desactivar", data={"csrf_token": token_de(client_csrf, "/usuarios")})
    assert r.status_code == 302
    assert fake_db.usuario("kineb")["activo"] is False


def test_logout_con_token_de_la_navbar(app_csrf, client_csrf):
    entrar(app_csrf, client_csrf, "kinea")
    r = client_csrf.post("/logout", data={"csrf_token": token_de(client_csrf, "/kinesiologo_main")})
    assert r.status_code == 302
    assert con_sesion(client_csrf) is False


# ------------------------------------------------------------------ (c) logout GET
def test_logout_por_get_sigue_405(app_csrf, client_csrf):
    entrar(app_csrf, client_csrf, "kinea")
    assert client_csrf.get("/logout").status_code == 405
    assert con_sesion(client_csrf) is True
