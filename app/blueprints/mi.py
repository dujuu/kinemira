"""Pantallas de la persona mayor (rol «Paciente»).

Ninguna ruta lleva el id de un paciente en la URL: todo se saca de la sesion (``current_user.fk_id_paciente``), asi
una persona mayor no puede alcanzar la informacion de otra cambiando un numero en la direccion."""

import logging

from flask import Blueprint, abort, flash, redirect, session, url_for
from flask_login import current_user, login_required, logout_user

from app.auditoria import marcar_paciente
from app.auth import roles_required
from app.constants import ROL_PACIENTE
from app.blueprints import _recorrido
from app.pagina import SCRIPTS_RECORRIDO, pagina
from app.repositories import get_repo
from app.services import frases_guia, perfil_sensorial, plan_paciente, resumen_dia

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


def _plan_visible(plan):
    """De la cápsula de hoy, solo lo que muestra la pantalla de inicio."""
    if plan is None:
        return None
    r = plan["resumen"]
    return {"capsula": {"nombre": plan["capsula"]["nombre"]},
            "pasos": [{"nombre": p["nombre"], "dosis_texto": p["dosis_texto"], "estado": p["estado"]} for p in plan["pasos"]],
            "resumen": {k: r.get(k) for k in ("terminada", "total", "actual_numero", "completados")}}


@bp.route("", methods=["GET"])
@login_required
@roles_required(ROL_PACIENTE)
def inicio():
    """Su capsula de hoy: la secuencia completa, en cual va y, si ya termino, un mensaje claro (HU-13)."""
    paciente = paciente_en_sesion()
    plan = _recorrido.cargar_plan(paciente["id_paciente"])
    return pagina("InicioPaciente", "Inicio", layout="paciente", nombre=_primer_nombre(paciente), plan=_plan_visible(plan),
                  acompanante=perfil_sensorial.ayudas(paciente)["acompanante"])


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
    ayudas = perfil_sensorial.ayudas(paciente)
    return pagina("SesionPaciente", "Tu ejercicio", layout="paciente", scripts=SCRIPTS_RECORRIDO + ["js/paciente/esqueleto.js"],
                  plan=_recorrido.plan_cliente(plan), frases=frases_guia.para_el_navegador(), voz=ayudas["voz"], ayudas=ayudas)


@bp.route("/resumen", methods=["GET"])
@login_required
@roles_required(ROL_PACIENTE)
def resumen():
    """Como le fue hoy (HU-21): ejercicios hechos, cuanto de cada uno y una comparacion simple con la vez anterior.
    Es una pagina completa del servidor, sin script: la entiende tambien un familiar que la mire."""
    paciente = paciente_en_sesion()
    plan = _recorrido.cargar_plan(paciente["id_paciente"])
    if plan is None or not plan["pasos"]:
        return redirect(url_for("mi.inicio"))
    repo = get_repo()
    previos = repo.listar_registros_previos(paciente["id_paciente"], {p["id_ejercicio"] for p in plan["pasos"]},
                                            plan_paciente.inicio_de_hoy())
    datos = resumen_dia.armar(frases_guia.cargar(), _primer_nombre(paciente), plan["pasos"], plan["resumen"],
                              plan["registros"], previos)
    return pagina("ResumenPaciente", "Cómo te fue", layout="paciente", resumen=datos)


@bp.route("/sesion/token", methods=["POST"])
@login_required
@roles_required(ROL_PACIENTE)
def token():
    paciente = paciente_en_sesion()
    return _recorrido.responder_token(paciente["id_paciente"], "autoguiado", paciente)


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
    session.clear()
    return redirect(url_for("ingreso.formulario"))
