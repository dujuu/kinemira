"""Programa del paciente: que capsula tiene asignada, con que vigencia y con que frecuencia."""

import logging

from flask import Blueprint, abort, flash, redirect, request
from flask_login import current_user, login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import render_ficha, url_ficha
from app.constants import FRECUENCIA_OTAGO, MSG_GUARDADO_ERROR, MSG_REVISA
from app.forms.capsulas import AsignacionForm
from app.repositories import get_repo
from app.services import asignaciones as reglas
from app.utils import formato
from app.utils.formato import a_fecha

log = logging.getLogger(__name__)
bp = Blueprint("programa", __name__)

_VALORES_VACIOS = {"fkIdCapsula": "", "fechaInicio": "", "fechaTermino": "", "frecuenciaSemanal": str(FRECUENCIA_OTAGO)}


def valores_vacios():
    return {**_VALORES_VACIOS, "fechaInicio": formato.hoy().isoformat()}


def _volver_con_error(id_paciente, paciente, valores, errores, status=400):
    return render_ficha(paciente, "programa", status=status, val_asignacion=valores, err_asignacion=errores)


@bp.route("/paciente/<int:id_paciente>/programa", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def asignar(id_paciente):
    repo = get_repo()
    paciente = repo.get_paciente(id_paciente)
    form = AsignacionForm(request.form)
    valido = form.validate()
    valores, errores = forms.valores(form), forms.errores(form)
    hoy = formato.hoy()

    capsula = repo.get_capsula(int(form.fkIdCapsula.data)) if form.fkIdCapsula.data and not errores.get("fkIdCapsula") else None
    if not errores.get("fkIdCapsula") and (capsula is None or str(capsula.get("fk_id_usuario")) != str(current_user.id)):
        errores["fkIdCapsula"] = "Selecciona una de tus cápsulas."       # solo se asignan las propias
    inicio, termino = a_fecha(form.fechaInicio.data), a_fecha(form.fechaTermino.data)
    if valido and not errores:
        mensaje = reglas.error_de_fechas(inicio, termino, hoy)
        if mensaje:
            errores["fechaTermino"] = mensaje
        else:
            choque = reglas.solapada_con(inicio, termino, repo.listar_asignaciones_de(id_paciente))
            if choque:
                errores["fechaInicio"] = (f"El paciente ya tiene la cápsula «{(choque.get('Capsulas') or {}).get('nombre', '')}» "
                                          f"del {reglas.descripcion_rango(choque)}. Las fechas no pueden solaparse.")
    if not valido or errores:
        flash(MSG_REVISA, "danger")
        return _volver_con_error(id_paciente, paciente, valores, errores)
    try:
        repo.crear_asignacion({"fk_id_capsula": capsula["id"], "fk_id_paciente": id_paciente,
                               "fecha_inicio": inicio.isoformat(), "fecha_termino": termino.isoformat(),
                               "frecuencia_semanal": form.frecuenciaSemanal.data, "creado_por": current_user.id})
    except Exception as error:
        if reglas.es_solapamiento(error):       # dos asignaciones a la vez: la base tiene la ultima palabra
            flash("Ese paciente ya tiene una cápsula en esas fechas.", "danger")
            return _volver_con_error(id_paciente, paciente, valores,
                                     {"fechaInicio": "Las fechas se solapan con otra cápsula del paciente."})
        log.exception("Error al asignar la capsula %s al paciente %s", capsula["id"], id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _volver_con_error(id_paciente, paciente, valores, {}, status=500)
    flash(f"Cápsula «{capsula['nombre']}» asignada.", "success")
    return redirect(url_ficha(id_paciente, "programa"))


def _asignacion_de(id_paciente, id_asignacion):
    """Asignacion del paciente de la URL; 404 si no existe o es de otro paciente (no se confia en la URL)."""
    asignacion = get_repo().get_asignacion(id_asignacion)
    if asignacion is None or str(asignacion.get("fk_id_paciente")) != str(id_paciente):
        abort(404)
    return asignacion


@bp.route("/paciente/<int:id_paciente>/programa/<int:id_asignacion>/finalizar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def finalizar(id_paciente, id_asignacion):
    asignacion = _asignacion_de(id_paciente, id_asignacion)
    hoy = formato.hoy()
    if reglas.estado(asignacion, hoy) != "vigente":
        flash("Solo se puede terminar una cápsula que está vigente.", "warning")
        return redirect(url_ficha(id_paciente, "programa"))
    try:
        get_repo().finalizar_asignacion(id_asignacion, hoy.isoformat())
    except Exception:
        log.exception("Error al terminar la asignacion %s", id_asignacion)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        flash("La cápsula terminó hoy. Queda en el historial del paciente.", "success")
    return redirect(url_ficha(id_paciente, "programa"))


@bp.route("/paciente/<int:id_paciente>/programa/<int:id_asignacion>/quitar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def quitar(id_paciente, id_asignacion):
    """Anula una asignacion que aun no empieza (no tiene datos clinicos asociados todavia)."""
    asignacion = _asignacion_de(id_paciente, id_asignacion)
    if reglas.estado(asignacion, formato.hoy()) != "futura":
        flash("Solo se puede quitar una asignación que aún no empieza.", "warning")
        return redirect(url_ficha(id_paciente, "programa"))
    try:
        get_repo().eliminar_asignacion(id_asignacion)
    except Exception:
        log.exception("Error al quitar la asignacion %s", id_asignacion)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        flash("Asignación quitada.", "success")
    return redirect(url_ficha(id_paciente, "programa"))
