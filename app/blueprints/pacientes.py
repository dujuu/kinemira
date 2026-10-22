"""Pacientes del kinesiologo y su ficha."""

import logging

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import (PACIENTE_VACIO, opciones, render_ficha, url_ficha)
from app.constants import GENEROS, MSG_GUARDADO_ERROR, MSG_REVISA, PESTANAS_FICHA
from app.forms.pacientes import PacienteForm
from app.repositories import get_repo
from app.utils import formato
from app.utils.texto import normalizar

log = logging.getLogger(__name__)
bp = Blueprint("pacientes", __name__)


def _limitacion_enviada(form):
    """fk_id_limitacion solo si el formulario lo envia como entero positivo; si no, None."""
    bruto = (form.get("fkIdLimitacion") or "").strip()
    return bruto if bruto.isdigit() and int(bruto) > 0 else None


def _render_listado(filas, q, error_carga=False, status=200):
    return render_template("views/kine/CRUDpacientes/listarPacientes.html", filas=filas, q=q,
                           error_carga=error_carga, total=len(filas)), status


@bp.route("/pacientes", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def listar():
    q = (request.args.get("q") or "").strip()[:100]
    try:
        lista = get_repo().listar_pacientes_de(current_user.id)
    except Exception:
        log.exception("Error al listar los pacientes del usuario %s", current_user.id)
        flash("No pudimos cargar tus pacientes. Intenta de nuevo.", "danger")
        return _render_listado([], q, error_carga=True, status=500)
    if q:
        termino = normalizar(q)
        lista = [p for p in lista if termino in normalizar(p.get("nombre_completo"))]
    lista = sorted(lista, key=lambda p: (normalizar(p.get("nombre_completo")), p.get("id_paciente") or 0))
    filas = [{"id": p.get("id_paciente"), "nombre": p.get("nombre_completo") or "Sin nombre",
              "edad": formato.edad_texto(p.get("fecha_nacimiento"), vacio="No registrada")} for p in lista]
    return _render_listado(filas, q)


def _render_form(valores, errores=None, status=200):
    return render_template("views/kine/CRUDpacientes/formPaciente.html", valores=valores,
                           errores=errores or {}, generos=opciones(GENEROS),
                           hoy=formato.hoy().isoformat()), status


@bp.route("/pacientes/nuevo", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
def nuevo():
    if request.method == "GET":
        return _render_form(PACIENTE_VACIO)
    form = PacienteForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return _render_form(forms.valores(form), forms.errores(form), status=400)
    datos = form.datos()
    # El dueño es siempre el usuario en sesion; fkIdKinesiologo del cliente se ignora.
    datos["fk_id_kinesiologo"] = datos["creado_por"] = current_user.id
    datos["fk_id_limitacion"] = _limitacion_enviada(request.form) or "1"
    try:
        creado = get_repo().crear_paciente(datos)
    except Exception:
        log.exception("Error al registrar un paciente")
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_form(forms.valores(form), status=500)
    flash(f"Paciente registrado: {datos['nombre_completo']}.", "success")
    id_nuevo = (creado or {}).get("id_paciente")
    return redirect(url_ficha(id_nuevo) if id_nuevo else url_for("pacientes.listar"))


@bp.route("/paciente/<int:id_paciente>", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def ficha(id_paciente):
    paciente = get_repo().get_paciente(id_paciente)
    pestana = request.args.get("pestana", "datos")
    return render_ficha(paciente, pestana if pestana in PESTANAS_FICHA else "datos")


@bp.route("/paciente/<int:id_paciente>/editar", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def editar(id_paciente):
    paciente = get_repo().get_paciente(id_paciente)
    if request.method == "GET":
        return render_ficha(paciente, edicion=True)
    form = PacienteForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return render_ficha(paciente, edicion=True, status=400,
                            val_paciente=forms.valores(form), err_paciente=forms.errores(form))
    datos = form.datos()
    # Nunca se envia fk_id_kinesiologo (el dueño no cambia). fk_id_limitacion solo si el
    # formulario lo envia validado; si no, se conserva el valor existente.
    limitacion = _limitacion_enviada(request.form)
    if limitacion:
        datos["fk_id_limitacion"] = limitacion
    try:
        get_repo().actualizar_paciente(id_paciente, datos)
    except Exception:
        log.exception("Error al editar el paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return render_ficha(paciente, edicion=True, status=500, val_paciente=forms.valores(form))
    flash(f"Datos de {datos['nombre_completo']} guardados.", "success")
    return redirect(url_ficha(id_paciente))


@bp.route("/paciente/<int:id_paciente>/eliminar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def eliminar(id_paciente):
    repo = get_repo()
    nombre = (repo.get_paciente(id_paciente) or {}).get("nombre_completo") or "el paciente"
    try:
        repo.inactivar_paciente(id_paciente, current_user.id)
    except Exception:
        log.exception("Error al dar de baja al paciente %s", id_paciente)
        flash("No pudimos eliminar al paciente. Intenta de nuevo.", "danger")
        return redirect(url_ficha(id_paciente))
    flash(f"Paciente eliminado: {nombre}. Su historial clínico se conserva.", "success")
    return redirect(url_for("pacientes.listar"))
