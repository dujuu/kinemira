"""Evolucion de un paciente entre sesiones (HU-23): una serie por ejercicio, sin Flask ni base de datos.

Construida sobre los resultados guardados (``Registros``), agrupados por dia y SOLO por ejercicio y forma de medir: un mismo
ejercicio del mismo paciente medido igual es lo unico comparable (repeticiones con camara no se mezclan con segundos de una
cuenta regresiva). Lo declarado («Termine») no tiene numero y no entra en las series.

Con menos de ``MIN_SESIONES`` dias se muestran los puntos y NO se sugiere una tendencia (tres datos no dicen nada); desde
tres, se compara el ultimo dia con la mediana de los anteriores y se dice si mejoro, bajo o se mantuvo."""

from statistics import median

from app.utils import formato

MIN_SESIONES = 3
UMBRAL_VALOR = 0.10          # cambio relativo del valor (repeticiones o segundos) que se considera real
UMBRAL_CALIDAD = 0.10        # cambio absoluto de la proporcion de repeticiones sin alertas (10 puntos)
UNIDAD = {"camara": "repeticiones", "tiempo": "segundos"}
TENDENCIA = {"mejora": "Mejoró respecto de las sesiones anteriores", "baja": "Bajó respecto de las sesiones anteriores",
             "estable": "Se mantiene parecida a las sesiones anteriores"}


def episodios_de_alerta(registro):
    """Episodios de alerta de la serie: repeticiones incompletas, movimientos bruscos, asimetrias y errores de forma."""
    forma = sum(((registro.get("detalle") or {}).get("errores_forma") or {}).values())
    return ((registro.get("repeticiones_incompletas") or 0) + (registro.get("movimientos_bruscos") or 0)
            + (registro.get("alertas_asimetria") or 0) + forma)


def calidad_de(repeticiones, alertas):
    """Proporcion de repeticiones sin alertas (0 a 1): ``1 - alertas/repeticiones`` acotada. None sin repeticiones."""
    if not repeticiones:
        return None
    return round(max(0.0, 1 - alertas / repeticiones), 2)


def tendencia(valores, umbral, relativo):
    """``mejora | baja | estable`` comparando el ultimo valor con la mediana de los anteriores; None con pocos datos."""
    if len(valores) < MIN_SESIONES:
        return None
    anterior, ultimo = median(valores[:-1]), valores[-1]
    cambio = (ultimo - anterior) / anterior if relativo and anterior else ultimo - anterior
    if relativo and not anterior:
        cambio = 1.0 if ultimo > 0 else 0.0
    return "mejora" if cambio >= umbral else "baja" if cambio <= -umbral else "estable"


def _dia(registro):
    momento = formato.a_datetime_local(registro.get("finalizado_en") or registro.get("iniciado_en"))
    return momento.date() if momento else None


def _grafico(puntos, valores, ancho=320, alto=120, margen=14):
    """Coordenadas SVG de los puntos (repartidos parejo en el tiempo; no es una linea de tendencia, une los datos reales)."""
    if not puntos:
        return None
    maximo = max(valores) or 1
    n = len(puntos)
    util_x, util_y = ancho - 2 * margen, alto - 2 * margen
    salida = []
    for i, valor in enumerate(valores):
        x = margen + (util_x * i / (n - 1) if n > 1 else util_x / 2)
        y = margen + util_y * (1 - valor / maximo)
        salida.append({"x": round(x, 1), "y": round(y, 1)})
    return {"ancho": ancho, "alto": alto, "puntos": salida, "une": n >= 2,
            "linea": " ".join(f"{p['x']},{p['y']}" for p in salida)}


grafico = _grafico          # publico: el panel general dibuja sus puntos con la misma regla


def por_ejercicio(registros):
    """Lista de series, una por (ejercicio, forma de medir), con sus puntos por dia, tendencia y grafico."""
    grupos, declaradas = {}, {}
    for r in registros:
        dia = _dia(r)
        if dia is None:
            continue
        medicion = r.get("medicion") or "camara"
        nombre = (r.get("Ejercicios") or {}).get("nombre") or "Ejercicio eliminado"
        if medicion not in UNIDAD:
            declaradas.setdefault(r["fk_id_ejercicio"], {"nombre": nombre, "dias": set()})["dias"].add(dia)
            continue
        clave = (r["fk_id_ejercicio"], medicion)
        g = grupos.setdefault(clave, {"nombre": nombre, "medicion": medicion, "dias": {},
                                      # La camara cuenta en la unidad del ejercicio (repeticiones, pasos, vueltas, segundos...).
                                      "unidad": ((r.get("Ejercicios") or {}).get("unidad_dosis") or UNIDAD[medicion])
                                      if medicion == "camara" else UNIDAD[medicion]})
        d = g["dias"].setdefault(dia, {"valor": 0.0, "repeticiones": 0, "alertas": 0, "series": 0})
        d["series"] += 1
        if medicion == "camara":
            d["valor"] += r.get("repeticiones") or 0
            d["repeticiones"] += r.get("repeticiones") or 0
            d["alertas"] += episodios_de_alerta(r)
        else:
            d["valor"] += float(r.get("duracion") or 0)

    series = []
    for (id_ejercicio, medicion), g in grupos.items():
        puntos = []
        for dia in sorted(g["dias"]):
            d = g["dias"][dia]
            puntos.append({"fecha": dia, "valor": round(d["valor"]), "series": d["series"],
                           "calidad": calidad_de(d["repeticiones"], d["alertas"]) if medicion == "camara" else None})
        valores = [p["valor"] for p in puntos]
        con_calidad = [p["calidad"] for p in puntos if p["calidad"] is not None]
        t_valor = tendencia(valores, UMBRAL_VALOR, relativo=True)
        t_calidad = tendencia(con_calidad, UMBRAL_CALIDAD, relativo=False) if len(con_calidad) == len(puntos) else None
        series.append({
            "id_ejercicio": id_ejercicio, "nombre": g["nombre"], "medicion": medicion, "unidad": g["unidad"],
            "puntos": puntos, "sesiones": len(puntos), "tiene_calidad": bool(con_calidad),
            "tendencia_valor": t_valor, "tendencia_calidad": t_calidad,
            "texto_valor": TENDENCIA.get(t_valor), "texto_calidad": TENDENCIA.get(t_calidad),
            "sin_tendencia": len(puntos) < MIN_SESIONES,
            "grafico": _grafico(puntos, valores),
            "grafico_calidad": _grafico(puntos, [p["calidad"] or 0 for p in puntos]) if len(con_calidad) == len(puntos) and con_calidad else None,
        })
    series.sort(key=lambda s: (-s["sesiones"], s["nombre"]))
    return {"series": series, "declaradas": [{"nombre": v["nombre"], "dias": len(v["dias"])} for v in declaradas.values()]}
