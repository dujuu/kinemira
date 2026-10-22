"""Resume las mediciones de docs/caudal/*.json (HT-27): peso del cuadro, fps efectivos y caudal.

Uso: python scripts/analizar_caudal.py [carpeta]
Descarta el primer segundo (arranque) de cada medición.
"""

import glob
import json
import os
import statistics
import sys

CARPETA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "docs", "caudal")
ORDEN = ["libre", "fibra_100mbps", "cable_20mbps", "adsl_3mbps", "rural_1mbps"]


def resumir(datos):
    m = [x for x in datos["muestras"] if x["t_ms"] - datos["muestras"][0]["t_ms"] >= 1000]
    if len(m) < 3:
        return None
    ventana = (m[-1]["t_ms"] - m[0]["t_ms"]) / 1000
    ciclos = sorted(x["ciclo_ms"] for x in m)
    return {
        "cuadros": len(m),
        "fps": (len(m) - 1) / ventana,
        "kb_cuadro": statistics.mean(x["bytes_subida"] for x in m) / 1024,
        "subida_kbit_s": sum(x["bytes_subida"] for x in m[1:]) * 8 / 1000 / ventana,
        "bajada_kbit_s": sum(x["bytes_bajada"] for x in m[1:]) * 8 / 1000 / ventana,
        "ciclo_p50": statistics.median(ciclos),
        "ciclo_p95": ciclos[int(len(ciclos) * 0.95) - 1],
        "captura_ms": statistics.mean(x["captura_ms"] for x in m),
        "backend_ms": statistics.mean(x["backend_ms"] for x in m if x["backend_ms"] is not None),
        "resolucion": m[0].get("camara"),
    }


def main():
    por_perfil = {}
    for ruta in glob.glob(os.path.join(CARPETA, "*.json")):
        datos = json.load(open(ruta))
        por_perfil[datos["perfil"]] = (datos, resumir(datos))
    print(f"{'perfil':<15}{'subida lim.':>12}{'lat.':>6}{'fps':>7}{'KB/cuadro':>11}{'sube kbit/s':>13}"
          f"{'baja kbit/s':>13}{'ciclo p50':>11}{'p95':>7}{'captura':>9}{'backend':>9}")
    for nombre in sorted(por_perfil, key=lambda n: ORDEN.index(n) if n in ORDEN else 99):
        datos, r = por_perfil[nombre]
        if r is None:
            print(f"{nombre:<15} sin muestras suficientes")
            continue
        lim = f"{datos['subida_kb_s'] * 8:.0f} kbit/s" if datos["subida_kb_s"] else "—"
        print(f"{nombre:<15}{lim:>12}{datos['latencia_ms'] * 2:>5}ms{r['fps']:>7.1f}{r['kb_cuadro']:>11.1f}"
              f"{r['subida_kbit_s']:>13.0f}{r['bajada_kbit_s']:>13.0f}{r['ciclo_p50']:>10.0f}ms{r['ciclo_p95']:>6.0f}ms"
              f"{r['captura_ms']:>8.1f}ms{r['backend_ms']:>8.1f}ms")
    r = next((r for _, r in por_perfil.values() if r), None)
    if r:
        print(f"\nCámara: {r['resolucion']}. 'ciclo' = captura + subida + backend + bajada de un cuadro "
              "(el envío es parar-y-esperar: el siguiente cuadro sale al llegar la respuesta).")


if __name__ == "__main__":
    main()
