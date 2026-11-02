"""Seguimiento del paciente (HU-25): observaciones fechadas y ajuste del plan sin perder el historial.

La evolucion en si (HU-23) se ve en la pestaña «Evolución» de la ficha; aqui viven las dos acciones que la acompañan: anotar
lo que el kinesiologo observa y ajustar la capsula tras ver los resultados. Tambien el reporte descargable (HU-26)."""

import logging
from datetime import timedelta

from flask import Blueprint, Response, current_app, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import render_ficha, url_ficha
from app.constants import MSG_CARGA_ERROR, MSG_GUARDADO_ERROR, MSG_REVISA
from app.extensions import limiter
from app.forms.observaciones import ObservacionForm
from app.repositories import get_repo
from app.services import adherencia, reporte
from app.settings import get_settings
from app.utils import formato, pdf_reporte

log = logging.getLogger(__name__)
bp = Blueprint("seguimiento", __name__)


@bp.route("/paciente/<int:id_paciente>/observaciones", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def observar(id_paciente):
    paciente = get_repo().get_paciente(id_paciente)
    form = ObservacionForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return render_ficha(paciente, "evolucion", status=400, val_observacion=forms.valores(form),
                            err_observacion=forms.errores(form))
    try:
        get_repo().crear_observacion(id_paciente, current_user.id, form.texto.data, formato.hoy())
    except Exception:
        log.exception("Error al guardar la observacion del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return render_ficha(paciente, "evolucion", status=500, val_observacion=forms.valores(form))
    flash("Observación guardada.", "success")
    return redirect(url_ficha(id_paciente, "evolucion"))


@bp.route("/paciente/<int:id_paciente>/programa/ajustar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def ajustar(id_paciente):
    """Ajustar el plan: la capsula vigente se copia, la asignacion vieja se cierra HOY y la copia rige desde manana.
    El plan anterior (y lo que el paciente hizo bajo el) queda intacto; el kinesiologo edita la copia."""
    repo = get_repo()
    hoy = formato.hoy()
    vigente = repo.get_asignacion_vigente(id_paciente, hoy.isoformat())
    if vigente is None:
        flash("El paciente no tiene una cápsula vigente que ajustar.", "warning")
        return redirect(url_ficha(id_paciente, "evolucion"))
    nombre_original = (vigente.get("Capsulas") or {}).get("nombre") or "Cápsula"
    nombre = f"{nombre_original} (ajuste {hoy.strftime('%d-%m-%Y')})"[:100]
    try:
        nuevo = repo.ajustar_plan(vigente["id"], current_user.id, nombre, hoy)
    except Exception:
        log.exception("Error al ajustar el plan del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "evolucion"))
    inicio = hoy + timedelta(days=1)
    flash(f"Se creó «{nombre}» y rige desde el {inicio.strftime('%d-%m-%Y')}. La cápsula anterior quedó en el historial hasta hoy. "
          "Edita la nueva para hacer el ajuste.", "success")
    return redirect(url_for("capsulas.editar", id_capsula=nuevo["id_capsula"]))


@bp.route("/paciente/<int:id_paciente>/reporte.pdf", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
@limiter.limit(lambda: current_app.config["LIMITE_REPORTE"])
def reporte_pdf(id_paciente):
    """HU-26: reporte de progreso en PDF. Solo el kinesiologo a cargo (ni otro kinesiologo ni el administrador); contiene datos de
    salud, por eso se descarga como archivo, no se guarda en cache y su descarga queda en la auditoria."""
    repo = get_repo()
    ahora = formato.ahora()
    try:
        paciente = repo.get_paciente(id_paciente)
        limitacion = next((x["nombre"] for x in repo.listar_limitaciones() if x["id"] == paciente.get("fk_id_limitacion")), None)
        hoy = ahora.date()
        vigente = repo.get_asignacion_vigente(id_paciente, hoy.isoformat())
        datos = reporte.armar(
            paciente, limitacion, current_user.nombre_completo, vigente,
            adherencia.de_paciente(repo, id_paciente, hoy, get_settings().adherencia_dias_sin_actividad),
            repo.listar_registros_para_evolucion(id_paciente), repo.listar_observaciones_de(id_paciente, limite=200), ahora)
        contenido = pdf_reporte.generar(datos)
    except Exception:
        log.exception("Error al generar el reporte del paciente %s", id_paciente)
        flash(MSG_CARGA_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "evolucion"))
    return Response(contenido, mimetype="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{reporte.nombre_de_archivo(id_paciente, ahora)}"',
        "Cache-Control": "no-store, private", "Pragma": "no-cache"})
