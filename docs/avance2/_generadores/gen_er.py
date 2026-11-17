"""Vistas del modelo entidad-relación de Kinemira, dibujadas con las columnas reales leídas de las migraciones.

El esquema completo es demasiado grande para un solo diagrama (16 tablas, 34 claves foráneas): se muestra en cuatro vistas
con las columnas clave de cada tabla; el diccionario completo va en el anexo del informe."""
from dd import *
from esquema import leer

TABLAS, ORDEN, RESTR, OBJ = leer()
RH = 14      # alto de cada fila
HD = 28      # alto del encabezado

# columnas que se muestran de cada tabla (el resto se resume en «+ n columnas»)
VISTA = {
    'Usuarios': ['id', 'username', 'password', 'rol', 'activo', 'fk_id_paciente'],
    'Pacientes': ['id_paciente', 'fk_id_kinesiologo', 'fk_id_limitacion', 'nombre_completo', 'activo', 'guia_por_voz'],
    'Limitaciones': ['id', 'nombre', 'activa'],
    'AccesosPaciente': ['id', 'fk_id_paciente', 'huella', 'creado_por', 'expira_en', 'revocado_en'],
    'Auditoria': ['id', 'ocurrido_en', 'usuario_id', 'accion', 'resultado', 'paciente_id'],
    'Ejercicios': ['id', 'nombre', 'tipo', 'tipo_evaluacion', 'unidad_dosis', 'por_lado', 'cantidad_base', 'descanso_base_seg'],
    'EjercicioNiveles': ['id', 'fk_id_ejercicio', 'nivel', 'cantidad', 'series', 'apoyo'],
    'EjercicioIncompatibilidades': ['fk_id_ejercicio', 'fk_id_limitacion', 'motivo', 'definido_por'],
    'Capsulas': ['id', 'fk_id_usuario', 'nombre', 'objetivo', 'notas'],
    'CapsulaEjercicios': ['id', 'fk_id_capsula', 'fk_id_ejercicio', 'orden', 'series', 'cantidad', 'descanso_seg', 'nivel'],
    'AsignacionesCapsula': ['id', 'fk_id_capsula', 'fk_id_paciente', 'fecha_inicio', 'fecha_termino', 'frecuencia_semanal'],
    'Registros': ['id', 'fk_id_paciente', 'fk_id_ejercicio', 'fk_id_capsula', 'fk_id_item_capsula', 'fk_id_asignacion',
                  'fk_id_rutina', 'fk_id_sesion', 'serie', 'modo', 'medicion', 'repeticiones', 'duracion', 'sesion_camara',
                  'movimientos_bruscos', 'detalle'],
    'Observaciones': ['id', 'fk_id_paciente', 'fk_id_usuario', 'fecha', 'texto'],
    'Sesiones': ['id', 'fk_id_paciente', 'fecha', 'objetivo', 'evaluacion'],
    'Rutinas': ['id', 'fk_id_paciente', 'titulo', 'objetivo'],
    'RutinaEjercicios': ['id', 'fk_id_rutina', 'fk_id_ejercicio', 'orden'],
}
EXTRA_UQ = {('Registros', 'sesion_camara')}     # índice único parcial (registros_sesion_camara_uidx)


class Vista:
    def __init__(self):
        self.geo, self.partes = {}, []

    def tabla(self, nombre, x, y, w=260, stub=False, foco=False, mostrar=None):
        cols = {c['nombre']: c for c in TABLAS[nombre]['columnas']}
        nombres = mostrar or VISTA[nombre]
        if stub:
            nombres = [nombres[0]]
        filas = [cols[n] for n in nombres]
        resto = len(cols) - len(filas)
        h = HD + RH * len(filas) + (RH if (resto and not stub) else 0) + 8
        self.geo[nombre] = dict(x=x, y=y, w=w, h=h, filas=[c['nombre'] for c in filas])
        stroke, fill, dash = (ACC, ACCT, '') if foco else ((MUTED, 'rgba(45,49,66,0.03)', ' stroke-dasharray="4,3"') if stub else (INK, '#ffffff', ''))
        s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff"/>'
        s += f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{1.4 if foco else 1}"{dash}/>'
        s += f'<line x1="{x}" y1="{y + HD}" x2="{x + w}" y2="{y + HD}" stroke="{RULE}" stroke-width="1"/>'
        s += text(x + 10, y + 18, nombre, 12, INK, 600)
        if stub:
            s += text(x + w - 10, y + 18, 'ver otra vista', 8, SOFT, 400, 'end', True)
        for i, c in enumerate(filas):
            ry = y + HD + RH * i + 11
            s += text(x + 10, ry + 3, c['nombre'], 9, INK, 400, 'start', True)
            etiqueta, col = None, MUTED
            if c['pk']:
                etiqueta, col = 'PK', ACC
            elif c['fk']:
                etiqueta, col = 'FK', LINK
            elif c['unico'] or (nombre, c['nombre']) in EXTRA_UQ:
                etiqueta, col = 'UQ', MUTED
            if nombre == 'EjercicioIncompatibilidades' and c['nombre'] in ('fk_id_ejercicio', 'fk_id_limitacion'):
                etiqueta, col = 'PK·FK', ACC
            if etiqueta:
                s += text(x + w - 84, ry + 3, etiqueta, 8, col, 600, 'start', True)
            tipo = c['tipo'].replace('timestamp with time zone', 'timestamptz').replace('timestamptz', 'timestamptz')
            s += text(x + w - 10, ry + 3, tipo[:15], 8, SOFT, 400, 'end', True)
        if resto and not stub:
            s += text(x + 10, y + HD + RH * len(filas) + 12, f'+ {resto} columnas más', 8, SOFT, 400, 'start', True)
        self.partes.append(s)

    def fila_y(self, t, col):
        g = self.geo[t]
        i = g['filas'].index(col) if col in g['filas'] else 0
        return g['y'] + HD + RH * i + 8

    def borde(self, t, lado, y=None, x=None):
        g = self.geo[t]
        if lado == 'l':
            return (g['x'], y if y is not None else g['y'] + g['h'] / 2)
        if lado == 'r':
            return (g['x'] + g['w'], y if y is not None else g['y'] + g['h'] / 2)
        if lado == 't':
            return (x if x is not None else g['x'] + g['w'] / 2, g['y'])
        return (x if x is not None else g['x'] + g['w'] / 2, g['y'] + g['h'])

    def relacion(self, pts, uno, muchos, rotulo=None, opcional=False, color=MUTED):
        """pts: puntos ortogonales del padre (1) al hijo (N)."""
        d = f'M{pts[0][0]},{pts[0][1]}'
        for i in range(1, len(pts) - 1):
            (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
            l1, l2 = max(abs(x1 - x0) + abs(y1 - y0), 1), max(abs(x2 - x1) + abs(y2 - y1), 1)
            r = min(8, l1 / 2, l2 / 2)
            d += f' L{x1 - (x1 - x0) / l1 * r:.1f},{y1 - (y1 - y0) / l1 * r:.1f} Q{x1},{y1} {x1 + (x2 - x1) / l2 * r:.1f},{y1 + (y2 - y1) / l2 * r:.1f}'
        d += f' L{pts[-1][0]},{pts[-1][1]}'
        dash = ' stroke-dasharray="5,4"' if opcional else ''
        self.partes.insert(0, f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.2"{dash}/>')
        # cardinalidades junto a cada extremo
        def junto(p, q, t):
            dx, dy = (q[0] - p[0]), (q[1] - p[1])
            if abs(dx) >= abs(dy):
                px, py = p[0] + (12 if dx > 0 else -12), p[1] - 7
            else:
                px, py = p[0] + 9, p[1] + (14 if dy > 0 else -6)
            return f'<rect x="{px - 7:.0f}" y="{py - 9:.0f}" width="14" height="12" fill="#ffffff"/>' + text(px, py, t, 9, ACC, 600, 'middle', True)
        self.partes.append(junto(pts[0], pts[1], uno))
        self.partes.append(junto(pts[-1], pts[-2], muchos))
        if rotulo:
            # rótulo en el segmento más largo
            segs = [(abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]), i) for i in range(len(pts) - 1)]
            _, i = max(segs)
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ancho = len(rotulo) * 5.2 + 8
            if abs(y1 - y0) < 1:
                self.partes.append(f'<rect x="{cx - ancho / 2:.0f}" y="{cy - 20:.0f}" width="{ancho:.0f}" height="12" fill="#ffffff"/>')
                self.partes.append(text(cx, cy - 11, rotulo, 8, MUTED, 400, 'middle', True))
            else:
                self.partes.append(f'<rect x="{cx + 6:.0f}" y="{cy - 6:.0f}" width="{ancho:.0f}" height="12" fill="#ffffff"/>')
                self.partes.append(text(cx + 10, cy + 3, rotulo, 8, MUTED, 400, 'start', True))

    def guardar(self, slug, titulo, desc, W, H, eyebrow_txt):
        cuerpo = eyebrow(30, 28, eyebrow_txt) + '\n'.join(self.partes)
        save(slug, eyebrow_txt, titulo, desc, W, H, cuerpo,
             [('box', 'Tabla'), ('box-focal', 'Tabla central'), ('box-ext', 'Tabla de otra vista'),
              ('line', 'Relación 1 : N'), ('line-dash', 'Opcional (nula)')])


def v1():
    v = Vista()
    v.tabla('Usuarios', 40, 124, 250)
    v.tabla('Pacientes', 400, 70, 250, foco=True)
    v.tabla('Limitaciones', 760, 98, 200)
    v.tabla('AccesosPaciente', 400, 300, 250)
    v.tabla('Auditoria', 760, 300, 200)
    f = v.fila_y
    y1 = f('Pacientes', 'fk_id_kinesiologo')
    yu = f('Usuarios', 'id')
    v.relacion([(290, yu), (345, yu), (345, y1), (400, y1)], '1', 'N', 'tratante')
    y2, yb = f('Usuarios', 'fk_id_paciente'), v.geo['Pacientes']['y'] + v.geo['Pacientes']['h']
    v.relacion([(450, yb), (450, y2), (290, y2)], '1', '1', 'cuenta', opcional=True)
    y3 = f('Pacientes', 'fk_id_limitacion')
    v.relacion([(760, f('Limitaciones', 'id')), (650, y3)], '1', 'N', 'limita', opcional=True)
    xa = 525
    v.relacion([(xa, v.geo['Pacientes']['y'] + v.geo['Pacientes']['h']), (xa, 300)], '1', 'N', 'accede')
    ya = f('AccesosPaciente', 'creado_por')
    v.relacion([(400, ya), (165, ya), (165, v.geo['Usuarios']['y'] + v.geo['Usuarios']['h'])], '1', 'N', 'emite')
    v.guardar('er-1-cuentas-y-acceso', 'Modelo de datos (1/4): cuentas, pacientes y acceso',
              'Usuarios, pacientes, limitaciones, accesos de la persona mayor y la auditoría, con sus relaciones.', 1000, 500,
              'Modelo entidad-relación · vista 1 de 4 · SS-01')


def v2():
    v = Vista()
    v.tabla('Limitaciones', 30, 64, 220)
    v.tabla('EjercicioIncompatibilidades', 350, 50, 280)
    v.tabla('Ejercicios', 730, 50, 250, foco=True)
    v.tabla('Pacientes', 30, 230, 220, stub=True)
    v.tabla('CapsulaEjercicios', 350, 230, 280)
    v.tabla('EjercicioNiveles', 730, 290, 250)
    v.tabla('AsignacionesCapsula', 20, 440, 240)
    v.tabla('Capsulas', 350, 454, 280)
    f = v.fila_y
    v.relacion([(250, f('Limitaciones', 'id')), (350, f('EjercicioIncompatibilidades', 'fk_id_limitacion'))], '1', 'N', 'no apto')
    v.relacion([(730, f('Ejercicios', 'id')), (630, f('EjercicioIncompatibilidades', 'fk_id_ejercicio'))], '1', 'N', 'excluye')
    v.relacion([(860, v.geo['Ejercicios']['y'] + v.geo['Ejercicios']['h']), (860, 290)], '1', 'N', 'dosis')
    y = f('CapsulaEjercicios', 'fk_id_ejercicio')
    gx = v.geo['Ejercicios']
    v.relacion([(gx['x'], gx['y'] + 120), (680, gx['y'] + 120), (680, y), (630, y)], '1', 'N', 'se usa en')
    v.relacion([(490, v.geo['Capsulas']['y']), (490, v.geo['CapsulaEjercicios']['y'] + v.geo['CapsulaEjercicios']['h'])], '1', 'N', 'contiene')
    y = f('AsignacionesCapsula', 'fk_id_capsula')
    v.relacion([(350, f('Capsulas', 'id')), (260, y)], '1', 'N', 'asignada')
    v.relacion([(140, v.geo['Pacientes']['y'] + v.geo['Pacientes']['h']), (140, 440)], '1', 'N', 'recibe')
    v.guardar('er-2-prescripcion', 'Modelo de datos (2/4): biblioteca, cápsulas y asignaciones',
              'Ejercicios con su dosis por nivel y sus incompatibilidades, cápsulas, ejercicios de cada cápsula y asignación a pacientes.', 1000, 620,
              'Modelo entidad-relación · vista 2 de 4 · SS-02')


def v3():
    v = Vista()
    v.tabla('Pacientes', 30, 74, 240, stub=True)
    v.tabla('Observaciones', 30, 190, 240)
    v.tabla('AsignacionesCapsula', 30, 340, 240, stub=True)
    v.tabla('Registros', 360, 60, 290, foco=True)
    v.tabla('Ejercicios', 740, 60, 230, stub=True)
    v.tabla('Capsulas', 740, 130, 230, stub=True)
    v.tabla('CapsulaEjercicios', 740, 200, 230, stub=True)
    f = v.fila_y
    y = f('Registros', 'fk_id_paciente')
    v.relacion([(270, f('Pacientes', 'id_paciente')), (360, y)], '1', 'N', 'de quién')
    y = f('Registros', 'fk_id_asignacion')
    v.relacion([(270, f('AsignacionesCapsula', 'id')), (315, f('AsignacionesCapsula', 'id')), (315, y), (360, y)], '1', 'N', opcional=True)
    v.relacion([(150, v.geo['Pacientes']['y'] + v.geo['Pacientes']['h']), (150, 190)], '1', 'N', 'anota')
    for t, col, xm, ro, op in (('Ejercicios', 'fk_id_ejercicio', 720, None, False), ('Capsulas', 'fk_id_capsula', 700, None, True),
                               ('CapsulaEjercicios', 'fk_id_item_capsula', 675, None, True)):
        y, yt = f('Registros', col), f(t, 'id')
        v.relacion([(740, yt), (xm, yt), (xm, y), (650, y)], '1', 'N', ro, opcional=op)
    v.guardar('er-3-seguimiento', 'Modelo de datos (3/4): registros de lo realizado y observaciones',
              'La tabla Registros guarda cada serie realizada y la enlaza con el paciente, el ejercicio, la cápsula y la asignación; Observaciones guarda las notas del kinesiólogo.',
              1000, 480, 'Modelo entidad-relación · vista 3 de 4 · SS-05')


def v4():
    v = Vista()
    v.tabla('Pacientes', 30, 78, 220, stub=True)
    v.tabla('Rutinas', 350, 64, 260)
    v.tabla('RutinaEjercicios', 710, 50, 260)
    v.tabla('Sesiones', 30, 250, 220)
    v.tabla('Registros', 350, 250, 260, stub=True)
    v.tabla('Ejercicios', 710, 250, 260, stub=True)
    f = v.fila_y
    v.relacion([(250, f('Pacientes', 'id_paciente')), (350, f('Rutinas', 'fk_id_paciente'))], '1', 'N', 'tiene')
    v.relacion([(610, f('Rutinas', 'id')), (710, f('RutinaEjercicios', 'fk_id_rutina'))], '1', 'N', 'ordena')
    v.relacion([(840, 250), (840, v.geo['RutinaEjercicios']['y'] + v.geo['RutinaEjercicios']['h'])], '1', 'N', 'usa')
    v.relacion([(140, v.geo['Pacientes']['y'] + v.geo['Pacientes']['h']), (140, 250)], '1', 'N', 'tiene')
    v.relacion([(250, f('Sesiones', 'id')), (350, f('Registros', 'id'))], '1', 'N', 'agrupa', opcional=True)
    v.relacion([(480, v.geo['Rutinas']['y'] + v.geo['Rutinas']['h']), (480, 250)], '1', 'N', 'evalúa', opcional=True)
    v.relacion([(710, f('Ejercicios', 'id')), (610, f('Registros', 'id'))], '1', 'N', 'mide')
    v.guardar('er-4-heredado', 'Modelo de datos (4/4): estructura heredada del prototipo',
              'Rutinas, sesiones y los ejercicios de una rutina: la estructura del prototipo de 2023, que coexiste con las cápsulas y sigue enlazada a Registros.',
              1000, 400, 'Modelo entidad-relación · vista 4 de 4 · heredado')


if __name__ == '__main__':
    v1(); v2(); v3(); v4()
