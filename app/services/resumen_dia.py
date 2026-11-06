"""Resumen de lo que hizo hoy la persona mayor (HU-21), pensado para que lo entienda tambien un familiar.

Sin metricas tecnicas: cuantos ejercicios hizo, cuanto de cada uno y una comparacion simple con la vez anterior. Puro (sin Flask);
el texto sale de ``frases_guia.json``."""

from app.services import progreso

_PALABRA = {"repeticiones": "veces", "segundos": "segundos", "pasos": "pasos", "minutos": "minutos", "vueltas": "vueltas"}


def _texto_cantidad(valor, medicion):
    if valor is None:
        return "hecho"
    n = int(round(valor))
    return f"{n} {'veces' if medicion == 'camara' else 'segundos'}"


def _comparacion_general(resultados):
    """Una frase para todo el dia a partir de las comparaciones por ejercicio (ninguna dice «menos»)."""
    comparables = [r for r in resultados if r is not None]
    if not comparables or "menos" in comparables:
        return "sin_comparar"
    if all(r == "primera" for r in comparables):
        return "primera"
    if "mas" in comparables:
        return "mas"
    return "igual"


def armar(frases, nombre, pasos, resumen_pasos, registros_de_hoy, registros_previos):
    """``{titulo, hechos, todos, lineas, comparacion, cierre}`` listo para mostrar."""
    textos = frases["resumen"]
    hoy = progreso.totales_por_ejercicio(
        [r for r in registros_de_hoy if r.get("modo") in ("autoguiado", "supervisado")])
    previo = {e: progreso._total(rs) for e, rs in progreso.ultimo_dia_por_ejercicio(registros_previos).items()}

    lineas, resultados = [], []
    for p in pasos:
        if p["estado"] != "hecho" and p["series_hechas"] == 0:
            continue
        valor, medicion = hoy.get(p["id_ejercicio"], (None, "declarada"))
        texto = f"{p['nombre']}: {_texto_cantidad(valor, medicion)}"
        anterior = previo.get(p["id_ejercicio"])
        resultado = None
        if valor is not None:
            ant_valor, ant_medicion = anterior if anterior else (None, None)
            if ant_valor is None or ant_medicion != medicion:
                resultado = "primera"
            else:
                resultado = "mas" if valor > ant_valor else "igual" if valor == ant_valor else "menos"
                if resultado != "menos":
                    texto += f" (la vez pasada: {_texto_cantidad(ant_valor, ant_medicion)})"
        resultados.append(resultado)
        lineas.append(texto)

    total, hechos = resumen_pasos["total"], resumen_pasos["completados"]
    titulo = textos["titulo"].format(nombre=nombre) if nombre else textos["titulo_sin_nombre"]
    if hechos == total:
        frase_hechos = textos["todos"]
    else:
        frase_hechos = (textos["hechos_uno"] if hechos == 1 else textos["hechos_varios"]).format(hechos=hechos, total=total)
    return {
        "titulo": titulo, "hechos": frase_hechos, "lineas": lineas, "todos": hechos == total,
        "comparacion": textos[_comparacion_general(resultados)] if lineas else None,
        "cierre": textos["cierre_completo"] if hechos == total else textos["cierre_parcial"],
    }
