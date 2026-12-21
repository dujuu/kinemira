"""Robustez: base caida con sesion activa, cascada del esquema, clave temporal y tope de contrasena."""

import pytest
import importlib


from app import auth
from app.repositories import Repositorio, set_repo
from tests.conftest import CLAVES, _Consulta, login, texto

ctrl = importlib.import_module("app.blueprints.auth")
perfil_bp = importlib.import_module("app.blueprints.perfil")
contexto = importlib.import_module("app.context")


class RepoCaido(Repositorio):
    def get_usuario(self, id):
        raise RuntimeError("supabase caido")


class RepoSinListado(Repositorio):
    def listar_usuarios(self, *args, **kwargs):
        raise RuntimeError("listado caido")


# ------------------------------------------------------- H2: load_user resistente
def test_load_user_devuelve_none_si_el_repositorio_falla(app, fake_db):
    models = importlib.import_module("app.models")
    set_repo(RepoCaido(fake_db))
    assert models.load_user("2") is None


def test_base_caida_con_sesion_activa_deja_anonimo_y_redirige(app, fake_db, kine_a):
    set_repo(RepoCaido(fake_db))
    for ruta in ("/pacientes", "/kinesiologo_main", "/perfil", "/paciente/1"):
        r = kine_a.get(ruta)
        assert r.status_code == 302 and "/login" in r.headers["Location"], ruta
    assert kine_a.get("/login").status_code == 200
    r = kine_a.get("/no-existe")
    assert r.status_code == 404 and "Error 404" in texto(r)


def test_nav_que_falla_no_rompe_la_pagina(kine_a, monkeypatch):
    def roto(_item, _endpoint):
        raise RuntimeError("nav roto")
    monkeypatch.setattr(contexto, "_es_activo", roto)
    r = kine_a.get("/kinesiologo_main")
    assert r.status_code == 200


# ------------------------------------------------------- H3: dar de baja no borra nada (HT-06)
def test_eliminar_paciente_no_borra_filas_y_conserva_su_historial(kine_a, fake_db, monkeypatch):
    borrados = []
    original = _Consulta.execute

    def espia(self):
        if self.op == "delete":
            borrados.append(self.tabla)
        return original(self)

    monkeypatch.setattr(_Consulta, "execute", espia)
    r = kine_a.post("/paciente/1/eliminar")
    assert r.status_code == 302
    assert borrados == []                                   # ningun DELETE: solo se marca inactivo
    assert [s["id"] for s in fake_db.rows("Sesiones")] == [1, 2]
    assert [r_["id"] for r_ in fake_db.rows("Rutinas")] == [1, 2, 3]


# ------------------------------------------------------- H5: la clave temporal no se pierde
def test_usuario_nuevo_muestra_la_clave_aunque_falle_el_listado(admin, fake_db):
    set_repo(RepoSinListado(fake_db))
    r = admin.post("/usuarios/nuevo", data={"nombre_completo": "Nueva Persona", "username": "nueva.persona",
                                            "rol": "Kinesiologo"})
    html = texto(r)
    assert r.status_code == 200
    assert fake_db.usuario("nueva.persona") is not None
    assert "Contraseña temporal creada" in html and "data-secret" in html
    assert "no pudimos mostrar la lista" in html
    assert r.headers["Cache-Control"] == "no-store"


def test_usuario_restablecer_muestra_la_clave_aunque_falle_el_listado(admin, fake_db):
    set_repo(RepoSinListado(fake_db))
    antes = fake_db.usuario("kineb")["password"]
    r = admin.post("/usuarios/3/restablecer")
    html = texto(r)
    assert r.status_code == 200 and "data-secret" in html and "no pudimos mostrar la lista" in html
    assert fake_db.usuario("kineb")["password"] != antes
    assert fake_db.usuario("kineb")["debe_cambiar_password"] is True


def test_listado_caido_sin_clave_sigue_dando_500(admin, fake_db):
    set_repo(RepoSinListado(fake_db))
    r = admin.get("/usuarios")
    assert r.status_code == 500 and "No pudimos cargar los usuarios" in texto(r)


# ------------------------------------------------------- H8: tope de largo de contrasena
def test_politica_rechaza_mas_de_128_y_acepta_128():
    assert auth.MAX_LARGO_PASSWORD == 128
    assert auth.validate_password_policy("a1" * 64) == []
    assert auth.validate_password_policy("a1" * 64 + "x") == ["La contraseña no puede superar 128 caracteres."]


def test_login_con_clave_enorme_no_hashea_y_da_el_mensaje_unico(client, monkeypatch):
    def prohibido(*_a, **_k):
        raise AssertionError("no debe hashear ni verificar")
    monkeypatch.setattr(ctrl, "verify_and_upgrade", prohibido)
    monkeypatch.setattr(ctrl, "check_password", prohibido)
    r = login(client, "admin", "a" * 129)
    assert r.status_code == 200 and "Usuario o contraseña incorrectos." in texto(r)
    assert client.get("/administrador_main").status_code == 302


def test_cambiar_password_rechaza_nueva_de_mas_de_128(kine_a, fake_db):
    antes = fake_db.usuario("kinea")["password"]
    larga = "a1" * 64 + "x"
    r = kine_a.post("/perfil/contrasena", data={"password_actual": CLAVES["kinea"], "password_nueva": larga,
                                                "password_repite": larga})
    assert r.status_code == 400 and "La contraseña no puede superar 128 caracteres." in texto(r)
    assert fake_db.usuario("kinea")["password"] == antes


def test_cambiar_password_con_actual_enorme_no_hashea(kine_a, fake_db, monkeypatch):
    def prohibido(*_a, **_k):
        raise AssertionError("no debe verificar")
    monkeypatch.setattr(perfil_bp, "verify_and_upgrade", prohibido)
    r = kine_a.post("/perfil/contrasena", data={"password_actual": "x" * 500, "password_nueva": "nuevaClave99",
                                                "password_repite": "nuevaClave99"})
    assert r.status_code == 400 and "La contraseña actual no es correcta." in texto(r)


# ------------------------------------------------ [T4] ids que no caben en un bigint
@pytest.mark.parametrize("metodo,ruta", [("get", "/editar_ejercicio/99999999999999999999"),
                                         ("post", "/eliminar_ejercicio/99999999999999999999"),
                                         ("post", "/editar_ejercicio/99999999999999999999/incompatibilidades")])
def test_un_id_de_ejercicio_gigante_es_404_y_no_500(admin, metodo, ruta):
    assert getattr(admin, metodo)(ruta).status_code == 404


@pytest.mark.parametrize("metodo,ruta", [("get", "/sesion/99999999999999999999/editar"),
                                         ("post", "/sesion/99999999999999999999/eliminar"),
                                         ("post", "/paciente/99999999999999999999/sesiones")])
def test_un_id_de_sesion_o_paciente_gigante_es_404_y_no_500(login_as, metodo, ruta):
    assert getattr(login_as("kinea"), metodo)(ruta).status_code == 404
