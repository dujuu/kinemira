"""Catalogo de ejercicios (solo Administrador)."""

import logging

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.auth import roles_required
from app.constants import MSG_GUARDADO_ERROR
from app.forms.ejercicios import EjercicioForm
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("ejercicios", __name__)


@bp.route("/listar_ejercicios", methods=["GET", "POST"])
@login_required
@roles_required("Administrador")
def listar():
    if request.method == "POST":
        form = EjercicioForm(request.form)
        if not form.validate():
            flash(next(iter(form.errors.values()))[0], "danger")
        else:
            try:
                # El autor es siempre el usuario en sesion, no un valor del formulario.
                get_repo().crear_ejercicio({**form.datos(), "fk_id_usuario": current_user.id})
            except Exception:
                log.exception("Error al crear un ejercicio")
                flash(MSG_GUARDADO_ERROR, "danger")
        return redirect(url_for("ejercicios.listar"))
    return render_template("views/admin/CRUDejercicios/listarEjercicios.html",
                           ejercicios=get_repo().listar_ejercicios())


@bp.route("/eliminar_ejercicio/<int:id_ejercicio>", methods=["POST"])
@login_required
@roles_required("Administrador")
def eliminar(id_ejercicio):
    get_repo().eliminar_ejercicio(id_ejercicio)
    flash("Ejercicio eliminado exitosamente", "danger")
    return redirect(url_for("ejercicios.listar"))


@bp.route("/editar_ejercicio/<int:id_ejercicio>", methods=["GET", "POST"])
@login_required
@roles_required("Administrador")
def editar(id_ejercicio):
    repo = get_repo()
    ejercicio = repo.get_ejercicio(id_ejercicio)
    if ejercicio is None:
        abort(404)
    if request.method == "POST":
        form = EjercicioForm(request.form)
        if not form.validate():
            flash(next(iter(form.errors.values()))[0], "danger")
            return redirect(url_for("ejercicios.editar", id_ejercicio=id_ejercicio))
        # El autor original no cambia al editar.
        datos = {k: v for k, v in form.datos().items() if k != "fk_id_usuario"}
        try:
            repo.actualizar_ejercicio(id_ejercicio, datos)
        except Exception:
            log.exception("Error al editar el ejercicio %s", id_ejercicio)
            flash(MSG_GUARDADO_ERROR, "danger")
            return redirect(url_for("ejercicios.editar", id_ejercicio=id_ejercicio))
        return redirect(url_for("ejercicios.listar"))
    return render_template("views/admin/CRUDejercicios/editarEjercicio.html", ejercicio=ejercicio)
