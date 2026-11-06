"""Comparacion con la vez anterior (HU-19 y HU-21): una sola regla para el logro de cada ejercicio y para el resumen del dia.

Solo se comparan series medidas de la misma forma: repeticiones contadas por la camara, o segundos mantenidos. Lo que la
persona declaro («Termine») no tiene numero que comparar. Nunca se dice «menos que la vez pasada»: bajar un dia es normal
y un mensaje asi desalienta; en ese caso se reconoce que cumplio el ejercicio."""

from app.utils import formato

_CAMPO_POR_MEDICION = {"camara": "repeticiones", "tiempo": "duracion"}


def medicion_de(registro):
    return registro.get("medicion") or "camara"          # los registros anteriores a las capsulas son de camara


def valor_de(registro):
    """Numero comparable de un registro (repeticiones o segundos); None si no tiene."""
    campo = _CAMPO_POR_MEDICION.get(medicion_de(registro))
    valor = registro.get(campo) if campo else None
    return float(valor) if valor is not None else None


def comparar(actual, anterior):
    """``'primera' | 'mas' | 'igual' | 'menos'`` o None si lo actual no se puede comparar (declarado)."""
    a = valor_de(actual)
    if a is None:
        return None
    if anterior is None or medicion_de(anterior) != medicion_de(actual) or valor_de(anterior) is None:
        return "primera"
    b = valor_de(anterior)
    return "mas" if a > b else "igual" if a == b else "menos"


def frase_de_logro(frases, resultado):
    logros = frases["logro"]
    return logros.get(resultado) if resultado in ("primera", "mas", "igual") else logros["completo"]


def logro_de(repo, frases, registro, inicio_del_dia):
    """Frase para felicitar al terminar un ejercicio, comparada con el ultimo dia anterior en que lo hizo."""
    anterior = repo.get_registro_anterior(registro["fk_id_paciente"], registro["fk_id_ejercicio"],
                                          medicion_de(registro), inicio_del_dia)
    return frase_de_logro(frases, comparar(registro, anterior))


def _dia(registro):
    return formato.a_datetime_local(registro.get("finalizado_en")).date()


def _total(registros):
    """``(valor, medicion)`` de las series de un ejercicio; la medicion es la de la primera serie."""
    medicion = medicion_de(registros[0])
    valores = [valor_de(r) for r in registros]
    if medicion not in _CAMPO_POR_MEDICION or any(v is None for v in valores):
        return None, medicion
    return sum(valores), medicion


def totales_por_ejercicio(registros):
    """``{id_ejercicio: (total, medicion)}`` de todas las series dadas."""
    por_ejercicio = {}
    for r in registros:
        por_ejercicio.setdefault(r["fk_id_ejercicio"], []).append(r)
    return {e: _total(rs) for e, rs in por_ejercicio.items()}


def ultimo_dia_por_ejercicio(registros_previos):
    """Los registros del dia mas reciente en que se hizo cada ejercicio (``{id_ejercicio: [registros]}``)."""
    por_ejercicio = {}
    for r in registros_previos:
        por_ejercicio.setdefault(r["fk_id_ejercicio"], []).append(r)
    salida = {}
    for e, rs in por_ejercicio.items():
        ultimo = max(_dia(r) for r in rs)
        salida[e] = [r for r in rs if _dia(r) == ultimo]
    return salida
