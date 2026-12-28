"""Adherencia del paciente a su plan (HU-24): sesiones esperadas contra sesiones hechas, y aviso de abandono. Sin Flask ni base.

Una «sesion» es un dia en que el paciente guardo al menos una serie (con camara, con cuenta regresiva o declarada). La
frecuencia asignada son veces por semana, y las semanas van de lunes a domingo, recortadas a la vigencia de la capsula: una
semana a medias espera una parte proporcional (redondeada hacia arriba), no la frecuencia completa.

Solo cuentan las semanas CERRADAS en el porcentaje: la semana en curso se muestra, pero todavia no se le puede reprochar nada
al paciente. Hacer mas de lo asignado no sube del 100 %.

Que se considera «abandono» (cuantos dias sin actividad) lo define el cliente, no el equipo: ``UMBRAL_DIAS_PROVISIONAL`` es un
valor de partida configurable (ADHERENCIA_DIAS_SIN_ACTIVIDAD) hasta que el kinesiologo lo confirme."""

from datetime import datetime, time, timedelta
from math import ceil

from app.utils.formato import ZONA, a_datetime_local, a_fecha

UMBRAL_DIAS_PROVISIONAL = 7        # PENDIENTE_VALIDAR por el cliente (Rodrigo Romo)


TOPE_SEMANAS = 160                 # mas que el plan mas largo que se puede asignar (un año atras y dos adelante)


def dia_de(instante):
    """Dia (hora de Chile) de un instante ISO o datetime; None si no se puede leer."""
    momento = a_datetime_local(instante)
    return momento.date() if momento else None


def _semanas(inicio, termino, hoy):
    """(desde, hasta) de cada semana lunes-domingo que toca la vigencia y ya empezo, recortada a la vigencia."""
    lunes = inicio - timedelta(days=inicio.weekday())
    tramos = []
    while lunes <= termino and max(lunes, inicio) <= hoy:
        tramos.append((max(lunes, inicio), min(lunes + timedelta(days=6), termino)))
        lunes += timedelta(days=7)
    return tramos


def calcular(asignacion, dias_con_actividad, ultima_actividad, hoy, umbral=UMBRAL_DIAS_PROVISIONAL):
    """Adherencia de una asignacion: semanas, porcentaje de las cerradas, dias sin actividad y si hay que avisar.

    ``dias_con_actividad``: fechas (``date``) con alguna serie guardada; ``ultima_actividad``: la ultima fecha con actividad
    del paciente en cualquier momento (o None). Con ``asignacion`` None (sin capsula vigente) no hay nada que medir."""
    if asignacion is None:
        return None
    # Un plan guardado antes de que existieran los topes puede empezar en el año 1: solo se miran sus ultimas semanas.
    inicio = max(a_fecha(asignacion["fecha_inicio"]), hoy - timedelta(weeks=TOPE_SEMANAS))
    termino = a_fecha(asignacion["fecha_termino"])
    frecuencia = int(asignacion.get("frecuencia_semanal") or 0)
    dias = {d for d in dias_con_actividad if d is not None}
    semanas, esperadas_cerradas, hechas_cerradas = [], 0, 0
    for desde, hasta in _semanas(inicio, termino, hoy):
        esperadas = ceil(frecuencia * ((hasta - desde).days + 1) / 7)
        hechas = len({d for d in dias if desde <= d <= hasta})
        cerrada = hasta < hoy
        semanas.append({"desde": desde, "hasta": hasta, "esperadas": esperadas, "hechas": hechas,
                        "estado": "cerrada" if cerrada else "en_curso"})
        if cerrada:
            esperadas_cerradas += esperadas
            hechas_cerradas += min(hechas, esperadas)
    porcentaje = round(100 * hechas_cerradas / esperadas_cerradas) if esperadas_cerradas else None

    referencia = max(ultima_actividad, inicio) if ultima_actividad else inicio
    sin_actividad = max(0, (hoy - referencia).days) if inicio <= hoy else 0
    return {"asignacion": asignacion, "frecuencia": frecuencia, "semanas": semanas, "porcentaje": porcentaje,
            "esperadas": esperadas_cerradas, "hechas": hechas_cerradas, "ultima_actividad": ultima_actividad,
            "dias_sin_actividad": sin_actividad, "umbral": umbral, "alerta": inicio <= hoy and sin_actividad >= umbral,
            "estado": estado_texto(ultima_actividad, sin_actividad, umbral, inicio <= hoy)}


def estado_texto(ultima_actividad, dias_sin_actividad, umbral, ya_empezo=True):
    """``aun_no_empieza`` | ``aun_sin_actividad`` | ``abandono`` | ``al_dia``: lo que se muestra en la lista de pacientes."""
    if not ya_empezo:
        return "aun_no_empieza"
    if dias_sin_actividad >= umbral:
        return "abandono"
    return "al_dia" if ultima_actividad else "aun_sin_actividad"


def para_lista(vigente_por_paciente, ultima_por_paciente, hoy, umbral=UMBRAL_DIAS_PROVISIONAL):
    """Estado de cada paciente para la lista del kinesiologo: ``{id: {estado, dias_sin_actividad}}``.

    Un paciente sin capsula vigente aparece como ``sin_plan`` (no se le mide nada, y tampoco se le avisa)."""
    salida = {}
    for id_paciente, asignacion in vigente_por_paciente.items():
        if asignacion is None:
            salida[id_paciente] = {"estado": "sin_plan", "dias_sin_actividad": None}
            continue
        resumen = calcular(asignacion, [], ultima_por_paciente.get(id_paciente), hoy, umbral)
        salida[id_paciente] = {"estado": resumen["estado"], "dias_sin_actividad": resumen["dias_sin_actividad"]}
    return salida


def de_paciente(repo, id_paciente, hoy, umbral=UMBRAL_DIAS_PROVISIONAL):
    """Adherencia del paciente a su capsula vigente hoy (None si no tiene una). Dos consultas: los dias de la vigencia y la
    ultima actividad."""
    vigente = repo.get_asignacion_vigente(id_paciente, hoy.isoformat())
    if vigente is None:
        return None
    inicio = max(a_fecha(vigente["fecha_inicio"]), hoy - timedelta(weeks=TOPE_SEMANAS))
    termino = min(a_fecha(vigente["fecha_termino"]), hoy)       # nada puede haberse hecho despues de hoy
    desde = datetime.combine(inicio, time.min, tzinfo=ZONA).isoformat()
    hasta = datetime.combine(termino + timedelta(days=1), time.min, tzinfo=ZONA).isoformat()
    dias = [dia_de(i) for i in repo.listar_instantes_de_actividad(id_paciente, desde, hasta)]
    ultima = dia_de(repo.ultima_actividad_de([id_paciente]).get(id_paciente))
    return calcular(vigente, dias, ultima, hoy, umbral)


def de_pacientes(repo, ids_pacientes, hoy, umbral=UMBRAL_DIAS_PROVISIONAL):
    """Estado de varios pacientes para la lista del kinesiologo, en dos consultas (no una por fila)."""
    vigentes = repo.listar_asignaciones_vigentes_de(ids_pacientes, hoy.isoformat())
    ultimas = {i: dia_de(v) for i, v in repo.ultima_actividad_de(list(vigentes)).items()}
    return para_lista({i: vigentes.get(i) for i in ids_pacientes}, ultimas, hoy, umbral)
