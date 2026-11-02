"""Mi perfil: datos propios y cambio de contrasena."""

import logging

from flask import Blueprint, current_app, flash, redirect, request, session, url_for
from flask_login import current_user, login_required, logout_user

from app import forms
from app.auth import (MAX_LARGO_PASSWORD, MSG_PASSWORD_LARGA, hash_password, roles_required, validate_password_policy,
                      verify_and_upgrade)
from app.constants import MSG_GUARDADO_ERROR, MSG_PASSWORD_TEMPORAL, MSG_REVISA
from app.extensions import limiter
from app.forms.usuarios import PerfilForm
from app.pagina import pagina
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("perfil", __name__)


def _render_perfil(errores_nombre=None, errores_password=None, nombre=None, status=200):
    fila = get_repo().get_usuario(current_user.id)
    if fila is None:
        logout_user()
        return redirect(url_for("auth.login"))
    if getattr(current_user, "debe_cambiar_password", False):
        pendientes = [m for _, m in session.get("_flashes", [])]
        if MSG_PASSWORD_TEMPORAL not in pendientes:
            flash(MSG_PASSWORD_TEMPORAL, "info")
    # Solo lo que la pantalla muestra: la fila de la base trae también el hash de la contraseña.
    usuario = {k: fila.get(k) for k in ("nombre_completo", "username", "rol", "activo", "creado_en", "ultimo_acceso")}
    return pagina("Perfil", "Mi perfil", usuario=usuario,
                  nombre=fila.get("nombre_completo") if nombre is None else nombre,
                  errores_nombre=errores_nombre or {}, errores_password=errores_password or {}), status


@bp.route("/perfil", methods=["GET", "POST"])
@login_required
@roles_required("Administrador", "Kinesiologo")      # la persona mayor no tiene contraseña que cambiar
def ver():
    if request.method == "GET":
        return _render_perfil()
    form = PerfilForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return _render_perfil(errores_nombre=forms.errores(form), nombre=form.nombre_completo.data, status=400)
    nombre = form.nombre_completo.data
    try:
        get_repo().actualizar_usuario(current_user.id, nombre_completo=nombre)
    except Exception:
        log.exception("Error al guardar el nombre del usuario %s", current_user.id)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_perfil(nombre=nombre, status=500)
    flash("Tus datos se guardaron.", "success")
    return redirect(url_for("perfil.ver"))


def _errores_cambio_password(fila, actual, nueva, repite):
    if len(actual) > MAX_LARGO_PASSWORD or not verify_and_upgrade(fila.get("password"), actual)[0]:
        return {"password_actual": "La contraseña actual no es correcta."}
    problemas = validate_password_policy(nueva, fila.get("username"), fila.get("password"))
    if len(nueva) > MAX_LARGO_PASSWORD:
        return {"password_nueva": MSG_PASSWORD_LARGA}
    if any("distinta" in p for p in problemas):
        return {"password_nueva": "La nueva contraseña debe ser distinta de la actual."}
    if problemas:
        return {"password_nueva": "La nueva contraseña no cumple los requisitos."}
    if nueva != repite:
        return {"password_repite": "Las contraseñas no coinciden."}
    return {}


@bp.route("/perfil/contrasena", methods=["POST"])
@login_required
@roles_required("Administrador", "Kinesiologo")
@limiter.limit(lambda: current_app.config["LIMITE_CAMBIO_PASSWORD"])
def cambiar_password():
    repo = get_repo()
    fila = repo.get_usuario_con_clave(current_user.id)      # hay que verificar la contrasena actual
    if fila is None:
        logout_user()
        return redirect(url_for("auth.login"))
    nueva = request.form.get("password_nueva") or ""
    errores = _errores_cambio_password(
        fila, request.form.get("password_actual") or "", nueva, request.form.get("password_repite") or "")
    if errores:
        flash(MSG_REVISA, "danger")
        return _render_perfil(errores_password=errores, status=400)
    try:
        repo.actualizar_password(fila["id"], hash_password(nueva), debe_cambiar=False)
    except Exception:
        log.exception("Error al cambiar la contrasena del usuario %s", fila.get("id"))
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_perfil(status=500)
    flash("Tu contraseña se cambió correctamente.", "success")
    return redirect(url_for("perfil.ver"))
