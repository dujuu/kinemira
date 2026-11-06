"""Advertencia de ejercicios no aptos para la limitacion del paciente (HU-11): informa, nunca bloquea."""

import logging

from app.repositories import get_repo
from app.services import compatibilidad

log = logging.getLogger(__name__)


def para(paciente, ids_ejercicio):
    """Texto de advertencia para el kinesiologo, o ``""``. Un fallo al consultarla no debe impedir guardar: se registra y se sigue."""
    id_limitacion = (paciente or {}).get("fk_id_limitacion")
    if not id_limitacion or not ids_ejercicio:
        return ""
    try:
        repo = get_repo()
        incompatibles = repo.listar_incompatibilidades_de_limitacion(id_limitacion)
        if not incompatibles:
            return ""
        catalogo = {e["id"]: e for e in repo.listar_ejercicios()}
        limitacion = next((lim["nombre"] for lim in repo.listar_limitaciones() if lim["id"] == id_limitacion), "del paciente")
        return compatibilidad.mensaje(compatibilidad.advertencias(ids_ejercicio, incompatibles, catalogo), limitacion)
    except Exception:
        log.exception("No se pudo revisar la compatibilidad de los ejercicios con la limitacion %s", id_limitacion)
        return ""
