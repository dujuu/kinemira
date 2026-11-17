"""Une el texto base con los fragmentos generados y las cifras, y deja docs/avance2/informe-avance2.md."""
import json, pathlib, re

AQUI = pathlib.Path(__file__).resolve().parent.parent
REPO = pathlib.Path('/home/duju/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular')
base = (AQUI / 'informe-avance2.base.md').read_text()
frag = lambda n: (AQUI / 'fragmentos' / f'{n}.md').read_text()
c = json.load(open(AQUI / 'fragmentos' / 'cifras.json'))

# Corrida del 2 de noviembre de 2026 sobre la rama sprint6: Postgres local con las 20 migraciones.
PAS, OMIT, XFAIL = 1250, 1, 4

ci = len(re.findall(r'^  [a-z-]+:\n    name:', (REPO / '.github/workflows/ci.yml').read_text(), re.M))
import subprocess
# Se cuentan las migraciones de la rama sprint6 (estado descrito), no del árbol de trabajo.
n_mig = len([l for l in subprocess.run(['git','-C',str(REPO),'ls-tree','--name-only','refs/heads/sprint6','supabase/migrations/'],capture_output=True,text=True,check=True).stdout.splitlines() if l.endswith('.sql')])
vals = {
    'secuencias': c['secuencias'], 'mensajes': c['mensajes_total'], 'alternativas': c['total_alternativas'],
    'vinculos': c['vinculos']['vinculos'], 'solo_alt': c['vinculos']['solo_alt'], 'rutas_citadas': c['rutas_citadas'],
    'rutas_faltantes': len(c['rutas_faltantes']), 'tablas': c['esquema']['tablas'], 'columnas': c['esquema']['columnas'],
    'fks': c['esquema']['fks'], 'restricciones': c['esquema']['restricciones'], 'indices': c['esquema']['indices'],
    'funciones_n': len(c['esquema']['funciones']), 'politicas': c['esquema']['politicas'], 'migraciones': n_mig,
    'trabajos_ci': ci,
    'pytest_resultado': f'**{PAS} pasan**, {OMIT} se omite y {XFAIL} fallan como se espera (`xfail`, hallazgos conocidos del motor)',
}
assert ci == 8, ci
assert n_mig == 20, n_mig

alts = {}
for bloque in frag('alternativas').split('#### Rutas alternativas de ')[1:]:
    sid, resto = bloque.split('\n', 1)
    alts[sid.strip()] = '**Rutas alternativas**\n' + resto.strip() + '\n'

texto = base
texto = texto.replace('{{figura:arquitectura}}', '![Figura 1. Arquitectura de Kinemira y su despliegue.](diagramas/arquitectura.png)')
for nombre in ('secuencias', 'colaboracion', 'migraciones', 'diccionario'):
    texto = texto.replace('{{incluir:%s}}' % nombre, frag(nombre))
texto = re.sub(r'\{\{alt:([\w-]+)\}\}', lambda m: alts[m.group(1)], texto)
for k, v in vals.items():
    texto = texto.replace('{{%s}}' % k, str(v))
sin = re.findall(r'\{\{[^}]*\}\}', texto)
assert not sin, sin
assert 'PENDIENTE' not in texto, 'quedó un marcador PENDIENTE en el texto'
(AQUI / 'informe-avance2.md').write_text(texto)
print('ok', len(texto.split('\n')), 'líneas;', vals['pytest_resultado'])
