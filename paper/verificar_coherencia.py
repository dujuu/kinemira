#!/usr/bin/env python3
"""Contrasta el Acta de Acuerdo contra la carta Gantt y el backlog.

POR QUÉ EXISTE: el acta es lo que el cliente firma. Si sus fechas no son las
del tablero, se firma un compromiso que el proyecto no está ejecutando — que
es exactamente lo que había pasado (el acta prometía seis meses hasta febrero
de 2027; el ramo cierra el 14/12/2026).

USO:  python3 paper/verificar_coherencia.py     # sale 1 si algo diverge
"""
import re, sys, importlib.util
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "paper"))
import contenido_requisitos as C

def cargar(ruta, nombre):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

g = cargar(RAIZ / "redmine" / "generar_gantt_csv.py", "gantt")

fallos = []
# --- sprints
for n, (nombre, ini, fin, _d) in g.SPRINTS.items():
    esperado = f"{ini.day:02d}/{ini.month:02d} – {fin.day:02d}/{fin.month:02d}"
    actual = C.PLAN_SPRINTS[n-1][1]
    if actual != esperado:
        fallos.append(f"Sprint {n}: acta dice {actual!r}, Gantt dice {esperado!r}")
# --- fase 0
f0 = g.FASE0
esp0 = f"{f0[1].day:02d}/{f0[1].month:02d} – {f0[2].day:02d}/{f0[2].month:02d}"
if C.FASE_CERO[1] != esp0:
    fallos.append(f"Fase 0: acta {C.FASE_CERO[1]!r} vs Gantt {esp0!r}")
# --- hitos
if len(C.HITOS_RAMO) != len(g.HITOS):
    fallos.append(f"hitos: acta {len(C.HITOS_RAMO)} vs Gantt {len(g.HITOS)}")
for (fa, _t), (_n, fg) in zip(C.HITOS_RAMO, g.HITOS):
    esp = f"{fg.day:02d}/{fg.month:02d}/{fg.year}"
    if fa != esp:
        fallos.append(f"hito: acta {fa} vs Gantt {esp}")
# --- requisitos citados en el backlog vs los que existen
import json
bl = json.loads((RAIZ / "jira" / "backlog.json").read_text(encoding="utf-8"))
ids = {i for i, _r, _d in C.FUNCIONALES} | {i for i, _r, _d in C.NO_FUNCIONALES}
citados = set(re.findall(r"RFN?-\d+", json.dumps(bl, ensure_ascii=False)))
huerfanos = citados - ids
if huerfanos:
    fallos.append(f"el backlog cita requisitos inexistentes: {sorted(huerfanos)}")

print(f"sprints: {len(C.PLAN_SPRINTS)} · hitos: {len(C.HITOS_RAMO)} · "
      f"RF: {len(C.FUNCIONALES)} · RFN: {len(C.NO_FUNCIONALES)}")
print(f"requisitos citados en el backlog: {len(citados)}")
if fallos:
    print("\nDIVERGENCIAS:"); [print("  -", f) for f in fallos]; sys.exit(1)
print("\nTodo coincide: acta = carta Gantt = backlog.")
