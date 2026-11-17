"""Frases de la guia (voz, correcciones, refuerzo, logros, resumen): una sola fuente para el servidor y el navegador.

Viven en ``app/static/datos/frases_guia.json``. Estan pendientes de validar con el kinesiologo (ver ``_nota`` del archivo)."""

import json
import os
from functools import lru_cache

RUTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "datos", "frases_guia.json")


@lru_cache(maxsize=1)
def cargar():
    with open(RUTA, encoding="utf-8") as archivo:
        return json.load(archivo)


def para_el_navegador():
    """Lo que usa guia.js: sin la nota interna ni las frases que solo usa el servidor."""
    f = cargar()
    return {k: f[k] for k in ("correcciones", "direccion", "refuerzo", "encuadre", "lectura")}
