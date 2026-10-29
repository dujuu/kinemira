"""Fragmentos del informe que salen de las mismas fuentes que los diagramas y la base: rutas alternativas por secuencia,
tabla de vínculos, verificación de las rutas citadas contra el código, migraciones y diccionario de datos."""
import json
import pathlib
import re

from esquema import leer, resumen
from seq2 import analizar
from secuencias import SEQS

SALIDA = pathlib.Path(__file__).resolve().parent.parent / 'fragmentos'
SALIDA.mkdir(exist_ok=True)
REPO = pathlib.Path('/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular')


def esc(s):
    return str(s).replace('|', '/')


# ------------------------------------------------------------ rutas alternativas por secuencia
def rutas_alternativas(seq):
    """Lista de (id, condición, [(n, texto)]) de cada BREAK, OPT o rama alternativa de ALT."""
    pila, n, rutas, k = [], 0, [], 0
    for it in seq['items']:
        t = it[0]
        if t == 'f':
            pila.append({'op': it[1], 'rama': 0, 'guarda': it[2], 'ruta': None})
            if it[1] in ('BREAK', 'OPT'):
                k += 1
                pila[-1]['ruta'] = [f"A{k}", it[2], it[1], []]
                rutas.append(pila[-1]['ruta'])
        elif t == 'e':
            f = pila[-1]
            f['rama'] += 1
            k += 1
            f['guarda'] = it[1]
            f['ruta'] = [f"A{k}", it[1], 'ALT', []]
            rutas.append(f['ruta'])
        elif t == 'x':
            pila.pop()
        elif t == 'm':
            n += 1
            for f in reversed(pila):
                if f['ruta'] is not None and (f['op'] in ('BREAK', 'OPT') or f['rama'] > 0):
                    f['ruta'][3].append((n, it[3]))
                    break
        elif t == 'r':
            for f in reversed(pila):
                if f['ruta'] is not None and (f['op'] in ('BREAK', 'OPT') or f['rama'] > 0):
                    f['ruta'][3].append((None, it[1]))
                    break
    return rutas


def escribir_alternativas():
    out = []
    for s in SEQS:
        rs = rutas_alternativas(s)
        out.append(f"#### Rutas alternativas de {s['id']}\n")
        out.append('| Ruta | Marco | Condición | Qué ocurre |')
        out.append('|---|---|---|---|')
        for rid, guarda, op, msgs in rs:
            que = '; '.join((f'{n} · {t}' if n else t) for n, t in msgs) or 'ver el flujo principal'
            out.append(f"| {s['id']}-{rid} | {op} | {esc(guarda.strip('[]'))} | {esc(que)} |")
        out.append('')
    (SALIDA / 'alternativas.md').write_text('\n'.join(out))
    return {s['id']: len(rutas_alternativas(s)) for s in SEQS}


# ------------------------------------------------------------ vínculos de la colaboración
def escribir_vinculos():
    datos = json.load(open(pathlib.Path(__file__).parent / 'colaboracion.json'))
    out, total_v, total_m, solo_alt = [], 0, 0, 0
    nombres = {'K': 'Kinesiólogo', 'P': 'Persona mayor', 'A': 'Administrador', 'NAV': 'Navegador', 'WEB': 'Rutas Flask',
               'SVC': 'Servicios', 'REPO': 'Repositorio + BD', 'WS': 'Canal Socket.IO', 'MOT': 'Motor de visión'}
    for ss, d in datos.items():
        out.append(f"#### Vínculos de {ss} · {d['nombre']}\n")
        out.append('| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |')
        out.append('|---|---|---|')
        for v in d['vinculos']:
            partes = []
            for cu, ms in sorted(v['por_cu'].items()):
                prin = [str(m['n']) for m in ms if not m['alt']]
                alt = [str(m['n']) for m in ms if m['alt']]
                txt = cu.replace('SEC-', '') + ': ' + ' '.join(prin)
                if alt:
                    txt += (' ' if prin else '') + '(' + ' '.join(alt) + ')'
                partes.append(txt)
                total_m += len(ms)
            total_v += 1
            solo_alt += 1 if v['alt_solo'] else 0
            out.append(f"| {nombres[v['de']]} → {nombres[v['a']]} | {' · '.join(partes)} | {'solo alternativa' if v['alt_solo'] else 'principal'} |")
        out.append('')
    (SALIDA / 'vinculos.md').write_text('\n'.join(out))
    return {'vinculos': total_v, 'mensajes': total_m, 'solo_alt': solo_alt}


# ------------------------------------------------------------ rutas citadas contra el código
def rutas_del_codigo():
    rutas = set()
    for f in (REPO / 'app' / 'blueprints').glob('*.py'):
        t = f.read_text()
        pref = re.search(r'Blueprint\([^)]*url_prefix="([^"]*)"', t)
        pref = pref.group(1) if pref else ''
        for m in re.finditer(r'@bp\.route\("([^"]*)"', t):
            r = pref + m.group(1)
            rutas.add(re.sub(r'<(?:int:)?\w+>', '<>', r))
    return rutas


def verificar_rutas():
    codigo = rutas_del_codigo()
    citadas, faltan = set(), []
    for s in SEQS:
        for m in analizar(s):
            for mm in re.finditer(r'(?:GET|POST) (/[\w/‹›?=&.<>-]*)', m['texto']):
                r = mm.group(1).split('?')[0]
                r = re.sub(r'‹[^›]*›', '<>', r)
                citadas.add(r)
    for r in sorted(citadas):
        if r not in codigo:
            faltan.append(r)
    return len(citadas), faltan


# ------------------------------------------------------------ migraciones y diccionario
PROPOSITO = {
    '20260707000000_init_schema': 'Esquema inicial recreado con Supabase local (7 tablas del prototipo).',
    '20261003000000_usuarios_perfil': 'Perfil de usuario: activo, creado_en, ultimo_acceso, debe_cambiar_password.',
    '20261021000000_seguridad_rls': 'RLS activo y permisos de anon y authenticated revocados (Sprint 1).',
    '20261021120000_auditoria_accesos': 'Auditoría de accesos de solo agregar (Sprint 1).',
    '20261022100000_rutina_ejercicios': 'HU-01: los ejercicios de una rutina, con orden.',
    '20261022110000_ejercicio_evaluacion_camara': 'HU-03: qué ejercicios evalúa la cámara (tipo_evaluacion).',
    '20261022120000_registros_evaluacion': 'HU-04: guardar el resultado de la evaluación en Registros.',
    '20261023100000_modelo_datos_ht06': 'HT-06: autoría, baja lógica, claves foráneas restrictivas e índices.',
    '20261023110000_catalogo_limitaciones': 'HU-06: catálogo de limitaciones físicas.',
    '20261023120000_catalogo_otago': 'HU-37 y HU-07: biblioteca de ejercicios con dosis por nivel (Otago).',
    '20261023130000_busqueda_ejercicios': 'HU-07: búsqueda sin tildes (unaccent y trigramas).',
    '20261023140000_capsulas_y_asignaciones': 'HU-08, HU-09 y HU-10: cápsulas, sus ejercicios y asignaciones sin solapamiento.',
    '20261024100000_acceso_persona_mayor': 'HU-12: rol Paciente y acceso por código.',
    '20261024110000_registros_de_capsula': 'HU-13 a HU-15 y HU-17: Registros enlazado a cápsula, ejercicio, asignación, modo y medición.',
    '20261025100000_contrasenas_cifradas': 'HU-29: restricción de contraseñas derivadas.',
    '20261025110000_rls_por_rol': 'HU-30: políticas de fila por rol y funciones de identidad.',
    '20261025120000_guia_por_voz': 'HU-22: voz activable por paciente.',
    '20261026100000_observaciones_y_ajuste_de_plan': 'HU-25: observaciones fechadas y ajustar el plan.',
    '20261027100000_incompatibilidades': 'HU-11: ejercicios no aptos por limitación.',
    '20261028100000_actividad_de_pacientes': 'HU-24: última actividad por paciente (adherencia).',
}


def escribir_migraciones():
    import glob, os
    from esquema import MIG
    out = ['| # | Migración | Qué incorpora | Tablas nuevas | Políticas RLS |', '|---|---|---|---|---|']
    for i, f in enumerate(sorted(glob.glob(os.path.join(MIG, '*.sql'))), 1):
        base = os.path.basename(f)[:-4]
        t = re.sub(r'--[^\n]*', '', open(f).read())
        nuevas = re.findall(r'create table (?:if not exists )?(?:public\.)?"?(\w+)"?\s*\(', t, re.I)
        pol = len(re.findall(r'create policy', t, re.I))
        out.append(f"| {i} | `{base}` | {PROPOSITO[base]} | {', '.join(nuevas) or '—'} | {pol or '—'} |")
    (SALIDA / 'migraciones.md').write_text('\n'.join(out))


NOTAS = {
    ('Usuarios', 'password'): 'Solo derivada con scrypt; nunca legible con una identidad de usuario.',
    ('Usuarios', 'rol'): 'Administrador, Kinesiologo o Paciente.',
    ('Usuarios', 'fk_id_paciente'): 'Obligatoria si y solo si el rol es Paciente.',
    ('AccesosPaciente', 'huella'): 'HMAC-SHA256 del código; el código no se guarda.',
    ('AccesosPaciente', 'expira_en'): 'El código caduca a los 180 días.',
    ('Auditoria', 'usuario_id'): 'Sin clave foránea a propósito: el registro sobrevive a la baja.',
    ('Auditoria', 'paciente_id'): 'Sin clave foránea a propósito.',
    ('Pacientes', 'activo'): 'Baja lógica: el historial clínico se conserva.',
    ('Pacientes', 'guia_por_voz'): 'La voz se puede desactivar por paciente.',
    ('Registros', 'sesion_camara'): 'Índice único parcial: una sesión no se guarda dos veces.',
    ('Registros', 'medicion'): 'camara, tiempo o declarada.',
    ('Registros', 'modo'): 'rutina, autoguiado o supervisado.',
    ('Registros', 'detalle'): 'Tipo de ejercicio, cuadros y errores de forma.',
    ('AsignacionesCapsula', 'fecha_termino'): 'Sin solapamiento por paciente (restricción de exclusión).',
    ('CapsulaEjercicios', 'orden'): 'Único dentro de la cápsula.',
    ('Ejercicios', 'busqueda'): 'Columna generada para la búsqueda sin tildes.',
    ('EjercicioNiveles', 'nivel'): 'A, B, C o D (niveles de Otago).',
}


def escribir_diccionario():
    tablas, orden, restr, obj = leer()
    out = []
    for n in orden:
        out.append(f"#### {n}\n")
        out.append('| Columna | Tipo | Clave | Nulo | Nota |')
        out.append('|---|---|---|---|---|')
        for c in tablas[n]['columnas']:
            clave = 'PK' if c['pk'] else (f"FK → {c['fk'][0]}" if c['fk'] else ('UQ' if c['unico'] else ''))
            out.append(f"| `{c['nombre']}` | {esc(c['tipo'])} | {clave} | {'sí' if c['nulo'] else 'no'} | {esc(NOTAS.get((n, c['nombre']), ''))} |")
        out.append('')
    (SALIDA / 'diccionario.md').write_text('\n'.join(out))


if __name__ == '__main__':
    alt = escribir_alternativas()
    vin = escribir_vinculos()
    nrutas, faltan = verificar_rutas()
    escribir_migraciones()
    escribir_diccionario()
    res = resumen()
    todo = {'alternativas': alt, 'total_alternativas': sum(alt.values()), 'vinculos': vin, 'rutas_citadas': nrutas,
            'rutas_faltantes': faltan, 'esquema': res,
            'mensajes_total': sum(len(analizar(s)) for s in SEQS), 'secuencias': len(SEQS)}
    json.dump(todo, open(SALIDA / 'cifras.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(todo, ensure_ascii=False, indent=1))


# ------------------------------------------------------------ secuencias y colaboraciones, con su figura
NOMBRE_PARTE = {'K': 'Kinesiólogo', 'P': 'Persona mayor', 'A': 'Administrador', 'NAV': 'Navegador', 'WEB': 'Rutas Flask',
                'SVC': 'Servicios', 'REPO': 'Repositorio + BD', 'WS': 'Canal Socket.IO', 'MOT': 'Motor de visión'}
TITULO_CU = {'CU-01': 'Autenticarse', 'CU-03': 'Gestionar pacientes', 'CU-04': 'Gestionar ejercicios', 'CU-05': 'Componer cápsula',
             'CU-06': 'Asignar cápsula a paciente', 'CU-07': 'Ejecutar cápsula autoguiada', 'CU-08': 'Evaluar ejercicio por cámara',
             'CU-09': 'Registrar sesión', 'CU-10': 'Consultar evolución', 'CU-11': 'Exportar reporte de progreso',
             'CU-12': 'Registrar observaciones y plan', 'CU-13': 'Gestionar cuentas'}


def escribir_secuencias():
    out, fig = [], 2
    for i, s in enumerate(SEQS, 1):
        msgs = analizar(s)
        partes = ', '.join(NOMBRE_PARTE[l if isinstance(l, str) else l[0]] for l in s['lifelines'])
        sub = {'SEC-01a': 'a', 'SEC-01b': 'b'}.get(s['id'], '')
        out.append(f"### 5.2.{i} {s['cu']} · {TITULO_CU[s['cu']]}" + (f" ({'personal clínico' if sub == 'a' else 'persona mayor'})" if sub else ''))
        out.append('')
        out.append(f"![Figura {fig}. {s['titulo']}.](diagramas/{s['slug']}.png)")
        out.append('')
        out.append(f"{s['desc']} Participan: {partes}. El diagrama tiene {len(msgs)} mensajes, {sum(m['alt'] for m in msgs)} de ellos en rutas alternativas. "
                   f"Fuente en el código: `{s['fuente']}`.")
        out.append('')
        out.append(f"{{{{alt:{s['id']}}}}}")
        out.append('')
        fig += 1
    (SALIDA / 'secuencias.md').write_text('\n'.join(out))
    return fig


TEXTO_SS = {
    'SS-01': ('Los dos modos de entrar (clave del personal clínico y código de la persona mayor) consultan la base con la identidad del servidor, '
              'porque cuando alguien ingresa todavía no hay una identidad con la que consultar. La gestión de cuentas (CU-13) sigue el patrón de '
              'formulario, ruta y repositorio del resto del sistema. El canal en tiempo real no participa.'),
    'SS-02': ('La gestión clínica es una cadena de formulario, ruta, reglas puras y repositorio. Las reglas de fechas y solapamiento viven en los servicios '
              'y la base las vuelve a garantizar con una restricción de exclusión; lo que toca varias tablas a la vez (guardar o duplicar una cápsula) '
              'es una función SQL que corre en una sola transacción.'),
    'SS-03': ('La evaluación por visión no pasa por las rutas Flask: el navegador habla directo con el canal Socket.IO y este con el motor, que corre '
              'en el mismo proceso. Mientras dura la evaluación el servidor no escribe nada en la base; el resultado se guarda al cerrar (CU-09).'),
    'SS-04': ('El recorrido de la cápsula corre en el navegador, pero el servidor decide qué ejercicio se mide con un token firmado que sale de los '
              'servicios. Lo que se mide con cámara entra por CU-08 y CU-09; lo que no (tiempo o declarado) vuelve por `/mi/sesion/paso`.'),
    'SS-05': ('El seguimiento tiene dos entradas: el canal en tiempo real, que guarda lo realizado (CU-09), y las rutas del kinesiólogo, que lo leen '
              '(CU-10 y CU-11) o lo anotan (CU-12). Los servicios calculan evolución, adherencia, logro y reporte; la base conserva todo.'),
}


def escribir_colaboracion():
    datos = json.load(open(pathlib.Path(__file__).parent / 'colaboracion.json'))
    vin = (SALIDA / 'vinculos.md').read_text().split('#### ')
    mapa = {}
    for bloque in vin[1:]:
        ss = bloque.split(' ')[2]
        mapa[ss] = '#### ' + bloque
    out, fig = [], 15
    for i, (ss, d) in enumerate(datos.items(), 1):
        out.append(f"### 5.3.{i} {ss} · {d['nombre']}")
        out.append('')
        out.append(f"![Figura {fig}. Colaboración del subsistema {ss}: {d['nombre']}.](diagramas/{d['slug']}.png)")
        out.append('')
        casos = ', '.join(c.replace('SEC-', 'CU-') for c in d['secuencias'])
        out.append(f"{TEXTO_SS[ss]} Interacciones que lo componen: {', '.join(d['secuencias'])}.")
        out.append('')
        out.append(mapa[ss])
        fig += 1
    (SALIDA / 'colaboracion.md').write_text('\n'.join(out))


if __name__ == '__main__':
    escribir_secuencias()
    escribir_colaboracion()
