"""Validación de las alertas de calidad con repeticiones deliberadamente mal hechas (HU-33).

Reproduce cada video del manifiesto con el motor, igual que la aplicación (cuadros a 640 px, tiempos del video para que el
resultado sea repetible, sesión armada), cuenta los **episodios** de cada alerta con el mismo resumen que guarda el sistema
(``ResumenSesion``) y compara con lo que el manifiesto espera. No modifica el motor ni sus umbrales.

Uso:
    venv/bin/python -m scripts.validar_alertas                      # manifiesto por defecto
    venv/bin/python -m scripts.validar_alertas --manifiesto otro.json --md docs/validacion_alertas_resultados.md

Formato del manifiesto (``app/static/videos/validacion/validacion.json``): ver docs/validacion_alertas.md.
Código de salida: 0 si todo se cumple, 1 si alguna expectativa falla, 2 si faltan videos.
"""
import argparse
import json
import os
import sys

import cv2 as cv

from app import functions as F
from app.services.resumen_sesion import ResumenSesion

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEOS = os.path.join(RAIZ, "app", "static", "videos")
MANIFIESTO = os.path.join(VIDEOS, "validacion", "validacion.json")
ANCHO_PRODUCCION = 640
CAMPOS = ("repeticiones", "repeticiones_incompletas", "movimientos_bruscos", "alertas_asimetria")


def reproducir(ruta, tipo):
    """``{repeticiones, repeticiones_incompletas, movimientos_bruscos, alertas_asimetria, errores_forma, asimetria_maxima, cuadros}``."""
    cap = cv.VideoCapture(ruta)
    if not cap.isOpened():
        raise FileNotFoundError(ruta)
    fps = cap.get(cv.CAP_PROP_FPS) or 30.0
    sesion = F.EjercicioSession(tipo, usar_filtro=True)
    resumen = ResumenSesion(tipo)
    n = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[1] > ANCHO_PRODUCCION:
                escala = ANCHO_PRODUCCION / frame.shape[1]
                frame = cv.resize(frame, (ANCHO_PRODUCCION, round(frame.shape[0] * escala)))
            _, info = sesion.procesar(frame, timestamp_ms=int(n * 1000 / fps))
            resumen.registrar(info)
            n += 1
    finally:
        cap.release()
        sesion.cerrar()
    return {"repeticiones": resumen.repeticiones, "repeticiones_incompletas": resumen.repeticiones_incompletas,
            "movimientos_bruscos": resumen.movimientos_bruscos, "alertas_asimetria": resumen.alertas_asimetria,
            "errores_forma": dict(resumen.errores_forma), "asimetria_maxima": resumen.asimetria_maxima, "cuadros": n}


def evaluar(observado, esperado):
    """Lista de incumplimientos (vacía si todo se cumple). ``esperado``: ``{campo: {"min": n, "max": n}}``."""
    fallas = []
    for campo, limites in (esperado or {}).items():
        valor = observado.get(campo)
        if isinstance(valor, dict):
            valor = sum(valor.values())
        if valor is None:
            fallas.append(f"{campo}: no se observó")
            continue
        if "min" in limites and valor < limites["min"]:
            fallas.append(f"{campo}: {valor} < {limites['min']} (la alerta no disparó cuando correspondía)")
        if "max" in limites and valor > limites["max"]:
            fallas.append(f"{campo}: {valor} > {limites['max']} (la alerta disparó sin corresponder)")
    return fallas


def validar(manifiesto, carpeta=VIDEOS):
    """``[{video, ejercicio, descripcion, observado, fallas}]`` y la lista de videos que faltan."""
    resultados, faltan = [], []
    for v in manifiesto["videos"]:
        ruta = os.path.join(carpeta, v["archivo"])
        if not os.path.isfile(ruta):
            faltan.append(v["archivo"])
            continue
        observado = reproducir(ruta, v["ejercicio"])
        resultados.append({"video": v["archivo"], "ejercicio": v["ejercicio"], "descripcion": v.get("descripcion", ""),
                           "esperado": v.get("esperado", {}), "observado": observado, "fallas": evaluar(observado, v.get("esperado"))})
    return resultados, faltan


def tabla_md(resultados):
    filas = ["| Video | Ejercicio | Repeticiones | Incompletas | Bruscos | Asimetrías | Errores de forma | Resultado |", "|---|---|---|---|---|---|---|---|"]
    for r in resultados:
        o = r["observado"]
        forma = ", ".join(f"{k}: {v}" for k, v in o["errores_forma"].items()) or "—"
        filas.append(f"| `{r['video']}` | {r['ejercicio']} | {o['repeticiones']} | {o['repeticiones_incompletas']} | {o['movimientos_bruscos']} "
                     f"| {o['alertas_asimetria']} | {forma} | {'✅' if not r['fallas'] else '❌ ' + '; '.join(r['fallas'])} |")
    return "\n".join(filas)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--manifiesto", default=MANIFIESTO)
    p.add_argument("--md", help="escribe la tabla de resultados en este archivo Markdown")
    args = p.parse_args(argv)
    with open(args.manifiesto, encoding="utf-8") as f:
        manifiesto = json.load(f)
    resultados, faltan = validar(manifiesto)
    for r in resultados:
        print(f"{'OK   ' if not r['fallas'] else 'FALLA'} {r['video']} ({r['ejercicio']}): {r['observado']}")
        for falla in r["fallas"]:
            print(f"       - {falla}")
    for archivo in faltan:
        print(f"FALTA {archivo}")
    if args.md and resultados:
        with open(args.md, "w", encoding="utf-8") as f:
            f.write(tabla_md(resultados) + "\n")
    if faltan:
        return 2
    return 1 if any(r["fallas"] for r in resultados) else 0


if __name__ == "__main__":
    sys.exit(main())
