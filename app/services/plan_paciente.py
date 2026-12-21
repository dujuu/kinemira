"""Plan de entrenamiento de hoy de una persona: capsula vigente, pasos y cuanto lleva (sin Flask).

Lo usan la pantalla de la persona mayor (HU-13, HU-15) y la sesion supervisada del kinesiologo (HU-17): la misma
fuente para que las dos conduzcan el mismo recorrido."""

from datetime import datetime, time, timedelta

from app.services import recorrido
from app.utils import formato
from app.utils.formato import ZONA


def limites_del_dia(hoy):
    """``(desde, hasta)`` ISO del dia local de ``hoy`` (``hasta`` excluido)."""
    desde = datetime.combine(hoy, time.min, ZONA)
    return desde.isoformat(), (desde + timedelta(days=1)).isoformat()


def inicio_de_hoy():
    """Instante ISO en que empezo hoy (hora de Chile): lo anterior es «la vez pasada»."""
    return limites_del_dia(formato.hoy())[0]


def plan_de_hoy(repo, id_paciente, hoy, existe_video=lambda ruta: False):
    """``{asignacion, capsula, pasos, resumen, registros}`` de la capsula vigente hoy, o None si no tiene una."""
    asignacion = repo.get_asignacion_vigente(id_paciente, hoy.isoformat())
    if not asignacion:
        return None
    capsula = repo.get_capsula(asignacion["fk_id_capsula"])
    if capsula is None or capsula.get("archivada_en"):
        return None
    items = repo.listar_items_de_capsula(capsula["id"])
    catalogo = {e["id"]: e for e in repo.listar_ejercicios()}
    pasos = recorrido.armar(items, catalogo, {}, existe_video)
    desde, hasta = limites_del_dia(hoy)
    registros = repo.listar_registros_de_capsula_entre(id_paciente, capsula["id"], desde, hasta)
    pasos, resumen = recorrido.con_progreso(pasos, registros)
    return {"asignacion": asignacion, "capsula": capsula, "pasos": pasos, "resumen": resumen, "registros": registros}
