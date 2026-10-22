"""Reglas de la asignacion de capsulas a pacientes (sin Flask ni base de datos).

La regla de fondo (un paciente no puede tener dos capsulas con fechas solapadas) la garantiza la base con
una restriccion de exclusion; aqui se revisa antes para dar un mensaje claro, y se interpreta el error de la
base si dos asignaciones llegan a la vez."""

from app.utils.formato import a_fecha

ESTADOS = {"vigente": "Vigente", "futura": "Aún no empieza", "finalizada": "Finalizada"}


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
    """Mensaje si el rango no sirve, o None."""
    if inicio is None or termino is None:
        return "Ingresa fechas válidas."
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


