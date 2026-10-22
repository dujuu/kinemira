"""
Calibración de L2 (calidad de repetición) y L3 (asimetría) con datos reales
del propio repo — cierre del bloque de pruebas final (ver
docs/ablacion/resultados.md para L1, este script complementa con L2/L3).

No hay video con reps deliberadamente defectuosas (grabarlo queda para el
próximo curso, ver docs/trabajo_futuro.md). En su lugar, se reutilizan los
CSV ya generados por `scripts/ablacion_filtro.py` (con filtro ON, que es el
modo real de la app) para segmentar por repetición (transición de `count`) y
medir, POR REPETICIÓN REAL: rango de movimiento, velocidad angular máxima y
asimetría máxima — y comparar contra los umbrales heurísticos de L2/L3.

Objetivo: confirmar con datos reales que los umbrales no generan falsas
alarmas en reps buenas (o, si generan alguna, explicar por qué y dejarlo
documentado en vez de ignorarlo).

Uso:
    venv/bin/python -m scripts.analizar_l2_l3
"""
import csv

UMBRALES = {
    "squat": {"rango_min": 30.0, "vel_max": 300.0, "asim_max": 15.0},
    "pushup": {"rango_min": 40.0, "vel_max": 300.0, "asim_max": 15.0},
}

VIDEOS = [
    ("docs/ablacion/squat2_con_filtro.csv", "squat"),
    ("docs/ablacion/push1_con_filtro.csv", "pushup"),
]


def segmentar_por_rep(path):
    reps = []
    prev_count = 0
    min_ang, max_ang, vel_max, asim_max = 999.0, -999.0, 0.0, 0.0
    for fila in csv.DictReader(open(path)):
        if fila["angulo"] in ("", "None"):
            continue
        ang = float(fila["angulo"])
        vel = float(fila["velocidad_angular"] or 0)
        asim = float(fila["asimetria"] or 0)
        count = int(fila["count"])
        min_ang, max_ang = min(min_ang, ang), max(max_ang, ang)
        vel_max = max(vel_max, vel)
        asim_max = max(asim_max, asim)
        if count > prev_count:
            reps.append({
                "rep": count, "rango": round(max_ang - min_ang, 1),
                "vel_max": round(vel_max, 1), "asim_max": round(asim_max, 1),
            })
            prev_count = count
            min_ang, max_ang, vel_max, asim_max = 999.0, -999.0, 0.0, 0.0
    return reps


def main():
    for path, tipo in VIDEOS:
        u = UMBRALES[tipo]
        print(f"\n=== {path} ({tipo}) — umbrales: rango>={u['rango_min']}°, "
              f"vel<={u['vel_max']}°/s, asim<={u['asim_max']}° ===")
        for r in segmentar_por_rep(path):
            alertas = []
            if r["rango"] < u["rango_min"]:
                alertas.append("RANGO INCOMPLETO")
            if r["vel_max"] > u["vel_max"]:
                alertas.append("MOVIMIENTO BRUSCO")
            if r["asim_max"] > u["asim_max"]:
                alertas.append("ASIMETRÍA")
            estado = ", ".join(alertas) if alertas else "OK"
            print(f"  rep {r['rep']}: rango={r['rango']}° "
                  f"vel_max={r['vel_max']}°/s asim_max={r['asim_max']}° "
                  f"-> {estado}")


if __name__ == "__main__":
    main()
