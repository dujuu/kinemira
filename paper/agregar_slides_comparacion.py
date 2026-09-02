# -*- coding: utf-8 -*-
"""Agrega al PPT existente (Adult-Trainer_Avance_2semanas.pptx) 2 slides nuevos
que documentan la comparación de técnicas clásicas de detección/seguimiento vs.
MediaPipe (aprendizaje profundo), replicando el mismo sistema de diseño manual
(rectángulos + textboxes, sin usar placeholders de layout) que ya usan los
demás slides."""
import copy
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

PPTX_PATH = "/home/duju/Escritorio/proyectoVision/Adult-Trainer_Avance_2semanas.pptx"
DIR_CMP = "/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular/docs/comparacion_metodos"

# ---- paleta (idéntica a la del resto del PPT) ----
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


def _text(slide, l, t, w, h, text, size, color, bold=True, align=PP_ALIGN.LEFT, italic=False):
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
    run.font.name = "Calibri"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return tb


def _base_slide(prs, numero, titulo, subtitulo):
    blank = prs.slide_layouts[6]  # Blank
    slide = prs.slides.add_slide(blank)
    _rect(slide, 0, 0, SLIDE_W, SLIDE_H, BG)
    _rect(slide, 0, 0, SLIDE_W, 1234440, WHITE)
    _rect(slide, 502920, 384048, 82296, 502920, TEAL)
    _text(slide, 731520, 292608, 9144000, 320040, titulo, 12, BLUE_TITLE, bold=True)
    _text(slide, 731520, 548640, 10058400, 548640, subtitulo, 26, NAVY, bold=True)
    _text(slide, 11155680, 457200, 822960, 457200, numero, 13, GREY_NUM, bold=True, align=PP_ALIGN.RIGHT)
    _rect(slide, 731520, 1115568, 10698480, 17780, BG)
    return slide


def slide_tabla_comparacion(prs):
    slide = _base_slide(
        prs, "11", "COMPARACIÓN COMPLEMENTARIA",
        "Técnicas clásicas de detección vs. aprendizaje profundo",
    )

    filas = [
        ("", "Método", "Jitter\nsentadilla (px)", "Jitter\nflexión (px)", "Robustez\nsent. / flex.", "Costo\n(ms/cuadro)"),
        ("A", "Contornos + Shi-Tomasi + Lucas-Kanade", "20.08", "5.61", "99.7% / 99.9%", "3 – 6"),
        ("B", "ORB + matching (BFMatcher)", "260.9", "85.5", "75.4% / 38.2%", "50 – 65"),
        ("C", "MediaPipe crudo", "11.57", "7.24", "100% / 100%", "~45"),
        ("D", "MediaPipe + OneEuro (L1, aporte propio)", "8.35", "2.52", "100% / 100%", "~45"),
    ]

    y = 1554480
    row_h = 548640
    col_x = [731520, 1258200, 5334000, 6934200, 8534400, 10312400]
    col_w = [526680, 4075800, 1600200, 1600200, 1778000, 1116080]

    header_bg = NAVY
    _rect(slide, col_x[0], y, sum(col_w) + (col_x[-1]+col_w[-1]-col_x[0]-sum(col_w)), row_h, header_bg)
    labels = filas[0]
    for i, (x, w, lab) in enumerate(zip(col_x, col_w, labels[1:] if False else labels)):
        pass
    # cabecera (una sola franja de color con 6 textos)
    _rect(slide, 731520, y, 10725912, row_h, header_bg)
    header_labels = ["", "Método", "Jitter sent.\n(px)", "Jitter flex.\n(px)", "Robustez\nsent. / flex.", "Costo\n(ms/cuadro)"]
    for x, w, lab in zip(col_x, col_w, header_labels):
        tb = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(row_h))
        tf = tb.text_frame; tf.word_wrap = True
        tf.margin_left = 0; tf.margin_top = Emu(90000)
        p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
        run = p.add_run(); run.text = lab
        run.font.name = "Calibri"; run.font.size = Pt(11.5); run.font.bold = True
        run.font.color.rgb = WHITE
    y += row_h

    destacar = "MediaPipe + OneEuro (L1, aporte propio)"
    for idx, (letra, metodo, jit_s, jit_f, rob, costo) in enumerate(filas[1:]):
        bg = ROW_ALT if idx % 2 == 1 else WHITE
        _rect(slide, 731520, y, 10725912, row_h, bg)
        es_destacada = metodo == destacar
        vals = [letra, metodo, jit_s, jit_f, rob, costo]
        for col_i, (x, w, val) in enumerate(zip(col_x, col_w, vals)):
            tb = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(row_h))
            tf = tb.text_frame; tf.word_wrap = True
            tf.margin_left = 0; tf.margin_top = Emu(110000)
            p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
            run = p.add_run(); run.text = val
            run.font.name = "Calibri"
            if col_i == 0:
                run.font.size = Pt(15); run.font.bold = True; run.font.color.rgb = TEAL
            elif col_i == 1:
                run.font.size = Pt(13); run.font.bold = es_destacada; run.font.color.rgb = NAVY
            elif col_i in (2, 3):
                es_malo = (idx == 1)  # ORB
                run.font.size = Pt(12.5); run.font.bold = es_destacada or es_malo
                run.font.color.rgb = RED if es_malo else (GREEN if es_destacada else GREY_TXT)
            else:
                run.font.size = Pt(12.5); run.font.bold = es_destacada
                run.font.color.rgb = GREEN if es_destacada else GREY_TXT
        y += row_h

    _text(slide, 731520, y + 90000, 10725912, 700000,
          "Los métodos clásicos no tienen noción de anatomía humana: encuentran el punto de "
          "mayor contraste (pelo, ropa, ramas), no la articulación. Solo MediaPipe + OneEuro es "
          "preciso y robusto en ambos ejercicios.",
          13, GREY_NUM, bold=True, italic=True)
    return slide


def slide_evidencia_visual(prs):
    slide = _base_slide(
        prs, "12", "EVIDENCIA VISUAL",
        "Dónde termina cada método, sobre cuadros reales",
    )

    # aspect ratios reales: seguimiento_pushup 2700x675 (4.0:1), orb_matches_pushup 2100x900 (2.33:1)
    img1_h = 2450000
    img1_w = int(img1_h * 2700 / 675)
    img1_left = 731520 + (10725912 - img1_w) // 2
    img_top = 1280000
    slide.shapes.add_picture(f"{DIR_CMP}/seguimiento_pushup.png", Emu(img1_left), Emu(img_top),
                              width=Emu(img1_w), height=Emu(img1_h))
    cap1_top = img_top + img1_h + 30000
    _text(slide, 731520, cap1_top, 10725912, 420000,
          "El punto de contornos (azul) se ancla en un pliegue de ropa lejos del codo; "
          "MediaPipe crudo (naranjo) y MediaPipe + OneEuro (verde) siguen el codo real, "
          "con el verde visiblemente más estable.",
          12, GREY_TXT, bold=False)

    img2_h = 1850000
    img2_w = int(img2_h * 2100 / 900)
    img2_left = 731520 + (10725912 - img2_w) // 2
    img2_top = cap1_top + 460000
    slide.shapes.add_picture(f"{DIR_CMP}/orb_matches_pushup.png", Emu(img2_left), Emu(img2_top),
                              width=Emu(img2_w), height=Emu(img2_h))
    cap2_top = img2_top + img2_h + 30000
    _text(slide, 731520, cap2_top, 10725912, 380000,
          "Matching ORB restringido a la máscara de movimiento: los mejores emparejamientos "
          "caen sobre el brazo en movimiento, no sobre el fondo estático.",
          12, GREY_TXT, bold=False)
    return slide


def _mover_slide(prs, slide, indice_destino):
    xml_slides = prs.slides._sldIdLst
    slides = list(xml_slides)
    elem = slides[-1]  # el slide recién agregado está al final
    xml_slides.remove(elem)
    xml_slides.insert(indice_destino, elem)


def main():
    prs = Presentation(PPTX_PATH)

    s1 = slide_tabla_comparacion(prs)
    _mover_slide(prs, s1, 10)  # después del slide "RIGOR" (índice 9), antes de "Estado del avance"

    s2 = slide_evidencia_visual(prs)
    _mover_slide(prs, s2, 11)  # justo después del slide de tabla

    # el slide "LO QUE SIGUE" tenía numeración "11"; ahora está más adelante -> "13"
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip() == "11" and shape.left > 11000000:
                # slide "LO QUE SIGUE": distinguir por buscar el texto del título en el mismo slide
                textos = " ".join(sh.text_frame.text for sh in slide.shapes if sh.has_text_frame)
                if "LO QUE SIGUE" in textos or "Próximos pasos" in textos:
                    shape.text_frame.paragraphs[0].runs[0].text = "13"

    prs.save(PPTX_PATH)
    print("OK ->", PPTX_PATH)


if __name__ == "__main__":
    main()
