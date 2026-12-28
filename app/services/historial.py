"""Historial de sesiones de un paciente: filas listas para mostrar (sin Flask ni base de datos)."""

import logging
from datetime import datetime, timezone

from app.constants import CATEGORIAS_EJERCICIO, POR_PAGINA
from app.services import grabaciones, lugar
from app.services.paginacion import paginar

log = logging.getLogger(__name__)

_CATEGORIAS = dict(CATEGORIAS_EJERCICIO)
_MOTIVOS = {"finalizada": "Finalizada", "desconexion": "Cortada (se cerró la pantalla)"}


def _plural(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def duracion_texto(segundos):
    """``mm:ss`` (o ``h:mm:ss``) de una duracion en segundos; guion si no hay dato."""
    try:
        total = round(float(segundos))
    except (TypeError, ValueError):
        return "—"
    horas, resto = divmod(total, 3600)
    minutos, seg = divmod(resto, 60)
    return f"{horas}:{minutos:02d}:{seg:02d}" if horas else f"{minutos}:{seg:02d}"


def alertas_de(registro):
    """Alertas de calidad que quedaron registradas en la sesion, en lenguaje claro."""
    alertas = []
    incompletas = registro.get("repeticiones_incompletas") or 0
    bruscos = registro.get("movimientos_bruscos") or 0
    asimetrias = registro.get("alertas_asimetria") or 0
    if incompletas:
        alertas.append(_plural(incompletas, "repetición incompleta", "repeticiones incompletas"))
    if bruscos:
        alertas.append(_plural(bruscos, "movimiento brusco", "movimientos bruscos"))
    if asimetrias:
        alertas.append(_plural(asimetrias, "aviso de asimetría", "avisos de asimetría"))
    return alertas


def video_de(grabacion):
    """Lo que el historial muestra de un video: su id (para el enlace) y el día en que se elimina; None si no hay video."""
    if not grabacion:
        return None
    return {"id": grabacion.get("id"), "elimina": grabaciones.dia_de_eliminacion(grabacion)}


def fila_de(registro, grabacion=None):
    """``grabacion``: la grabación VIGENTE de esa serie (misma ``sesion_camara``), si la hay; una vencida no se pasa."""
    ejercicio = registro.get("Ejercicios") or {}
    return {
        "id": registro.get("id"),
        "fecha": registro.get("finalizado_en") or registro.get("iniciado_en") or registro.get("creado_en"),
        "ejercicio": ejercicio.get("nombre") or "Ejercicio eliminado",
        "categoria": _CATEGORIAS.get(ejercicio.get("tipo"), ""),
        "repeticiones": registro.get("repeticiones") or 0,
        "duracion": duracion_texto(registro.get("duracion")),
        "alertas": alertas_de(registro),
        "motivo": _MOTIVOS.get(registro.get("motivo_fin"), ""),
        "lugar": lugar.de_registro(registro),                  # «casa» | «presencial» (ver services/lugar.py)
        "video": video_de(grabacion),
        "anulada_en": registro.get("anulada_en"), "anulada_por": registro.get("anulada_por"),
        "motivo_anulacion": registro.get("motivo_anulacion"),
    }


def videos_de(repo, id_paciente, registros, ahora):
    """``{sesion_camara: grabación}`` de las series de la página que tienen un video vigente (una sola consulta).

    Un video vencido no se junta aunque la purga no haya corrido. Si no se pueden leer los videos (por ejemplo, la tabla aún no está
    migrada), el historial se ve igual, sin enlaces: el video es un extra de esta pantalla, no su contenido."""
    sesiones = [str(r["sesion_camara"]) for r in registros if r.get("sesion_camara")]
    if not sesiones:
        return {}
    try:
        return {g["sesion_camara"]: g for g in repo.listar_grabaciones_de_sesiones(id_paciente, sesiones, ahora)
                if grabaciones.esta_vigente(g, ahora)}
    except Exception:
        log.exception("No se pudieron leer los videos del historial del paciente %s", id_paciente)
        return {}


def pagina_de_historial(repo, id_paciente, pagina, por_pagina=POR_PAGINA, ahora=None):
    """Pagina del historial con sus filas ya formateadas; cada serie con video vigente trae su ``video``."""
    ahora = ahora or datetime.now(timezone.utc)
    p = paginar(lambda offset, limite: repo.listar_registros_de(id_paciente, offset, limite), pagina, por_pagina)
    videos = videos_de(repo, id_paciente, p.filas, ahora)
    return p.__class__([fila_de(r, videos.get(str(r.get("sesion_camara")))) for r in p.filas], p.total, p.pagina, p.paginas_total)
