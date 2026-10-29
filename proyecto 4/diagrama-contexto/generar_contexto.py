# -*- coding: utf-8 -*-
"""Genera el diagrama de contexto (DFD nivel 0) de Adult-Trainer en .drawio y .svg
desde una unica fuente de verdad. El .png se obtiene con:
    rsvg-convert -z 2 DiagramaContexto_AdultTrainer.svg -o DiagramaContexto_AdultTrainer.png
Fuente: Documento_Requisitos_AdultTrainer (RAN, RF y RNF)."""
import html, os

OUT = os.path.dirname(os.path.abspath(__file__))
NOMBRE = "DiagramaContexto_AdultTrainer"
W, H = 1640, 960

# Proceso central (circulo)
CX, CY, R = 820, 480, 140

# Entidades externas: id -> (texto, x, y, w, h)
ENT = {
    "pm":    ("Persona mayor\n(paciente)", 40, 420, 250, 120),
    "kine":  ("Kinesiólogo", 1350, 420, 250, 120),
    "admin": ("Administrador", 700, 60, 240, 80),
    "cam":   ("Cámara web\ndel equipo", 700, 830, 240, 80),
}

# Flujos: (entidad, sentido, eje, flujos)
#   sentido "in" = entidad -> sistema, "out" = sistema -> entidad
#   eje: coordenada y (flechas horizontales) o x (flechas verticales)
FLUJOS = [
    ("pm", "in", 450, [
        "Acceso simple a su cuenta (RF18)",
        "Inicio o detención de la sesión (RF19)",
    ]),
    ("pm", "out", 510, [
        "Cápsula vigente y ejercicio en curso (RF18, RF19)",
        "Conteo de repeticiones y cuenta regresiva",
        "Correcciones visuales y por voz (RF08, RF09, RF21)",
        "Refuerzo positivo y logros (RF20)",
    ]),
    ("kine", "in", 450, [
        "Credenciales + segundo factor (RF01, RNF02)",
        "Fichas de paciente y limitación física (RF02, RF03)",
        "Ejercicios de la biblioteca (RF04)",
        "Rutinas y cápsulas: series, reps, descansos (RF05, RF16)",
        "Asignación: vigencia y frecuencia (RF17)",
        "Observaciones y ajustes del plan (RF22)",
        "Inicio de evaluación supervisada (RF06)",
    ]),
    ("kine", "out", 510, [
        "Pacientes, rutinas y cápsulas registradas",
        "Métricas y alertas en vivo (RF07, RF08)",
        "Historial y evolución del paciente (RF10, RF11)",
        "Aviso de ejercicio no apto (RF14)",
        "Reporte de progreso exportable (RF12)",
    ]),
    ("admin", "in", 790, [
        "Credenciales + segundo factor (RF01, RNF02)",
        "Alta y baja de cuentas con rol (RF13)",
    ]),
    ("admin", "out", 850, [
        "Listado y estado de cuentas (RF13)",
    ]),
    ("cam", "in", 790, [
        "Cuadros de video en tiempo real (RAN05, RNF03)",
    ]),
    ("cam", "out", 850, [
        "Selección de dispositivo (RF15)",
    ]),
]

LH = 17          # alto de linea de las etiquetas
PAD = 12         # separacion etiqueta-flecha
C_ENT, C_ENT_B = "#e8f0fb", "#2f5d9a"
C_SYS, C_SYS_B = "#fdf1e3", "#b7651b"
C_FLE = "#333333"


def circulo_y(x, arriba):
    dy = (R * R - (x - CX) ** 2) ** 0.5
    return CY - dy if arriba else CY + dy


def circulo_x(y, izquierda):
    dx = (R * R - (y - CY) ** 2) ** 0.5
    return CX - dx if izquierda else CX + dx


def geometria(ent, sentido, eje):
    """Devuelve (x1,y1,x2,y2) de la flecha en el sentido del flujo, y la etiqueta:
    (x, y_primera_linea, alineacion)."""
    _, x, y, w, h = ENT[ent]
    if ent in ("pm", "kine"):
        izq = ent == "pm"
        borde_ent = x + w if izq else x
        borde_sys = circulo_x(eje, izquierda=izq)
        a, b = (borde_ent, borde_sys) if sentido == "in" else (borde_sys, borde_ent)
        lx = (borde_ent + 20) if izq else (borde_sys + 20)
        return (a, eje, b, eje), (lx, "arriba" if sentido == "in" else "abajo", eje, "start")
    arriba = ent == "admin"
    borde_ent = y + h if arriba else y
    borde_sys = circulo_y(eje, arriba=arriba)
    a, b = (borde_ent, borde_sys) if sentido == "in" else (borde_sys, borde_ent)
    medio = (borde_ent + borde_sys) / 2
    if eje < CX:
        return (eje, a, eje, b), (eje - PAD, "centro", medio, "end")
    return (eje, a, eje, b), (eje + PAD, "centro", medio, "start")


def lineas_y(pos, ref, n):
    if pos == "arriba":
        return [ref - PAD - (n - 1 - i) * LH for i in range(n)]
    if pos == "abajo":
        return [ref + PAD + LH - 4 + i * LH for i in range(n)]
    top = ref - (n * LH) / 2 + LH - 4
    return [top + i * LH for i in range(n)]


# ---------------------------------------------------------------- SVG
def svg():
    e = html.escape
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" font-family="DejaVu Sans, Arial, sans-serif">',
         '<defs><marker id="p" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" '
         f'markerHeight="9" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{C_FLE}"/></marker></defs>',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="40" y="44" font-size="22" font-weight="bold" fill="#222">'
         'Diagrama de contexto — Adult-Trainer</text>',
         '<text x="40" y="68" font-size="13" fill="#555">Diagrama de flujo de datos, nivel 0</text>']
    # sistema
    o.append(f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="{C_SYS}" stroke="{C_SYS_B}" stroke-width="2.5"/>')
    o.append(f'<text x="{CX}" y="{CY-22}" font-size="15" text-anchor="middle" fill="#7a4210">0</text>')
    o.append(f'<text x="{CX}" y="{CY+6}" font-size="20" font-weight="bold" text-anchor="middle" fill="#222">Sistema</text>')
    o.append(f'<text x="{CX}" y="{CY+32}" font-size="20" font-weight="bold" text-anchor="middle" fill="#222">Adult-Trainer</text>')
    # entidades
    for nombre, x, y, w, h in ENT.values():
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{C_ENT}" stroke="{C_ENT_B}" stroke-width="2"/>')
        ls = nombre.split("\n")
        y0 = y + h / 2 - (len(ls) - 1) * 11 + 6
        for i, l in enumerate(ls):
            fs, fw = (17, "bold") if i == 0 else (14, "normal")
            o.append(f'<text x="{x+w/2}" y="{y0+i*22}" font-size="{fs}" font-weight="{fw}" '
                     f'text-anchor="middle" fill="#1d3557">{e(l)}</text>')
    # flujos
    for ent, sentido, eje, fl in FLUJOS:
        (x1, y1, x2, y2), (lx, pos, ref, anchor) = geometria(ent, sentido, eje)
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{C_FLE}" '
                 'stroke-width="1.6" marker-end="url(#p)"/>')
        for ly, t in zip(lineas_y(pos, ref, len(fl)), fl):
            o.append(f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="13" text-anchor="{anchor}" fill="#222">{e(t)}</text>')
    # leyenda
    lx, ly = 40, 850
    o += [f'<text x="{lx}" y="{ly}" font-size="13" font-weight="bold" fill="#333">Notación (Yourdon/DeMarco)</text>',
          f'<rect x="{lx}" y="{ly+12}" width="34" height="20" fill="{C_ENT}" stroke="{C_ENT_B}" stroke-width="1.5"/>',
          f'<text x="{lx+44}" y="{ly+27}" font-size="12" fill="#333">Entidad externa</text>',
          f'<circle cx="{lx+17}" cy="{ly+52}" r="11" fill="{C_SYS}" stroke="{C_SYS_B}" stroke-width="1.5"/>',
          f'<text x="{lx+44}" y="{ly+56}" font-size="12" fill="#333">Sistema (proceso 0)</text>',
          f'<line x1="{lx}" y1="{ly+80}" x2="{lx+34}" y2="{ly+80}" stroke="{C_FLE}" stroke-width="1.6" marker-end="url(#p)"/>',
          f'<text x="{lx+44}" y="{ly+84}" font-size="12" fill="#333">Flujo de datos (requisito que lo origina)</text>']
    o.append("</svg>")
    return "\n".join(o)


# ---------------------------------------------------------------- draw.io
def drawio():
    e = lambda s: html.escape(s, quote=True)
    cells, n = [], [10]

    def nid():
        n[0] += 1
        return f"c{n[0]}"

    def texto(t, x, y, w, h, align, extra=""):
        cells.append(f'<mxCell id="{nid()}" value="{e(t)}" style="text;html=1;align={align};'
                     f'verticalAlign=middle;fontSize=13;whiteSpace=nowrap;{extra}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    texto("Diagrama de contexto — Adult-Trainer", 40, 24, 500, 26, "left", "fontSize=22;fontStyle=1;")
    texto("Diagrama de flujo de datos, nivel 0", 40, 54, 400, 20, "left")
    cells.append(f'<mxCell id="sys" value="0&lt;br&gt;&lt;b&gt;&lt;font style=&quot;font-size:20px&quot;&gt;Sistema&lt;br&gt;Adult-Trainer&lt;/font&gt;&lt;/b&gt;" '
                 f'style="ellipse;whiteSpace=wrap;html=1;fillColor={C_SYS};strokeColor={C_SYS_B};strokeWidth=2.5;fontSize=15;" '
                 f'vertex="1" parent="1"><mxGeometry x="{CX-R}" y="{CY-R}" width="{2*R}" height="{2*R}" as="geometry"/></mxCell>')
    for k, (nombre, x, y, w, h) in ENT.items():
        ls = nombre.split("\n")
        v = f"<b><font style='font-size:17px'>{ls[0]}</font></b>" + "".join(f"<br>{l}" for l in ls[1:])
        cells.append(f'<mxCell id="{k}" value="{e(v)}" style="rounded=0;whiteSpace=wrap;html=1;fillColor={C_ENT};'
                     f'strokeColor={C_ENT_B};strokeWidth=2;fontSize=14;fontColor=#1d3557;" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    for ent, sentido, eje, fl in FLUJOS:
        (x1, y1, x2, y2), (lx, pos, ref, anchor) = geometria(ent, sentido, eje)
        _, ex, ey, ew, eh = ENT[ent]
        # punto de anclaje en la entidad (relativo) y en el circulo (relativo a su caja)
        if ent in ("pm", "kine"):
            p_ent = (1 if ent == "pm" else 0, (eje - ey) / eh)
            p_sys = ((circulo_x(eje, ent == "pm") - (CX - R)) / (2 * R), (eje - (CY - R)) / (2 * R))
        else:
            p_ent = ((eje - ex) / ew, 1 if ent == "admin" else 0)
            p_sys = ((eje - (CX - R)) / (2 * R), (circulo_y(eje, ent == "admin") - (CY - R)) / (2 * R))
        src, tgt, ps, pt = (ent, "sys", p_ent, p_sys) if sentido == "in" else ("sys", ent, p_sys, p_ent)
        cells.append(f'<mxCell id="{nid()}" style="endArrow=block;endFill=1;html=1;strokeWidth=1.6;strokeColor={C_FLE};'
                     f'exitX={ps[0]:.4f};exitY={ps[1]:.4f};exitDx=0;exitDy=0;exitPerimeter=0;'
                     f'entryX={pt[0]:.4f};entryY={pt[1]:.4f};entryDx=0;entryDy=0;entryPerimeter=0;" '
                     f'edge="1" parent="1" source="{src}" target="{tgt}"><mxGeometry relative="1" as="geometry"/></mxCell>')
        alto = len(fl) * LH + 6
        if pos == "arriba":
            ty = ref - PAD - alto + 4
        elif pos == "abajo":
            ty = ref + PAD - 2
        else:
            ty = ref - alto / 2
        ancho = 400
        tx = lx if anchor == "start" else lx - ancho
        texto("<br>".join(e(t) for t in fl), tx, ty, ancho, alto,
              "left" if anchor == "start" else "right", "spacing=0;")
    xml = ('<mxfile host="generar_contexto.py"><diagram id="ctx" name="Contexto">'
           f'<mxGraphModel dx="{W}" dy="{H}" grid="1" gridSize="10" guides="1" page="1" pageWidth="{W}" '
           f'pageHeight="{H}" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
           + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>")
    return xml


if __name__ == "__main__":
    with open(os.path.join(OUT, NOMBRE + ".svg"), "w", encoding="utf-8") as f:
        f.write(svg())
    with open(os.path.join(OUT, NOMBRE + ".drawio"), "w", encoding="utf-8") as f:
        f.write(drawio())
    print("ok")
