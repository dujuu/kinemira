"""Reglas de la asignacion de capsulas a pacientes (sin Flask ni base de datos).

La regla de fondo (un paciente no puede tener dos capsulas con fechas solapadas) la garantiza la base con
una restriccion de exclusion; aqui se revisa antes para dar un mensaje claro, y se interpreta el error de la
base si dos asignaciones llegan a la vez."""

from datetime import timedelta

from app.utils.formato import a_fecha

ESTADOS = {"vigente": "Vigente", "futura": "Aún no empieza", "finalizada": "Finalizada"}

DIAS_ATRAS = timedelta(days=366)          # un plan que ya venia haciendose fuera del sistema
DIAS_ADELANTE = timedelta(days=731)


def estado(asignacion, hoy):
    """``vigente`` | ``futura`` | ``finalizada`` segun ``hoy`` (rangos inclusivos)."""
    inicio, termino = a_fecha(asignacion["fecha_inicio"]), a_fecha(asignacion["fecha_termino"])
    if hoy < inicio:
        return "futura"
    return "vigente" if hoy <= termino else "finalizada"


def vigente(asignaciones, hoy):
    """La asignacion en curso hoy (como mucho una), o None. El paciente ve unicamente esta."""
    return next((a for a in asignaciones if estado(a, hoy) == "vigente"), None)


def solapada_con(inicio, termino, asignaciones):
    """Primera asignacion cuyo rango comparte al menos un dia con ``inicio``..``termino`` (inclusivo)."""
    for a in asignaciones:
        if inicio <= a_fecha(a["fecha_termino"]) and a_fecha(a["fecha_inicio"]) <= termino:
            return a
    return None


def error_de_fechas(inicio, termino, hoy):
    """Mensaje si el rango no sirve, o None. Los topes atajan un año mal escrito (0026, 9999): con el, la adherencia y los
    reportes calcularian miles de semanas."""
    if inicio is None or termino is None:
        return "Ingresa fechas válidas."
    if inicio < hoy - DIAS_ATRAS:
        return "La fecha de inicio es de hace más de un año: revisa que el año esté bien escrito."
    if termino > hoy + DIAS_ADELANTE:
        return "La fecha de término es para dentro de más de dos años: revisa que el año esté bien escrito."
    if termino < inicio:
        return "La fecha de término no puede ser anterior a la de inicio."
    if termino < hoy:
        return "La fecha de término ya pasó: no habría nada que hacer."
    return None


def es_solapamiento(error):
    """True si el error de la base es la restriccion de exclusion (``23P01``) de las asignaciones."""
    texto = str(error)
    return "23P01" in texto or "asignaciones_sin_solapamiento" in texto


def descripcion_rango(asignacion):
    return f"{a_fecha(asignacion['fecha_inicio']).strftime('%d-%m-%Y')} al {a_fecha(asignacion['fecha_termino']).strftime('%d-%m-%Y')}"




def retiro(asignacion, hoy):
    """Que hacer para QUITAR una asignacion ahora mismo: ``("borrar", None)``, ``("terminar", fecha_termino)`` o ``(None, None)``.

    * Aun no empieza: se borra (no hay datos clinicos asociados).
    * Ya empezo antes de hoy: queda en el historial y termina AYER, para que el paciente deje de verla de inmediato
      (``vigente`` incluye el dia de termino, asi que terminar «hoy» la dejaria activa hasta la noche).
    * Empieza hoy: no hay un «ayer» valido (el termino no puede ser anterior al inicio): se borra; los resultados que el
      paciente ya guardo hoy se conservan (la base solo suelta su vinculo con la asignacion).
    * Ya finalizo: es historial, no se toca."""
    situacion = estado(asignacion, hoy)
    if situacion == "futura":
        return "borrar", None
    if situacion == "vigente":
        if a_fecha(asignacion["fecha_inicio"]) >= hoy:
            return "borrar", None
        return "terminar", (hoy - timedelta(days=1)).isoformat()
    return None, None


def retirar(repo, asignacion, hoy):
    """Quita la asignacion segun ``retiro``; devuelve ``"borrar"``, ``"terminar"`` o None si no habia nada que quitar."""
    accion, termino = retiro(asignacion, hoy)
    if accion == "borrar":
        repo.eliminar_asignacion(asignacion["id"])
    elif accion == "terminar":
        repo.finalizar_asignacion(asignacion["id"], termino)
    return accion


def eliminar_capsula(repo, id_capsula, hoy, ahora):
    """Elimina una capsula sin importar si esta en uso. Devuelve ``{"pacientes": n, "archivada": bool}``.

    Primero se retiran las asignaciones que siguen abiertas (los pacientes dejan de verla de inmediato); lo que ya termino
    es historial clinico y se conserva. Si queda historial, la capsula se ARCHIVA (no se lista ni se puede asignar, pero los
    resultados y asignaciones pasadas siguen apuntando a ella); si no queda nada, se borra de verdad."""
    pacientes = set()
    for a in repo.listar_asignaciones_de_capsula(id_capsula):
        if retirar(repo, a, hoy):
            pacientes.add(a["fk_id_paciente"])
    archivar = bool(repo.contar_asignaciones_de_capsula(id_capsula))
    if not archivar:
        try:
            repo.eliminar_capsula(id_capsula)
        except Exception:        # alguien la asigno justo ahora (clave foranea): se conserva archivada
            archivar = True
    if archivar:
        repo.archivar_capsula(id_capsula, ahora.isoformat())
    return {"pacientes": len(pacientes), "archivada": archivar}
