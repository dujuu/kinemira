# -*- coding: utf-8 -*-
"""Deck de cierre (11 slides), en base al contenido de `Meneses_AdultTrainer_VC.pdf`
(informe final). Mismo contenido que `generar_ppt_cierre.py`, sistema visual nuevo:
estética de instrumento de medición / goniómetro, anclada en que el aporte técnico
central del proyecto es medir ángulos articulares (ley de cosenos) — reemplaza el
template navy/teal anterior (rechazado por genérico). Ver prototipo aprobado:
Adult-Trainer_Cierre_v2_PROTOTIPO.pptx."""
import math

from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

OUT = "/home/duju/Escritorio/proyectoVision/Adult-Trainer_Cierre_Final_v2.pptx"

# ---- paleta ----
PAPER = RGBColor(0xEF, 0xED, 0xE6)
INK = RGBColor(0x1B, 0x1D, 0x22)
BRASS = RGBColor(0xB8, 0x76, 0x3C)
MOSS = RGBColor(0x5B, 0x7A, 0x5E)
BRICK = RGBColor(0xA8, 0x46, 0x32)
STEEL = RGBColor(0x6B, 0x6F, 0x76)
HAIRLINE = RGBColor(0xD9, 0xD6, 0xCC)

DISPLAY_FONT = "Bahnschrift"
BODY_FONT = "Calibri Light"
MONO_FONT = "Consolas"

SLIDE_W = Emu(12191695)
SLIDE_H = Emu(6858000)

CONTENT_L = 1450000
CONTENT_W = 9991695
RULER_X = 1000000
RULER_TOP = 1550000
RULER_BOTTOM = 6250000

prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
BLANK = prs.slide_layouts[6]


# ---------------------------------------------------------------- helpers --

def _track(run, pts):
    try:
        rPr = run._r.get_or_add_rPr()
        rPr.set("spc", str(int(pts * 100)))
    except Exception:
        pass


def _bg(slide, color=PAPER):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _text(slide, l, t, w, h, text, size, color, font=BODY_FONT, bold=False,
          align=PP_ALIGN.LEFT, italic=False, track=None):
    tb = slide.shapes.add_textbox(Emu(int(l)), Emu(int(t)), Emu(int(w)), Emu(int(h)))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    if track:
        _track(run, track)
    return tb


def _line(slide, x1, y1, x2, y2, color=STEEL, weight=1.0):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Emu(int(x1)), Emu(int(y1)),
                                       Emu(int(x2)), Emu(int(y2)))
    conn.line.color.rgb = color
    conn.line.width = Pt(weight)
    conn.shadow.inherit = False
    return conn


def _angle_mark(slide, cx, cy, size, opening=70, bisector=-90, color=BRASS, weight=1.75,
                 dot=True):
    """Ícono de firma: dos rayos + arco (símbolo de ángulo, θ). Geometría calculada
    en Python — no adjustment-guides de OOXML — para control exacto del resultado."""
    half = math.radians(opening / 2)
    b = math.radians(bisector)
    a1, a2 = b - half, b + half

    def pt(r, a):
        return (cx + r * math.cos(a), cy + r * math.sin(a))

    p1, p2 = pt(size, a1), pt(size, a2)
    _line(slide, cx, cy, p1[0], p1[1], color, weight)
    _line(slide, cx, cy, p2[0], p2[1], color, weight)

    r_arc = size * 0.42
    n = 16
    arc_pts = [pt(r_arc, a1 + (a2 - a1) * i / (n - 1)) for i in range(n)]
    fb = slide.shapes.build_freeform(Emu(int(arc_pts[0][0])), Emu(int(arc_pts[0][1])), scale=1.0)
    fb.add_line_segments([(Emu(int(x)), Emu(int(y))) for x, y in arc_pts[1:]], close=False)
    arc_shape = fb.convert_to_shape()
    arc_shape.fill.background()
    arc_shape.line.color.rgb = color
    arc_shape.line.width = Pt(weight * 0.85)
    arc_shape.shadow.inherit = False

    if dot:
        d = max(20000, int(size * 0.06))
        h = d // 2
        dot_shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Emu(int(cx) - h), Emu(int(cy) - h),
                                          Emu(d), Emu(d))
        dot_shp.fill.solid()
        dot_shp.fill.fore_color.rgb = color
        dot_shp.line.fill.background()
        dot_shp.shadow.inherit = False


def _ruler(slide, x=RULER_X, y_top=RULER_TOP, y_bottom=RULER_BOTTOM, step=430000,
           color=STEEL, tick_len=55000, weight=1.0):
    _line(slide, x, y_top, x, y_bottom, color, weight)
    y = y_top
    while y <= y_bottom:
        _line(slide, x, y, x + tick_len, y, color, weight)
        y += step


def _dots(slide, x, y, n, passed, d=150000, gap=88000):
    for i in range(n):
        cx = x + i * (d + gap)
        shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Emu(int(cx)), Emu(int(y)), Emu(d), Emu(d))
        shp.fill.solid()
        shp.fill.fore_color.rgb = MOSS if i < passed else BRICK
        shp.line.fill.background()
        shp.shadow.inherit = False


def _footer(slide, marker):
    _text(slide, RULER_X, 6540000, 2000000, 260000, marker, 11, STEEL, font=MONO_FONT,
          track=1.2)
    _text(slide, 3300000, 6540000, 5000000, 260000, "ADULT-TRAINER · CIERRE DEL PROYECTO",
          10, STEEL, font=MONO_FONT, track=1.2)
    _text(slide, 8600000, 6540000, 3300000, 260000, "J. MENESES", 10, STEEL, font=MONO_FONT,
          align=PP_ALIGN.RIGHT, track=1.2)


def _base_slide(marker, eyebrow, title, title_size=26):
    slide = prs.slides.add_slide(BLANK)
    _bg(slide)
    _ruler(slide)
    _text(slide, CONTENT_L, 520000, 8500000, 260000, eyebrow, 12, BRASS, font=MONO_FONT,
          track=1.6)
    _text(slide, CONTENT_L, 850000, 10200000, 650000, title, title_size, INK,
          font=DISPLAY_FONT, bold=True)
    _footer(slide, marker)
    return slide


def _bullets(slide, l, t, w, items, size=15, gap=16, color=INK, marker="—",
             marker_color=BRASS):
    tb = slide.shapes.add_textbox(Emu(int(l)), Emu(int(t)), Emu(int(w)), Emu(4500000))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_top = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        r1 = p.add_run()
        r1.text = marker + "  "
        r1.font.name = MONO_FONT
        r1.font.size = Pt(size)
        r1.font.bold = True
        r1.font.color.rgb = marker_color
        r2 = p.add_run()
        r2.text = item
        r2.font.name = BODY_FONT
        r2.font.size = Pt(size)
        r2.font.color.rgb = color
    return tb


def _readout(slide, x, y, w, rows, col1_w, row_h=520000, label_size=13, value_size=13):
    for i, (label, value) in enumerate(rows):
        ry = y + i * row_h
        _text(slide, x, ry, col1_w, row_h, label, label_size, INK, font=MONO_FONT, bold=True)
        _text(slide, x + col1_w + 150000, ry, w - col1_w - 150000, row_h, value, value_size,
              STEEL, font=BODY_FONT)
        _line(slide, x, ry + row_h - 90000, x + w, ry + row_h - 90000, HAIRLINE, 0.75)
    return y + len(rows) * row_h


def _defect_row(slide, x, y, w, idx, defect, fix, row_gap=1000000):
    _text(slide, x, y, 500000, 300000, idx, 16, BRASS, font=MONO_FONT, bold=True)
    _text(slide, x + 650000, y, w - 650000, 500000, defect, 14, INK, font=BODY_FONT, bold=True)
    _text(slide, x + 650000, y + 430000, w - 650000, 400000, "→  " + fix, 12.5, STEEL,
          font=BODY_FONT, italic=True)
    _line(slide, x, y + row_gap - 150000, x + w, y + row_gap - 150000, HAIRLINE, 0.75)


def _callout(slide, x, y, w, text, color=BRASS, size=14):
    _angle_mark(slide, cx=x + 140000, cy=y + 180000, size=260000, opening=78, bisector=-90,
                color=color, weight=1.5, dot=False)
    _text(slide, x + 650000, y, w - 650000, 1600000, text, size, INK, font=BODY_FONT)


# ============================================================
# 1 · PORTADA
# ============================================================
slide = prs.slides.add_slide(BLANK)
_bg(slide)
_angle_mark(slide, cx=9800000, cy=3550000, size=1550000, opening=72, bisector=-90,
            color=BRASS, weight=2.25)
_text(slide, 1000000, 1500000, 7300000, 260000,
      "APLICACIÓN DE TELE-REHABILITACIÓN — ADULT-TRAINER", 12, BRASS, font=MONO_FONT,
      track=1.6)
_text(slide, 1000000, 1850000, 7300000, 1650000,
      "Cierre del aporte de visión computacional: validación de calidad de "
      "movimiento y extensión a nuevas posturas terapéuticas", 28, INK,
      font=DISPLAY_FONT, bold=True)
_line(slide, 1000000, 3650000, 6600000, 3650000, STEEL, 1.0)
_text(slide, 1000000, 3860000, 7300000, 400000, "Juan Meneses", 18, INK, font=DISPLAY_FONT,
      bold=True)
_text(slide, 1000000, 4280000, 7300000, 260000,
      "Curso de Visión Computacional — Prof. Diego Aracena Pizarro", 11, STEEL,
      font=MONO_FONT, track=0.6)
_text(slide, 1000000, 4580000, 7300000, 260000,
      "Departamento de Ingeniería, Universidad de Tarapacá, Arica, Chile", 11, STEEL,
      font=MONO_FONT, track=0.6)

# ============================================================
# 2 · CONTEXTO
# ============================================================
slide = _base_slide("01⁄11", "CONTEXTO", "Lo ya hecho en el avance no se repite aquí")
_text(slide, CONTENT_L, 1650000, CONTENT_W, 550000,
      "En la etapa de avance se aportaron 3 mejoras, con evidencia cuantitativa "
      "reproducible. Este cierre agrega 3 aportes nuevos, sin modificar nada de lo "
      "anterior.", 14.5, INK, font=BODY_FONT)
rows = [
    ("OneEuro (L1)", "jitter −33% a −50%; conteo flexión 14→4"),
    ("Máquina de estados (L5/L6)", "conteo solo con postura válida; bug de vista de perfil corregido"),
    ("Errores de forma (Aporte A)", "0 falsas alarmas sobre repeticiones correctas"),
    ("Clásico vs. profundo", "ningún método clásico iguala la robustez de MediaPipe"),
]
y_end = _readout(slide, CONTENT_L, 2350000, CONTENT_W, rows, col1_w=3300000, row_h=520000)
_text(slide, CONTENT_L, y_end + 150000, CONTENT_W, 400000,
      "Detalle metodológico completo de estos 4 puntos: informe de avance anterior "
      "(Adult-Trainer_Avance.pdf).", 11.5, STEEL, font=BODY_FONT, italic=True)

# ============================================================
# 3 · APORTE 1 — Calidad y simetría (metodología)
# ============================================================
slide = _base_slide("02⁄11", "L2 · L3 — MÉTODO", "Calidad y simetría de la repetición")
_bullets(slide, CONTENT_L, 1700000, CONTENT_W, [
    "Rango de movimiento: máximo − mínimo del ángulo principal dentro de la ventana de "
    "la repetición en curso, cerrada justo cuando el contador incrementa.",
    "Velocidad angular instantánea entre cuadros, comparada contra un umbral máximo, "
    "para señalar movimiento brusco.",
    "Asimetría izquierda/derecha: la ley de cosenos ya calcula el ángulo de cada lado "
    "del cuerpo por separado (cadera izq./der. en sentadilla, codo izq./der. en flexión) "
    "para promediarlos — se expone también su diferencia absoluta.",
    "Ninguna métrica modifica la lógica de conteo heredada.",
    "Validación reutiliza los mismos 2 videos y las mismas repeticiones reales de la "
    "etapa de avance (8 sentadillas, 4 flexiones, ground truth ya verificado) — sin "
    "grabar contenido nuevo solo para esta validación.",
], size=15, gap=15)

# ============================================================
# 4 · APORTE 1 — Resultados
# ============================================================
slide = _base_slide("03⁄11", "L2 · L3 — LECTURA", "Validación contra repeticiones reales")
_text(slide, CONTENT_L, 1650000, 3000000, 260000, "SENTADILLA · 8 REPS", 12, INK,
      font=MONO_FONT, bold=True, track=1.0)
y = 2000000
for label, n, passed in [("rango", 8, 8), ("veloc.", 8, 8), ("asim.", 8, 8)]:
    _text(slide, CONTENT_L, y + 15000, 900000, 240000, label, 11, INK, font=MONO_FONT)
    _dots(slide, CONTENT_L + 1050000, y, n, passed)
    y += 400000
_text(slide, CONTENT_L, y + 150000, 3000000, 260000, "FLEXIÓN · 4 REPS", 12, INK,
      font=MONO_FONT, bold=True, track=1.0)
y += 500000
for label, n, passed in [("rango", 4, 4), ("veloc.", 4, 3), ("asim.", 4, 0)]:
    _text(slide, CONTENT_L, y + 15000, 900000, 240000, label, 11, INK, font=MONO_FONT)
    _dots(slide, CONTENT_L + 1050000, y, n, passed)
    y += 400000
_text(slide, CONTENT_L, y + 60000, CONTENT_W, 260000,
      "verde = dentro de umbral   ·   ladrillo = disparó alerta", 10, STEEL, font=MONO_FONT,
      track=0.6)
y_find = y + 480000
_callout(slide, CONTENT_L, y_find,
         CONTENT_W,
         "Hallazgo honesto: el umbral de asimetría (15°) resulta inválido para el video de "
         "flexión — las 4 repeticiones correctas disparan la alerta (28°–130°). Causa más "
         "probable: el video no está grabado en ángulo frontal estricto, por lo que MediaPipe "
         "ve los codos a distancia de cámara distinta. No se ajustó el umbral a ciegas, para "
         "no sobreajustarlo a un único video — queda como limitación documentada.",
         color=BRICK, size=13.5)

# ============================================================
# 5 · APORTE 2 — Extensión a nuevas posturas (contexto clínico)
# ============================================================
slide = _base_slide("04⁄11", "OTAGO — CONTEXTO CLÍNICO",
                     "Extensión a posturas del Programa Otago")
_bullets(slide, CONTENT_L, 1700000, CONTENT_W, [
    "Programa de Ejercicios Otago: protocolo de fuerza y equilibrio con evidencia (ensayos "
    "controlados aleatorizados) de reducir caídas en adultos mayores en más de un tercio; "
    "promovido en Chile por SENAMA —junto con el programa Vivifrail— la misma entidad para "
    "la que se desarrolló Adult-Trainer.",
    "Sentarse-y-pararse (sit-to-stand): reutiliza exactamente el mismo ángulo de cadera que "
    "la sentadilla — el ciclo arranca en el extremo bajo (sentado) en vez del alto (de pie).",
    "Es también la base del 30-second chair stand test (Rikli & Jones), instrumento clínico "
    "estándar para cuantificar fuerza funcional de piernas en geriatría.",
], size=15, gap=16)
_callout(slide, CONTENT_L, 4200000, CONTENT_W,
         "Validación reciente: Hwang et al. (Journal of Cachexia, Sarcopenia and Muscle, "
         "2026) reportan ICC 0.83–0.89 entre ángulos articulares derivados de pose 2D y una "
         "referencia clínica, y 0.94 en potencia pico del movimiento — confirma que medir "
         "este ejercicio con estimación de pose 2D (no solo instrumentación de laboratorio) "
         "es válido.", color=BRASS, size=13.5)

# ============================================================
# 6 · Extensión de rodilla sentado (diseño unilateral)
# ============================================================
slide = _base_slide("05⁄11", "OTAGO — DISEÑO UNILATERAL", "Extensión de rodilla sentado")
_bullets(slide, CONTENT_L, 1700000, CONTENT_W, [
    "Reutiliza el ángulo de rodilla (cadera–rodilla–tobillo) que la sentadilla ya calculaba "
    "internamente para dibujar el esqueleto, sin exponerlo — aquí pasa a ser la métrica "
    "principal.",
    "A diferencia de sentadilla y sit-to-stand (bilaterales), este ejercicio se prescribe "
    "clínicamente de forma unilateral: una pierna a la vez.",
    "Extender una sola pierna mientras la otra permanece flexionada es la ejecución correcta, "
    "no una asimetría a alertar — por eso la métrica de asimetría (L3) se omite a propósito "
    "para esta postura.",
    "Se sigue el ángulo de la rodilla más extendida en cada cuadro, para no requerir que el "
    "evaluador indique de antemano qué pierna se está ejercitando.",
], size=15, gap=15)

# ============================================================
# 7 · Verificación de las posturas nuevas
# ============================================================
slide = _base_slide("06⁄11", "VERIFICACIÓN", "Pruebas con landmarks sintéticos")
_bullets(slide, CONTENT_L, 1700000, CONTENT_W, [
    "Un ciclo completo (sentado→de pie→sentado en sit-to-stand; flexionada→extendida→"
    "flexionada en extensión de rodilla) cuenta exactamente 1 repetición.",
    "La validación de postura inicial rechaza correctamente un inicio en el extremo "
    "equivocado.",
    "En extensión de rodilla, un ciclo unilateral (una pierna se extiende, la otra permanece "
    "flexionada) cuenta igual y no genera ninguna alerta de asimetría — confirma la decisión "
    "de diseño.",
    "Los tres defectos de la auditoría se verificaron con pruebas dirigidas sobre cada "
    "condición corregida, sin alterar el conteo de sentadilla y flexión (Tabla I) — la "
    "arquitectura no se modificó, solo se reutilizó.",
], size=15, gap=15)
_callout(slide, CONTENT_L, 4700000, CONTENT_W,
         "Pendiente: a diferencia de sentadilla y flexión, estas posturas aún no tienen un "
         "video propio para validación visual contra una repetición real (ver trabajo "
         "futuro).", color=STEEL, size=13)

# ============================================================
# 8 · APORTE 3 — Auditoría y hardening
# ============================================================
slide = _base_slide("07⁄11", "HARDENING — AUDITORÍA", "Auditoría de la retroalimentación en vivo")
y = 1750000
_defect_row(slide, CONTENT_L, y, CONTENT_W, "01",
            "Flecha de dirección (subir/bajar) invertida en sentadilla",
            "flags internos traducidos sin ambigüedad (bajar/subir/None)")
y += 1000000
_defect_row(slide, CONTENT_L, y, CONTENT_W, "02",
            "Semáforo nunca amarillo en estado 'persona perdida'",
            "rama de código inalcanzable reordenada")
y += 1000000
_defect_row(slide, CONTENT_L, y, CONTENT_W, "03",
            "Excepción no capturada en ley de cosenos podía congelar la sesión",
            "guarda + clamp, y recuperación automática (error_frame)")
y += 1000000
_text(slide, CONTENT_L, y + 150000, CONTENT_W, 700000,
      "Ninguno de los 3 defectos estaba relacionado con la lógica de conteo. Verificados con "
      "pruebas dirigidas sobre cada condición corregida, sin afectar el conteo de sentadilla "
      "y flexión.", 13.5, STEEL, font=BODY_FONT)

# ============================================================
# 9 · DISCUSIÓN
# ============================================================
slide = _base_slide("08⁄11", "DISCUSIÓN", "Dos hallazgos más allá del resultado puntual")
_callout(slide, CONTENT_L, 1750000, CONTENT_W,
         "El diseño en capas de la etapa de avance (envolver la lógica heredada, sin "
         "reescribirla) generaliza más allá de sentadilla y flexión: las dos posturas nuevas "
         "se integraron reutilizando, sin modificar, la máquina de estados, el filtro y las "
         "métricas de calidad — cambiando solo los umbrales y, en extensión de rodilla, qué "
         "landmarks se leen.", color=BRASS, size=14)
_callout(slide, CONTENT_L, 3650000, CONTENT_W,
         "Un umbral heurístico debe declararse junto con las condiciones de captura bajo las "
         "que se midió, no como constante universal: la proyección 2D de un ángulo simétrico "
         "en 3D deja de verse simétrica en la imagen si el plano del movimiento no es frontal "
         "a la cámara — expone una limitación conocida de la estimación de pose 2D de una "
         "sola cámara, no un error de implementación.", color=BRICK, size=14)

# ============================================================
# 10 · CONCLUSIONES Y TRABAJO FUTURO
# ============================================================
slide = _base_slide("09⁄11", "CIERRE", "Conclusiones y trabajo futuro")
_text(slide, CONTENT_L, 1650000, CONTENT_W, 300000, "SE CIERRA ESTA ETAPA CON", 12, INK,
      font=MONO_FONT, bold=True, track=1.2)
_bullets(slide, CONTENT_L, 2000000, CONTENT_W, [
    "L2/L3 validadas con datos reales (umbrales de sentadilla confirmados; hallazgo honesto "
    "sobre el umbral de asimetría de flexión, no ocultado).",
    "2 posturas terapéuticas nuevas, fundamentadas en Otago y en evidencia reciente de "
    "validez de pose 2D — continuando la línea de trabajo futuro que el equipo original "
    "de 2023 dejó planteada.",
    "Auditoría y hardening de la retroalimentación en vivo (3 defectos corregidos).",
], size=13.5, gap=10, marker_color=MOSS)
_text(slide, CONTENT_L, 3950000, CONTENT_W, 300000, "TRABAJO FUTURO (PRÓXIMO RAMO)", 12,
      STEEL, font=MONO_FONT, bold=True, track=1.2)
_bullets(slide, CONTENT_L, 4300000, CONTENT_W, [
    "Grabar un video propio de cada postura nueva para su validación visual y calibración "
    "de Aporte A.",
    "Recalibrar el umbral de asimetría de flexión con una vista frontal controlada.",
    "Validar en vivo con cámara y usuarios reales, incluyendo repeticiones deliberadamente "
    "defectuosas para confirmar que las alertas disparan cuando corresponde.",
    "Completar el aporte de equilibrio postural (sway) — diseñado, no implementado por falta "
    "de datos temporales para calibrarlo.",
], size=13.5, gap=10, color=STEEL, marker_color=STEEL)

# ============================================================
# 11 · CIERRE
# ============================================================
slide = prs.slides.add_slide(BLANK)
_bg(slide)
_angle_mark(slide, cx=9800000, cy=2600000, size=1150000, opening=72, bisector=-90,
            color=BRASS, weight=2.0)
_text(slide, 1000000, 2450000, 7300000, 1350000,
      "Adult-Trainer ahora valida su propia calidad de movimiento con datos "
      "reales, y expande la variedad de ejercicios que puede rastrear.", 26, INK,
      font=DISPLAY_FONT, bold=True)
_line(slide, 1000000, 4000000, 6600000, 4000000, STEEL, 1.0)
_text(slide, 1000000, 4250000, 7300000, 400000, "Gracias.", 20, BRASS, font=DISPLAY_FONT,
      bold=True)
_text(slide, 1000000, 6300000, 7300000, 320000, "J. MENESES", 11, STEEL, font=MONO_FONT,
      track=1.2)

prs.save(OUT)
print("OK ->", OUT)
