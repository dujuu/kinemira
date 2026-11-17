"""Panel del kinesiologo: todos sus pacientes en una sola vista y sus datos en Excel.

Responde «¿a quien miro primero?» con lo que el sistema ya guarda: adherencia, volumen y calidad semana a semana, y los ejercicios
de fuerza que convendria ajustar. Las reglas viven en ``services/panel_kine.py``; aqui solo se lee de la base y se entrega.

Es del kinesiologo y solo ve SUS pacientes (``listar_pacientes_de``): ni el administrador ni otro kinesiologo. Contiene datos de
salud, asi que el Excel se baja como archivo, sin cache, con limite de descargas y con la descarga en la auditoria."""

import logging
from datetime import datetime, time

from flask import Blueprint, current_app, flash, redirect, url_for
from flask_login import current_user, login_required

from app.auth import roles_required
from app.blueprints.seguimiento import XLSX, descarga
from app.constants import MSG_CARGA_ERROR
from app.extensions import limiter
from app.pagina import pagina
from app.repositories import get_repo
from app.services import adherencia, panel, panel_kine
from app.services.progresion import NOTA
from app.settings import get_settings
from app.utils import formato, xlsx_reporte

log = logging.getLogger(__name__)
bp = Blueprint("panel", __name__)


def _cargar():
    """``(filas, resumen del grupo)`` de los pacientes del kinesiologo en sesion: tres consultas, no una por paciente."""
    repo, hoy = get_repo(), formato.hoy()
    pacientes = repo.listar_pacientes_de(current_user.id)
    ids = [p["id_paciente"] for p in pacientes]
    estados = adherencia.de_pacientes(repo, ids, hoy, get_settings().adherencia_dias_sin_actividad)
    desde = datetime.combine(panel.inicio_de_ventana(hoy), time.min, tzinfo=formato.ZONA).isoformat()
    registros = panel_kine.agrupar_por_paciente(repo.listar_registros_recientes_de(ids, desde))
    filas = panel_kine.filas(pacientes, registros, estados, hoy)
    return filas, panel_kine.resumen_del_grupo(filas)


def _visible(f):
    """Solo lo que la pantalla muestra (no las semanas completas ni el texto de cada sugerencia: eso va en el Excel)."""
    return {"id": f["id"], "nombre": f["nombre"], "edad": f["edad"], "adherencia": f["adherencia"], "nivel": f["nivel"],
            "motivos": f["motivos"], "sesiones_semana": f["sesiones_semana"], "series_ventana": f["series_ventana"],
            "ultima_actividad": f["ultima_actividad"], "calidad_reciente": f["calidad_reciente"], "lugares": f["lugares"],
            "tendencia_volumen": f["tendencia_volumen"], "tendencia_calidad": f["tendencia_calidad"],
            "sugerencias": [{"nombre": s["nombre"], "accion": s["accion"], "titulo": s["titulo"]} for s in f["sugerencias"]],
            "mini": f["mini"]}


@bp.route("/panel", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def resumen():
    try:
        filas, grupo = _cargar()
    except Exception:
        log.exception("Error al armar el panel de pacientes del usuario %s", current_user.id)
        flash(MSG_CARGA_ERROR, "danger")
        return pagina("PanelKine", "Panel de pacientes", css=["css/paciente.css"], filas=[], grupo=None, error_carga=True,
                      semanas=panel.SEMANAS, nota=NOTA), 500
    return pagina("PanelKine", "Panel de pacientes", css=["css/paciente.css"], filas=[_visible(f) for f in filas], grupo=grupo,
                  error_carga=False, semanas=panel.SEMANAS, nota=NOTA)


@bp.route("/panel/datos.xlsx", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@limiter.limit(lambda: current_app.config["LIMITE_REPORTE"])
def datos_xlsx():
    """El panel completo en Excel: una fila por paciente, una por paciente y semana, y las sugerencias."""
    ahora = formato.ahora()
    try:
        filas, grupo = _cargar()
        contenido = xlsx_reporte.grupo(filas, grupo, current_user.nombre_completo, ahora)
    except Exception:
        log.exception("Error al generar el Excel del panel del usuario %s", current_user.id)
        flash(MSG_CARGA_ERROR, "danger")
        return redirect(url_for("panel.resumen"))
    return descarga(contenido, XLSX, xlsx_reporte.nombre_de_archivo_grupo(ahora))
