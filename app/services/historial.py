"""Historial de sesiones de un paciente: filas listas para mostrar (sin Flask ni base de datos)."""

from app.constants import CATEGORIAS_EJERCICIO, POR_PAGINA
from app.services import lugar
from app.services.paginacion import paginar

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


def fila_de(registro):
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
    }


def pagina_de_historial(repo, id_paciente, pagina, por_pagina=POR_PAGINA):
    """Pagina del historial con sus filas ya formateadas."""
    p = paginar(lambda offset, limite: repo.listar_registros_de(id_paciente, offset, limite), pagina, por_pagina)
    return p.__class__([fila_de(r) for r in p.filas], p.total, p.pagina, p.paginas_total)
