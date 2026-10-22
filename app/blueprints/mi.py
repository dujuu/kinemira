"""Pantallas de la persona mayor (rol «Paciente»).

Ninguna ruta lleva el id de un paciente en la URL: todo se saca de la sesion (``current_user.fk_id_paciente``), asi
una persona mayor no puede alcanzar la informacion de otra cambiando un numero en la direccion."""

import logging

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required, logout_user

from app.auditoria import marcar_paciente
from app.auth import roles_required
from app.constants import ROL_PACIENTE
from app.blueprints import _recorrido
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


def _primer_nombre(paciente):
    return (paciente.get("nombre_completo") or "").split(" ")[0]


@bp.route("", methods=["GET"])
@login_required
@roles_required(ROL_PACIENTE)
def inicio():
    """Su capsula de hoy: la secuencia completa, en cual va y, si ya termino, un mensaje claro (HU-13)."""
    paciente = paciente_en_sesion()
    plan = _recorrido.cargar_plan(paciente["id_paciente"])
    return render_template("views/paciente/inicio.html", nombre=_primer_nombre(paciente), plan=plan)


@bp.route("/sesion", methods=["GET"])
@login_required
@roles_required(ROL_PACIENTE)
def sesion():
    """Pantalla que conduce la capsula (HU-15): el recorrido corre en el navegador y avanza solo."""
    paciente = paciente_en_sesion()
    plan = _recorrido.cargar_plan(paciente["id_paciente"])
    if plan is None or plan["resumen"]["terminada"] or not plan["pasos"]:
        flash("Hoy no tienes ejercicios por hacer.", "success" if plan else "info")
        return redirect(url_for("mi.inicio"))
    return render_template("views/paciente/sesion.html", nombre=_primer_nombre(paciente),
                           plan=_recorrido.plan_cliente(plan), capsula=plan["capsula"])


@bp.route("/sesion/token", methods=["POST"])
@login_required
@roles_required(ROL_PACIENTE)
def token():
    return _recorrido.responder_token(paciente_en_sesion()["id_paciente"], "autoguiado")


@bp.route("/sesion/paso", methods=["POST"])
@login_required
@roles_required(ROL_PACIENTE)
def paso():
    paciente_en_sesion()
    return _recorrido.responder_paso("autoguiado")


@bp.route("/salir", methods=["POST"])
@login_required
@roles_required(ROL_PACIENTE)
def salir():
    logout_user()
    return redirect(url_for("ingreso.formulario"))
