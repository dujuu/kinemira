# -*- coding: utf-8 -*-
"""Genera los dos PDF de análisis del problema pedidos por el profesor.

A — Lectura del encargo: se construye SOLO con la carta del cliente
    (PLAN-KINE-ADULTO-MAYOR.pdf, 28-ago-2026). No asume conocimiento del
    código heredado ni del trabajo ya realizado.

B — Estado real del sistema: responde las mismas cuatro preguntas
    (problema / dolor / qué pensamos / cómo lo resolvemos) con el contexto
    del diagnóstico del código de 2023 y del aporte de visión computacional
    ya cerrado y verificado.
"""
import os
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, Table, TableStyle, KeepTogether)

ROOT = "/home/duju/Escritorio/proyectoVision"

# ---------------------------------------------------------------- tipografía
FONTS = "/home/duju/.local/share/fonts/kundev"
pdfmetrics.registerFont(TTFont("Display", f"{FONTS}/DMSerifDisplay-Regular.ttf"))
pdfmetrics.registerFont(TTFont("DisplayIt", f"{FONTS}/DMSerifDisplay-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Body", f"{FONTS}/Inter-Regular.ttf"))
pdfmetrics.registerFont(TTFont("BodyBd", f"{FONTS}/Inter-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Mono", f"{FONTS}/SpaceMono-Regular.ttf"))
pdfmetrics.registerFont(TTFont("MonoBd", f"{FONTS}/SpaceMono-Bold.ttf"))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBd",
                              italic="Body", boldItalic="BodyBd")

# ------------------------------------------------------------------- paleta
INK      = HexColor("#101E24")   # titulares
BODY     = HexColor("#35474E")   # texto corrido
MUTED    = HexColor("#6E8087")   # metadatos, notas
ACCENT   = HexColor("#0B6B63")   # teal clínico
ACCENTDK = HexColor("#064A44")   # cabeceras de tabla
ACCENTSF = HexColor("#E4EFED")   # fondo suave teal
AMBER    = HexColor("#9C5A12")   # marca del "dolor"
AMBERSF  = HexColor("#F7EFE4")
RULE     = HexColor("#D3DCDA")
PANEL    = HexColor("#F2F6F5")
ZEBRA    = HexColor("#F7FAF9")
WHITE    = HexColor("#FFFFFF")
PAPER    = HexColor("#FCFDFD")

# ------------------------------------------------------------------ geometría
PW, PH = letter
ML = MR = 62
MT_FIRST = 236          # espacio del cabezal en la página 1
MT_REST = 62
MB = 58
CW = PW - ML - MR

# -------------------------------------------------------------------- estilos
def ps(name, **kw):
    kw.setdefault("fontName", "Body")
    kw.setdefault("textColor", BODY)
    return ParagraphStyle(name, **kw)

S_BODY = ps("body", fontSize=9.9, leading=15.4, alignment=TA_JUSTIFY,
            spaceAfter=8)
S_LEAD = ps("lead", fontSize=11.6, leading=17.6, textColor=INK,
            alignment=TA_LEFT, spaceAfter=10)
S_H1 = ps("h1", fontName="Display", fontSize=17.5, leading=21, textColor=INK,
          spaceBefore=0, spaceAfter=2)
S_H1N = ps("h1n", fontName="Display", fontSize=17.5, leading=21, textColor=ACCENT)
S_EY = ps("ey", fontName="MonoBd", fontSize=6.6, leading=9, textColor=ACCENT,
          charSpace=1.5, spaceAfter=4)
S_H2 = ps("h2", fontName="BodyBd", fontSize=10.2, leading=14, textColor=INK,
          spaceBefore=9, spaceAfter=4)
S_BULL = ps("bull", fontSize=9.9, leading=15.2, alignment=TA_LEFT,
            leftIndent=15, bulletIndent=3, spaceAfter=6)
S_NOTE = ps("note", fontSize=8.5, leading=13, textColor=MUTED, spaceAfter=4)
S_PANEL = ps("panel", fontSize=9.9, leading=15.4, textColor=INK,
             alignment=TA_LEFT)
S_PANLB = ps("panlb", fontName="MonoBd", fontSize=6.6, leading=9,
             textColor=ACCENT, charSpace=1.4, spaceAfter=3)
S_TH = ps("th", fontName="MonoBd", fontSize=6.8, leading=9.5, textColor=WHITE,
          charSpace=0.9)
S_TD = ps("td", fontSize=8.9, leading=12.8)
S_TDB = ps("tdb", fontName="BodyBd", fontSize=8.9, leading=12.8, textColor=INK)
S_TDM = ps("tdm", fontName="Mono", fontSize=7.8, leading=12.4, textColor=ACCENT)
S_CAP = ps("cap", fontName="Mono", fontSize=7.2, leading=10.5, textColor=MUTED,
           spaceBefore=4, spaceAfter=10)
S_ST_OK = ps("stok", fontName="MonoBd", fontSize=7.2, leading=11.5, textColor=ACCENT)
S_ST_WAIT = ps("stwait", fontName="MonoBd", fontSize=7.2, leading=11.5, textColor=AMBER)

# ------------------------------------------------------------------ flowables
def h1(num, text):
    """Encabezado de sección: filete + número en teal + título en serif."""
    bar = Table([[""]], colWidths=[CW], rowHeights=[1.6])
    bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), RULE),
                             ("LINEABOVE", (0, 0), (0, 0), 1.6, ACCENT),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                             ("TOPPADDING", (0, 0), (-1, -1), 0),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    head = Paragraph(f'<font color="#0B6B63">{num}</font>  {text}', S_H1)
    return KeepTogether([Spacer(1, 16), bar, Spacer(1, 9), head, Spacer(1, 7)])


def p(text, style=S_BODY):
    return Paragraph(text, style)


def bullets(items, color=ACCENT):
    out = []
    for it in items:
        out.append(Paragraph(it, S_BULL, bulletText="–"))
    return out


def panel(label, text, tone="accent"):
    """Bloque destacado con barra lateral de color."""
    bg, bar, lab = PANEL, ACCENT, ACCENT
    if tone == "amber":
        bg, bar, lab = AMBERSF, AMBER, AMBER
    lb = ParagraphStyle("lb", parent=S_PANLB, textColor=lab)
    inner = [Paragraph(label.upper(), lb)] if label else []
    inner.append(Paragraph(text, S_PANEL))
    t = Table([["", inner]], colWidths=[3.2, CW - 3.2])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), bar),
        ("BACKGROUND", (1, 0), (1, 0), bg),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (0, 0), 0),
        ("TOPPADDING", (0, 0), (0, 0), 0), ("BOTTOMPADDING", (0, 0), (0, 0), 0),
        ("LEFTPADDING", (1, 0), (1, 0), 13), ("RIGHTPADDING", (1, 0), (1, 0), 13),
        ("TOPPADDING", (1, 0), (1, 0), 11), ("BOTTOMPADDING", (1, 0), (1, 0), 12),
    ]))
    return KeepTogether([Spacer(1, 3), t, Spacer(1, 11)])


def table(header, rows, widths, caption=None, mono_col=None, bold_col=0,
          state_col=None):
    """Tabla con cabecera teal, filas cebra y filetes finos."""
    data = [[Paragraph(h.upper(), S_TH) for h in header]]
    for r in rows:
        cells = []
        for i, c in enumerate(r):
            st = S_TD
            if i == bold_col:
                st = S_TDB
            if mono_col is not None and i == mono_col:
                st = S_TDM
            if state_col is not None and i == state_col:
                st = S_ST_WAIT if c.lower().startswith("pendiente") else S_ST_OK
            cells.append(Paragraph(c, st))
        data.append(cells)
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), ACCENTDK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 1), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 7),
        ("LINEBELOW", (0, 1), (-1, -2), 0.4, RULE),
        ("LINEBELOW", (0, -1), (-1, -1), 0.9, ACCENT),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), ZEBRA))
    t.setStyle(TableStyle(style))
    flow = [Spacer(1, 4), t]
    if caption:
        flow.append(Paragraph(caption, S_CAP))
    else:
        flow.append(Spacer(1, 10))
    return flow


# --------------------------------------------------------------- cabezal y pie
def tracked(c, x, y, text, font, size, color, tracking=0.0, align="left"):
    """Dibuja texto con letter-spacing (el canvas no expone setCharSpace)."""
    w = pdfmetrics.stringWidth(text, font, size) + tracking * max(len(text) - 1, 0)
    if align == "right":
        x -= w
    t = c.beginText()
    t.setTextOrigin(x, y)
    t.setFont(font, size)
    t.setFillColor(color)
    t.setCharSpace(tracking)
    t.textOut(text)
    t.setCharSpace(0)          # el estado del text object se propaga al canvas
    c.drawText(t)
    return w


def make_canvas_hooks(doc_spec):
    eyebrow = doc_spec["eyebrow"]
    title = doc_spec["title"]
    subtitle = doc_spec["subtitle"]
    meta = doc_spec["meta"]
    footer = doc_spec["footer"]

    def paint_ground(c):
        c.setFillColor(PAPER)
        c.rect(0, 0, PW, PH, stroke=0, fill=1)

    def paint_footer(c, doc):
        y = MB - 24
        c.setStrokeColor(RULE)
        c.setLineWidth(0.4)
        c.line(ML, y + 13, PW - MR, y + 13)
        tracked(c, ML, y, footer, "Mono", 6.8, MUTED, 0.6)
        tracked(c, PW - MR, y, "%02d" % c.getPageNumber(), "MonoBd", 6.8,
                ACCENT, 0.6, align="right")

    def first(c, doc):
        c.saveState()
        paint_ground(c)

        # banda superior de identidad
        c.setFillColor(ACCENTDK)
        c.rect(0, PH - 15, PW, 15, stroke=0, fill=1)
        c.setFillColor(ACCENT)
        c.rect(0, PH - 18.5, PW * 0.33, 3.5, stroke=0, fill=1)

        y = PH - 66
        tracked(c, ML, y, eyebrow, "MonoBd", 7.0, ACCENT, 1.8)

        # título en serif, línea por línea
        y -= 32
        c.setFillColor(INK)
        for i, line in enumerate(title):
            c.setFont("Display", 27)
            c.drawString(ML, y - i * 31, line)
        y -= (len(title) - 1) * 31

        # subtítulo
        y -= 26
        c.setFont("Body", 10.6)
        c.setFillColor(BODY)
        for i, line in enumerate(subtitle):
            c.drawString(ML, y - i * 15, line)
        y -= (len(subtitle) - 1) * 15

        # filete + metadatos en dos columnas de etiqueta/valor
        y -= 22
        c.setStrokeColor(ACCENT)
        c.setLineWidth(1.4)
        c.line(ML, y, ML + 54, y)
        c.setStrokeColor(RULE)
        c.setLineWidth(0.5)
        c.line(ML + 54, y, PW - MR, y)

        y -= 17
        colw = CW / len(meta)
        for i, (label, value) in enumerate(meta):
            x = ML + i * colw
            tracked(c, x, y, label.upper(), "MonoBd", 6.2, MUTED, 1.2)
            c.setFont("Body", 8.6)
            c.setFillColor(INK)
            for j, ln in enumerate(value):
                c.drawString(x, y - 12 - j * 11, ln)

        paint_footer(c, doc)
        c.restoreState()

    def rest(c, doc):
        c.saveState()
        paint_ground(c)
        c.setFillColor(ACCENTSF)
        c.rect(0, PH - 6, PW, 6, stroke=0, fill=1)
        tracked(c, ML, PH - 34, doc_spec["running"], "Mono", 6.8, MUTED, 0.6)
        paint_footer(c, doc)
        c.restoreState()

    return first, rest


def build(spec, out_path):
    doc = BaseDocTemplate(out_path, pagesize=letter,
                          leftMargin=ML, rightMargin=MR,
                          topMargin=MT_REST, bottomMargin=MB,
                          title=spec["pdftitle"], author="Juan Meneses",
                          subject=spec["pdfsubject"])
    f_first = Frame(ML, MB, CW, PH - MT_FIRST - MB, id="first",
                    leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    f_rest = Frame(ML, MB, CW, PH - MT_REST - MB, id="rest",
                   leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    on_first, on_rest = make_canvas_hooks(spec)
    doc.addPageTemplates([
        PageTemplate(id="first", frames=[f_first], onPage=on_first,
                     autoNextPageTemplate="rest"),
        PageTemplate(id="rest", frames=[f_rest], onPage=on_rest),
    ])
    doc.build(spec["story"])
    print("escrito:", out_path)


# =============================================================================
# DOCUMENTO A — Lectura del encargo (solo la carta del cliente)
# =============================================================================
def story_a():
    s = []
    s.append(panel(
        "Base de este documento",
        'Todo lo que sigue se deduce <b>únicamente</b> de la carta del cliente '
        '(<font name="Mono" size="8.6">PLAN-KINE-ADULTO-MAYOR.pdf</font>, '
        '28 de agosto de 2026). No se asume conocimiento del código, del sistema '
        'existente ni de trabajo previo: es la lectura del problema tal como llega '
        'desde el cliente.'))

    s.append(h1("01", "¿Cuál es el problema?"))
    s.append(p("El adulto mayor necesita ejercitarse justamente porque dejar de moverse "
               "es lo que lo deteriora. Pero ejercitarse sin supervisión kinesiológica "
               "es riesgoso a esa edad, y no hay kinesiólogos suficientes para acompañar "
               "a cada paciente en cada repetición. Ese es el problema: <b>la indicación "
               "clínica existe, la supervisión no alcanza.</b>", S_LEAD))
    s.append(p("La carta lo plantea en un contexto concreto — el programa de adultos "
               "mayores autovalentes — y nombra los cuatro daños que se quieren evitar: "
               "riesgo de caídas, dismovilidad, atrofia muscular y lesiones por úlceras. "
               "Los cuatro tienen la misma raíz: el paciente se mueve menos de lo que "
               "debería, o se mueve mal. Conviene separar el problema en tres capas, "
               "porque cada una se resuelve distinto."))

    s.extend(table(
        ["Capa", "En qué consiste", "Por qué importa"],
        [["Clínica",
          "La inactividad produce dismovilidad, atrofia y caídas; el ejercicio mal "
          "ejecutado produce la lesión traumática que se quería prevenir.",
          "El ejercicio incorrecto no es neutro: en esta población hace daño."],
         ["Operacional",
          "El ejercicio se prescribe en el centro pero se ejecuta lejos del "
          "kinesiólogo, entre una sesión y la siguiente.",
          "Es el intervalo en que nadie observa: ahí ocurre casi todo el ejercicio."],
         ["De información",
          "El profesional no tiene registro objetivo de qué hizo el paciente, cuánto "
          "ni con qué calidad.",
          "Sin datos, la progresión del programa se ajusta por memoria del paciente."]],
        [CW * 0.16, CW * 0.46, CW * 0.38]))

    s.append(panel(
        "El problema en una frase",
        "Entre una sesión de kinesiología y la siguiente, el sistema de salud queda "
        "<b>ciego</b>: no sabe si el adulto mayor ejercitó, cuánto, ni si lo hizo de "
        "una forma que ayuda o que lesiona."))

    s.append(h1("02", "¿Cuál es el dolor?"))
    s.append(p("El problema es una descripción; el dolor es de alguien. En este encargo "
               "hay tres actores y a cada uno le duele algo distinto — y esos dolores no "
               "se resuelven con la misma funcionalidad."))
    s.extend(table(
        ["Quién", "Qué le duele", "Cómo se manifiesta hoy"],
        [["Adulto mayor",
          "No saber si lo está haciendo bien. Nadie lo corrige mientras ejercita.",
          "La duda se resuelve por el lado malo: o abandona el programa, o insiste con "
          "una técnica que le va a costar una lesión."],
         ["Kinesiólogo<br/><font name='Body' size='7.6' color='#6E8087'>Rodrigo Romo, guía del proyecto</font>",
          "No poder estar en todas partes. Su tiempo clínico se consume supervisando "
          "repeticiones, que es lo más mecánico de su trabajo.",
          "Evalúa el avance con lo que el paciente recuerda haber hecho, no con lo que "
          "efectivamente hizo."],
         ["Programa / institución",
          "Financiar una intervención cuyo efecto no puede medir paciente por paciente.",
          "La adherencia se pierde en silencio y no queda rastro de en qué momento ni "
          "por qué el paciente dejó de ejercitar."]],
        [CW * 0.20, CW * 0.40, CW * 0.40]))
    s.append(panel(
        "El dolor de fondo",
        "Los tres dolores son la misma ausencia vista desde tres lugares: <b>nadie "
        "observa la ejecución</b>. El paciente no recibe corrección, el profesional no "
        "recibe evidencia y la institución no recibe medición.", tone="amber"))

    s.append(h1("03", "¿Qué pensamos sobre esto?"))
    s.append(p("Cuatro posiciones que ordenan cómo vamos a abordar el encargo. No son "
               "conclusiones técnicas todavía — son la lectura que hacemos del problema "
               "y que queremos contrastar con el cliente."))

    s.append(p("1 · El problema no es contar repeticiones.", S_H2))
    s.append(p("Contar es la parte fácil y es la que salta a la vista. Pero lo que decide "
               "si el paciente mejora o se lesiona es <b>cómo</b> hace cada repetición: "
               "el rango del movimiento, la velocidad, si compensa con un lado. Una "
               "aplicación que solo cuenta le pone tecnología encima al mismo problema y "
               "lo deja intacto — incluso lo empeora, porque le da al paciente la "
               "confianza de un número que no verifica nada."))

    s.append(p("2 · El sistema debe reemplazar el ojo del kinesiólogo, no su criterio.", S_H2))
    s.append(p("La máquina observa, mide y registra; el profesional prescribe, interpreta "
               "y decide. Mantener esa frontera no es una limitación técnica: es lo que "
               "hace que el sistema sea clínicamente aceptable y que el kinesiólogo lo "
               "quiera usar en vez de desconfiar de él."))

    s.append(p("3 · El valor no está en la sesión, está en la serie.", S_H2))
    s.append(p("Una sesión bien medida sirve poco por sí sola. El valor aparece cuando el "
               "kinesiólogo abre la ficha y ve la evolución de las últimas ocho semanas. "
               "Si el dato no queda guardado, no hay seguimiento — y seguimiento es "
               "exactamente la palabra que usa la carta."))

    s.append(p("4 · El contexto impone restricciones duras que no son negociables.", S_H2))
    s.append(p("El usuario tiene setenta años o más. Cámara web común, sin sensores "
               "adicionales, sin marcadores en el cuerpo, sin calibración previa. "
               "Cualquier cosa que exija que el paciente configure algo va a fallar en "
               "la práctica, por bien resuelta que esté en el laboratorio."))

    s.append(h1("04", "¿Cómo podríamos resolverlo?"))
    s.append(p("La carta ya apunta al camino técnico — visión computacional con OpenCV y "
               "MediaPipe. Nuestra propuesta es estructurarlo en cuatro movimientos, en "
               "este orden, porque cada uno depende del anterior."))
    s.extend(table(
        ["", "Movimiento", "Qué resuelve"],
        [["Ver",
          "Estimación de pose sobre cámara común: puntos anatómicos por cuadro y "
          "ángulos articulares derivados de ellos.",
          "Es la única forma de observar sin equipamiento clínico ni presencia física."],
         ["Juzgar",
          "Sobre esos ángulos, evaluar <b>calidad</b> además de cantidad: rango completo "
          "del movimiento, velocidad no brusca, simetría izquierda-derecha, postura "
          "inicial válida antes de empezar a contar.",
          "Ataca el dolor real del paciente: la diferencia entre ejercitar y lesionarse."],
         ["Corregir",
          "Retroalimentación visual y auditiva <b>durante</b> la ejecución, no después.",
          "Una corrección posterior no evita la lesión. Y la voz importa: este público "
          "no está mirando una pantalla mientras se agacha."],
         ["Registrar",
          "Persistir cada sesión — repeticiones, calidad, alertas — y mostrarla al "
          "kinesiólogo como evolución en el tiempo.",
          "Convierte el ejercicio en información clínica: es el 'seguimiento de programa' "
          "que pide la carta."]],
        [CW * 0.10, CW * 0.48, CW * 0.42], mono_col=0, bold_col=None))

    s.append(panel(
        "Cómo sabremos que resolvimos el problema",
        "El criterio de éxito no es «la aplicación funciona». Es: <b>el kinesiólogo puede "
        "tomar una decisión clínica sobre un paciente a partir de lo que el sistema "
        "registró, sin haber estado presente cuando el paciente ejercitó.</b> Si eso se "
        "cumple, el intervalo ciego dejó de existir."))

    s.append(h1("05", "Lo que la carta no dice y necesitamos preguntar"))
    s.append(p("Estas son las decisiones que no podemos tomar solos sin arriesgarnos a "
               "construir lo correcto para el problema equivocado. Van dirigidas al "
               "cliente en la próxima reunión."))
    s.extend(bullets([
        "<b>El marco normativo.</b> Resuelto: el cliente es <b>Hogar de Cristo</b> y la "
        "contraparte que valida y firma es <b>Rodrigo Romo, kinesiólogo</b>, en el "
        "contexto del Programa Más Adultos Mayores Autovalentes. La carta escribía "
        "«Sename» y el prototipo de 2023 se hizo para SENAMA, que ya no participa. "
        "Queda por confirmar qué exige Hogar de Cristo sobre custodia de datos de salud.",
        "<b>Qué ejercicios.</b> La carta no lista el protocolo. Necesitamos saber qué "
        "prescribe efectivamente el programa, para no implementar ejercicios elegidos "
        "por conveniencia de programación.",
        "<b>Dónde ejercita el paciente.</b> ¿En el centro con supervisión intermitente, o "
        "en su domicilio? Cambia por completo los supuestos de iluminación, encuadre y "
        "operación del sistema.",
        "<b>Quién opera la aplicación.</b> ¿El propio adulto mayor, un cuidador, o el "
        "kinesiólogo? Define toda la interfaz.",
        "<b>Qué evidencia da por buena una sesión.</b> Qué necesita ver el kinesiólogo "
        "para aceptar el registro del sistema en lugar del reporte verbal del paciente.",
    ]))
    return s


SPEC_A = {
    "eyebrow": "PROYECTO 4  ·  VISIÓN COMPUTACIONAL  ·  ANÁLISIS DEL PROBLEMA",
    "title": ["Lectura del encargo"],
    "subtitle": ["Qué problema nos trae el cliente, a quién le duele,",
                 "qué pensamos de eso y cómo proponemos resolverlo."],
    "meta": [("Equipo", ["Juan Meneses", "Andrea Navia"]),
             ("Cliente / guía", ["Rodrigo Romo", "Kinesiólogo"]),
             ("Fuente única", ["Carta del cliente", "28 · ago · 2026"]),
             ("Documento", ["Versión A", "sin contexto técnico"])],
    "running": "ANÁLISIS DEL PROBLEMA · VERSIÓN A · LECTURA DEL ENCARGO",
    "footer": "TRAINER FOR SENIOR CITIZENS (3RD AGE)  ·  MENESES · NAVIA",
    "pdftitle": "Lectura del encargo — Análisis del problema (versión A)",
    "pdfsubject": "Análisis del problema construido solo con la carta del cliente",
    "story": None,
}


# =============================================================================
# DOCUMENTO B — Estado real del sistema (con el contexto ya construido)
# =============================================================================
def story_b():
    s = []
    s.append(panel(
        "Base de este documento",
        "Las mismas cuatro preguntas, respondidas ahora con todo lo que sabemos: la "
        "carta del cliente, el <b>diagnóstico del código heredado</b> de 2023 y el "
        "<b>aporte de visión computacional</b> ya implementado y verificado en esta "
        "etapa. Aquí el problema deja de ser una hipótesis y pasa a tener evidencia "
        "medida."))

    s.append(h1("01", "¿Cuál es el problema?"))
    s.append(p("El problema no es que la aplicación no exista. Existe: Adult-Trainer, "
               "entregada en 2023 por un equipo previo para SENAMA, que ya no participa "
               "en el proyecto. El problema es que "
               "lo entregado es un <b>prototipo demostrativo</b> — el módulo de visión "
               "funciona aislado, pero el ciclo clínico completo nunca se cierra.", S_LEAD))
    s.append(p("El ciclo que el proyecto promete es: el kinesiólogo prescribe una rutina, "
               "el paciente ejecuta frente a la cámara, el sistema evalúa, el resultado "
               "queda registrado y el profesional ajusta la rutina. De esos cinco pasos, "
               "el sistema heredado cumple uno y medio. La inspección del código lo "
               "mostró con precisión:"))
    s.extend(table(
        ["Hallazgo", "Qué encontramos", "Ref."],
        [["Cuenta, pero no recuerda",
          "La tabla <font name='Mono' size='7.8'>Registros</font> existe en la base de "
          "datos y <b>ninguna ruta escribe en ella</b>. Las repeticiones contadas se "
          "pierden al cerrar el stream de video.",
          "N2 · L4"],
         ["Cuenta lo que nadie le pidió",
          "El ejercicio está fijo en el código (siempre flexiones). La vista de cámara "
          "no recibe qué prescribió el kinesiólogo para ese paciente.",
          "N3 · N4"],
         ["Contaba mal",
          "El temblor cuadro a cuadro de los puntos de MediaPipe se propagaba al ángulo: "
          "un video de <b>4 flexiones reales se contaba como 14</b>.",
          "L1"],
         ["Contaba cantidad, no calidad",
          "Una repetición incompleta, brusca o compensada con un solo lado sumaba igual "
          "que una bien hecha. No existía noción de error de ejecución.",
          "L2 · L3"],
         ["Faltaba lo comprometido",
          "La ayuda de voz y la adaptación a limitaciones físicas del paciente estaban "
          "prometidas en el informe original y no se implementaron.",
          "N1 · N5"]],
        [CW * 0.22, CW * 0.63, CW * 0.15], mono_col=2,
        caption="Referencias al informe de diagnóstico técnico (julio 2026). "
                "N = comprometido y no implementado · L = limitación del módulo de visión."))

    s.append(h1("02", "¿Cuál es el dolor?"))
    s.append(p("El dolor es el mismo que describe la carta. La diferencia es que ahora "
               "podemos señalar exactamente dónde se produce dentro del sistema — y en "
               "varios casos, cuantificarlo."))
    s.extend(table(
        ["Lo que pide la carta", "Qué lo impedía", "Evidencia"],
        [["Ejercitar de manera <b>efectiva</b>",
          "Conteo inflado por el ruido de la estimación de pose.",
          "14 reps contadas vs. 4 reales"],
         ["Ejercitar de manera <b>segura</b>, evitando lesiones traumáticas",
          "El sistema no evaluaba la ejecución: una sentadilla con el tronco mal "
          "inclinado contaba igual que una correcta.",
          "Sin detección de errores (L2)"],
         ["<b>Seguimiento</b> del programa kinesiológico",
          "Nada se persiste. Cada sesión desaparece al cerrar la cámara.",
          "0 escrituras en Registros"],
         ["Adecuado a las <b>características etarias</b>",
          "Solo sentadilla y flexión de brazos en el suelo; ninguna adaptada a "
          "limitación física, pese a existir la tabla en la base de datos.",
          "N5 sin implementar"],
         ["Prevención de <b>caídas</b> y dismovilidad",
          "Los dos ejercicios implementados no pertenecen a ningún protocolo publicado "
          "de prevención de caídas para esta población.",
          "Elección sin base clínica"]],
        [CW * 0.28, CW * 0.46, CW * 0.26], mono_col=2))
    s.append(panel(
        "El dolor, dicho sin rodeos",
        "El equipo anterior entregó un sistema que <b>impresiona en la demostración y no "
        "deja registro</b>. El kinesiólogo sigue exactamente igual de ciego que antes de "
        "que existiera la aplicación — solo que ahora hay una pantalla mostrando un "
        "número que además era incorrecto.", tone="amber"))

    s.append(h1("03", "¿Qué pensamos sobre esto?"))
    s.append(p("A diferencia de la versión anterior de este análisis, estas ya no son "
               "hipótesis: cada una se puso a prueba y algunas cambiaron por el "
               "resultado."))

    s.append(p("1 · La causa era la señal, no el contador.", S_H2))
    s.append(p("La sospecha inicial era que la lógica de conteo estaba mal escrita. El "
               "estudio de ablación mostró otra cosa: suavizar el ángulo ya calculado no "
               "arregla el conteo — se queda en 9 o 10 repeticiones con cualquier método "
               "(media móvil, mediana, promedio exponencial). Solo filtrar los puntos "
               "anatómicos <b>antes</b> de derivar el ángulo lo corrige (14 → 4). El "
               "ruido nace en la posición, no en el ángulo. Es una decisión de diseño "
               "validada con datos, no una preferencia."))

    s.append(p("2 · No hay que reescribir el sistema heredado; hay que envolverlo.", S_H2))
    s.append(p("Cada mejora se diseñó como una capa alrededor de la lógica existente, sin "
               "tocarla. La prueba de que la decisión fue correcta llegó después: las dos "
               "posturas terapéuticas nuevas se integraron reutilizando sin modificar el "
               "filtro, la máquina de estados y las métricas de calidad — solo cambiaron "
               "los umbrales. El diseño generaliza más allá de los ejercicios para los "
               "que se pensó."))

    s.append(p("3 · Un umbral sin sus condiciones de captura es una constante falsa.", S_H2))
    s.append(p("El umbral de asimetría de 15° se invalidó al probarlo: cuatro flexiones "
               "correctas, confirmadas visualmente, dispararon la alerta con valores de "
               "28° a 130°. La causa no es asimetría real sino perspectiva — el video no "
               "está grabado de frente y la proyección 2D ve los codos a distinta "
               "distancia de cámara. <b>No ajustamos el umbral a ciegas</b> para que "
               "cuadrara con ese video: quedó declarado como limitación. Un umbral "
               "heurístico se reporta junto con las condiciones bajo las que se midió."))

    s.append(p("4 · Qué ejercicio rastrear es una decisión clínica, no de ingeniería.", S_H2))
    s.append(p("Por eso las dos posturas nuevas — sentarse-y-pararse y extensión de "
               "rodilla sentado — salen del Programa de Ejercicios Otago y del test de "
               "sit-to-stand de 30 segundos, ambos protocolos con evidencia en prevención "
               "de caídas y promovidos en Chile por el propio SENAMA. No salen de lo que "
               "era más fácil de programar."))

    s.append(p("5 · Lo que mantiene el problema abierto ya no es la visión.", S_H2))
    s.append(p("El motor de visión computacional está cerrado y medido. Lo que sigue "
               "impidiendo que esto sea una herramienta clínica y no una demostración es "
               "el ciclo: que el ejercicio venga de la rutina del paciente y que el "
               "resultado quede guardado."))

    s.append(h1("04", "¿Cómo lo estamos resolviendo?"))
    s.append(p("Estado real, frente por frente. Lo cerrado va con la evidencia que lo "
               "respalda; lo pendiente va declarado como pendiente."))
    s.extend(table(
        ["Frente", "Qué se hizo", "Evidencia", "Estado"],
        [["Ruido de la estimación de pose <font name='Mono' size='7.4'>L1</font>",
          "Filtro temporal OneEuro aplicado sobre las trayectorias de los puntos "
          "anatómicos, antes de calcular cualquier ángulo.",
          "Jitter −33 % a −50 %; conteo de flexión corregido de 14 a 4.",
          "Cerrado"],
         ["Robustez del conteo <font name='Mono' size='7.4'>L5 · L6</font>",
          "Máquina de estados de sesión (sin persona → validando postura → contando → "
          "persona perdida) que exige postura inicial válida sostenida.",
          "Solo cuenta con postura válida; corregido el bug de vista de perfil.",
          "Cerrado"],
         ["Errores de forma <font name='Mono' size='7.4'>Aporte A</font>",
          "Reglas geométricas: inclinación del tronco en sentadilla, alineación corporal "
          "en flexión, con umbrales calibrados sobre repeticiones reales.",
          "0 falsas alarmas sobre repeticiones correctas.",
          "Cerrado"],
         ["Calidad y simetría <font name='Mono' size='7.4'>L2 · L3</font>",
          "Rango de movimiento, velocidad angular y asimetría izquierda-derecha por "
          "repetición, sin tocar la lógica de conteo.",
          "Sentadilla 8/8 en las tres métricas; asimetría de flexión invalidada por "
          "perspectiva y declarada como limitación.",
          "Cerrado con limitación"],
         ["Posturas terapéuticas nuevas",
          "Sentarse-y-pararse y extensión de rodilla sentado, fundamentadas en Otago y "
          "en el chair-stand test de 30 s.",
          "Verificadas con puntos sintéticos; aún sin video propio de validación visual.",
          "Implementado"],
         ["Auditoría de la retroalimentación en vivo",
          "Revisión de consistencia de lo que ve el paciente en pantalla.",
          "3 defectos corregidos: flecha de dirección invertida, rama de código "
          "inalcanzable en el semáforo, excepción sin capturar que cortaba el video.",
          "Cerrado"],
         ["Persistencia de la sesión <font name='Mono' size='7.4'>N2</font>",
          "Escribir repeticiones y métricas de calidad en la tabla que ya existe.",
          "—",
          "Pendiente"],
         ["Ejercicio desde la rutina <font name='Mono' size='7.4'>N3 · N4</font>",
          "Parametrizar la vista de cámara con el ejercicio prescrito al paciente.",
          "—",
          "Pendiente"],
         ["Ayuda de voz <font name='Mono' size='7.4'>N1</font>",
          "Retroalimentación auditiva sincronizada con la visual.",
          "—",
          "Pendiente"],
         ["Base técnica <font name='Mono' size='7.4'>D1–D5</font>",
          "Portabilidad fuera de Windows, dependencias reproducibles, contraseñas "
          "cifradas, credenciales fuera del código.",
          "—",
          "Pendiente"]],
        [CW * 0.23, CW * 0.29, CW * 0.32, CW * 0.16], state_col=3,
        caption="Los frentes cerrados están reportados en detalle en el informe de "
                "avance y en el informe final de visión computacional."))

    s.append(h1("05", "La brecha que queda"))
    s.append(p("Puesto lado a lado: lo que la carta encarga contra lo que el sistema hace "
               "hoy. Esta es la conversación que hay que tener con el cliente."))
    s.extend(table(
        ["Lo que encarga la carta", "Dónde estamos"],
        [["Contar repeticiones",
          "<b>Resuelto y medido.</b> Conteo robusto, validado contra video real cuadro "
          "por cuadro."],
         ["Asegurar posturas correctas durante el ejercicio",
          "<b>Resuelto para sentadilla y flexión</b>, con la limitación de asimetría "
          "declarada. Falta probarlo con repeticiones deliberadamente mal hechas."],
         ["Seguimiento de programa kinesiológico",
          "<b>No existe.</b> Es la brecha principal: sin persistencia no hay seguimiento, "
          "y sin seguimiento el proyecto no resuelve el dolor del kinesiólogo."],
         ["Prevención de caídas, dismovilidad y atrofia",
          "Posturas del protocolo Otago implementadas, pero <b>nunca validadas con un "
          "adulto mayor real</b> ni con cámara en vivo."],
         ["Uso por parte del adulto mayor",
          "<b>Sin evidencia.</b> Todo el trabajo se hizo sobre video grabado; no hay "
          "ayuda de voz ni prueba con un usuario del público objetivo."]],
        [CW * 0.36, CW * 0.64]))

    s.append(h1("06", "Qué proponemos hacer ahora"))
    s.append(p("Priorizado por cuánto dolor real elimina cada cosa, no por dificultad "
               "técnica."))
    s.extend(bullets([
        "<b>Cerrar el ciclo clínico.</b> Que la cámara reciba el ejercicio prescrito y "
        "que el resultado de cada sesión quede guardado y visible para el kinesiólogo. "
        "Es lo único que convierte el prototipo en herramienta, y es lo que la carta "
        "llama seguimiento.",
        "<b>Validar en vivo.</b> Con cámara real y al menos un adulto mayor del programa, "
        "incluyendo repeticiones hechas mal a propósito, para confirmar que las alertas "
        "se disparan cuando corresponde y no solo que no molestan cuando todo está bien.",
        "<b>Implementar la ayuda de voz.</b> Comprometida desde 2023 y nunca entregada. "
        "Para alguien de setenta años agachándose frente a una cámara, la corrección "
        "tiene que escucharse, no leerse.",
        "<b>Sanear la base técnica.</b> Hoy el sistema no corre fuera de Windows y guarda "
        "contraseñas de profesionales en texto plano. Con datos de pacientes reales de "
        "por medio, esto deja de ser deuda técnica y pasa a ser un impedimento.",
    ]))
    s.append(panel(
        "Dónde está el riesgo del proyecto",
        "Con el semestre por delante —cierre el 14 de diciembre de 2026— y un cliente "
        "real, el riesgo ya no es técnico: el "
        "motor de visión está cerrado, medido y documentado. El riesgo es repetir la "
        "historia de 2023 — <b>entregar otra vez algo que se ve bien en la demostración "
        "y no deja registro</b> del que el kinesiólogo pueda tomar una decisión."))
    return s


SPEC_B = {
    "eyebrow": "PROYECTO 4  ·  VISIÓN COMPUTACIONAL  ·  ANÁLISIS DEL PROBLEMA",
    "title": ["Estado real del sistema"],
    "subtitle": ["El mismo problema, ahora con el diagnóstico del código heredado",
                 "y la evidencia del aporte de visión computacional ya cerrado."],
    "meta": [("Equipo", ["Juan Meneses", "Andrea Navia"]),
             ("Cliente / guía", ["Rodrigo Romo", "Kinesiólogo"]),
             ("Fuentes", ["Carta + diagnóstico", "+ informe de VC"]),
             ("Documento", ["Versión B", "con contexto técnico"])],
    "running": "ANÁLISIS DEL PROBLEMA · VERSIÓN B · ESTADO REAL DEL SISTEMA",
    "footer": "TRAINER FOR SENIOR CITIZENS (3RD AGE)  ·  MENESES · NAVIA",
    "pdftitle": "Estado real del sistema — Análisis del problema (versión B)",
    "pdfsubject": "Análisis del problema con el contexto del sistema heredado y el aporte de VC",
    "story": None,
}


if __name__ == "__main__":
    SPEC_A["story"] = story_a()
    build(SPEC_A, os.path.join(ROOT, "Analisis-Problema_A_Lectura-del-encargo.pdf"))
    SPEC_B["story"] = story_b()
    build(SPEC_B, os.path.join(ROOT, "Analisis-Problema_B_Estado-real-del-sistema.pdf"))
