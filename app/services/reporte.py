"""Reporte de progreso de un paciente (HU-26): reune lo que ya calculan evolucion y adherencia en un documento ordenado.

Sin Flask, base de datos ni PDF: recibe los datos ya leidos y devuelve un diccionario listo para dibujar
(``app/utils/pdf_reporte.py``). Asi lo que dice el reporte se prueba sin abrir un PDF.

El reporte contiene datos de salud. Por eso nace identificado (a quien pertenece, quien lo genero y cuando) y NO incluye nada
que el sistema no tenga registrado: lo que falta se dice («No registrado»), no se completa."""

from app.services import evolucion, panel, progresion
from app.services.adherencia import dia_de
from app.utils import formato

MAX_REGISTROS = 2000          # tope con el que se leen las series (ver Registros.listar_registros_para_evolucion)
ASIGNACION_ESTADOS = {"cerrada": "Cerrada", "en_curso": "En curso"}


def por_dia(registros):
    """Una fila por dia con actividad, de la mas reciente a la mas antigua: series, ejercicios, repeticiones y segundos."""
    dias = {}
    for r in registros:
        dia = dia_de(r.get("finalizado_en") or r.get("iniciado_en"))
        if dia is None:
            continue
        d = dias.setdefault(dia, {"fecha": dia, "series": 0, "ejercicios": [], "repeticiones": 0, "segundos": 0,
                                  "declaradas": 0, "alertas": 0})
        d["series"] += 1
        nombre = (r.get("Ejercicios") or {}).get("nombre") or "Ejercicio eliminado"
        if nombre not in d["ejercicios"]:
            d["ejercicios"].append(nombre)
        medicion = r.get("medicion") or "camara"
        if medicion == "camara":
            # La camara cuenta en la unidad del ejercicio: lo medido en tiempo va a la columna de segundos, no a la de repeticiones.
            unidad = (r.get("Ejercicios") or {}).get("unidad_dosis") or "repeticiones"
            if unidad in ("segundos", "minutos"):
                d["segundos"] += (r.get("repeticiones") or 0) * (60 if unidad == "minutos" else 1)
            else:
                d["repeticiones"] += r.get("repeticiones") or 0
            d["alertas"] += evolucion.episodios_de_alerta(r)
        elif medicion == "tiempo":
            d["segundos"] += round(float(r.get("duracion") or 0))
        else:
            d["declaradas"] += 1
    return sorted(dias.values(), key=lambda d: d["fecha"], reverse=True)


def _resumen_de_serie(serie):
    puntos = serie["puntos"]
    return {"nombre": serie["nombre"], "unidad": serie["unidad"], "sesiones": serie["sesiones"],
            "primera": puntos[0]["fecha"], "ultima": puntos[-1]["fecha"],
            "primer_valor": puntos[0]["valor"], "ultimo_valor": puntos[-1]["valor"],
            "maximo": max(p["valor"] for p in puntos),
            "tendencia": serie["texto_valor"] or "Pocas sesiones para comparar (se necesitan tres)",
            "tendencia_calidad": serie["texto_calidad"], "tiene_calidad": serie["tiene_calidad"]}


def armar(paciente, limitacion, profesional, vigente, adherencia, registros, observaciones, generado_en):
    """Diccionario del reporte. ``generado_en`` es un datetime con zona (hora de Chile)."""
    series = evolucion.por_ejercicio(registros)
    dias = por_dia(registros)
    return {
        "paciente": {
            "id": paciente.get("id_paciente"),
            "nombre": paciente.get("nombre_completo") or "Sin nombre",
            "fecha_nacimiento": paciente.get("fecha_nacimiento"),
            "edad": formato.edad_texto(paciente.get("fecha_nacimiento"), vacio="No registrada"),
            "genero": paciente.get("genero") or "No registrado",
            "limitacion": limitacion or "No registrada",
            "peso": formato.decimal_es(paciente.get("peso")),
            "estatura": formato.decimal_es(paciente.get("estatura")),
        },
        "profesional": profesional,
        "generado_en": generado_en,
        "periodo": {"desde": dias[-1]["fecha"], "hasta": dias[0]["fecha"]} if dias else None,
        "plan": {"nombre": (vigente.get("Capsulas") or {}).get("nombre") or "Cápsula", "desde": vigente["fecha_inicio"],
                 "hasta": vigente["fecha_termino"], "frecuencia": vigente.get("frecuencia_semanal")} if vigente else None,
        "adherencia": adherencia,
        "rendimiento": panel.resumen(registros, generado_en.date()),
        "sugerencias": progresion.sugerencias(registros), "nota_sugerencias": progresion.NOTA,
        "ejercicios": [_resumen_de_serie(s) for s in series["series"]],
        "declaradas": series["declaradas"],
        "dias": dias,
        "total_series": len(registros),
        "truncado": len(registros) >= MAX_REGISTROS,
        "observaciones": [{"fecha": o.get("fecha"), "texto": o.get("texto") or ""} for o in observaciones],
    }


def nombre_de_archivo(id_paciente, generado_en):
    """Nombre del archivo descargado: sin el nombre de la persona (los nombres de archivo quedan en historiales y descargas)."""
    return f"reporte-progreso-paciente-{id_paciente}-{generado_en.strftime('%Y%m%d')}.pdf"
