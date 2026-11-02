"""Sesiones de un paciente: registrar, editar y eliminar."""

import logging

from flask import Blueprint, flash, redirect, request
from flask_login import current_user, login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import (opciones_evaluacion, render_ficha, sesion_autorizada, url_ficha,
                                   valores_de_sesion)
from app.constants import MSG_GUARDADO_ERROR, MSG_REVISA
from app.forms.pacientes import SesionForm
from app.pagina import pagina
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("sesiones", __name__)


@bp.route("/paciente/<int:id_paciente>/sesiones", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def nueva(id_paciente):
    form = SesionForm(request.form)
    paciente = get_repo().get_paciente(id_paciente)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return render_ficha(paciente, "sesiones", status=400,
                            val_sesion=forms.valores(form), err_sesion=forms.errores(form))
    datos = {**form.datos(), "fk_id_paciente": id_paciente, "creado_por": current_user.id}
    try:
        get_repo().crear_sesion(datos)
    except Exception:
        log.exception("Error al registrar una sesión del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return render_ficha(paciente, "sesiones", status=500, val_sesion=forms.valores(form))
    flash("Sesión registrada.", "success")
    return redirect(url_ficha(id_paciente, "sesiones"))


@bp.route("/sesion/<int:id_sesion>/editar", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
def editar(id_sesion):
    sesion = sesion_autorizada(id_sesion)
    id_paciente = sesion.get("fk_id_paciente")
    paciente = get_repo().get_paciente(id_paciente)

    def pantalla(valores, errores=None, status=200):
        return pagina("SesionEditar", "Editar sesión", css=["css/paciente.css"], sesion={"id": sesion["id"], "fecha": sesion.get("fecha")},
                      paciente={"nombre_completo": paciente.get("nombre_completo")}, valores=valores, errores=errores or {},
                      evaluaciones=opciones_evaluacion(), url_ficha=url_ficha(id_paciente, "sesiones")), status

    if request.method == "GET":
        return pantalla(valores_de_sesion(sesion))
    form = SesionForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return pantalla(forms.valores(form), forms.errores(form), 400)
    # idPaciente del formulario se ignora: una sesion no cambia de paciente.
    try:
        get_repo().actualizar_sesion(id_sesion, form.datos())
    except Exception:
        log.exception("Error al editar la sesión %s", id_sesion)
        flash(MSG_GUARDADO_ERROR, "danger")
        return pantalla(forms.valores(form), status=500)
    flash("Sesión actualizada.", "success")
    return redirect(url_ficha(id_paciente, "sesiones"))


@bp.route("/sesion/<int:id_sesion>/eliminar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def eliminar(id_sesion):
    id_paciente = sesion_autorizada(id_sesion).get("fk_id_paciente")
    try:
        get_repo().eliminar_sesion(id_sesion)
    except Exception:
        log.exception("Error al eliminar la sesión %s", id_sesion)
        flash("No pudimos eliminar la sesión. Intenta de nuevo.", "danger")
    else:
        flash("Sesión eliminada.", "success")
    return redirect(url_ficha(id_paciente, "sesiones"))
