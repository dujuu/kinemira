# -*- coding: utf-8 -*-
"""
Genera el Documento de requisitos y Acta de acuerdo de Adult-Trainer para la
firma del cliente, siguiendo la plantilla del ramo (Proyecto IV ICCI, Diego
Aracena Pizarro): portada institucional, Definición del proyecto
(Contexto/Problema/Solución), plan comprometido, Requisitos del sistema (alto
nivel + funcionales + no funcionales) y Acta de acuerdo formal con espacio de
firma.

EL CONTENIDO NO VIVE ACÁ. Se importa de `contenido_requisitos.py`, el mismo
módulo que alimenta el Documento de Requisitos oficial, para que ambos digan
exactamente lo mismo. Este archivo solo se ocupa de cómo se ve el PDF.

QUÉ SE CORRIGIÓ (2026-09-08): la versión anterior tenía su propia copia del
texto y había quedado vieja. Nombraba a SENAMA como mandante cuando SENAMA ya
no participa; expandía "HdC" como Hospital del Carmen cuando es Hogar de
Cristo; comprometía un plan a seis meses en vez del calendario real del ramo,
que cierra el 14/12/2026; y listaba 15 requisitos funcionales y 8 no
funcionales cuando ya son 22 y 10.

Es un documento para ENVIAR ANTES de la reunión de firma con el cliente
(Rodrigo Romo, kinesiólogo) — la firma queda en blanco.

Salida: Acta_Acuerdo_AdultTrainer.pdf
"""

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
    Table, TableStyle, KeepTogether, PageBreak, NextPageTemplate,
)

from contenido_requisitos import (
    RESUMEN, CONTEXTO, PROBLEMA, SOLUCION,
    ALTO_NIVEL, FUNCIONALES, NO_FUNCIONALES,
    FASE_CERO, PLAN_SPRINTS, HITOS_RAMO,
)

# El anexo de trazabilidad se arma con el backlog real, no con una copia: si una
# historia cambia de requisito, el anexo cambia solo la próxima vez que se genera.
BACKLOG = json.loads(
    (Path(__file__).resolve().parent.parent / "jira" / "backlog.json")
    .read_text(encoding="utf-8")
)

# Junto al script, no en el directorio desde el que se invoque.
SALIDA = str(Path(__file__).resolve().parent / "Acta_Acuerdo_AdultTrainer.pdf")

# ---------------------------------------------------------------- paleta
PINO      = colors.HexColor("#0F5C4A")
TINTA     = colors.HexColor("#16211F")
TINTA_SUA = colors.HexColor("#4A5551")
GRIS      = colors.HexColor("#78827E")
REGLA     = colors.HexColor("#D2D8D4")
FONDO     = colors.HexColor("#F1F4F2")

# ---------------------------------------------------------------- estilos
_ss = getSampleStyleSheet()

institucional = ParagraphStyle(
    "institucional", parent=_ss["Normal"], fontName="Helvetica-Bold",
    fontSize=10.5, leading=14, textColor=TINTA, alignment=TA_CENTER,
)
institucional_sub = ParagraphStyle(
    "institucionalSub", parent=institucional, fontName="Helvetica",
    fontSize=9.5, textColor=TINTA_SUA,
)
titulo_portada = ParagraphStyle(
    "tituloPortada", parent=_ss["Title"], fontName="Helvetica-Bold",
    fontSize=19, leading=24, textColor=TINTA, alignment=TA_CENTER, spaceAfter=0,
)
subtitulo_portada = ParagraphStyle(
    "subPortada", parent=_ss["Normal"], fontName="Helvetica-Oblique",
    fontSize=11.5, leading=16, textColor=TINTA_SUA, alignment=TA_CENTER,
)
portada_meta_label = ParagraphStyle(
    "portadaMetaLabel", parent=_ss["Normal"], fontName="Helvetica-Bold",
    fontSize=9.6, leading=15, textColor=TINTA,
)
portada_meta_val = ParagraphStyle(
    "portadaMetaVal", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=9.6, leading=15, textColor=TINTA_SUA,
)
portada_fecha = ParagraphStyle(
    "portadaFecha", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=10, leading=14, textColor=TINTA_SUA, alignment=TA_CENTER,
)
h1 = ParagraphStyle(
    "h1", parent=_ss["Heading1"], fontName="Helvetica-Bold",
    fontSize=13.5, leading=17, textColor=TINTA,
    spaceBefore=15, spaceAfter=6,
)
h2 = ParagraphStyle(
    "h2", parent=_ss["Heading2"], fontName="Helvetica-Bold",
    fontSize=11, leading=14, textColor=PINO,
    spaceBefore=11, spaceAfter=4,
)
cuerpo = ParagraphStyle(
    "cuerpo", parent=_ss["BodyText"], fontName="Helvetica",
    fontSize=9.8, leading=14.4, textColor=TINTA_SUA,
    alignment=TA_JUSTIFY, spaceAfter=7,
)
vineta = ParagraphStyle(
    "vineta", parent=cuerpo, leftIndent=13, bulletIndent=3, spaceAfter=4.5,
)
celda = ParagraphStyle(
    "celda", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=8.7, leading=12.2, textColor=TINTA_SUA,
)
celda_id = ParagraphStyle(
    "celdaId", parent=celda, fontName="Helvetica-Bold", textColor=PINO,
)
celda_encab = ParagraphStyle(
    "celdaEncab", parent=celda, fontName="Helvetica-Bold",
    fontSize=7.8, textColor=GRIS,
)
acuerdo_texto = ParagraphStyle(
    "acuerdoTexto", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=11, leading=18, textColor=TINTA, alignment=TA_JUSTIFY,
)
firma_label = ParagraphStyle(
    "firmaLabel", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=9, leading=13, textColor=GRIS, alignment=TA_CENTER,
)


def tabla(datos, anchos, alto_encabezado=True):
    t = Table(datos, colWidths=anchos, repeatRows=1 if alto_encabezado else 0)
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, REGLA),
    ]
    if alto_encabezado:
        estilo += [
            ("LINEBELOW", (0, 0), (-1, 0), 0.9, colors.HexColor("#B9C1BC")),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ]
    t.setStyle(TableStyle(estilo))
    return t


# ---------------------------------------------------------------- página
def decorar_portada(canvas, doc):
    canvas.saveState()
    ancho, alto = A4
    canvas.setStrokeColor(PINO)
    canvas.setLineWidth(1.3)
    canvas.line(2.3 * cm, alto - 2.0 * cm, ancho - 2.3 * cm, alto - 2.0 * cm)
    canvas.restoreState()


def decorar_pagina(canvas, doc):
    canvas.saveState()
    ancho, alto = A4
    canvas.setFont("Helvetica", 7.4)
    canvas.setFillColor(GRIS)
    canvas.drawString(
        2.3 * cm, 1.35 * cm,
        "Departamento de Ingeniería en Computación e Informática · "
        "Facultad de Ingeniería · Universidad de Tarapacá")
    canvas.drawRightString(ancho - 2.3 * cm, 1.35 * cm, str(doc.page))
    canvas.setStrokeColor(REGLA)
    canvas.setLineWidth(0.4)
    canvas.line(2.3 * cm, 1.72 * cm, ancho - 2.3 * cm, 1.72 * cm)
    canvas.restoreState()


def fila_meta(etiqueta_txt, valor_txt):
    return [Paragraph(etiqueta_txt, portada_meta_label),
            Paragraph(valor_txt, portada_meta_val)]




def parrafos(texto, estilo=cuerpo):
    """El contenido compartido separa párrafos con línea en blanco."""
    return [Paragraph(t.strip(), estilo) for t in texto.split("\n\n") if t.strip()]


def tabla_requisitos(filas):
    encab = [Paragraph("ID", celda_encab), Paragraph("REQUISITO", celda_encab),
             Paragraph("DESCRIPCIÓN", celda_encab)]
    cuerpo_filas = [[Paragraph(i, celda_id), Paragraph(r, celda), Paragraph(d, celda)]
                    for i, r, d in filas]
    return tabla([encab] + cuerpo_filas, [1.5 * cm, 4.3 * cm, 9.8 * cm])


def construir():
    doc = BaseDocTemplate(
        SALIDA, pagesize=A4,
        leftMargin=2.6 * cm, rightMargin=2.6 * cm,
        topMargin=2.6 * cm, bottomMargin=2.2 * cm,
        title="Adult-Trainer — Documento de requisitos y Acta de acuerdo",
        author="Juan Meneses, Andrea Navia",
        subject="Documento de requisitos y Acta de acuerdo — Adult-Trainer",
    )
    marco = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="principal")
    doc.addPageTemplates([
        PageTemplate(id="portada", frames=[marco], onPage=decorar_portada),
        PageTemplate(id="base", frames=[marco], onPage=decorar_pagina),
    ])

    F = []  # flujo

    # ================================================== PORTADA
    F.append(Spacer(1, 30))
    F.append(Paragraph("UNIVERSIDAD DE TARAPACÁ", institucional))
    F.append(Spacer(1, 3))
    F.append(Paragraph("FACULTAD DE INGENIERÍA", institucional_sub))
    F.append(Paragraph("INGENIERÍA CIVIL EN COMPUTACIÓN E INFORMÁTICA", institucional_sub))
    F.append(Paragraph("ARICA – CHILE", institucional_sub))
    F.append(Spacer(1, 90))

    F.append(Paragraph("Documento de requisitos y", subtitulo_portada))
    F.append(Paragraph("Acta de acuerdo para el proyecto", subtitulo_portada))
    F.append(Spacer(1, 10))
    F.append(Paragraph("Adult-Trainer", titulo_portada))
    F.append(Paragraph("“Trainer for Senior Citizens (3rd Age)”", subtitulo_portada))
    F.append(Spacer(1, 90))

    meta = Table([
        fila_meta("Equipo de desarrollo:", "Juan Meneses<br/>Andrea Navia"),
        fila_meta("Cliente:", "Rodrigo Romo, kinesiólogo — contraparte del proyecto<br/>"
                              "Hogar de Cristo<br/>"
                              "Programa Más Adultos Mayores Autovalentes"),
        fila_meta("Curso:", "Proyecto IV ICCI"),
        fila_meta("Profesor:", "Diego Aracena Pizarro"),
    ], colWidths=[3.6 * cm, 11.2 * cm])
    meta.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    F.append(meta)
    F.append(Spacer(1, 60))
    F.append(Paragraph("Arica, Chile — septiembre de 2026", portada_fecha))
    F.append(Paragraph(
        "<i>Documento enviado para revisión previa a la reunión de firma — "
        "la firma se completa una vez validado en conjunto con el cliente.</i>",
        ParagraphStyle("nota_borrador", parent=portada_fecha, fontSize=8.4,
                       textColor=GRIS, spaceBefore=8)))

    F.append(NextPageTemplate("base"))
    F.append(PageBreak())

    # ================================================== RESUMEN
    F.append(Paragraph("Resumen o introducción", h1))
    F.extend(parrafos(RESUMEN))

    # ================================================== I. DEFINICIÓN
    F.append(Paragraph("I. Definición del proyecto", h1))

    F.append(Paragraph("Contexto", h2))
    F.extend(parrafos(CONTEXTO))

    F.append(Paragraph("Descripción del problema", h2))
    F.extend(parrafos(PROBLEMA))

    F.append(Paragraph("Descripción de la solución", h2))
    F.extend(parrafos(SOLUCION))

    # ---- plan comprometido: las mismas fechas que la carta Gantt y Jira
    F.append(Paragraph("Plan de trabajo comprometido", h2))
    F.append(Paragraph(
        "El trabajo se organiza en seis ciclos quincenales sobre el calendario del "
        "semestre, con cierre el 14 de diciembre de 2026. Estas son las mismas fechas "
        "que rigen la carta Gantt y el tablero de seguimiento del proyecto.",
        cuerpo))

    plan = [[Paragraph("CICLO", celda_encab), Paragraph("FECHAS", celda_encab),
             Paragraph("TRABAJO COMPROMETIDO", celda_encab)]]
    plan.append([Paragraph(FASE_CERO[0], celda_id), Paragraph(FASE_CERO[1], celda),
                 Paragraph(FASE_CERO[2], celda)])
    for nombre, fechas, detalle in PLAN_SPRINTS:
        plan.append([Paragraph(nombre, celda_id), Paragraph(fechas, celda),
                     Paragraph(detalle, celda)])
    F.append(tabla(plan, [1.9 * cm, 2.6 * cm, 11.1 * cm]))

    F.append(Paragraph("Hitos de entrega", h2))
    hitos = [[Paragraph("FECHA", celda_encab), Paragraph("HITO", celda_encab)]]
    hitos += [[Paragraph(f, celda_id), Paragraph(t, celda)] for f, t in HITOS_RAMO]
    F.append(tabla(hitos, [2.7 * cm, 12.9 * cm]))

    # ================================================== II. REQUISITOS
    F.append(Paragraph("II. Requisitos del sistema", h1))

    F.append(Paragraph("Requisitos de alto nivel", h2))
    for texto in ALTO_NIVEL:
        F.append(Paragraph(texto, vineta, bulletText="—"))

    F.append(Paragraph("Requisitos funcionales", h2))
    F.append(tabla_requisitos(FUNCIONALES))

    F.append(Paragraph("Requisitos no funcionales", h2))
    F.append(tabla_requisitos(NO_FUNCIONALES))

    # ================================================== ANEXO: TRAZABILIDAD
    F.append(PageBreak())
    F.append(Paragraph("Anexo — Trazabilidad de los requisitos", h1))
    F.append(Paragraph(
        "Cada requisito de este documento está asociado al trabajo que lo construye. "
        "La tabla se genera desde el backlog del proyecto, de modo que refleja el "
        "estado real del plan y no una lista escrita aparte. Los requisitos marcados "
        "como <i>ya implementado</i> están satisfechos por el sistema existente y por "
        "la etapa de Visión Computacional cerrada en julio de 2026.",
        cuerpo))

    por_requisito = {}
    for historia in BACKLOG["historias"]:
        for requisito in historia.get("requisitos", []):
            por_requisito.setdefault(requisito, []).append(
                (historia["ref"], historia["sprint"]))
    ya_cubiertos = BACKLOG["_meta"].get("requisitos_cubiertos_por_base", {})

    filas = [[Paragraph("REQUISITO", celda_encab), Paragraph("LO CONSTRUYE", celda_encab),
              Paragraph("SPRINT", celda_encab)]]
    for ident, nombre, _descripcion in list(FUNCIONALES) + list(NO_FUNCIONALES):
        trabajo = por_requisito.get(ident, [])
        if trabajo:
            quien = ", ".join(ref for ref, _s in trabajo)
            cuando = ", ".join(str(n) for n in sorted({s for _r, s in trabajo}))
        else:
            quien = "Ya implementado"
            cuando = "—"
        if ident in ya_cubiertos and trabajo:
            quien += " (base ya implementada)"
        filas.append([Paragraph(f"<b>{ident}</b> {nombre}", celda),
                      Paragraph(quien, celda), Paragraph(cuando, celda)])
    F.append(tabla(filas, [7.4 * cm, 6.2 * cm, 2.0 * cm]))

    # ================================================== III. ACTA
    F.append(PageBreak())
    F.append(Paragraph("III. Acta de acuerdo formal", h1))
    F.append(Spacer(1, 10))

    recuadro = Table([[Paragraph(
        "Yo _______________________________________________ en representación de "
        "<b>Hogar de Cristo</b>, en el marco del Programa Más Adultos Mayores "
        "Autovalentes, en adelante cliente usuario del proyecto "
        "<b>“Adult-Trainer — Trainer for Senior Citizens (3rd Age)”</b>. "
        "Estoy de acuerdo con los requisitos planteados en este documento y autorizo al "
        "equipo de software compuesto por <b>Juan Meneses</b> y <b>Andrea Navia</b>, "
        "ambos estudiantes de la carrera Ingeniería Civil en Computación e Informática "
        "de la Universidad de Tarapacá, el desarrollo del sistema (subsistema o "
        "aplicación) sugerido.",
        acuerdo_texto)]], colWidths=[15.3 * cm])
    recuadro.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FONDO),
        ("BOX", (0, 0), (-1, -1), 0.6, REGLA),
        ("LEFTPADDING", (0, 0), (-1, -1), 18),
        ("RIGHTPADDING", (0, 0), (-1, -1), 18),
        ("TOPPADDING", (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
    ]))
    F.append(recuadro)
    F.append(Spacer(1, 55))

    firma = Table([
        ["_______________________________", "_______________________________"],
        [Paragraph("Firma y nombre del cliente<br/>Rodrigo Romo, kinesiólogo", firma_label),
         Paragraph("Fecha", firma_label)],
    ], colWidths=[8.5 * cm, 6.8 * cm])
    firma.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 1), (-1, 1), 4),
    ]))
    F.append(firma)

    doc.build(F)
    print(f"Generado: {SALIDA}")
    print(f"  Requisitos de alto nivel:  {len(ALTO_NIVEL)}")
    print(f"  Requisitos funcionales:    {len(FUNCIONALES)}")
    print(f"  Requisitos no funcionales: {len(NO_FUNCIONALES)}")


if __name__ == "__main__":
    construir()
