"""Pantallas de la persona mayor (rol «Paciente»).

Ninguna ruta lleva el id de un paciente en la URL: todo se saca de la sesion (``current_user.fk_id_paciente``), asi
una persona mayor no puede alcanzar la informacion de otra cambiando un numero en la direccion."""

import logging

from flask import Blueprint, abort, redirect, render_template, url_for
from flask_login import current_user, login_required, logout_user

from app.auditoria import marcar_paciente
from app.auth import roles_required
from app.constants import ROL_PACIENTE
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("mi", __name__, url_prefix="/mi")


def paciente_en_sesion():
    """La ficha de la persona que inicio sesion; 404 si ya no existe o fue dada de baja."""
    id_paciente = getattr(current_user, "fk_id_paciente", None)
    paciente = get_repo().get_paciente(id_paciente) if id_paciente else None
    if paciente is None or paciente.get("activo", True) is False:
        abort(404)
    marcar_paciente(paciente["id_paciente"])
    return paciente


@bp.route("", methods=["GET"])
@login_required
@roles_required(ROL_PACIENTE)
def inicio():
    paciente = paciente_en_sesion()
    primer_nombre = (paciente.get("nombre_completo") or "").split(" ")[0]
    return render_template("views/paciente/inicio.html", nombre=primer_nombre)


@bp.route("/salir", methods=["POST"])
@login_required
@roles_required(ROL_PACIENTE)
def salir():
    logout_user()
    return redirect(url_for("ingreso.formulario"))
