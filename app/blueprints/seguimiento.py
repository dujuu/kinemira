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
from app.forms.observaciones import AnulacionForm, ObservacionForm
from app.repositories import get_repo
from app.services import adherencia, reporte
from app.settings import get_settings
from app.utils import formato, pdf_reporte, xlsx_reporte

log = logging.getLogger(__name__)
bp = Blueprint("seguimiento", __name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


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
    flash(f"Observación guardada en la ficha de {paciente['nombre_completo']}.", "success")
    return redirect(url_ficha(id_paciente, "evolucion"))


def _anular(anular, id_fila, id_paciente, que):
    """Anula con motivo y deja el aviso. ``anular``: metodo del repositorio; ``que``: «observación» | «evaluación»."""
    form = AnulacionForm(request.form)
    if not form.validate():
        flash(next(iter(forms.errores(form).values())), "danger")
        return
    try:
        fila = anular(id_fila, id_paciente, current_user.id, form.motivo.data)
    except Exception:
        log.exception("Error al anular la %s %s del paciente %s", que, id_fila, id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return
    if fila is None:
        flash(f"Esa {que} no está en esta ficha o ya estaba anulada.", "warning")
    else:
        flash(f"La {que} quedó anulada: sigue a la vista con el motivo, pero ya no cuenta.", "success")


@bp.route("/paciente/<int:id_paciente>/observaciones/<int:id_observacion>/anular", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def anular_observacion(id_paciente, id_observacion):
    _anular(get_repo().anular_observacion, id_observacion, id_paciente, "observación")
    return redirect(url_ficha(id_paciente, "evolucion"))


@bp.route("/paciente/<int:id_paciente>/registros/<int:id_registro>/anular", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def anular_registro(id_paciente, id_registro):
    """Una evaluacion hecha a otra persona: deja de contar en la evolucion, la adherencia y los reportes, y se ve tachada en el historial."""
    _anular(get_repo().anular_registro, id_registro, id_paciente, "evaluación")
    return redirect(url_ficha(id_paciente, "historial", max(request.form.get("pagina", 1, type=int), 1)))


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
    manana = (hoy + timedelta(days=1)).isoformat()
    try:
        ya_ajustado = vigente.get("fecha_termino") == hoy.isoformat() and any(
            a.get("fecha_inicio") == manana for a in repo.listar_asignaciones_de(id_paciente))
    except Exception:
        ya_ajustado = False                    # si no se pudo mirar, se intenta: la base rechaza el solapamiento sin dañar nada
    if ya_ajustado:                            # doble clic, o volver atras y repetir: la base lo rechazaria con un error confuso
        flash("El plan ya se ajustó hoy. La cápsula nueva rige desde mañana: edítala desde la pestaña Programa.", "warning")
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


def _datos_del_reporte(repo, id_paciente, ahora):
    """Lo que necesitan el PDF y el Excel del paciente: el diccionario del reporte y las series guardadas (una sola lectura)."""
    paciente = repo.get_paciente(id_paciente)
    limitacion = next((x["nombre"] for x in repo.listar_limitaciones() if x["id"] == paciente.get("fk_id_limitacion")), None)
    hoy = ahora.date()
    vigente = repo.get_asignacion_vigente(id_paciente, hoy.isoformat())
    registros = repo.listar_registros_para_evolucion(id_paciente)
    datos = reporte.armar(
        paciente, limitacion, current_user.nombre_completo, vigente,
        adherencia.de_paciente(repo, id_paciente, hoy, get_settings().adherencia_dias_sin_actividad),
        registros, repo.listar_observaciones_de(id_paciente, limite=200, con_anuladas=False), ahora)
    return datos, registros


def descarga(contenido, tipo, nombre):
    """Respuesta de un archivo con datos de salud: se baja como archivo y no se guarda en ninguna cache."""
    return Response(contenido, mimetype=tipo, headers={"Content-Disposition": f'attachment; filename="{nombre}"',
                                                       "Cache-Control": "no-store, private", "Pragma": "no-cache"})


@bp.route("/paciente/<int:id_paciente>/reporte.pdf", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
@limiter.limit(lambda: current_app.config["LIMITE_REPORTE"])
def reporte_pdf(id_paciente):
    """HU-26: reporte de progreso en PDF. Solo el kinesiologo a cargo (ni otro kinesiologo ni el administrador); contiene datos de
    salud, por eso se descarga como archivo, no se guarda en cache y su descarga queda en la auditoria."""
    ahora = formato.ahora()
    try:
        datos, _ = _datos_del_reporte(get_repo(), id_paciente, ahora)
        contenido = pdf_reporte.generar(datos)
    except Exception:
        log.exception("Error al generar el reporte del paciente %s", id_paciente)
        flash(MSG_CARGA_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "evolucion"))
    return descarga(contenido, "application/pdf", reporte.nombre_de_archivo(id_paciente, ahora))


@bp.route("/paciente/<int:id_paciente>/datos.xlsx", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
@limiter.limit(lambda: current_app.config["LIMITE_REPORTE"])
def datos_xlsx(id_paciente):
    """Los mismos datos del reporte en Excel (una hoja por tema, numeros como numeros) para ordenarlos, filtrarlos o graficarlos.
    Mismas reglas que el PDF: solo el kinesiologo a cargo, como archivo, sin cache y con la descarga en la auditoria."""
    ahora = formato.ahora()
    try:
        datos, registros = _datos_del_reporte(get_repo(), id_paciente, ahora)
        contenido = xlsx_reporte.paciente(datos, registros)
    except Exception:
        log.exception("Error al generar el Excel del paciente %s", id_paciente)
        flash(MSG_CARGA_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "evolucion"))
    return descarga(contenido, XLSX, xlsx_reporte.nombre_de_archivo_paciente(id_paciente, ahora))
