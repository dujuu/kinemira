"""Inicio y cierre de sesion, y el cambio obligatorio de contrasena temporal."""

import logging

from flask import Blueprint, current_app, flash, redirect, request, session, url_for
from flask_login import current_user, login_user, logout_user

from app.auth import MAX_LARGO_PASSWORD, check_password, hash_password, safe_next_url, verify_and_upgrade
from app.constants import (ROL_PACIENTE, MSG_CREDENCIALES, MSG_CUENTA_DESACTIVADA, MSG_LOGIN_ERROR, MSG_ROL_INVALIDO,
                           ROLES)
from app.extensions import limiter
from app.models import usuario_desde_fila
from app.pagina import pagina
from app.repositories import get_repo
from app.utils.web import home_url

log = logging.getLogger(__name__)
bp = Blueprint("auth", __name__)

# Hash de una contrasena inexistente: se verifica igual para que el tiempo de
# respuesta no delate si el usuario existe.
_HASH_FICTICIO = hash_password("contrasena-ficticia-1")
_EXENTOS_CAMBIO_PASSWORD = (None, "static", "perfil.ver", "perfil.cambiar_password", "auth.logout")


@bp.before_app_request
def exigir_cambio_de_password():
    if not current_user.is_authenticated or not getattr(current_user, "debe_cambiar_password", False):
        return None
    if request.endpoint in _EXENTOS_CAMBIO_PASSWORD:
        return None
    return redirect(url_for("perfil.ver"))


@bp.route("/")
def main():
    return redirect(url_for("auth.login"))


def _render_login(siguiente=None, username="", errores=None, foco_password=False):
    return pagina("Login", "Iniciar sesión", layout="simple", siguiente=siguiente, username=username,
                  errores=errores or {}, foco_password=foco_password)


def _credenciales_validas(repo, username, password):
    """Devuelve ``(fila, nuevo_hash)``; ``fila`` es None si no coinciden."""
    fila = repo.get_usuario_por_username(username)
    if fila:
        ok, nuevo_hash = verify_and_upgrade(fila.get("password"), password)
        return (fila if ok else None), nuevo_hash
    check_password(_HASH_FICTICIO, password)
    return None, None


def _clave_usuario():
    return "usuario:" + (request.form.get("nombreUsuario") or "").strip().lower()[:100]


# Dos frenos a la fuerza bruta: por IP (rapido) y por nombre de usuario (frena
# el ataque repartido en muchas IPs sin dejar fuera a la cuenta tras unos pocos
# errores). Los limites vienen de la configuracion.
@bp.route("/login", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["LIMITE_LOGIN_IP"], methods=["POST"])
@limiter.limit(lambda: current_app.config["LIMITE_LOGIN_USUARIO"], methods=["POST"], key_func=_clave_usuario)
def login():
    if current_user.is_authenticated:
        return redirect(home_url(getattr(current_user, "rol", None)))
    siguiente = safe_next_url(request.values.get("next"))
    if request.method == "GET":
        return _render_login(siguiente)

    username = (request.form.get("nombreUsuario") or "").strip()[:100]
    password = request.form.get("password") or ""
    errores = {}
    if not username:
        errores["username"] = "Ingresa tu usuario."
    if not password:
        errores["password"] = "Ingresa tu contraseña."
    if errores:
        return _render_login(siguiente, username, errores, foco_password=bool(username))
    if len(password) > MAX_LARGO_PASSWORD:
        flash(MSG_CREDENCIALES, "danger")
        return _render_login(siguiente, username, foco_password=True)

    repo = get_repo().como_servicio()      # aun no hay identidad: el ingreso es del servidor
    try:
        fila, nuevo_hash = _credenciales_validas(repo, username, password)
        if fila is None:
            flash(MSG_CREDENCIALES, "danger")
            return _render_login(siguiente, username, foco_password=True)
        if not fila.get("activo", True):
            flash(MSG_CUENTA_DESACTIVADA, "warning")
            return _render_login(siguiente, username, foco_password=True)
        if fila.get("rol") == ROL_PACIENTE:
            # La persona mayor no entra por aqui (su unica puerta es el codigo): misma respuesta que una clave mala.
            flash(MSG_CREDENCIALES, "danger")
            return _render_login(siguiente, username, foco_password=True)
        if fila.get("rol") not in ROLES:
            flash(MSG_ROL_INVALIDO, "danger")
            return _render_login(siguiente, username, foco_password=True)
        debe_cambiar = bool(fila.get("debe_cambiar_password", False))
        if nuevo_hash:
            repo.actualizar_password(fila["id"], nuevo_hash, debe_cambiar=debe_cambiar)
    except Exception:
        log.exception("Error al iniciar sesion")
        flash(MSG_LOGIN_ERROR, "danger")
        return _render_login(siguiente, username, foco_password=True)

    try:
        repo.registrar_acceso(fila["id"])
    except Exception:
        log.warning("No se pudo registrar el ultimo acceso del usuario %s", fila.get("id"))

    session.clear()      # nada de la cuenta anterior (tampoco su token CSRF) sirve para la que entra
    login_user(usuario_desde_fila(fila))
    if debe_cambiar:
        return redirect(url_for("perfil.ver"))
    return redirect(siguiente or home_url(fila["rol"]))


@bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    # Se vacia la sesion entera: con el token CSRF anterior, un formulario que quedo abierto en otra pestaña se guardaria
    # a nombre de quien entre despues en este mismo navegador.
    session.clear()
    flash("Cerraste sesión correctamente.", "success")
    return redirect(url_for("auth.login"))
