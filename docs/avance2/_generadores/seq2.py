"""Motor de diagramas de secuencia con marcos alternativos (BREAK / OPT / ALT / LOOP / REF).

El diseño es el de dd.py (minimal light). Una secuencia es una lista de ítems:
  ('m', de, a, texto[, estilo])   mensaje; estilo: call | ret | acc | link
  ('f', op, guarda)               abre un marco (BREAK, OPT, ALT, LOOP)
  ('e', guarda)                   otra rama del marco ALT abierto
  ('x',)                          cierra el marco
  ('r', texto)                    uso de otra interacción (REF) a todo el ancho
Un mensaje es «alternativo» si está dentro de un BREAK, un OPT o una rama de ALT que no es la primera;
esa marca se usa luego para armar los diagramas de comunicación a partir de las mismas secuencias.
"""
import re
from dd import *

W = 900
X0, X1 = 110, 790
STEP = 31          # distancia entre mensajes
LINE = 11          # alto extra por cada línea de rótulo adicional
CHAR = 5.7         # ancho aproximado de un carácter mono de 9,5 px

PARTES = {
    'K':    ('Kinesiólogo', 'actor', 'user'),
    'P':    ('Persona mayor', 'actor', 'user'),
    'A':    ('Administrador', 'actor', 'user'),
    'NAV':  ('Navegador', 'Vue 3 · Vite · JS', 'backend'),
    'WEB':  ('Rutas Flask', 'blueprint', 'backend'),
    'SVC':  ('Servicios', 'reglas puras', 'backend'),
    'REPO': ('Repositorio + BD', 'PostgREST · RLS', 'store'),
    'WS':   ('Canal Socket.IO', 'socket_events.py', 'backend'),
    'MOT':  ('Motor de visión', 'MediaPipe', 'focal'),
}


def _ajustar(texto, ancho):
    """Parte el rótulo en 1 o 2 líneas de a lo más `ancho` caracteres (corta en espacios, «/» y «?»)."""
    if len(texto) <= ancho:
        return [texto]
    trozos = re.findall(r'[^ /?]+[ /?]?', texto)
    a = ''
    for k, t in enumerate(trozos):
        if len(a + t) <= ancho:
            a += t
        else:
            b = ''.join(trozos[k:])
            break
    else:
        b = ''
    a, b = a.rstrip(), b.strip()
    if not a or len(b) > ancho:
        raise ValueError(f'Rótulo demasiado largo ({len(texto)}): {texto}')
    return [a, b]


def analizar(seq):
    """Numera los mensajes y marca los alternativos. Devuelve la lista de mensajes."""
    pila, msgs, n = [], [], 0
    for it in seq['items']:
        k = it[0]
        if k == 'f':
            pila.append({'op': it[1], 'rama': 0})
        elif k == 'e':
            pila[-1]['rama'] += 1
        elif k == 'x':
            pila.pop()
        elif k == 'm':
            n += 1
            alt = any(f['op'] in ('BREAK', 'OPT') or (f['op'] == 'ALT' and f['rama'] > 0) for f in pila)
            msgs.append({'n': n, 'de': it[1], 'a': it[2], 'texto': it[3],
                         'estilo': it[4] if len(it) > 4 else 'call', 'alt': alt})
    assert not pila, f"marco sin cerrar en {seq['id']}"
    return msgs


def _marco(x, y, w, h, op, guarda):
    s = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="rgba(45,49,66,0.02)" '
         f'stroke="rgba(45,49,66,0.30)" stroke-width="1"/>')
    tw = len(op) * 7 + 18
    s += f'<rect x="{x}" y="{y}" width="{tw}" height="16" rx="2" fill="#ffffff" stroke="rgba(45,49,66,0.30)" stroke-width="1"/>'
    s += text(x + tw / 2, y + 12, op, 8, MUTED, 500, 'middle', True, ls='0.12em')
    if guarda:
        s += f'<rect x="{x + tw + 4}" y="{y + 2}" width="{len(guarda) * 5.3 + 8:.0f}" height="13" fill="#ffffff"/>'
        s += text(x + tw + 8, y + 12, guarda, 8.5, MUTED, 400, 'start', True)
    return s


def dibujar(seq):
    """Devuelve (cuerpo_svg, alto)."""
    ids = [l if isinstance(l, str) else l[0] for l in seq['lifelines']]
    nombres = {}
    for l in seq['lifelines']:
        if not isinstance(l, str):
            nombres[l[0]] = (l[1], l[2])
    n = len(ids)
    xs = {i: (X0 + k * (X1 - X0) / (n - 1)) if n > 1 else W / 2 for k, i in enumerate(ids)}
    sep = (X1 - X0) / (n - 1)
    capa = int((sep + 40) / CHAR)

    cuerpo, marcos, flechas, y, num = [], [], [], 118, 0
    pila = []
    for it in seq['items']:
        k = it[0]
        prof = len(pila)
        fx0, fx1 = X0 - 84 + prof * 9, X1 + 84 - prof * 9
        if k == 'f':
            y += 10
            pila.append({'op': it[1], 'y0': y, 'x0': fx0, 'x1': fx1, 'sep': []})
            pila[-1]['guarda'] = it[2]
            y += 28
        elif k == 'e':
            f = pila[-1]
            y += 6
            f['sep'].append((y, it[1]))
            y += 28
        elif k == 'x':
            f = pila.pop()
            alto = y - f['y0'] - 16
            marcos.append(_marco(f['x0'], f['y0'], f['x1'] - f['x0'], alto, f['op'], f['guarda']))
            for (ys, g) in f['sep']:
                marcos.append(f'<line x1="{f["x0"]}" y1="{ys}" x2="{f["x1"]}" y2="{ys}" stroke="rgba(45,49,66,0.30)" stroke-width="1" stroke-dasharray="6,3"/>')
                marcos.append(f'<rect x="{f["x0"] + 6}" y="{ys + 7}" width="{len(g) * 5.3 + 8:.0f}" height="13" fill="#ffffff"/>')
                marcos.append(text(f['x0'] + 10, ys + 17, g, 8.5, MUTED, 400, 'start', True))
            y += 8
        elif k == 'r':
            y += 6
            marcos.append(_marco(X0 - 84 + prof * 9, y, X1 - X0 + 168 - prof * 18, 34, 'REF', ''))
            marcos.append(text(W / 2, y + 24, it[1], 9.5, INK, 600, 'middle', True))
            y += 34 + 14
        elif k == 'm':
            num += 1
            de, a, tx = it[1], it[2], it[3]
            estilo = it[4] if len(it) > 4 else 'call'
            lineas = _ajustar(f'{num} · {tx}', int((abs(xs[a] - xs[de]) + 40) / CHAR))
            y += 6 + (len(lineas) - 1) * LINE
            d = 1 if xs[a] > xs[de] else -1
            x1, x2 = xs[de] + 4 * d, xs[a] - 4 * d
            col = {'call': MUTED, 'ret': MUTED, 'acc': ACC, 'link': LINK}[estilo]
            mk = {'call': 'arrow', 'ret': 'arrow', 'acc': 'arrow-accent', 'link': 'arrow-link'}[estilo]
            flechas.append(line(x1, y, x2, y, col, dash='4,3' if estilo == 'ret' else None, marker=mk, sw=1.3 if estilo == 'acc' else 1.2))
            cx = (x1 + x2) / 2
            for j, ln in enumerate(lineas):
                ty = y - 6 - (len(lineas) - 1 - j) * LINE
                ancho = len(ln) * CHAR + 8
                flechas.append(f'<rect x="{cx - ancho / 2:.0f}" y="{ty - 9}" width="{ancho:.0f}" height="12" fill="#ffffff"/>')
                flechas.append(text(cx, ty, ln, 9.5, ACC if estilo == 'acc' else (LINK if estilo == 'link' else MUTED),
                                    500 if estilo == 'acc' else 400, 'middle', True))
            y += STEP - 6
    fondo = y + 14
    for i in ids:
        cuerpo.append(f'<line x1="{xs[i]:.0f}" y1="92" x2="{xs[i]:.0f}" y2="{fondo}" stroke="rgba(45,49,66,0.20)" stroke-width="1" stroke-dasharray="3,3"/>')
    cuerpo += marcos + flechas
    for i in ids:
        nom, sub, kind = PARTES[i][0], PARTES[i][1], PARTES[i][2]
        if i in nombres:
            nom, sub = nombres[i]
        cuerpo.append(node(round(xs[i]) - 70, 44, 140, 44, nom, sub, kind=kind))
    return '\n'.join(cuerpo), fondo + 8


def guardar(seq):
    cuerpo, alto = dibujar(seq)
    ey = f"Diagrama de secuencia · {seq['cu']} · {seq['ss']}"
    cab = eyebrow(30, 28, ey)
    est = {m['estilo'] for m in analizar(seq)}
    leyenda = [('line', 'Llamada')]
    if 'link' in est: leyenda.append(('line-link', 'Canal en tiempo real'))
    if 'ret' in est: leyenda.append(('line-dash', 'Respuesta'))
    if 'acc' in est: leyenda.append(('line-accent', 'Resultado al usuario'))
    if any((l if isinstance(l, str) else l[0]) == 'MOT' for l in seq['lifelines']): leyenda.append(('box-focal', 'Motor ya existente'))
    leyenda.append(('box-store', 'Almacén'))
    save(seq['slug'], ey, seq['titulo'], seq['desc'], W, alto, cab + cuerpo, leyenda)
