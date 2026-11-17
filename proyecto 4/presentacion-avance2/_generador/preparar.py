"""Prepara las figuras y la plantilla UTA que usa generar.py.

Entradas : el PDF del informe (figuras embebidas) y el pptx del Avance 1 (plantilla UTA).
Salidas  : _generador/fig/*.png y _generador/plantilla_uta.pptx (sin diapositivas).
Uso      : python3 preparar.py  (desde cualquier carpeta)
"""
import subprocess, tempfile, zipfile, copy
from pathlib import Path
from PIL import Image, ImageChops

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]                      # .../proyecto 4
PDF = RAIZ.parent / "informe-avance21.docx (3).pdf"
PPTX = RAIZ / "Kinemira_Presentacion_Avance1_pauta.pptx"
FIG = AQUI / "fig"
FIG.mkdir(exist_ok=True)

# --- 1. figuras del informe -------------------------------------------------
tmp = Path(tempfile.mkdtemp())
subprocess.run(["pdfimages", "-png", str(PDF), str(tmp / "f")], check=True)

def trim(im, tol=12, pad=6):
    """Recorta el borde de color uniforme (según la esquina superior izquierda)."""
    im = im.convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((0, 0)))
    diff = ImageChops.difference(im, bg).convert("L").point(lambda p: 255 if p > tol else 0)
    box = diff.getbbox()
    if not box:
        return im
    l, t, r, b = box
    return im.crop((max(l - pad, 0), max(t - pad, 0), min(r + pad, im.width), min(b + pad, im.height)))

# nombre -> (n.º de figura extraída, recorte opcional (l, t, r, b) o 'trim')
FIGS = {
    "arquitectura": (0, "trim"),
    "bpmn":         (1, "trim"),
    "pm_inicio":    (2, None),
    "pm_ejercicio": (3, None),
    "pm_resumen":   (4, None),
    "k_pacientes":  (5, None),
    "k_evolucion":  (6, (0, 0, 1061, 815)),      # solo plan actual + adherencia
    "k_capsula":    (7, (0, 0, 1280, 1060)),     # formulario sin el pie vacío
    "sec06":        (13, "trim"),
    "sec07":        (14, "trim"),
    "sec08":        (15, "trim"),
    "ss03":         (23, "trim"),
    "ss05":         (25, "trim"),
    "er_prescripcion": (27, "trim"),
}
for nombre, (n, corte) in FIGS.items():
    im = Image.open(tmp / f"f-{n:03d}.png").convert("RGB")
    if corte == "trim":
        im = trim(im)
    elif corte:
        im = im.crop(corte)
    im.save(FIG / f"{nombre}.png", optimize=True)
    print(f"{nombre:16s} {im.size}")

# --- 2. plantilla UTA -------------------------------------------------------
from pptx import Presentation
prs = Presentation(str(PPTX))
s1 = prs.slides[0]
for sh in s1.shapes:
    if sh.shape_type == 13:
        (FIG / ("escudo_uta.png" if sh.name.startswith("Escudo") else "logo_ingenieria.png")).write_bytes(sh.image.blob)
# XML del número de diapositiva (placeholder) tal como lo usa la plantilla
num = [sh for sh in prs.slides[4].shapes if sh.name == "PlaceHolder 2"][0]
from lxml import etree
(AQUI / "sldnum.xml").write_bytes(etree.tostring(num._element))
# quitar todas las diapositivas
sldIdLst = prs.slides._sldIdLst
for sldId in list(sldIdLst):
    prs.part.drop_rel(sldId.rId)
    sldIdLst.remove(sldId)
prs.save(str(AQUI / "plantilla_uta.pptx"))
print("plantilla guardada;", len(prs.slides), "diapositivas")
