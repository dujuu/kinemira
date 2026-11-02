"""Resume las pruebas con usuarios (HU-34) aplicando los criterios de docs/pruebas_usuarios/protocolo.md, sin interpretar.

Lee ``resultados.csv`` (una fila por participante y tarea) y ``hallazgos.csv`` y dice, criterio por criterio, si se cumple, no se cumple
o **no se puede evaluar** (faltan personas o datos). Nunca inventa un resultado: con datos incompletos responde «No evaluable».

    python scripts/resumir_pruebas.py                          # usa docs/pruebas_usuarios/
    python scripts/resumir_pruebas.py --carpeta otra/carpeta
"""

import argparse
import csv
import sys
from collections import Counter
from math import ceil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RESULTADOS = ("sola", "con_ayuda", "no_logro")
GRAVEDADES = ("bloqueante", "mayor", "menor")
ESTADOS = ("abierto", "corregido")
ROLES = ("persona_mayor", "kinesiologo")
TAREAS_MAYOR = tuple(str(i) for i in range(1, 11))             # las 10 de la pauta; «L» es la lectura
TAREAS_AUTONOMIA = ("1", "3", "8")                              # entrar, empezar y terminar todo
MIN_PERSONAS = 3                                                # meta comprometida
PROPORCION_AUTONOMIA = 0.8
CUMPLE, NO_CUMPLE, NO_EVALUABLE = "Cumple", "No cumple", "No evaluable"


def leer_csv(ruta, columnas):
    """Filas del CSV como diccionarios; falla con el numero de linea si falta una columna."""
    with open(ruta, newline="", encoding="utf-8") as f:
        lector = csv.DictReader(f)
        faltan = [c for c in columnas if c not in (lector.fieldnames or [])]
        if faltan:
            raise ValueError(f"{ruta}: faltan las columnas {faltan}")
        return [{k: (v or "").strip() for k, v in fila.items()} for fila in lector]


def validar(resultados, hallazgos):
    """Lanza ``ValueError`` con la linea del problema si un valor no es de los permitidos (un dato mal escrito no se ignora)."""
    for n, r in enumerate(resultados, start=2):
        if not r["participante"] or not r["tarea"]:
            raise ValueError(f"resultados.csv, línea {n}: falta participante o tarea")
        if r["rol"] not in ROLES:
            raise ValueError(f"resultados.csv, línea {n}: rol «{r['rol']}» no es uno de {ROLES}")
        if r["resultado"] not in RESULTADOS:
            raise ValueError(f"resultados.csv, línea {n}: resultado «{r['resultado']}» no es uno de {RESULTADOS}")
    for n, h in enumerate(hallazgos, start=2):
        if h["gravedad"] not in GRAVEDADES or h["estado"] not in ESTADOS:
            raise ValueError(f"hallazgos.csv, línea {n}: gravedad {GRAVEDADES} y estado {ESTADOS}")


def _por_persona(resultados, rol):
    personas = {}
    for r in resultados:
        if r["rol"] == rol:
            personas.setdefault(r["participante"], {})[r["tarea"]] = r["resultado"]
    return personas


def evaluar(resultados, hallazgos):
    """Cada criterio como ``{estado, detalle}`` y los datos que lo sustentan."""
    validar(resultados, hallazgos)
    mayores = _por_persona(resultados, "persona_mayor")
    n = len(mayores)
    incompletos = sorted(p for p, t in mayores.items() if not all(x in t for x in TAREAS_AUTONOMIA))
    suficiente = n >= MIN_PERSONAS and not incompletos
    por_que_no = (f"hay {n} persona(s) mayor(es) y se necesitan al menos {MIN_PERSONAS}" if n < MIN_PERSONAS
                  else f"faltan las tareas {TAREAS_AUTONOMIA} de {incompletos}")

    criterios = {}
    completaron = sorted(p for p, t in mayores.items() if t.get("8") in ("sola", "con_ayuda"))
    criterios["C1 Meta comprometida (≥3 personas completan la cápsula)"] = (
        (NO_EVALUABLE, por_que_no) if n < MIN_PERSONAS
        else (CUMPLE if len(completaron) >= MIN_PERSONAS else NO_CUMPLE, f"completaron {len(completaron)} de {n}"))

    solas = sorted(p for p, t in mayores.items() if all(t.get(x) == "sola" for x in TAREAS_AUTONOMIA))
    necesarias = ceil(PROPORCION_AUTONOMIA * n) if n else 0
    criterios["C2 Autonomía (S1: 1, 3 y 8 sin ayuda)"] = (
        (CUMPLE if len(solas) >= necesarias else NO_CUMPLE, f"{len(solas)} de {n} lo lograron solas (se necesitan {necesarias})") if suficiente
        else (NO_EVALUABLE, por_que_no))

    fallan = {}
    for tarea in TAREAS_MAYOR:
        quienes = sorted(p for p, t in mayores.items() if t.get(tarea) in ("con_ayuda", "no_logro"))
        if len(quienes) > 1:
            fallan[tarea] = quienes
    hay_tareas = n >= MIN_PERSONAS and any(t.get(x) for t in mayores.values() for x in TAREAS_MAYOR)
    criterios["C3 Ninguna tarea necesita ayuda en más de una persona"] = (
        (NO_CUMPLE, "; ".join(f"tarea {t}: {', '.join(p)}" for t, p in fallan.items())) if fallan and hay_tareas
        else (CUMPLE, "ninguna tarea repetida") if hay_tareas else (NO_EVALUABLE, por_que_no))

    lectura = {p: t.get("L") for p, t in mayores.items()}
    sin_dato = sorted(p for p, v in lectura.items() if v is None)
    no_leen = sorted(p for p, v in lectura.items() if v == "no_logro")
    criterios["C4 Todas pueden leer los textos"] = (
        (NO_CUMPLE, f"no pudieron leer: {', '.join(no_leen)}") if no_leen
        else (NO_EVALUABLE, f"falta anotar la lectura de {', '.join(sin_dato)}") if sin_dato or not mayores
        else (CUMPLE, "todas leyeron"))

    abiertos = [h for h in hallazgos if h["gravedad"] == "bloqueante" and h["estado"] != "corregido"]
    criterios["C5 Ningún hallazgo bloqueante abierto"] = (
        (NO_CUMPLE, f"{len(abiertos)} abierto(s): {', '.join(h['id'] or h['descripcion'][:40] for h in abiertos)}") if abiertos
        else (CUMPLE, "sin bloqueantes abiertos") if hallazgos else (NO_EVALUABLE, "aún no hay hallazgos registrados"))

    return {"personas_mayores": n, "kinesiologos": len(_por_persona(resultados, "kinesiologo")), "criterios": criterios,
            "hallazgos": Counter((h["gravedad"], h["estado"]) for h in hallazgos), "matriz": mayores,
            "supuesto_s1": criterios["C2 Autonomía (S1: 1, 3 y 8 sin ayuda)"][0]}


def tabla(resultados, rol, tareas):
    """Tarea × persona con S (sola), A (con ayuda) o X (no logró); vacío = sin dato."""
    personas = _por_persona(resultados, rol)
    letra = {"sola": "S", "con_ayuda": "A", "no_logro": "X"}
    cab = "| Tarea | " + " | ".join(sorted(personas)) + " |"
    lineas = [cab, "|---|" + "---|" * len(personas)]
    for t in tareas:
        lineas.append(f"| {t} | " + " | ".join(letra.get(personas[p].get(t), "") for p in sorted(personas)) + " |")
    return "\n".join(lineas)


def informe(resultados, hallazgos):
    ev = evaluar(resultados, hallazgos)
    salida = [f"Personas mayores con datos: {ev['personas_mayores']} · kinesiólogos: {ev['kinesiologos']}", ""]
    salida += [f"- **{nombre}**: {estado} — {detalle}" for nombre, (estado, detalle) in ev["criterios"].items()]
    salida += ["", f"**Supuesto S1 (la pantalla accesible basta para usarla sola):** {ev['supuesto_s1']}",
               "**Supuesto S2 (el refuerzo positivo sostiene la adherencia):** No evaluable con una sesión; ver «Piloto de adherencia» "
               "del protocolo.", ""]
    if ev["matriz"]:
        salida += ["Personas mayores (S = sola, A = con ayuda, X = no logró):", tabla(resultados, "persona_mayor", (*TAREAS_MAYOR, "L")), ""]
    if ev["kinesiologos"]:
        salida += ["Kinesiólogos:", tabla(resultados, "kinesiologo", tuple(f"K{i}" for i in range(1, 9))), ""]
    if hallazgos:
        salida.append("Hallazgos: " + ", ".join(f"{g} {e}: {c}" for (g, e), c in sorted(ev["hallazgos"].items())))
    return "\n".join(salida)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--carpeta", default=str(RAIZ / "docs" / "pruebas_usuarios"))
    args = ap.parse_args(argv)
    carpeta = Path(args.carpeta)
    try:
        resultados = leer_csv(carpeta / "resultados.csv", ("participante", "rol", "tarea", "resultado"))
        hallazgos = leer_csv(carpeta / "hallazgos.csv", ("id", "descripcion", "gravedad", "estado"))
        print(informe(resultados, hallazgos))
    except (ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
