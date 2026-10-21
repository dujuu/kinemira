"""Rutinas de un paciente y catalogo de ejercicios para armarlas."""

import logging

from flask import Blueprint, flash, redirect, render_template, request
from flask_login import login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import render_ficha, rutina_autorizada, url_ficha
from app.constants import MSG_CARGA_ERROR, MSG_GUARDADO_ERROR, MSG_REVISA
from app.forms.pacientes import RutinaForm
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("rutinas", __name__)


@bp.route("/paciente/<int:id_paciente>/rutinas", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def nueva(id_paciente):
    form = RutinaForm(request.form)
    paciente = get_repo().get_paciente(id_paciente)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return render_ficha(paciente, "rutinas", status=400,
                            val_rutina=forms.valores(form), err_rutina=forms.errores(form))
    try:
        get_repo().crear_rutina({**form.datos(), "fk_id_paciente": id_paciente})
    except Exception:
        log.exception("Error al crear una rutina del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return render_ficha(paciente, "rutinas", status=500, val_rutina=forms.valores(form))
    flash("Rutina creada.", "success")
    return redirect(url_ficha(id_paciente, "rutinas"))


@bp.route("/rutina/<int:id_rutina>/eliminar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def eliminar(id_rutina):
    id_paciente = rutina_autorizada(id_rutina).get("fk_id_paciente")
    try:
        get_repo().eliminar_rutina(id_rutina)
    except Exception:
        log.exception("Error al eliminar la rutina %s", id_rutina)
        flash("No pudimos eliminar la rutina. Intenta de nuevo.", "danger")
    else:
        flash("Rutina eliminada.", "success")
    return redirect(url_ficha(id_paciente, "rutinas"))


# Catalogo de solo lectura: la asignacion de ejercicios a la rutina aun no existe en el modelo de datos.
@bp.route("/seleccionar_ejercicio/<int:id_rutina>", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def seleccionar_ejercicio(id_rutina):
    rutina = rutina_autorizada(id_rutina)
    id_paciente = rutina.get("fk_id_paciente")
    repo = get_repo()
    ejercicios, status = [], 200
    try:
        ejercicios = repo.listar_ejercicios()
    except Exception:
        log.exception("Error al cargar el catálogo de ejercicios")
        flash(MSG_CARGA_ERROR, "danger")
        status = 500
    return render_template("views/kine/CRUDrutinas/elegirEjercicio.html", ejercicios=ejercicios, rutina=rutina,
                           paciente=repo.get_paciente(id_paciente),
                           url_ficha=url_ficha(id_paciente, "rutinas")), status
