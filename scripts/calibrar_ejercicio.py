"""Ayuda para calibrar un ejercicio de Otago con grabaciones de personas (ver docs/calibracion_otago.md).

Reproduce cada video con el motor igual que la app (cuadros a 640 px de ancho, tiempos derivados del video para que el resultado se repita),
y informa: las repeticiones contadas contra las que anotó una persona a mano, cuándo se armó la sesión, el recorrido de cada repetición,
la distribución del valor del ejercicio y los umbrales sugeridos. **La sugerencia la revisa una persona: no se aplica a ciegas.**

    python scripts/calibrar_ejercicio.py video.mp4 --tipo knee_bend --esperadas 10
    python scripts/calibrar_ejercicio.py p1.mp4 p2.mp4 p3.mp4 --tipo heel_raise --esperadas 10 10 10 --csv salida.csv
    python scripts/calibrar_ejercicio.py --tabla                 # tabla de parámetros vigentes

La cuenta va en la unidad del ejercicio (repeticiones, segundos en la postura, pasos, vueltas o minutos caminando): ``--esperadas``
se anota en esa misma unidad. Si la sesión nunca se arma (el umbral de reposo no calza con la persona), la distribución
se muestra con todos los cuadros en que se vio a la persona (y se avisa), para corregir a mano el umbral de reposo; en ese caso
no se sugieren umbrales.

Sale con 0 si el conteo del motor coincide con el anotado en todos los videos (o si no se anotó ninguno), y con 1 si alguno no coincide.
"""

import argparse
import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import vision_perfiles as VP  # noqa: E402

ANCHO_PRODUCCION = 640


def analizar(tipo, cuadros, esperadas=None):
    """Resume una corrida. ``cuadros`` es una lista de dicts, uno por cuadro, con las claves ``valor`` (el ángulo principal o None),
    ``estado`` (estado de la sesión), ``cuenta`` (repeticiones acumuladas) y ``rango`` (recorrido de la última repetición cerrada).

    Es una función pura (no abre videos ni usa el motor) para poder probarla."""
    armados = [c for c in cuadros if c["estado"] == "contando" and c["valor"] is not None]
    valores = [c["valor"] for c in armados]
    perfil = VP.PERFILES.get(tipo)
    sin_armar = not valores
    if sin_armar and perfil is not None:      # nunca se armó: se mira todo lo que se vio, para poder corregir el umbral de reposo
        valores = [c["valor"] for c in cuadros if c["valor"] is not None]
    if perfil is not None and perfil.con_signo:
        valores = [abs(v) for v in valores]   # el valor oscila alrededor de cero: interesa su tamaño
    resultado = {"tipo": tipo, "cuadros": len(cuadros), "cuadros_armados": len(armados),
                 "unidad": perfil.cuenta if perfil else "repeticiones", "unidad_valor": perfil.unidad if perfil else "°",
                 "con_todos_los_cuadros": bool(sin_armar and valores),
                 "cuadro_de_armado": next((i for i, c in enumerate(cuadros) if c["estado"] == "contando"), None),
                 "contadas": cuadros[-1]["cuenta"] if cuadros else 0, "esperadas": esperadas, "rangos": [], "distribucion": None,
                 "sugerencia": None, "coincide": None}
    previa = 0
    for c in cuadros:
        if c["cuenta"] != previa:
            resultado["rangos"].append(round(c["rango"], 1) if c["rango"] is not None else None)
            previa = c["cuenta"]
    if esperadas is not None:
        resultado["coincide"] = resultado["contadas"] == esperadas
    if valores:
        resultado["distribucion"] = {"min": round(min(valores), 1), "p10": round(VP.percentil(valores, 10), 1),
                                     "p50": round(VP.percentil(valores, 50), 1), "p90": round(VP.percentil(valores, 90), 1),
                                     "max": round(max(valores), 1)}
        if tipo in VP.PERFILES and not sin_armar:      # sin sesión armada no se sugiere nada: no se sabe qué cuadros son del ejercicio
            rangos = [r for r in resultado["rangos"] if r]      # los modos sin recorrido (segundos, pasos) informan 0
            resultado["sugerencia"] = VP.sugerir_umbrales(VP.PERFILES[tipo], valores, rangos)
    return resultado


def reproducir(ruta, tipo):
    """Lista de cuadros (ver ``analizar``) de un video, procesado como en la app."""
    import cv2 as cv

    from app import functions as F
    clave = F._ANGULO_PRINCIPAL_KEY.get(tipo)
    cap = cv.VideoCapture(str(ruta))
    if not cap.isOpened():
        raise SystemExit(f"No se pudo abrir el video: {ruta}")
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0
    sesion = F.EjercicioSession(tipo, usar_filtro=True)
    cuadros = []
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[1] > ANCHO_PRODUCCION:
                frame = cv.resize(frame, (ANCHO_PRODUCCION, round(frame.shape[0] * ANCHO_PRODUCCION / frame.shape[1])))
            _, info = sesion.procesar(frame, timestamp_ms=int(len(cuadros) * 1000 / fps))
            cuadros.append({"valor": info.get(clave), "estado": sesion.estado_sesion, "cuenta": sesion.estado["count"],
                            "rango": info.get("rango_movimiento")})
    finally:
        cap.release()
        sesion.cerrar()
    return cuadros


def imprimir(ruta, r):
    print(f"\n== {ruta}  ({r['tipo']})")
    print(f"   cuadros: {r['cuadros']}  armados: {r['cuadros_armados']}  sesión armada en el cuadro: {r['cuadro_de_armado']}")
    estado = {True: "COINCIDE", False: "NO COINCIDE", None: "(sin conteo anotado)"}[r["coincide"]]
    print(f"   {r.get('unidad', 'repeticiones')} contadas: {r['contadas']}   anotadas a mano: {r['esperadas']}   → {estado}")
    if any(x for x in r["rangos"] if x):
        print(f"   recorrido de cada repetición ({r.get('unidad_valor', '°')}): {r['rangos']}")
    if r["distribucion"]:
        d = r["distribucion"]
        donde = " (TODOS los cuadros con la persona a la vista: la sesión no se armó)" if r.get("con_todos_los_cuadros") else ""
        print(f"   valor del ejercicio en {r.get('unidad_valor', '°')}{donde}: mín {d['min']}  p10 {d['p10']}  mediana {d['p50']}  "
              f"p90 {d['p90']}  máx {d['max']}")
    if r["sugerencia"]:
        print(f"   sugerencia (a revisar por una persona): {r['sugerencia']}")
    if r["cuadro_de_armado"] is None:
        print("   ATENCIÓN: la sesión nunca se armó. ¿Se ve la persona de cuerpo entero y parte de la postura de reposo del ejercicio?")


def principal(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("videos", nargs="*", help="uno o más videos del mismo ejercicio")
    ap.add_argument("--tipo", help="clave del ejercicio (tipo_evaluacion), p. ej. knee_bend")
    ap.add_argument("--esperadas", type=int, nargs="*",
                    help="lo contado a mano, uno por video, en la unidad del ejercicio (repeticiones, segundos, pasos, vueltas, minutos)")
    ap.add_argument("--csv", help="deja el valor de cada cuadro en este archivo (para graficarlo)")
    ap.add_argument("--tabla", action="store_true", help="imprime la tabla de parámetros vigentes y termina")
    args = ap.parse_args(argv)

    if args.tabla:
        print(VP.tabla_markdown())
        return 0
    if not args.videos or not args.tipo:
        ap.error("falta al menos un video y --tipo (o usa --tabla)")
    from app import functions as F
    if args.tipo not in F.EJERCICIOS_VALIDOS or args.tipo == "dibujar_articulaciones":
        ap.error(f"--tipo debe ser uno de: {', '.join(t for t in F.EJERCICIOS_VALIDOS if t != 'dibujar_articulaciones')}")
    if args.esperadas and len(args.esperadas) != len(args.videos):
        ap.error("--esperadas debe tener un valor por video")

    todos, resultados = [], []
    for i, ruta in enumerate(args.videos):
        cuadros = reproducir(ruta, args.tipo)
        r = analizar(args.tipo, cuadros, args.esperadas[i] if args.esperadas else None)
        resultados.append(r)
        imprimir(ruta, r)
        todos += [{**c, "video": Path(ruta).name, "cuadro": n} for n, c in enumerate(cuadros)]

    if len(args.videos) > 1 and args.tipo in VP.PERFILES:
        # Sugerencia sobre el conjunto: los valores de todos los cuadros armados y los recorridos de todas las repeticiones.
        valores = [c["valor"] for c in todos if c["estado"] == "contando" and c["valor"] is not None]
        rangos = [x for r in resultados for x in r["rangos"] if x]
        if valores:
            print("\n== Todos los videos juntos")
            print(f"   sugerencia sobre el conjunto (a revisar por una persona): {VP.sugerir_umbrales(VP.PERFILES[args.tipo], valores, rangos)}")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["video", "cuadro", "estado", "valor", "cuenta", "rango"])
            w.writeheader()
            w.writerows(todos)
        print(f"\nCSV: {args.csv}")
    return 0 if all(r["coincide"] in (True, None) for r in resultados) else 1


if __name__ == "__main__":
    sys.exit(principal())
