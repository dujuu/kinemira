"""Dibuja el reporte de progreso (HU-26) como PDF con reportlab. Recibe el diccionario de ``app/services/reporte.py``.

Solo usa las fuentes que trae el formato PDF (Helvetica): cubren las tildes y la ñ del español, y el reporte no depende de
ningun archivo del servidor. Todo texto que viene de la base se escapa antes de entrar a un parrafo."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.utils.formato import fecha_dia, fecha_hora

MARCA = "Kinemira"
GRIS, BORDE, FONDO = colors.HexColor("#374151"), colors.HexColor("#9CA3AF"), colors.HexColor("#F3F4F6")
ROJO = colors.HexColor("#991B1B")


def _estilos():
    base = getSampleStyleSheet()["BodyText"]
    return {
        "texto": ParagraphStyle("texto", parent=base, fontName="Helvetica", fontSize=10, leading=14, alignment=TA_LEFT),
        "chico": ParagraphStyle("chico", parent=base, fontName="Helvetica", fontSize=8.5, leading=11, textColor=GRIS),
        "celda": ParagraphStyle("celda", parent=base, fontName="Helvetica", fontSize=9, leading=11.5),
        "cabecera": ParagraphStyle("cabecera", parent=base, fontName="Helvetica-Bold", fontSize=9, leading=11.5),
        "titulo": ParagraphStyle("titulo", parent=base, fontName="Helvetica-Bold", fontSize=18, leading=22, spaceAfter=2),
        "seccion": ParagraphStyle("seccion", parent=base, fontName="Helvetica-Bold", fontSize=12.5, leading=16,
                                  spaceBefore=12, spaceAfter=5),
        "aviso": ParagraphStyle("aviso", parent=base, fontName="Helvetica-Bold", fontSize=9.5, leading=13, textColor=ROJO),
    }


def _p(texto, estilo):
    return Paragraph(escape(str(texto)), estilo)


def _tabla(filas, anchos, e, cabecera=True):
    """Tabla con la primera fila como cabecera repetida en cada pagina; cada celda es un parrafo (se ajusta al ancho)."""
    datos = [[_p(c, e["cabecera"] if cabecera and i == 0 else e["celda"]) for c in fila] for i, fila in enumerate(filas)]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [("GRID", (0, 0), (-1, -1), 0.4, BORDE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if cabecera:
        estilo.append(("BACKGROUND", (0, 0), (-1, 0), FONDO))
    t.setStyle(TableStyle(estilo))
    return t


def _fecha(valor):
    return fecha_dia(valor, vacio="—")


def _identificacion(d, e, ancho):
    p = d["paciente"]
    filas = [["Paciente", p["nombre"]], ["Edad", f"{p['edad']} (nacimiento: {_fecha(p['fecha_nacimiento'])})"],
             ["Sexo", p["genero"].capitalize()], ["Limitación física", p["limitacion"]],
             ["Peso / estatura", f"{p['peso']} kg / {p['estatura']} m"],
             ["Número de paciente en Kinemira", p["id"]], ["Profesional a cargo", d["profesional"]],
             ["Reporte generado", fecha_hora(d["generado_en"])]]
    return _tabla(filas, [55 * mm, ancho - 55 * mm], e, cabecera=False)


def _plan_y_adherencia(d, e, ancho, partes):
    partes.append(_p("Plan de ejercicios y adherencia", e["seccion"]))
    if not d["plan"]:
        partes.append(_p("El paciente no tiene una cápsula vigente en la fecha del reporte.", e["texto"]))
        return
    plan = d["plan"]
    partes.append(_p(f"Cápsula vigente: {plan['nombre']}, del {_fecha(plan['desde'])} al {_fecha(plan['hasta'])}, "
                     f"{plan['frecuencia']} veces por semana.", e["texto"]))
    a = d["adherencia"]
    if not a:
        return
    if a["porcentaje"] is None:
        partes.append(_p("Todavía no hay una semana completa para comparar lo esperado con lo hecho.", e["texto"]))
    else:
        partes.append(_p(f"Sesiones hechas: {a['hechas']} de {a['esperadas']} esperadas en las semanas cerradas "
                         f"({a['porcentaje']} %).", e["texto"]))
    ultima = _fecha(a["ultima_actividad"]) if a["ultima_actividad"] else "sin actividad registrada"
    partes.append(_p(f"Última actividad: {ultima}.", e["texto"]))
    if a["alerta"]:
        partes.append(_p(f"AVISO: {a['dias_sin_actividad']} días sin actividad (se avisa desde los {a['umbral']} días).", e["aviso"]))
    if a["semanas"]:
        filas = [["Semana", "Esperadas", "Hechas", "Estado"]]
        for s in a["semanas"]:
            estado = "En curso" if s["estado"] == "en_curso" else ("Cumplida" if s["hechas"] >= s["esperadas"] else "Incompleta")
            filas.append([f"{_fecha(s['desde'])} al {_fecha(s['hasta'])}", s["esperadas"], s["hechas"], estado])
        partes += [Spacer(1, 4), _tabla(filas, [ancho - 90 * mm, 25 * mm, 25 * mm, 40 * mm], e)]
    partes.append(_p("Una sesión es un día en que el paciente guardó al menos un ejercicio. La semana en curso no cuenta en el porcentaje.",
                     e["chico"]))


def _ejercicios(d, e, ancho, partes):
    partes.append(_p("Evolución por ejercicio", e["seccion"]))
    if not d["ejercicios"]:
        partes.append(_p("Aún no hay resultados medidos (con cámara o con cuenta regresiva).", e["texto"]))
    else:
        filas = [["Ejercicio", "Se mide en", "Sesiones", "Primera", "Última", "Mejor", "Comparación"]]
        for x in d["ejercicios"]:
            filas.append([x["nombre"], x["unidad"], x["sesiones"], f"{x['primer_valor']} ({_fecha(x['primera'])})",
                          f"{x['ultimo_valor']} ({_fecha(x['ultima'])})", x["maximo"], x["tendencia"]])
        anchos = [32 * mm, 22 * mm, 19 * mm, 26 * mm, 26 * mm, 13 * mm]
        partes.append(_tabla(filas, [*anchos, ancho - sum(anchos)], e))
        partes.append(_p("La comparación contrasta el último día con la mediana de los anteriores y solo aparece desde tres sesiones. "
                         "Solo se compara el mismo ejercicio medido de la misma forma.", e["chico"]))
    if d["declaradas"]:
        partes.append(_p("Ejercicios sin medición (el paciente declaró que los hizo): " + "; ".join(
            f"{x['nombre']} ({x['dias']} {'día' if x['dias'] == 1 else 'días'})" for x in d["declaradas"]) + ".", e["chico"]))


def _historial(d, e, ancho, partes):
    partes.append(_p("Historial de sesiones", e["seccion"]))
    if not d["dias"]:
        partes.append(_p("El paciente aún no ha guardado ejercicios.", e["texto"]))
        return
    filas = [["Fecha", "Series", "Ejercicios", "Repeticiones", "Segundos", "Alertas"]]
    for x in d["dias"]:
        filas.append([_fecha(x["fecha"]), x["series"], ", ".join(x["ejercicios"]), x["repeticiones"] or "—",
                      x["segundos"] or "—", x["alertas"] or "—"])
    fijas = [24 * mm, 14 * mm, 25 * mm, 20 * mm, 15 * mm]            # fecha, series, repeticiones, segundos, alertas
    partes.append(_tabla(filas, [fijas[0], fijas[1], ancho - sum(fijas), *fijas[2:]], e))
    partes.append(_p("«Alertas» cuenta repeticiones incompletas, movimientos bruscos, asimetrías y errores de forma que detectó la cámara. "
                     + (f"Se incluyen las últimas {d['total_series']} series." if d["truncado"] else
                        f"Total de series: {d['total_series']}."), e["chico"]))


def _observaciones(d, e, partes):
    partes.append(_p("Observaciones del profesional", e["seccion"]))
    if not d["observaciones"]:
        partes.append(_p("No hay observaciones registradas.", e["texto"]))
        return
    for o in d["observaciones"]:
        partes.append(KeepTogether([_p(_fecha(o["fecha"]), e["cabecera"]), _p(o["texto"], e["texto"]), Spacer(1, 5)]))


def generar(d):
    """Bytes del PDF. Cada pagina lleva a quien pertenece el documento, cuando se genero y que es confidencial."""
    e = _estilos()
    salida = BytesIO()
    ancho = A4[0] - 36 * mm
    nombre = d["paciente"]["nombre"]
    pie = f"{MARCA} · Documento confidencial · Datos de salud de {nombre[:40]}"
    generado = f"Generado el {fecha_hora(d['generado_en'])}"

    def decorar(lienzo, doc):
        lienzo.saveState()
        lienzo.setFont("Helvetica", 7.5)
        lienzo.setFillColor(GRIS)
        lienzo.drawString(18 * mm, 10 * mm, pie)
        lienzo.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{generado} · Página {doc.page}")
        lienzo.setStrokeColor(BORDE)
        lienzo.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
        lienzo.restoreState()

    doc = SimpleDocTemplate(salida, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
                            title=f"Reporte de progreso de {nombre}", author=f"{MARCA} · {d['profesional']}",
                            subject="Reporte de progreso del paciente (documento confidencial)", creator=MARCA)
    partes = [_p("Reporte de progreso", e["titulo"]),
              _p("Documento confidencial: contiene datos de salud. Uso exclusivo del equipo clínico a cargo del paciente.", e["aviso"]),
              Spacer(1, 8), _identificacion(d, e, ancho)]
    if d["periodo"]:
        partes.append(_p(f"Actividad registrada entre el {_fecha(d['periodo']['desde'])} y el {_fecha(d['periodo']['hasta'])}.", e["chico"]))
    _plan_y_adherencia(d, e, ancho, partes)
    _ejercicios(d, e, ancho, partes)
    _historial(d, e, ancho, partes)
    _observaciones(d, e, partes)
    doc.build(partes, onFirstPage=decorar, onLaterPages=decorar)
    return salida.getvalue()
