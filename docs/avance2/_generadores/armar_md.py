"""Une el texto base con los fragmentos generados y las cifras, y deja docs/avance2/informe-avance2.md."""
import json, pathlib, re
AQUI = pathlib.Path(__file__).resolve().parent.parent
base = (AQUI / 'informe-avance2.base.md').read_text()
frag = lambda n: (AQUI / 'fragmentos' / f'{n}.md').read_text()
c = json.load(open(AQUI / 'fragmentos' / 'cifras.json'))
pytest = (pathlib.Path('/tmp/claude-1000/-home-duju-Escritorio-proyectoVision/20d31486-bef0-4557-b259-1937a1fa579f/scratchpad/pytest_out.txt')).read_text()
m = re.search(r'(\d+) passed(?:, (\d+) skipped)?(?:, (\d+) deselected)?(?:, (\d+) xfailed)?', pytest)
pas, omit, desel, xf = (int(x or 0) for x in m.groups())
ci = len(re.findall(r'^  [a-z-]+:\n    name:', (pathlib.Path('/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular/.github/workflows/ci.yml')).read_text(), re.M))
import glob
n_mig = len(glob.glob('/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular/supabase/migrations/*.sql'))
vals = {
    'secuencias': c['secuencias'], 'mensajes': c['mensajes_total'], 'alternativas': c['total_alternativas'],
    'vinculos': c['vinculos']['vinculos'], 'solo_alt': c['vinculos']['solo_alt'], 'rutas_citadas': c['rutas_citadas'],
    'rutas_faltantes': len(c['rutas_faltantes']), 'tablas': c['esquema']['tablas'], 'columnas': c['esquema']['columnas'],
    'fks': c['esquema']['fks'], 'restricciones': c['esquema']['restricciones'], 'indices': c['esquema']['indices'],
    'funciones_n': len(c['esquema']['funciones']), 'politicas': c['esquema']['politicas'], 'migraciones': n_mig,
    'trabajos_ci': ci, 'pytest_omitidas': omit,
    'pytest_resultado': f'**{pas} pasan**, {xf} fallan como se espera (hallazgos conocidos del motor marcados `xfail`), {omit} se omiten y {desel} se excluyen (videos y navegador, que corren aparte)',
}
assert ci == 8, ci
alts = {}
for bloque in frag('alternativas').split('#### Rutas alternativas de ')[1:]:
    sid, resto = bloque.split('\n', 1)
    alts[sid.strip()] = '**Rutas alternativas**\n' + resto.strip() + '\n'

texto = base
texto = texto.replace('{{figura:arquitectura}}', '![Figura 1. Arquitectura de Kinemira con las herramientas elegidas.](diagramas/arquitectura.png)')
for nombre in ('secuencias', 'colaboracion', 'migraciones', 'diccionario'):
    texto = texto.replace('{{incluir:%s}}' % nombre, frag(nombre))
texto = re.sub(r'\{\{alt:([\w-]+)\}\}', lambda m: alts[m.group(1)], texto)
# Anexo B: todos los [PENDIENTE: ...] del texto, con su sección
filas, seccion, vistos = [], '', set()
for ln in texto.split('\n'):
    if ln.startswith('#'):
        seccion = ln.lstrip('#').strip()
        if seccion.startswith('Anexo B'):
            break
    for mm in re.finditer(r'`\[PENDIENTE:?\s*([^\]`]*)\]`', ln):
        t = mm.group(1).strip().rstrip('.')
        if t and t != '…' and t not in vistos:
            vistos.add(t)
            filas.append((t, re.sub(r'^(\d+(\.\d+)*)\s.*', r'\1', seccion) if re.match(r'^\d', seccion) else seccion))
tabla = ['| N.º | Pendiente | Sección |', '|---|---|---|'] + [f'| {i} | {t[0].upper() + t[1:]} | {s} |' for i, (t, s) in enumerate(filas, 1)]
texto = texto.replace('{{incluir:pendientes}}', '\n'.join(tabla))
for k, v in vals.items():
    texto = texto.replace('{{%s}}' % k, str(v))
sin = re.findall(r'\{\{[^}]*\}\}', texto)
assert not sin, sin
(AQUI / 'informe-avance2.md').write_text(texto)
print('ok', len(texto.split('\n')), 'líneas;', len(filas), 'pendientes;', vals['pytest_resultado'])
