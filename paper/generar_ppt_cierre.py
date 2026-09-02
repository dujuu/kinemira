# -*- coding: utf-8 -*-
"""Genera el PPT de cierre del proyecto (deck nuevo, separado del avance),
en base al contenido de `Meneses_AdultTrainer_VC.pdf` (informe final):
validación de L2/L3 con datos reales, extensión a dos posturas terapéuticas
nuevas (Otago) y auditoría de hardening de la retroalimentación en vivo.

No repite el avance en detalle (mismo criterio que el paper final) — solo lo
resume en una slide de contexto. Usa el mismo sistema de diseño manual
(rectángulos + textboxes con python-pptx) que ya usa
`Adult-Trainer_Avance_2semanas.pptx`, para que ambos decks se vean
consistentes si se presentan juntos."""
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

OUT = "/home/duju/Escritorio/proyectoVision/Adult-Trainer_Cierre_Final.pptx"

# ---- paleta (idéntica a la del PPT de avance) ----
BG = RGBColor(0xF4, 0xF6, 0xF9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEAL = RGBColor(0x18, 0xB5, 0xB0)
BLUE_TITLE = RGBColor(0x2E, 0x6F, 0xB5)
NAVY = RGBColor(0x1F, 0x3A, 0x5F)
GREY_NUM = RGBColor(0x8A, 0x90, 0x99)
GREY_TXT = RGBColor(0x55, 0x5A, 0x63)
GREEN = RGBColor(0x2E, 0x9E, 0x5B)
ROW_ALT = RGBColor(0xEA, 0xEF, 0xF5)
RED = RGBColor(0xC0, 0x39, 0x2B)

SLIDE_W = Emu(12191695)
SLIDE_H = Emu(6858000)

prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
BLANK = prs.slide_layouts[6]


def _rect(slide, l, t, w, h, color, line=False):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(l), Emu(t), Emu(w), Emu(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    if line:
        shp.line.color.rgb = color
        shp.line.width = Pt(0.5)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _text(slide, l, t, w, h, text, size, color, bold=True, align=PP_ALIGN.LEFT,
          italic=False, font="Calibri"):
    tb = slide.shapes.add_textbox(Emu(l), Emu(t), Emu(w), Emu(h))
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
    return tb


def _bullets(slide, l, t, w, h, items, size, color, gap=6, bold=False):
    tb = slide.shapes.add_textbox(Emu(l), Emu(t), Emu(w), Emu(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_top = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        run = p.add_run()
        run.text = "•  " + item
        run.font.name = "Calibri"
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return tb


def _base_slide(numero, titulo, subtitulo):
    slide = prs.slides.add_slide(BLANK)
    _rect(slide, 0, 0, SLIDE_W, SLIDE_H, BG)
    _rect(slide, 0, 0, SLIDE_W, 1234440, WHITE)
    _rect(slide, 502920, 384048, 82296, 502920, TEAL)
    _text(slide, 731520, 292608, 9144000, 320040, titulo, 12, BLUE_TITLE, bold=True)
    _text(slide, 731520, 548640, 10058400, 548640, subtitulo, 26, NAVY, bold=True)
    _text(slide, 11155680, 457200, 822960, 457200, numero, 13, GREY_NUM, bold=True,
          align=PP_ALIGN.RIGHT)
    _rect(slide, 731520, 1115568, 10698480, 17780, BG)
    return slide


def _foot(slide, texto="Adult-Trainer · Cierre del proyecto"):
    _text(slide, 731520, 6500000, 6000000, 260000, texto, 10, GREY_NUM, bold=False)
    _text(slide, 7191695, 6500000, 4266217, 260000, "J. Meneses — Prof. D. Aracena",
          10, GREY_NUM, bold=False, align=PP_ALIGN.RIGHT)


def _tabla(slide, y, col_x, col_w, header, filas, row_h=548640,
           highlight_row=None, cell_colors=None):
    _rect(slide, col_x[0], y, col_x[-1] + col_w[-1] - col_x[0], row_h, NAVY)
    for x, w, lab in zip(col_x, col_w, header):
        tb = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(row_h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = Emu(60000)
        tf.margin_top = Emu(90000)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = lab
        run.font.name = "Calibri"
        run.font.size = Pt(12)
        run.font.bold = True
        run.font.color.rgb = WHITE
    y += row_h
    for ridx, fila in enumerate(filas):
        bg = ROW_ALT if ridx % 2 == 1 else WHITE
        if highlight_row is not None and ridx == highlight_row:
            bg = RGBColor(0xFD, 0xEC, 0xEA)
        _rect(slide, col_x[0], y, col_x[-1] + col_w[-1] - col_x[0], row_h, bg)
        for cidx, (x, w, val) in enumerate(zip(col_x, col_w, fila)):
            tb = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(row_h))
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = Emu(60000)
            tf.margin_top = Emu(90000)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val
            run.font.name = "Calibri"
            run.font.size = Pt(13)
            color = NAVY
            if cell_colors and (ridx, cidx) in cell_colors:
                color = cell_colors[(ridx, cidx)]
            run.font.color.rgb = color
            run.font.bold = cidx == 0
        y += row_h
    return y


# ============================================================
# 1 · PORTADA
# ============================================================
slide = prs.slides.add_slide(BLANK)
_rect(slide, 0, 0, SLIDE_W, SLIDE_H, NAVY)
_text(slide, 900000, 1550000, 10391695, 274320, "CIERRE DEL APORTE DE VISIÓN COMPUTACIONAL",
      16, TEAL, bold=True)
_text(slide, 900000, 1900000, 10391695, 1150000,
      "Validación de calidad de movimiento y extensión a nuevas posturas "
      "terapéuticas en Adult-Trainer", 28, WHITE, bold=True)
_rect(slide, 900000, 3250000, SLIDE_W - 1800000, 30480, TEAL)
_text(slide, 900000, 3500000, 10391695, 320040, "Juan Meneses", 18, WHITE, bold=True)
_text(slide, 900000, 3850000, 10391695, 260000,
      "Curso de Visión Computacional — Prof. Diego Aracena Pizarro",
      13, RGBColor(0xB9, 0xC4, 0xD4), bold=False, italic=True)
_text(slide, 900000, 4130000, 10391695, 260000,
      "Departamento de Ingeniería, Universidad de Tarapacá, Arica, Chile",
      13, RGBColor(0xB9, 0xC4, 0xD4), bold=False, italic=True)

# ============================================================
# 2 · CONTEXTO (resumen del avance, no se repite en detalle)
# ============================================================
slide = _base_slide("01 / 11", "§ CONTEXTO",
                     "Lo ya hecho en el avance no se repite aquí")
_text(slide, 731520, 1300000, 10725912, 500000,
      "En la etapa de avance se aportaron 3 mejoras, con evidencia cuantitativa "
      "reproducible. Este cierre agrega 3 aportes nuevos, sin modificar nada de lo anterior.",
      15, GREY_TXT, bold=False)
header = ["Aporte (etapa de avance)", "Resultado clave"]
filas = [
    ["Filtro OneEuro (L1)", "jitter −33% a −50%; conteo flexión 14→4"],
    ["Máquina de estados (L5/L6)", "conteo solo con postura válida; bug de vista de perfil corregido"],
    ["Errores de forma (Aporte A)", "0 falsas alarmas sobre reps correctas"],
    ["Clásico vs. profundo", "ningún método clásico iguala la robustez de MediaPipe"],
]
_tabla(slide, 1950000, [731520, 4300000], [3568480, 7157432], header, filas, row_h=480000)
_text(slide, 731520, 4600000, 10725912, 500000,
      "Detalle metodológico completo de estos 4 puntos: informe de avance anterior "
      "(Adult-Trainer_Avance.pdf).", 12, GREY_NUM, bold=False, italic=True)
_foot(slide)

# ============================================================
# 3 · APORTE 1 — Calidad y simetría (metodología)
# ============================================================
slide = _base_slide("02 / 11", "§1 · APORTE NUEVO",
                     "Calidad y simetría de la repetición (L2 / L3)")
_bullets(slide, 731520, 1400000, 10725912, 3600000, [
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
], 16, NAVY, gap=14)
_foot(slide)

# ============================================================
# 4 · APORTE 1 — Resultados (Tabla II)
# ============================================================
slide = _base_slide("03 / 11", "§1 · RESULTADOS",
                     "Validación de L2/L3 contra repeticiones reales")
header = ["Ejercicio", "reps", "rango ✓", "veloc. ✓", "asim. ✓"]
filas = [
    ["Sentadilla", "8", "8/8", "8/8", "8/8"],
    ["Flexión", "4", "4/4", "3/4 *", "0/4 †"],
]
col_x = [731520, 3800000, 5600000, 7500000, 9400000]
col_w = [3068480, 1800000, 1900000, 1900000, 1957432]
y_end = _tabla(slide, 1500000, col_x, col_w, header, filas, row_h=650000,
               cell_colors={(1, 4): RED})
_text(slide, 731520, y_end + 100000, 10725912, 300000,
      "* incluye la fase de armado del movimiento.  † artefacto de perspectiva, no asimetría real (ver abajo).",
      12, GREY_NUM, bold=False, italic=True)
_rect(slide, 731520, y_end + 500000, 82296, 1500000, RED)
_text(slide, 950000, y_end + 550000, 9700000, 1500000,
      "Hallazgo honesto: el umbral de asimetría (15°) resulta inválido para el video de "
      "flexión — las 4 repeticiones correctas disparan la alerta (28°–130°). Causa más "
      "probable: el video no está grabado en ángulo frontal estricto, por lo que MediaPipe "
      "ve los codos a distancia de cámara distinta. No se ajustó el umbral a ciegas, para "
      "no sobreajustarlo a un único video — queda como limitación documentada.",
      15, NAVY, bold=False)
_foot(slide)

# ============================================================
# 5 · APORTE 2 — Extensión a nuevas posturas (contexto clínico)
# ============================================================
slide = _base_slide("04 / 11", "§2 · APORTE NUEVO",
                     "Extensión a posturas del Programa Otago")
_bullets(slide, 731520, 1350000, 10725912, 2400000, [
    "Programa de Ejercicios Otago: protocolo de fuerza y equilibrio con evidencia (ensayos "
    "controlados aleatorizados) de reducir caídas en adultos mayores en más de un tercio; "
    "promovido en Chile por SENAMA, la misma entidad para la que se desarrolló Adult-Trainer.",
    "Sentarse-y-pararse (sit-to-stand): reutiliza exactamente el mismo ángulo de cadera que "
    "la sentadilla — el ciclo arranca en el extremo bajo (sentado) en vez del alto (de pie).",
    "Es también la base del 30-second chair stand test (Rikli & Jones), instrumento clínico "
    "estándar para cuantificar fuerza funcional de piernas en geriatría.",
], 16, NAVY, gap=14)
_rect(slide, 731520, 4100000, 82296, 1400000, TEAL)
_text(slide, 950000, 4150000, 9700000, 1400000,
      "Validación reciente: Hwang et al. (Journal of Cachexia, Sarcopenia and Muscle, 2026) "
      "reportan ICC 0.83–0.89 entre ángulos articulares derivados de pose 2D y una referencia "
      "clínica, y 0.94 en potencia pico del movimiento — confirma que medir este ejercicio con "
      "estimación de pose 2D (no solo instrumentación de laboratorio) es válido.",
      15, NAVY, bold=False)
_foot(slide)

# ============================================================
# 6 · Extensión de rodilla sentado (diseño unilateral)
# ============================================================
slide = _base_slide("05 / 11", "§2 · APORTE NUEVO",
                     "Extensión de rodilla sentado — diseño unilateral")
_bullets(slide, 731520, 1350000, 10725912, 3000000, [
    "Reutiliza el ángulo de rodilla (cadera–rodilla–tobillo) que la sentadilla ya calculaba "
    "internamente para dibujar el esqueleto, sin exponerlo — aquí pasa a ser la métrica principal.",
    "A diferencia de sentadilla y sit-to-stand (bilaterales), este ejercicio se prescribe "
    "clínicamente de forma unilateral: una pierna a la vez.",
    "Extender una sola pierna mientras la otra permanece flexionada es la ejecución correcta, "
    "no una asimetría a alertar — por eso la métrica de asimetría (L3) se omite a propósito "
    "para esta postura.",
    "Se sigue el ángulo de la rodilla más extendida en cada cuadro, para no requerir que el "
    "evaluador indique de antemano qué pierna se está ejercitando.",
], 16, NAVY, gap=14)
_foot(slide)

# ============================================================
# 7 · Verificación de las posturas nuevas
# ============================================================
slide = _base_slide("06 / 11", "§2 · VERIFICACIÓN",
                     "Pruebas con landmarks sintéticos")
_bullets(slide, 731520, 1350000, 10725912, 3200000, [
    "Un ciclo completo (sentado→de pie→sentado en sit-to-stand; flexionada→extendida→"
    "flexionada en extensión de rodilla) cuenta exactamente 1 repetición.",
    "La validación de postura inicial rechaza correctamente un inicio en el extremo equivocado.",
    "En extensión de rodilla, un ciclo unilateral (una pierna se extiende, la otra permanece "
    "flexionada) cuenta igual y no genera ninguna alerta de asimetría — confirma la decisión "
    "de diseño.",
    "Regresión completa: sentadilla y flexión mantienen su conteo exacto (8/8 y 15/6) tras "
    "integrar las posturas nuevas — la arquitectura no se modificó, solo se reutilizó.",
], 16, NAVY, gap=14)
_rect(slide, 731520, 4750000, 82296, 900000, GREY_NUM)
_text(slide, 950000, 4790000, 9700000, 900000,
      "Pendiente: a diferencia de sentadilla y flexión, estas posturas aún no tienen un video "
      "propio para validación visual contra una repetición real (ver trabajo futuro).",
      14, GREY_TXT, bold=False, italic=True)
_foot(slide)

# ============================================================
# 8 · APORTE 3 — Auditoría y hardening
# ============================================================
slide = _base_slide("07 / 11", "§3 · APORTE NUEVO",
                     "Auditoría de la retroalimentación en vivo")
header = ["#", "Defecto encontrado", "Corrección"]
filas = [
    ["1", "Flecha de dirección (subir/bajar) invertida en sentadilla",
     "flags internos traducidos sin ambigüedad (bajar/subir/None)"],
    ["2", "Semáforo nunca amarillo en estado 'persona perdida'",
     "rama de código inalcanzable reordenada"],
    ["3", "Excepción no capturada en ley de cosenos podía congelar la sesión",
     "guarda + clamp, y recuperación automática (error_frame)"],
]
col_x = [731520, 1100000, 5100000]
col_w = [368480, 4000000, 5457432]
_tabla(slide, 1500000, col_x, col_w, header, filas, row_h=750000)
_text(slide, 731520, 4200000, 10725912, 700000,
      "Ninguno de los 3 defectos estaba relacionado con la lógica de conteo. Verificados con "
      "pruebas dirigidas sobre cada condición corregida, sin afectar el conteo de sentadilla "
      "y flexión.", 15, GREY_TXT, bold=False)
_foot(slide)

# ============================================================
# 9 · DISCUSIÓN
# ============================================================
slide = _base_slide("08 / 11", "§ DISCUSIÓN", "Dos hallazgos más allá del resultado puntual")
_rect(slide, 731520, 1400000, 82296, 1600000, TEAL)
_text(slide, 950000, 1450000, 9700000, 1600000,
      "El diseño en capas de la etapa de avance (envolver la lógica heredada, sin "
      "reescribirla) generaliza más allá de sentadilla y flexión: las dos posturas nuevas "
      "se integraron reutilizando, sin modificar, la máquina de estados, el filtro y las "
      "métricas de calidad — cambiando solo los umbrales y, en extensión de rodilla, qué "
      "landmarks se leen.", 16, NAVY, bold=False)
_rect(slide, 731520, 3300000, 82296, 1600000, RED)
_text(slide, 950000, 3350000, 9700000, 1600000,
      "Un umbral heurístico debe declararse junto con las condiciones de captura bajo las "
      "que se midió, no como constante universal: la proyección 2D de un ángulo simétrico "
      "en 3D deja de verse simétrica en la imagen si el plano del movimiento no es frontal "
      "a la cámara — expone una limitación conocida de la estimación de pose 2D de una sola "
      "cámara, no un error de implementación.", 16, NAVY, bold=False)
_foot(slide)

# ============================================================
# 10 · CONCLUSIONES Y TRABAJO FUTURO
# ============================================================
slide = _base_slide("09 / 11", "§ CIERRE", "Conclusiones y trabajo futuro")
_text(slide, 731520, 1300000, 10725912, 300000, "Se cierra esta etapa con:", 15, GREY_TXT, bold=True)
_bullets(slide, 731520, 1650000, 10725912, 1600000, [
    "L2/L3 validadas con datos reales (umbrales de sentadilla confirmados; hallazgo honesto "
    "sobre el umbral de asimetría de flexión, no ocultado).",
    "2 posturas terapéuticas nuevas, fundamentadas en Otago y en evidencia reciente de "
    "validez de pose 2D — continuando la línea de trabajo futuro que el equipo original "
    "de 2023 dejó planteada.",
    "Auditoría y hardening de la retroalimentación en vivo (3 defectos corregidos).",
], 14.5, NAVY, gap=8)
_text(slide, 731520, 3600000, 10725912, 300000, "Trabajo futuro (próximo ramo):", 15, GREY_TXT, bold=True)
_bullets(slide, 731520, 3950000, 10725912, 2500000, [
    "Grabar un video propio de cada postura nueva para su validación visual y calibración de Aporte A.",
    "Recalibrar el umbral de asimetría de flexión con una vista frontal controlada.",
    "Validar en vivo con cámara y usuarios reales, incluyendo repeticiones deliberadamente "
    "defectuosas para confirmar que las alertas disparan cuando corresponde.",
    "Completar el aporte de equilibrio postural (sway) — diseñado, no implementado por falta "
    "de datos temporales para calibrarlo.",
], 14.5, GREY_TXT, gap=8)
_foot(slide)

# ============================================================
# 11 · CIERRE
# ============================================================
slide = prs.slides.add_slide(BLANK)
_rect(slide, 0, 0, SLIDE_W, SLIDE_H, NAVY)
_text(slide, 900000, 2450000, 10391695, 1350000,
      "Adult-Trainer ahora valida su propia calidad de movimiento con datos "
      "reales, y expande la variedad de ejercicios que puede rastrear.",
      26, WHITE, bold=True)
_rect(slide, 900000, 4000000, SLIDE_W - 1800000, 30480, TEAL)
_text(slide, 900000, 4250000, 10391695, 400000, "Gracias.", 20, TEAL, bold=True)
_text(slide, 900000, 6300000, 10391695, 320040, "11 / 11 — J. Meneses", 12,
      RGBColor(0xB9, 0xC4, 0xD4), bold=False)

prs.save(OUT)
print("OK ->", OUT)
