"""Esquema real de Kinemira, leído de las migraciones de supabase/migrations (la misma fuente que crea la base).

No interpreta SQL en general: solo los CREATE TABLE y los ALTER TABLE ... ADD/DROP COLUMN que usan estas migraciones.
Devuelve tablas con columnas, claves foráneas y restricciones, y cuenta los objetos del esquema."""
import glob
import os
import re

MIG = '/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular/supabase/migrations'


def _partir(cuerpo):
    """Parte una lista separada por comas respetando paréntesis y comillas."""
    partes, nivel, actual, comilla = [], 0, '', None
    for ch in cuerpo:
        if comilla:
            actual += ch
            if ch == comilla:
                comilla = None
            continue
        if ch in "'\"":
            comilla = ch
            actual += ch
        elif ch == '(':
            nivel += 1; actual += ch
        elif ch == ')':
            nivel -= 1; actual += ch
        elif ch == ',' and nivel == 0:
            partes.append(actual.strip()); actual = ''
        else:
            actual += ch
    if actual.strip():
        partes.append(actual.strip())
    return partes


def _sin_comentarios(t):
    return re.sub(r'--[^\n]*', '', t)


def _columna(defn):
    m = re.match(r'"?(\w+)"?\s+(.*)', defn, re.S)
    nombre, resto = m.group(1), ' '.join(m.group(2).split())
    tipo = re.match(r'([a-z]+(?:\s*\([^)]*\))?(?:\s+with(?:out)? time zone)?)', resto, re.I).group(1)
    fk = re.search(r'references\s+"?(\w+)"?\s*\((\w+)\)', resto, re.I)
    return {
        'nombre': nombre, 'tipo': tipo.strip(),
        'pk': 'primary key' in resto.lower(),
        'unico': bool(re.search(r'\bunique\b', resto, re.I)) and 'primary key' not in resto.lower(),
        'nulo': 'not null' not in resto.lower() and 'primary key' not in resto.lower(),
        'fk': (fk.group(1), fk.group(2)) if fk else None,
        'check': bool(re.search(r'\bcheck\b', resto, re.I)),
        'def': resto,
    }


def leer():
    tablas, orden = {}, []
    restricciones, objetos = [], {'indices': 0, 'funciones': set(), 'disparadores': 0, 'politicas': 0}
    for f in sorted(glob.glob(os.path.join(MIG, '*.sql'))):
        t = _sin_comentarios(open(f).read())
        for m in re.finditer(r'create table (?:if not exists )?(?:public\.)?"?(\w+)"?\s*\((.*?)\n\);', t, re.S | re.I):
            nombre, cols = m.group(1), []
            for p in _partir(m.group(2)):
                if re.match(r'(unique|check|constraint|exclude|primary key|foreign key)\b', p, re.I):
                    restricciones.append((nombre, ' '.join(p.split())))
                    continue
                cols.append(_columna(p))
            tablas[nombre] = {'columnas': cols, 'migracion': os.path.basename(f)}
            orden.append(nombre)
        for m in re.finditer(r'alter table (?:if exists )?(?:public\.)?"?(\w+)"?\s+(.*?);', t, re.S | re.I):
            nombre, cuerpo = m.group(1), m.group(2)
            if nombre not in tablas:
                continue
            for p in _partir(cuerpo):
                p = ' '.join(p.split())
                a = re.match(r'add column (?:if not exists )?(.*)', p, re.I)
                if a:
                    tablas[nombre]['columnas'].append(_columna(a.group(1)))
                    continue
                d = re.match(r'drop column (?:if exists )?"?(\w+)"?', p, re.I)
                if d:
                    tablas[nombre]['columnas'] = [c for c in tablas[nombre]['columnas'] if c['nombre'] != d.group(1)]
                    continue
                c = re.match(r'add constraint "?(\w+)"? (.*)', p, re.I)
                if c:
                    restricciones.append((nombre, f'{c.group(1)}: {c.group(2)}'))
                    fk = re.search(r'foreign key \((\w+)\) references "?(\w+)"?\s*\((\w+)\)', c.group(2), re.I)
                    if fk:
                        col = next((x for x in tablas[nombre]['columnas'] if x['nombre'] == fk.group(1)), None)
                        if col:
                            col['fk'] = (fk.group(2), fk.group(3))
        objetos['indices'] += len(re.findall(r'create (?:unique )?index', t, re.I))
        objetos['disparadores'] += len(re.findall(r'create trigger', t, re.I))
        objetos['politicas'] += len(re.findall(r'create policy', t, re.I))
        for fn in re.findall(r'create (?:or replace )?function\s+([\w.]+)', t, re.I):
            objetos['funciones'].add(fn)
    objetos['funciones'] = sorted(objetos['funciones'])
    return tablas, orden, restricciones, objetos


def resumen():
    tablas, orden, restr, obj = leer()
    cols = sum(len(t['columnas']) for t in tablas.values())
    fks = sum(1 for t in tablas.values() for c in t['columnas'] if c['fk'])
    return {'tablas': len(tablas), 'columnas': cols, 'fks': fks, 'restricciones': len(restr), **obj}


if __name__ == '__main__':
    tablas, orden, restr, obj = leer()
    for n in orden:
        t = tablas[n]
        print(n, len(t['columnas']), 'cols;', ', '.join(f"{c['nombre']}{'→'+c['fk'][0] if c['fk'] else ''}" for c in t['columnas'] if c['fk']))
    print(resumen())
    print(obj['funciones'])
