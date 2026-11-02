"""Dibuja las pantallas Vue en las pruebas del servidor.

Las pantallas las dibuja el navegador, así que la respuesta de Flask trae solo el cascarón y un bloque de datos
(``<script type="application/json" id="datos-pagina">``). Para que las pruebas del servidor sigan comprobando lo que ve la persona,
este módulo manda esos datos a un proceso de Node (``front/ssr-servidor.mjs``) que dibuja la MISMA pantalla con el MISMO layout
(``front/src/ssr.js``) y devuelve el HTML; el cliente de pruebas lo pone en el cuerpo de la respuesta.

Requiere Node y ``cd front && npm ci``; la compilación para Node (``npm run build:ssr``) se hace sola si falta o está desactualizada.
"""

import atexit
import itertools
import json
import os
import re
import subprocess

from flask.testing import FlaskClient

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONT = os.path.join(RAIZ, "front")
SALIDA = os.path.join(FRONT, "dist-ssr", "ssr.js")

_DATOS = re.compile(r'<script type="application/json" id="datos-pagina">(.*?)</script>', re.S)
_APP = re.compile(r'(<div id="app"[^>]*>)(.*?)(</div>\s*<script type="application/json" id="datos-pagina">)', re.S)
_ids = itertools.count(1)
_proceso = None


def _fuentes_mas_nuevas():
    if not os.path.exists(SALIDA):
        return True
    hora = os.path.getmtime(SALIDA)
    for carpeta, _, archivos in os.walk(os.path.join(FRONT, "src")):
        if any(os.path.getmtime(os.path.join(carpeta, a)) > hora for a in archivos):
            return True
    return False


def _compilar():
    if not os.path.isdir(os.path.join(FRONT, "node_modules")):
        raise RuntimeError("Faltan las dependencias del front: ejecuta `cd front && npm ci`.")
    resultado = subprocess.run(["npm", "run", "build:ssr"], cwd=FRONT, capture_output=True, text=True)
    if resultado.returncode:
        raise RuntimeError("No compiló el front para las pruebas:\n" + resultado.stdout + resultado.stderr)


def _arrancar():
    global _proceso
    if _proceso is None or _proceso.poll() is not None:
        if _fuentes_mas_nuevas():
            _compilar()
        _proceso = subprocess.Popen(["node", "ssr-servidor.mjs"], cwd=FRONT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        atexit.register(lambda: _proceso and _proceso.kill())
    return _proceso


def dibujar(datos):
    """HTML que dibuja el navegador para los datos de una pantalla (el dict que entrega app/pagina.py)."""
    proceso = _arrancar()
    ident = next(_ids)
    proceso.stdin.write(json.dumps({"id": ident, "datos": datos}) + "\n")
    proceso.stdin.flush()
    respuesta = json.loads(proceso.stdout.readline())
    if "error" in respuesta:
        raise RuntimeError(f"La pantalla {datos.get('componente')} no se pudo dibujar:\n{respuesta['error']}")
    return respuesta["html"]


def con_pantalla_dibujada(html):
    """El HTML de una respuesta de Flask con el contenido de #app ya dibujado (sin cambios si no es una pantalla Vue)."""
    m = _DATOS.search(html)
    if not m:
        return html
    contenido = dibujar(json.loads(m.group(1)))
    return _APP.sub(lambda g: g.group(1) + contenido + g.group(3), html, count=1)


class ClienteConPantallas(FlaskClient):
    """Cliente de pruebas cuyas respuestas HTML ya traen la pantalla Vue dibujada, para leerlas como antes."""

    def open(self, *args, **kwargs):
        respuesta = super().open(*args, **kwargs)
        if (respuesta.mimetype == "text/html" and b'id="datos-pagina"' in respuesta.get_data()
                and not getattr(respuesta, "_dibujada", False)):
            respuesta.set_data(con_pantalla_dibujada(respuesta.get_data(as_text=True)))
            respuesta._dibujada = True
        return respuesta
