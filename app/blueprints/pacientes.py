"""Pacientes del kinesiologo y su ficha."""

import logging
from datetime import datetime, timezone

from flask import Blueprint, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app import auditoria, forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import (PACIENTE_VACIO, opciones, opciones_limitaciones, opciones_sentidos, opciones_video, render_ficha,
                                   url_ficha, valores_de_paciente)
from app.constants import GENEROS, MSG_GUARDADO_ERROR, MSG_REVISA, PESTANAS_FICHA
from app.forms.pacientes import PacienteForm
from app.pagina import pagina
from app.repositories import get_repo
from app.services import adherencia, grabaciones
from app.settings import get_settings
from app.utils import formato
from app.utils.texto import normalizar

log = logging.getLogger(__name__)
MSG_FICHA_CAMBIO = ("No guardamos: esta ficha cambió en otra pestaña o en otro equipo mientras la tenías abierta. "
                    "Aquí están los datos vigentes; revisa y vuelve a hacer tu cambio.")
bp = Blueprint("pacientes", __name__)


def _render_listado(filas, q, error_carga=False, status=200):
    return pagina("PacientesLista", "Pacientes", css=["css/paciente.css"], filas=filas, q=q, error_carga=error_carga, total=len(filas)), status


def _adherencia_de(pacientes):
    """Estado de adherencia de cada paciente de la lista (HU-24). Si falla, la lista se ve igual, sin la marca."""
    try:
        return adherencia.de_pacientes(get_repo(), [p["id_paciente"] for p in pacientes], formato.hoy(),
                                       get_settings().adherencia_dias_sin_actividad)
    except Exception:
        log.exception("No se pudo calcular la adherencia de la lista de pacientes")
        return {}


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
    estados = _adherencia_de(lista)
    filas = [{"id": p.get("id_paciente"), "nombre": p.get("nombre_completo") or "Sin nombre",
              "edad": formato.edad_texto(p.get("fecha_nacimiento"), vacio="No registrada"),
              "adherencia": estados.get(p.get("id_paciente"))} for p in lista]
    return _render_listado(filas, q)


def _render_form(valores, errores=None, status=200):
    return pagina("PacienteNuevo", "Nuevo paciente", css=["css/paciente.css"], valores=valores, errores=errores or {}, generos=opciones(GENEROS),
                  limitaciones=opciones_limitaciones(), hoy=formato.hoy().isoformat(), **opciones_sentidos(), **opciones_video()), status


def _formulario():
    """Formulario del paciente con el catalogo vigente de limitaciones como opciones validas."""
    return PacienteForm.con_limitaciones(request.form, get_repo().listar_limitaciones())


def _auditar_video(cambio, id_paciente):
    """Deja en la auditoría que se autorizó o se retiró el video de este paciente (solo cuando cambió, no cada vez que se guarda)."""
    if cambio and id_paciente is not None:
        auditoria.registrar_cambio("pacientes.video_autorizado" if cambio == "autorizada" else "pacientes.video_retirado", id_paciente)


@bp.route("/pacientes/nuevo", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
def nuevo():
    if request.method == "GET":
        return _render_form(PACIENTE_VACIO)
    form = _formulario()
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return _render_form(forms.valores(form), forms.errores(form), status=400)
    datos = form.datos()
    # El dueño es siempre el usuario en sesion; fkIdKinesiologo del cliente se ignora.
    datos["fk_id_kinesiologo"] = datos["creado_por"] = current_user.id
    video, cambio = grabaciones.autorizacion(None, form.autoriza_video(), datetime.now(timezone.utc))
    datos.update(video)
    try:
        creado = get_repo().crear_paciente(datos)
    except Exception:
        log.exception("Error al registrar un paciente")
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_form(forms.valores(form), status=500)
    flash(f"Paciente registrado: {datos['nombre_completo']}.", "success")
    id_nuevo = (creado or {}).get("id_paciente")
    _auditar_video(cambio, id_nuevo)
    return redirect(url_ficha(id_nuevo) if id_nuevo else url_for("pacientes.listar"))


@bp.route("/paciente/<int:id_paciente>", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def ficha(id_paciente):
    paciente = get_repo().get_paciente(id_paciente)
    pestana = request.args.get("pestana", "datos")
    try:
        pagina = int(request.args.get("pagina", 1))
    except ValueError:
        pagina = 1
    return render_ficha(paciente, pestana if pestana in PESTANAS_FICHA else "datos", pagina=pagina)


@bp.route("/paciente/<int:id_paciente>/editar", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def editar(id_paciente):
    paciente = get_repo().get_paciente(id_paciente)
    if request.method == "GET":
        return render_ficha(paciente, edicion=True)
    form = _formulario()
    version = request.form.get("version")
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return render_ficha(paciente, edicion=True, status=400,
                            val_paciente={**forms.valores(form), "version": version}, err_paciente=forms.errores(form))
    if version and version != valores_de_paciente(paciente)["version"]:
        # El formulario manda TODOS los campos: guardar una pestaña vieja desharia lo que se cambio en otra (p. ej. volveria a
        # autorizar el video que la persona ya retiro).
        flash(MSG_FICHA_CAMBIO, "warning")
        return render_ficha(paciente, edicion=True, status=409)
    datos = form.datos()   # nunca trae fk_id_kinesiologo: el dueño no cambia
    video, cambio = grabaciones.autorizacion(paciente, form.autoriza_video(), datetime.now(timezone.utc))
    datos.update(video)
    try:
        get_repo().actualizar_paciente(id_paciente, datos)
    except Exception:
        log.exception("Error al editar el paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return render_ficha(paciente, edicion=True, status=500, val_paciente={**forms.valores(form), "version": version})
    _auditar_video(cambio, id_paciente)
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
        repo.revocar_accesos_de(id_paciente)   # el codigo de una ficha dada de baja no debe quedar «activo» en la base
    except Exception:
        log.exception("Error al dar de baja al paciente %s", id_paciente)
        flash("No pudimos eliminar al paciente. Intenta de nuevo.", "danger")
        return redirect(url_ficha(id_paciente))
    flash(f"Paciente eliminado: {nombre}. Su historial clínico se conserva.", "success")
    return redirect(url_for("pacientes.listar"))
