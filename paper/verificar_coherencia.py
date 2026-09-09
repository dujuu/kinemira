#!/usr/bin/env python3
"""Comprueba que el Acta de Acuerdo, la carta Gantt y el backlog digan lo mismo.

POR QUÉ EXISTE: el acta es lo que el cliente firma. Si sus fechas no son las del
tablero, se firma un compromiso que el proyecto no está ejecutando — que es
exactamente lo que había pasado (el acta prometía seis meses hasta febrero de
2027; el ramo cierra el 14/12/2026). Y si un requisito firmado no tiene ninguna
historia que lo construya, nadie se entera hasta la entrega.

Comprueba tres cosas:
  1. Fechas: los sprints y los hitos del acta son los de la carta Gantt.
  2. Cobertura: todo RF y todo RFN tiene al menos una historia que lo cubre, o
     está declarado como ya satisfecho por el sistema existente.
  3. Sentido inverso: ninguna historia cita un requisito que no existe, y
     ninguna historia queda sin requisito (salvo los habilitadores de
     arquitectura, que sostienen el sistema sin cubrir un requisito concreto).
  4. Frases caducas: que ningún generador de documentos siga prometiendo un
     plan a seis meses, hablando de 2027 o expandiendo "HdC" como Hospital del
     Carmen. Son los tres errores concretos que ya se colaron una vez.

USO:  python3 paper/verificar_coherencia.py     # sale 1 si algo diverge
"""
import importlib.util
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "paper"))
import contenido_requisitos as C  # noqa: E402


def cargar(ruta, nombre):
    """El generador de la Gantt es un script; se importa sin ejecutarlo como tal."""
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def main():
    fallos = []
    avisos = []

    gantt = cargar(RAIZ / "redmine" / "generar_gantt_csv.py", "gantt")
    backlog = json.loads((RAIZ / "jira" / "backlog.json").read_text(encoding="utf-8"))
    historias = backlog["historias"]

    # ---------------------------------------------------------- 1. fechas
    f0 = gantt.FASE0
    esperado = f"{f0[1]:%d/%m} – {f0[2]:%d/%m}"
    if C.FASE_CERO[1] != esperado:
        fallos.append(f"Fase 0: el acta dice {C.FASE_CERO[1]!r}, la Gantt {esperado!r}")

    for n, (_nombre, ini, fin, _d) in gantt.SPRINTS.items():
        esperado = f"{ini:%d/%m} – {fin:%d/%m}"
        actual = C.PLAN_SPRINTS[n - 1][1]
        if actual != esperado:
            fallos.append(f"Sprint {n}: el acta dice {actual!r}, la Gantt {esperado!r}")

    if len(C.HITOS_RAMO) != len(gantt.HITOS):
        fallos.append(f"hitos: el acta lista {len(C.HITOS_RAMO)}, la Gantt {len(gantt.HITOS)}")
    for (fecha_acta, titulo), (_n, fecha_gantt) in zip(C.HITOS_RAMO, gantt.HITOS):
        esperado = f"{fecha_gantt:%d/%m/%Y}"
        if fecha_acta != esperado:
            fallos.append(f"hito «{titulo}»: el acta dice {fecha_acta}, la Gantt {esperado}")

    # ----------------------------------------------------- 2. y 3. cobertura
    existentes = {i for i, _r, _d in C.FUNCIONALES} | {i for i, _r, _d in C.NO_FUNCIONALES}
    por_base = backlog["_meta"].get("requisitos_cubiertos_por_base", {})

    cubre = {}
    sin_requisito = []
    for h in historias:
        refs = h.get("requisitos")
        if refs is None:
            fallos.append(f"{h['ref']}: no declara el campo 'requisitos'")
            continue
        for r in refs:
            if r not in existentes:
                fallos.append(f"{h['ref']} cita {r}, que no existe en el documento de requisitos")
            cubre.setdefault(r, []).append(h["ref"])
        if not refs:
            if h.get("tipo") == "habilitador":
                avisos.append(f"{h['ref']} es un habilitador y no cubre un requisito concreto")
            else:
                fallos.append(f"{h['ref']} no cubre ningún requisito")
                sin_requisito.append(h["ref"])

    for r in por_base:
        if r not in existentes:
            fallos.append(f"'{r}' se declara cubierto por el sistema base, pero no existe")

    huerfanos = sorted(existentes - set(cubre) - set(por_base),
                       key=lambda x: (x.startswith("RFN"), int(x.split("-")[1])))
    for r in huerfanos:
        fallos.append(f"{r} no tiene ninguna historia que lo cubra")

    # -------------------------------------------------------- 4. frases caducas
    CADUCAS = {
        "seis meses": "el plan ya no es a seis meses: son 17 semanas hasta el 14/12/2026",
        "6 meses": "el plan ya no es a seis meses: son 17 semanas hasta el 14/12/2026",
        "2027": "el proyecto cierra en diciembre de 2026",
        "Hospital del Carmen": "HdC es Hogar de Cristo",
    }
    # Los documentos ya entregados de la etapa de Visión Computacional (julio de
    # 2026) hablan del encargo tal como era entonces. Corregirlos sería reescribir
    # algo que el cliente ya recibió, así que quedan fuera del barrido.
    ENTREGADOS = {"generar_informe_senama.py", "generar_paper.py",
                  "generar_ppt_cierre.py", "generar_ppt_cierre_v2.py",
                  "generar_pauta.py"}
    for guion in sorted((RAIZ / "paper").glob("generar_*.py")):
        if guion.name in ENTREGADOS:
            continue
        texto = guion.read_text(encoding="utf-8")
        # El propio docstring de cada generador explica qué se corrigió: esas
        # menciones son deliberadas y van entre comillas de cita.
        cuerpo = texto.split('"""', 2)[-1] if texto.count('"""') >= 2 else texto
        for frase, porque in CADUCAS.items():
            if frase.lower() in cuerpo.lower():
                fallos.append(f"{guion.name} dice «{frase}»: {porque}")

    # ---------------------------------------------------------------- salida
    print(f"sprints: {len(C.PLAN_SPRINTS)} · hitos: {len(C.HITOS_RAMO)} · "
          f"RF: {len(C.FUNCIONALES)} · RFN: {len(C.NO_FUNCIONALES)}")
    print(f"historias: {len(historias)} · puntos: {sum(h['puntos'] for h in historias)}")
    print(f"requisitos cubiertos por historias: {len(cubre)} · "
          f"por el sistema existente: {len(por_base)} · sin cubrir: {len(huerfanos)}")
    for a in avisos:
        print(f"  · {a}")

    if fallos:
        print("\nDIVERGENCIAS:")
        for f in fallos:
            print(f"  - {f}")
        return 1

    print("\nTodo coincide: acta = carta Gantt = backlog, y no hay requisitos sin cubrir.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
