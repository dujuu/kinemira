"""Diagramas de comunicación (colaborativos) por subsistema, derivados de las secuencias.

Cada vínculo del diagrama existe porque al menos un mensaje de una secuencia del subsistema lo recorre; el rótulo
lista los casos de uso que lo usan, en cada sentido, y entre paréntesis los que lo usan solo en una ruta alternativa.
Además escribe `colaboracion.json` con el cruce vínculo × caso de uso × mensajes, que usa el informe y la verificación."""
import json
from collections import defaultdict
from dd import *
from seq2 import analizar, PARTES
from secuencias import SEQS

W = 960
NW, NH, AW = 130, 52, 120
POS = {'NAV': (350, 220), 'WEB': (570, 220), 'REPO': (790, 220), 'SVC': (570, 90), 'WS': (790, 350), 'MOT': (790, 470)}
ACTORES = ('K', 'P', 'A')
XR = 905                       # canal vertical a la derecha, para SVC–WS
SUBSISTEMAS = {
    'SS-01': 'Cuentas y acceso', 'SS-02': 'Gestión clínica', 'SS-03': 'Evaluación por visión',
    'SS-04': 'Acompañamiento en sesión', 'SS-05': 'Seguimiento y reportes',
}


def redondeada(pts, r=8):
    d = f'M{pts[0][0]},{pts[0][1]}'
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        l1 = max(abs(x1 - x0) + abs(y1 - y0), 1)
        l2 = max(abs(x2 - x1) + abs(y2 - y1), 1)
        rr = min(r, l1 / 2, l2 / 2)
        ax, ay = x1 - (x1 - x0) / l1 * rr, y1 - (y1 - y0) / l1 * rr
        bx, by = x1 + (x2 - x1) / l2 * rr, y1 + (y2 - y1) / l2 * rr
        d += f' L{ax:.1f},{ay:.1f} Q{x1},{y1} {bx:.1f},{by:.1f}'
    return d + f' L{pts[-1][0]},{pts[-1][1]}'


def borde(nombre, lado, dy=0):
    """Punto del borde de un nodo: lado 'l', 'r', 't', 'b'."""
    cx, cy = POS[nombre]
    w = NW
    return {'l': (cx - w / 2, cy + dy), 'r': (cx + w / 2, cy + dy), 't': (cx, cy - NH / 2), 'b': (cx, cy + NH / 2)}[lado]


def ruta(a, b, actores):
    """Puntos de la ruta ortogonal entre dos participantes (a, b), y el segmento donde va el rótulo."""
    par = frozenset((a, b))
    if a in ACTORES or b in ACTORES:
        ac = a if a in ACTORES else b
        k = len(actores)
        i = actores.index(ac)
        ay = 220 + (i - (k - 1) / 2) * 90
        ny = 220 + (i - (k - 1) / 2) * 16
        x_ac = 70 + AW / 2
        if k == 1:
            return [(x_ac, 220), borde('NAV', 'l')], 0, ac
        return [(x_ac, ay), (205, ay), (205, ny), borde('NAV', 'l', ny - 220)], 0, ac
    if par == {'NAV', 'WEB'}:
        return [borde('NAV', 'r'), borde('WEB', 'l')], 0, 'NAV'
    if par == {'WEB', 'REPO'}:
        return [borde('WEB', 'r'), borde('REPO', 'l')], 0, 'WEB'
    if par == {'WEB', 'SVC'}:
        return [borde('WEB', 't'), borde('SVC', 'b')], 0, 'WEB'
    if par == {'NAV', 'WS'}:
        n, w = borde('NAV', 'b'), borde('WS', 'l')
        return [n, (n[0], w[1]), w], 1, 'NAV'
    if par == {'WS', 'REPO'}:
        return [borde('WS', 't'), borde('REPO', 'b')], 0, 'WS'
    if par == {'WS', 'MOT'}:
        return [borde('WS', 'b'), borde('MOT', 't')], 0, 'WS'
    if par == {'WS', 'SVC'}:
        s, w = borde('SVC', 'r'), borde('WS', 'r')
        return [s, (XR, s[1]), (XR, w[1]), w], 1, 'SVC'
    raise KeyError(f'sin ruta para {a}–{b}')


def hacer():
    salida = {}
    for ss, nombre in SUBSISTEMAS.items():
        seqs = [s for s in SEQS if s['ss'] == ss]
        enlaces = defaultdict(lambda: defaultdict(list))        # par ordenado -> cu -> [(n, alt, texto)]
        partes, etiquetas = [], {}
        for s in seqs:
            for l in s['lifelines']:
                i = l if isinstance(l, str) else l[0]
                if i not in partes:
                    partes.append(i)
                if not isinstance(l, str):
                    etiquetas.setdefault(i, (l[1], l[2]))
            for m in analizar(s):
                enlaces[(m['de'], m['a'])][s['id']].append((m['n'], m['alt'], m['texto'], m['estilo']))
        actores = [p for p in ACTORES if p in partes]
        usados = [p for p in partes if p not in ACTORES]
        cuerpo = [eyebrow(30, 28, f'Diagrama de comunicación · {ss} · {nombre}')]
        # agrupa los dos sentidos de cada par
        pares = {}
        for (de, a), por_cu in enlaces.items():
            pares.setdefault(frozenset((de, a)), {})[(de, a)] = por_cu
        lineas, rotulos = [], []
        for par, dirs in pares.items():
            a, b = sorted(par, key=lambda p: (p not in ACTORES, p))
            pts, seg, ini = ruta(a, b, actores)
            fin = next(iter(par - {ini}))
            todos = [m for por_cu in dirs.values() for ms in por_cu.values() for m in ms]
            solo_alt = all(m[1] for m in todos)
            tiempo_real = any(m[3] == 'link' for m in todos)
            color = LINK if tiempo_real else MUTED
            marcador = 'arrow-link' if tiempo_real else 'arrow'
            d = redondeada(pts) if len(pts) > 2 else f'M{pts[0][0]},{pts[0][1]} L{pts[1][0]},{pts[1][1]}'
            dash = ' stroke-dasharray="5,4"' if solo_alt else ''
            hacia_fin = (ini, fin) in dirs
            hacia_ini = (fin, ini) in dirs
            mk = (f' marker-end="url(#{marcador})"' if hacia_fin else '')
            mkini = (f' marker-start="url(#{marcador})"' if hacia_ini else '')
            lineas.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.2"{dash}{mk}{mkini}/>')
            # rótulo: casos de uso en cada sentido
            txt = []
            for (de, an), por_cu in dirs.items():
                flecha = '>' if (de, an) == (ini, fin) else '<'
                items = []
                for cu_id in sorted(por_cu):
                    corto = cu_id.replace('SEC-', '')
                    alt = all(m[1] for m in por_cu[cu_id])
                    items.append(f'({corto})' if alt else corto)
                linea = f'{flecha} ' + ' '.join(items)
                # envuelve a 15 caracteres
                actual = ''
                for it in linea.split(' '):
                    if len(actual) + len(it) + 1 > 16 and actual:
                        txt.append(actual); actual = '  ' + it
                    else:
                        actual = (actual + ' ' + it).strip() if actual else it
                txt.append(actual)
            # segmento para el rótulo
            (x0, y0), (x1, y1) = pts[seg], pts[seg + 1]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ancho = max(len(t) for t in txt) * 6.4 + 8
            alto = len(txt) * 13 + 4
            if abs(y1 - y0) < 1:        # horizontal: rótulo encima
                rx, ry = cx - ancho / 2, cy - alto - 4
            else:                        # vertical: rótulo a la derecha
                rx, ry = cx + 8, cy - alto / 2
            rotulos.append(f'<rect x="{rx:.0f}" y="{ry:.0f}" width="{ancho:.0f}" height="{alto}" fill="#f5f5f5"/>')
            for j, t in enumerate(txt):
                rotulos.append(text(rx + 4, ry + 11 + j * 13, t, 10.5, color if not solo_alt else SOFT, 500, 'start', True))
        cuerpo += lineas + rotulos
        # nodos
        alto_total = 0
        for p in usados:
            cx, cy = POS[p]
            nom, sub, kind = PARTES[p]
            cuerpo.append(node(cx - NW / 2, cy - NH / 2, NW, NH, nom, sub, kind='focal' if p == 'MOT' else kind))
            alto_total = max(alto_total, cy + NH / 2)
        k = len(actores)
        for i, ac in enumerate(actores):
            ay = 220 + (i - (k - 1) / 2) * 90
            nom, sub = etiquetas.get(ac, PARTES[ac][:2])
            cuerpo.append(node(70 - AW / 2, ay - NH / 2, AW, NH, nom, sub if sub != 'actor' else None, kind='user'))
            alto_total = max(alto_total, ay + NH / 2)
        arriba = min([POS[p][1] - NH / 2 for p in usados] + [220 + (i - (k - 1) / 2) * 90 - NH / 2 for i in range(k)])
        dy = max(0, int(arriba - 80))
        cuerpo = cuerpo[:1] + [f'<g transform="translate(0,{-dy})">'] + cuerpo[1:] + ['</g>']
        derecha = max([POS[p][0] + NW / 2 for p in usados] + [70 + AW / 2])
        if any(frozenset(('SVC', 'WS')) == frozenset((a, b)) for (a, b) in enlaces):
            derecha = max(derecha, XR)
        W = int(derecha + 70)
        H = int(alto_total + 36 - dy)
        slug = f'colab-{ss.lower()}'
        leyenda = [('box', 'Componente'), ('box-store', 'Almacén'), ('box-user', 'Actor'), ('line', 'Ruta principal'),
                   ('line-dash', 'Solo ruta alternativa'), ('line-link', 'Canal en tiempo real')]
        save(slug, f'Diagrama de comunicación · {ss}', f'Colaboración del subsistema {ss}: {nombre}',
             f'Componentes que colaboran en los casos de uso de {nombre} y los casos de uso que recorren cada vínculo.',
             W, H, '\n'.join(cuerpo), leyenda)
        salida[ss] = {
            'nombre': nombre, 'slug': slug, 'secuencias': [s['id'] for s in seqs],
            'vinculos': [
                {'de': de, 'a': a, 'alt_solo': all(m[1] for ms in por_cu.values() for m in ms),
                 'por_cu': {cu: [{'n': m[0], 'alt': m[1], 'texto': m[2]} for m in ms] for cu, ms in por_cu.items()}}
                for (de, a), por_cu in enlaces.items()],
        }
    json.dump(salida, open('colaboracion.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    hacer()
