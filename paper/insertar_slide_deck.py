# -*- coding: utf-8 -*-
"""Inserta en el deck HTML real (Adult-Trainer-deck/index.html) el nuevo slide
'Comparación clásica vs. profunda' (técnicas preliminares: contornos, ORB,
matching), justo después del slide 'Comparación de métodos' (suavizado), y
renumera los folios y totales de 12 a 13 slides. Respeta el mismo sistema de
diseño (design tokens, tipografía, grid de 2 columnas) que ya usa el resto
del deck."""
import base64

DECK = "/home/duju/Escritorio/proyectoVision/Adult-Trainer-deck/index.html"
IMG = "/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular/docs/comparacion_metodos/seguimiento_pushup.png"

with open(DECK, "r", encoding="utf-8") as f:
    html = f.read()

with open(IMG, "rb") as f:
    b64 = base64.b64encode(f.read()).decode()

NUEVO_SLIDE = """
  <!-- ===== 5b · COMPARACIÓN CLÁSICA VS. PROFUNDA ===== -->
  <section class="slide" data-name="Clásico vs. profundo">
    <div class="pad">
      <div class="rh reveal d1"><span class="sec">§3 · Comparación</span><span class="run">Detección/seguimiento del punto articular</span><span class="folio">07 / 13</span></div>
      <h2 class="title reveal d2" style="font-size:54px;">¿Y si no se usara aprendizaje profundo?</h2>
      <div style="display:grid;grid-template-columns:1.1fr .9fr;gap:44px;margin-top:26px;align-items:start;">
        <div class="reveal d3">
          <table style="width:100%;border-collapse:collapse;font-family:var(--body);font-size:18px;">
            <thead>
              <tr>
                <th style="text-align:left;font-family:var(--mono);font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:var(--accent);padding:0 10px 10px;border-bottom:1.5px solid var(--ink);">Método</th>
                <th style="font-family:var(--mono);font-size:13px;text-transform:uppercase;color:var(--accent);padding:0 8px 10px;border-bottom:1.5px solid var(--ink);">jitter&#8595;<br>sent.</th>
                <th style="font-family:var(--mono);font-size:13px;text-transform:uppercase;color:var(--accent);padding:0 8px 10px;border-bottom:1.5px solid var(--ink);">jitter&#8595;<br>flex.</th>
                <th style="font-family:var(--mono);font-size:13px;text-transform:uppercase;color:var(--accent);padding:0 8px 10px;border-bottom:1.5px solid var(--ink);">robustez<br>sent.</th>
                <th style="font-family:var(--mono);font-size:13px;text-transform:uppercase;color:var(--accent);padding:0 8px 10px;border-bottom:1.5px solid var(--ink);">robustez<br>flex.</th>
              </tr>
            </thead>
            <tbody>
              <tr><td style="padding:11px 10px;border-bottom:1px solid var(--rule);color:var(--ink-soft);">Contornos + Shi-Tomasi + LK</td><td style="text-align:center;color:var(--ink-soft);">20.08</td><td style="text-align:center;color:var(--ink-soft);">5.61</td><td style="text-align:center;color:var(--ink-soft);">99.7&#8201;%</td><td style="text-align:center;color:var(--ink-soft);">99.9&#8201;%</td></tr>
              <tr><td style="padding:11px 10px;border-bottom:1px solid var(--rule);">ORB + matching (BFMatcher)</td><td style="text-align:center;color:var(--accent)">260.9</td><td style="text-align:center;color:var(--accent)">85.5</td><td style="text-align:center;">75.4&#8201;%</td><td style="text-align:center;">38.2&#8201;%</td></tr>
              <tr><td style="padding:11px 10px;border-bottom:1px solid var(--rule);">MediaPipe crudo</td><td style="text-align:center;">11.57</td><td style="text-align:center;">7.24</td><td style="text-align:center;">100&#8201;%</td><td style="text-align:center;">100&#8201;%</td></tr>
              <tr style="background:rgba(61,90,76,.10);"><td style="padding:13px 10px;border-bottom:2px solid var(--accent-2);font-weight:600;color:var(--accent-2);">MediaPipe + OneEuro (L1) &#9733;</td><td style="text-align:center;font-weight:600;color:var(--accent-2);">8.35</td><td style="text-align:center;font-weight:600;color:var(--accent-2);">2.52</td><td style="text-align:center;font-weight:600;color:var(--accent-2);">100&#8201;%</td><td style="text-align:center;font-weight:600;color:var(--accent-2);">100&#8201;%</td></tr>
            </tbody>
          </table>
          <p class="figcap" style="margin-top:12px;"><b>Tabla III</b> &#8212; Mismo punto articular (cadera/codo), ambos videos completos. Jitter en píxeles; robustez = % de cuadros donde el método logra seguir el punto.</p>
        </div>
        <div>
          <div class="reveal d4" style="background:var(--paper-2);border:1.5px solid var(--ink);border-radius:6px;padding:14px;box-shadow:6px 6px 0 rgba(33,27,18,.08);">
            <img alt="Punto seguido por cada método" style="width:100%;border-radius:3px;display:block;" src="data:image/png;base64,__B64_SEGUIMIENTO__">
          </div>
          <p class="figcap" style="margin-top:10px;">El punto clásico (contornos) se ancla en un pliegue de ropa lejos del codo; MediaPipe crudo y MediaPipe&#8202;+&#8202;OneEuro sí siguen el codo real.</p>
          <div class="callout reveal d5" style="margin-top:20px;"><span class="h">El hallazgo. </span><span class="b">Los detectores clásicos (esquinas, descriptores) no tienen <b>ninguna noción de anatomía</b>: encuentran el punto de mayor contraste, sea articulación, ropa o rama de árbol. Ningún ajuste de umbral cierra esa brecha &#8212; se necesita un modelo entrenado para reconocerla.</span></div>
        </div>
      </div>
      <div class="foot reveal d6"><span>Adult-Trainer &#183; Avance VC</span><span>J. Meneses &#8212; Prof. D. Aracena</span></div>
    </div>
  </section>

""".replace("__B64_SEGUIMIENTO__", b64)

MARCA_INSERCION = '  <!-- ===== 6 · L5/L6 + CÓDIGO ===== -->'
assert MARCA_INSERCION in html, "no se encontró el punto de inserción"
html = html.replace(MARCA_INSERCION, NUEVO_SLIDE + MARCA_INSERCION, 1)

# ---- renumerar folios ----
# slides antes de la inserción (02-06): mismo numerador, denominador 12->13
for n in ["02", "03", "04", "05", "06"]:
    html = html.replace(f'{n} / 12<', f'{n} / 13<')

# slides después de la inserción (07-11 originales -> 08-12), denominador 13
reemplazos = [
    ("Robustez del conteo (L5·L6)</span><span class=\"folio\">07 / 12<",
     "Robustez del conteo (L5·L6)</span><span class=\"folio\">08 / 13<"),
    ("Errores de forma</span><span class=\"folio\">08 / 12<",
     "Errores de forma</span><span class=\"folio\">09 / 13<"),
    ("Verificación</span><span class=\"folio\">09 / 12<",
     "Verificación</span><span class=\"folio\">10 / 13<"),
    ("Estado del avance</span><span class=\"folio\">10 / 12<",
     "Estado del avance</span><span class=\"folio\">11 / 13<"),
    ("Próximos pasos</span><span class=\"folio\">11 / 12<",
     "Próximos pasos</span><span class=\"folio\">12 / 13<"),
]
for old, new in reemplazos:
    assert old in html, f"no encontrado: {old[:60]}"
    html = html.replace(old, new)

with open(DECK, "w", encoding="utf-8") as f:
    f.write(html)

print("OK, slide insertado y folios renumerados.")
