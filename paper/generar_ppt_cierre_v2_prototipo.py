# -*- coding: utf-8 -*-
"""Prototipo (2 slides) del sistema visual nuevo para el deck de cierre:
estética de instrumento de medición / goniómetro, anclada en que el aporte
técnico central del proyecto es medir ángulos articulares (ley de cosenos).
Reemplaza el template navy/teal anterior. Antes de rehacer las 11 slides,
esto se genera solo, para revisión en PowerPoint."""
import math

from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

OUT = "/home/duju/Escritorio/proyectoVision/Adult-Trainer_Cierre_v2_PROTOTIPO.pptx"

# ---- paleta ----
PAPER = RGBColor(0xEF, 0xED, 0xE6)
INK = RGBColor(0x1B, 0x1D, 0x22)
BRASS = RGBColor(0xB8, 0x76, 0x3C)
MOSS = RGBColor(0x5B, 0x7A, 0x5E)
BRICK = RGBColor(0xA8, 0x46, 0x32)
STEEL = RGBColor(0x6B, 0x6F, 0x76)

DISPLAY_FONT = "Bahnschrift"
BODY_FONT = "Calibri Light"
MONO_FONT = "Consolas"

SLIDE_W = Emu(12191695)
SLIDE_H = Emu(6858000)

prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
BLANK = prs.slide_layouts[6]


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
    """Ícono de firma: dos rayos + arco (símbolo de ángulo, θ). Toda la geometría
    se calcula en Python (no adjustment-guides de OOXML), para control exacto."""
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


def _ruler(slide, x, y_top, y_bottom, step=430000, color=STEEL, tick_len=55000, weight=1.0):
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
    _text(slide, 1000000, 6540000, 2000000, 260000, marker, 11, STEEL, font=MONO_FONT,
          track=1.2)
    _text(slide, 3300000, 6540000, 5000000, 260000, "ADULT-TRAINER · CIERRE DEL PROYECTO",
          10, STEEL, font=MONO_FONT, track=1.2)
    _text(slide, 8600000, 6540000, 3300000, 260000, "J. MENESES", 10, STEEL, font=MONO_FONT,
          align=PP_ALIGN.RIGHT, track=1.2)


# ============================================================
# 1 · PORTADA
# ============================================================
slide = prs.slides.add_slide(BLANK)
_bg(slide)
_angle_mark(slide, cx=9800000, cy=3550000, size=1550000, opening=72, bisector=-90,
            color=BRASS, weight=2.25)

_text(slide, 1000000, 1500000, 7300000, 260000,
      "CIERRE DEL APORTE · VISIÓN COMPUTACIONAL", 12, BRASS, font=MONO_FONT, bold=False,
      track=1.6)
_text(slide, 1000000, 1850000, 7300000, 1450000,
      "Validación de calidad de movimiento y extensión a nuevas posturas "
      "terapéuticas en Adult-Trainer", 33, INK, font=DISPLAY_FONT, bold=True)
_line(slide, 1000000, 3350000, 6600000, 3350000, STEEL, 1.0)
_text(slide, 1000000, 3560000, 7300000, 400000, "Juan Meneses", 18, INK, font=DISPLAY_FONT,
      bold=True)
_text(slide, 1000000, 3980000, 7300000, 260000,
      "Curso de Visión Computacional — Prof. Diego Aracena Pizarro", 11, STEEL,
      font=MONO_FONT, track=0.6)
_text(slide, 1000000, 4280000, 7300000, 260000,
      "Departamento de Ingeniería, Universidad de Tarapacá, Arica, Chile", 11, STEEL,
      font=MONO_FONT, track=0.6)

# ============================================================
# 2 · RESULTADOS L2/L3 (equivalente a la slide 04/11 del deck anterior)
# ============================================================
slide = prs.slides.add_slide(BLANK)
_bg(slide)
_ruler(slide, x=1000000, y_top=1550000, y_bottom=6250000)

_text(slide, 1450000, 520000, 6000000, 260000, "L2 · L3 — LECTURA", 12, BRASS,
      font=MONO_FONT, bold=False, track=1.6)
_text(slide, 1450000, 850000, 10200000, 500000,
      "Validación contra repeticiones reales", 26, INK, font=DISPLAY_FONT, bold=True)

# bloque sentadilla
_text(slide, 1450000, 1650000, 3000000, 260000, "SENTADILLA · 8 REPS", 12, INK,
      font=MONO_FONT, bold=True, track=1.0)
rows_squat = [("rango", 8, 8), ("veloc.", 8, 8), ("asim.", 8, 8)]
y = 2000000
for label, n, passed in rows_squat:
    _text(slide, 1450000, y + 15000, 900000, 240000, label, 11, INK, font=MONO_FONT)
    _dots(slide, 2500000, y, n, passed)
    y += 400000

# bloque flexión
_text(slide, 1450000, y + 150000, 3000000, 260000, "FLEXIÓN · 4 REPS", 12, INK,
      font=MONO_FONT, bold=True, track=1.0)
y += 500000
rows_pushup = [("rango", 4, 4), ("veloc.", 4, 3), ("asim.", 4, 0)]
for label, n, passed in rows_pushup:
    _text(slide, 1450000, y + 15000, 900000, 240000, label, 11, INK, font=MONO_FONT)
    _dots(slide, 2500000, y, n, passed)
    y += 400000

_text(slide, 1450000, y + 60000, 10000000, 260000,
      "MOSS = dentro de umbral   ·   BRICK = disparó alerta", 10, STEEL,
      font=MONO_FONT, italic=False, track=0.6)

# hallazgo honesto, con el ícono de ángulo como marcador (no un rectángulo)
y_find = y + 480000
_angle_mark(slide, cx=1750000, cy=y_find + 260000, size=280000, opening=80, bisector=-90,
            color=BRICK, weight=1.5, dot=False)
_text(slide, 2150000, y_find, 9300000, 1400000,
      "Hallazgo honesto: el umbral de asimetría (15°) resulta inválido para el video de "
      "flexión — las 4 repeticiones correctas disparan la alerta (28°–130°). Causa más "
      "probable: el video no está grabado en ángulo frontal estricto, por lo que MediaPipe "
      "ve los codos a distancia de cámara distinta. No se ajustó el umbral a ciegas, para "
      "no sobreajustarlo a un único video — queda como limitación documentada.",
      14, INK, font=BODY_FONT)

_footer(slide, "04⁄11")

prs.save(OUT)
print("OK ->", OUT)
