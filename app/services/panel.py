"""Panel de rendimiento de una persona: lo que hizo semana a semana y en total. Sin Flask ni base de datos.

Complementa a ``evolucion`` (una serie por ejercicio) con la mirada general: cuanto entreno cada semana, con que calidad y si
eso va mejorando o bajando. Se construye sobre los mismos resultados guardados (``Registros``) y respeta sus reglas:

* Solo la camara y la cuenta regresiva tienen numero; lo «declarado» se cuenta como ejercicio hecho, no se suma a nada.
* Lo que la camara mide en segundos o minutos va a «segundos»; el resto (repeticiones, pasos, vueltas) a «repeticiones».
* La calidad es la proporcion de repeticiones sin alertas (``evolucion.calidad_de``), calculada solo sobre las series contadas
  en repeticiones: una alerta de un ejercicio de tiempo no tiene repeticiones contra las que compararse.
* Las semanas van de lunes a domingo (como en ``adherencia``). La semana en curso se muestra pero NO entra en la tendencia:
  todavia no se le puede reprochar nada a la persona.
* Con menos de ``MIN_SEMANAS`` semanas cerradas con actividad no se sugiere tendencia (tres datos no dicen nada)."""

from datetime import timedelta

from app.services import evolucion, lugar
from app.services.adherencia import dia_de

SEMANAS = 8                                    # cuantas semanas muestra el panel (incluida la que esta en curso)
MIN_SEMANAS = evolucion.MIN_SESIONES
SEMANAS_RECIENTES = 4                          # «solo entrena en el centro» mira las ultimas cuatro semanas (la en curso incluida)
MIN_DIAS_PRESENCIALES = 2                      # PENDIENTE_VALIDAR por el kinesiologo: con menos dias no hay patron que senalar
TEXTO_TENDENCIA = {"mejora": "Fue mejorando en las últimas semanas", "baja": "Bajó respecto de las semanas anteriores",
                   "estable": "Se mantiene parecido a las semanas anteriores"}


def lunes_de(dia):
    """El lunes de la semana de ``dia``."""
    return dia - timedelta(days=dia.weekday())


def inicio_de_ventana(hoy, semanas=SEMANAS):
    """Primer dia (un lunes) de las ``semanas`` que muestra el panel; sirve para pedir a la base solo lo necesario."""
    return lunes_de(hoy) - timedelta(days=7 * (semanas - 1))


def dia_de_serie(registro):
    return dia_de(registro.get("finalizado_en") or registro.get("iniciado_en"))


def _unidad(registro):
    return (registro.get("Ejercicios") or {}).get("unidad_dosis") or "repeticiones"


def _vacia(desde=None, hoy=None):
    hasta = desde + timedelta(days=6) if desde else None
    return {"desde": desde, "hasta": hasta, "en_curso": bool(hasta and hasta >= hoy), "sesiones": 0, "series": 0, "ejercicios": 0,
            "repeticiones": 0, "segundos": 0, "declaradas": 0, "alertas": 0, "calidad": None,
            "dias_casa": 0, "dias_presencial": 0, "_dias_casa": set(), "_dias_presencial": set(),
            "_dias": set(), "_ejercicios": set(), "_con_calidad": 0}


def _sumar(semana, registro, dia):
    """Suma una serie a su semana (o al total): una sola regla para las dos."""
    semana["_dias"].add(dia)
    semana["_dias_casa" if lugar.de_registro(registro) == lugar.CASA else "_dias_presencial"].add(dia)
    semana["_ejercicios"].add(registro.get("fk_id_ejercicio"))
    semana["series"] += 1
    medicion = registro.get("medicion") or "camara"
    if medicion == "camara":
        unidad, cantidad = _unidad(registro), registro.get("repeticiones") or 0
        if unidad in ("segundos", "minutos"):
            semana["segundos"] += cantidad * (60 if unidad == "minutos" else 1)
        else:
            semana["repeticiones"] += cantidad
            semana["alertas"] += evolucion.episodios_de_alerta(registro)
            semana["_con_calidad"] += cantidad
    elif medicion == "tiempo":
        semana["segundos"] += round(float(registro.get("duracion") or 0))
    else:
        semana["declaradas"] += 1


def _cerrar(semana):
    semana["sesiones"] = len(semana.pop("_dias"))
    semana["dias_casa"] = len(semana.pop("_dias_casa"))               # un dia con series de las dos formas cuenta en cada una
    semana["dias_presencial"] = len(semana.pop("_dias_presencial"))
    semana["ejercicios"] = len(semana.pop("_ejercicios") - {None})
    semana["calidad"] = evolucion.calidad_de(semana.pop("_con_calidad"), semana["alertas"])
    return semana


def por_semana(registros, hoy, semanas=SEMANAS):
    """Una fila por semana lunes-domingo de las ultimas ``semanas`` (la en curso incluida, y tambien las vacias: un hueco de
    actividad es justamente lo que el kinesiologo necesita ver). De la mas antigua a la mas reciente."""
    primero = inicio_de_ventana(hoy, semanas)
    filas = {primero + timedelta(days=7 * i): _vacia(primero + timedelta(days=7 * i), hoy) for i in range(semanas)}
    for r in registros:
        dia = dia_de_serie(r)
        if dia is None or dia < primero or dia > hoy:
            continue
        _sumar(filas[lunes_de(dia)], r, dia)
    return [_cerrar(s) for s in filas.values()]


def totales(registros):
    """Todo lo que la persona ha hecho, sin limite de semanas."""
    total = _vacia()
    dias = []
    for r in registros:
        dia = dia_de_serie(r)
        if dia is None:
            continue
        dias.append(dia)
        _sumar(total, r, dia)
    cerrado = _cerrar(total)
    cerrado["primera"], cerrado["ultima"] = (min(dias), max(dias)) if dias else (None, None)
    cerrado.pop("desde"), cerrado.pop("hasta"), cerrado.pop("en_curso")
    return cerrado


def barras(valores, ancho=320, alto=140, margen=14):
    """Barras SVG (ya en coordenadas) de un valor por semana; la base es siempre cero para que el alto sea comparable."""
    if not valores:
        return None
    maximo = max(valores) or 1
    util_x, util_y = ancho - 2 * margen, alto - 2 * margen
    paso = util_x / len(valores)
    ancho_barra = paso * 0.6
    barras = []
    for i, valor in enumerate(valores):
        alto_barra = util_y * valor / maximo
        barras.append({"x": round(margen + paso * i + (paso - ancho_barra) / 2, 1), "y": round(margen + util_y - alto_barra, 1),
                       "ancho": round(ancho_barra, 1), "alto": round(alto_barra, 1), "valor": valor})
    return {"ancho": ancho, "alto": alto, "barras": barras}


def barras_apiladas(semanas, ancho=320, alto=140, margen=14):
    """Barras SVG de los dias por semana, partidas en «en casa» (abajo) y «presencial» (arriba). La base es cero; la altura es la suma."""
    if not semanas:
        return None
    maximo = max(s["dias_casa"] + s["dias_presencial"] for s in semanas) or 1
    util_x, util_y = ancho - 2 * margen, alto - 2 * margen
    paso = util_x / len(semanas)
    ancho_barra = paso * 0.6
    base = margen + util_y
    barras_ = []
    for i, s in enumerate(semanas):
        h_casa, h_presencial = util_y * s["dias_casa"] / maximo, util_y * s["dias_presencial"] / maximo
        x = round(margen + paso * i + (paso - ancho_barra) / 2, 1)
        barras_.append({"x": x, "ancho": round(ancho_barra, 1),
                        "casa": {"y": round(base - h_casa, 1), "alto": round(h_casa, 1), "valor": s["dias_casa"]},
                        "presencial": {"y": round(base - h_casa - h_presencial, 1), "alto": round(h_presencial, 1), "valor": s["dias_presencial"]}})
    return {"ancho": ancho, "alto": alto, "barras": barras_}


def lugares(filas):
    """Cuántos días entrenó en casa y cuántos de forma presencial en las últimas semanas, y si solo lo hace cuando viene al centro.

    ``solo_presencial``: al menos ``MIN_DIAS_PRESENCIALES`` días presenciales y NINGUNO en casa en las ``SEMANAS_RECIENTES`` semanas.
    Es una ayuda para preguntar («¿por qué no entrena sola?»), no un reproche: puede que su plan sea presencial."""
    recientes = filas[-SEMANAS_RECIENTES:]
    casa, presencial = sum(s["dias_casa"] for s in recientes), sum(s["dias_presencial"] for s in recientes)
    return {"semanas": len(recientes), "casa": casa, "presencial": presencial,
            "solo_presencial": casa == 0 and presencial >= MIN_DIAS_PRESENCIALES}


def resumen(registros, hoy, semanas=SEMANAS):
    """Lo que muestra el panel de una persona: semanas, totales, tendencias y gráficos."""
    filas = por_semana(registros, hoy, semanas)
    cerradas = [s for s in filas if not s["en_curso"]]
    primera = next((i for i, s in enumerate(cerradas) if s["series"]), None)
    comparables = cerradas[primera:] if primera is not None else []      # desde que empezo a entrenar: antes no hay nada que comparar
    sin_tendencia = len(comparables) < MIN_SEMANAS
    con_calidad = [s["calidad"] for s in comparables if s["calidad"] is not None]
    t_volumen = None if sin_tendencia else evolucion.tendencia([s["repeticiones"] for s in comparables], evolucion.UMBRAL_VALOR, True)
    t_calidad = (evolucion.tendencia(con_calidad, evolucion.UMBRAL_CALIDAD, False) if len(con_calidad) >= MIN_SEMANAS else None)
    calidades = [(s, s["calidad"]) for s in filas if s["calidad"] is not None]
    return {
        "semanas": filas, "totales": totales(registros), "semanas_comparadas": len(comparables), "sin_tendencia": sin_tendencia,
        "tendencia_volumen": t_volumen, "tendencia_calidad": t_calidad,
        "texto_volumen": TEXTO_TENDENCIA.get(t_volumen), "texto_calidad": TEXTO_TENDENCIA.get(t_calidad),
        "grafico_repeticiones": barras([s["repeticiones"] for s in filas]), "grafico_lugares": barras_apiladas(filas),
        "lugares": lugares(filas),
        "grafico_calidad": evolucion.grafico(calidades, [c for _, c in calidades]) if calidades else None,
    }
