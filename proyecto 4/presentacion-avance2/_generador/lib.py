"""Utilidades de maquetación para las presentaciones de Kinemira (plantilla UTA).

Todo en pulgadas sobre una diapositiva de 13,333 x 7,5 in. Los colores y la tipografía
son los del pptx del Avance 1 (azul 1F3F73, naranja CF5F0B, Calibri).
"""
import math
import re
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

AQUI = Path(__file__).resolve().parent
FIG = AQUI / "fig"

NAVY = RGBColor(0x1F, 0x3F, 0x73)
ORANGE = RGBColor(0xCF, 0x5F, 0x0B)
INK = RGBColor(0x1F, 0x29, 0x37)
GRAY = RGBColor(0x5B, 0x65, 0x73)
GREEN = RGBColor(0x2E, 0x7D, 0x4F)
LIGHT = "EEF2F7"
LINE = "CBD3E0"
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

LEFT, RIGHT = 0.6, 12.73          # márgenes útiles
TOP, BOTTOM = 1.5, 6.85

# ----------------------------------------------------------------------------- texto


def _runs(p, text, size, color, bold, italic=False):
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        b = bold
        if part.startswith("**") and part.endswith("**"):
            part, b = part[2:-2], True
        r = p.add_run()
        r.text = part
        f = r.font
        f.name = "Calibri"
        f.size = Pt(size)
        f.bold = b
        f.italic = italic
        f.color.rgb = color


def _bullet(p, indent_in=0.2, char="•"):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(Inches(indent_in))))
    pPr.set("indent", str(-int(Inches(indent_in))))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum"):
        for e in pPr.findall(qn(tag)):
            pPr.remove(e)
    bu = etree.SubElement(pPr, qn("a:buChar"))
    bu.set("char", char)


def add_text(slide, x, y, w, h, paras, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, space_after=6, line=1.0, italic=False):
    """paras: lista de str o dict(t=, size=, color=, bold=, bullet=, space=, italic=). **negrita** inline."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, item in enumerate(paras):
        d = item if isinstance(item, dict) else {"t": item}
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = d.get("align", align)
        p.space_after = Pt(d.get("space", space_after))
        p.line_spacing = d.get("line", line)
        _runs(p, d["t"], d.get("size", size), d.get("color", color), d.get("bold", bold),
              d.get("italic", italic))
        if d.get("bullet"):
            _bullet(p, d.get("indent", 0.2))
    return tb


def est_lines(text, width_in, size):
    """Líneas estimadas de un texto en una caja (Calibri ~0,5 em por carácter)."""
    plain = re.sub(r"\*\*", "", text)
    chars = max(int(width_in * 72 / (size * 0.50)), 1)
    n = 0
    for para in plain.split("\n"):
        words, cur, lines = para.split(" "), 0, 1
        for wd in words:
            L = len(wd) + (1 if cur else 0)
            if cur + L > chars:
                lines += 1
                cur = len(wd)
            else:
                cur += L
        n += lines
    return n


# ----------------------------------------------------------------------------- tablas


def _set_borders(cell, bottom=LINE, top=None, w=0.75):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for e in tcPr.findall(qn(tag)):
            tcPr.remove(e)

    def mk(tag, color):
        ln = etree.Element(qn(tag))
        if color is None:
            ln.set("w", "0")
            etree.SubElement(ln, qn("a:noFill"))
        else:
            ln.set("w", str(int(w * 12700)))
            ln.set("cap", "flat")
            ln.set("cmpd", "sng")
            ln.set("algn", "ctr")
            sf = etree.SubElement(ln, qn("a:solidFill"))
            etree.SubElement(sf, qn("a:srgbClr")).set("val", color)
            etree.SubElement(ln, qn("a:prstDash")).set("val", "solid")
        return ln

    for i, (tag, col) in enumerate((("a:lnL", None), ("a:lnR", None), ("a:lnT", top), ("a:lnB", bottom))):
        tcPr.insert(i, mk(tag, col))


def add_table(slide, x, y, col_w, rows, size=13, header=True, hdr_size=None, bold_first=False,
              pad_x=0.08, pad_y=0.05, zebra=True, min_h=0.30, hdr_fill="1F3F73"):
    """rows: lista de filas; cada celda es str o (str, dict(color=, bold=)).  Devuelve alto total (in)."""
    hdr_size = hdr_size or size
    nr, nc = len(rows), len(col_w)
    heights = []
    for ri, row in enumerate(rows):
        sz = hdr_size if (header and ri == 0) else size
        need = 0
        for ci, cell in enumerate(row):
            txt = cell[0] if isinstance(cell, tuple) else cell
            lines = est_lines(txt, col_w[ci] - 2 * pad_x, sz)
            need = max(need, lines * sz * 1.2 / 72 + 2 * pad_y)
        heights.append(max(need, min_h))
    total_h = sum(heights)
    gf = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(sum(col_w)), Inches(total_h))
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    for attr in ("firstRow", "bandRow", "firstCol", "lastRow", "lastCol", "bandCol"):
        tblPr.set(attr, "0")
    for e in tblPr.findall(qn("a:tableStyleId")):
        tblPr.remove(e)
    for ci, wd in enumerate(col_w):
        tbl.columns[ci].width = Inches(wd)
    for ri, row in enumerate(rows):
        tbl.rows[ri].height = Inches(heights[ri])
        is_hdr = header and ri == 0
        for ci, cell in enumerate(row):
            txt, opt = (cell if isinstance(cell, tuple) else (cell, {}))
            c = tbl.cell(ri, ci)
            c.margin_left = c.margin_right = Inches(pad_x)
            c.margin_top = c.margin_bottom = Inches(pad_y)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE if is_hdr else MSO_ANCHOR.TOP
            tf = c.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            sz = hdr_size if is_hdr else size
            if is_hdr:
                _runs(p, txt, sz, WHITE, True)
                c.fill.solid()
                c.fill.fore_color.rgb = RGBColor.from_string(hdr_fill)
                _set_borders(c, bottom=hdr_fill)
            else:
                col = opt.get("color", INK)
                b = opt.get("bold", bold_first and ci == 0)
                _runs(p, txt, sz, col, b)
                c.fill.solid()
                shade = (LIGHT if (zebra and (ri % 2 == 0)) else "FFFFFF")
                c.fill.fore_color.rgb = RGBColor.from_string(shade)
                _set_borders(c)
    return total_h


# ----------------------------------------------------------------------------- imágenes


def add_fig(slide, name, x, y, w, h, align="left", border=True):
    """Inserta FIG/name.png dentro de la caja (x,y,w,h) conservando proporción. Devuelve (x,y,w,h) usados."""
    path = FIG / f"{name}.png"
    iw, ih = Image.open(path).size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    px = x if align == "left" else x + (w - pw) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(y), Inches(pw), Inches(ph))
    if border:
        pic.line.color.rgb = RGBColor.from_string(LINE)
        pic.line.width = Pt(0.75)
    return px, y, pw, ph


def caption(slide, x, y, w, text, size=11, align=PP_ALIGN.LEFT):
    return add_text(slide, x, y, w, 0.3, [text], size=size, color=GRAY, italic=True, align=align,
                    space_after=0)


def heading(slide, x, y, w, text, size=15, color=ORANGE):
    return add_text(slide, x, y, w, 0.32, [text], size=size, color=color, bold=True, space_after=0)
