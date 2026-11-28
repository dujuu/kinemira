"""Páginas con Vue: el servidor entrega los datos de la pantalla y el navegador la dibuja.

Cada ruta llama ``pagina("NombreDelComponente", "Título", **datos)``. Lo que se envía es EXACTAMENTE lo que se pasa en
``datos`` (más lo global: marca, navegación, quién es el usuario, avisos y el token CSRF), así que cada ruta decide qué
campos salen al navegador: nunca se vuelca una fila completa de la base. Los datos viajan en un bloque
``<script type="application/json">``, que la política de seguridad (CSP) no ejecuta, y el componente (``front/src/paginas``)
los dibuja. Ver docs/decisiones_arquitectura.md (decisión 6).
"""

import json
import re
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from flask import current_app, get_flashed_messages, render_template, request
from jinja2.utils import htmlsafe_json_dumps
from flask_login import current_user
from flask_wtf.csrf import generate_csrf

# Scripts clásicos (sin compilar) que cargan antes del módulo de Vue en las pantallas con cámara: transporte, grabador del video,
# guía, voz y recorrido.
SCRIPTS_CAMARA = ["js/socket.io.min.js", "js/nucleo/adaptacion.js", "js/nucleo/transporte.js", "js/nucleo/grabador.js", "js/nucleo/voz.js",
                  "js/guia/interprete.js", "js/guia/encuadre.js", "js/guia/lectura.js", "js/guia/guia.js"]
SCRIPTS_RECORRIDO = SCRIPTS_CAMARA + ["js/capsula/maquina.js", "js/capsula/ejecutor.js"]
_PARAMETRO = re.compile(r"<(?:[^:>]+:)?(\w+)>")


def _a_json(valor):
    """Valores que ``jsonify`` no conoce (fechas, decimales, dataclasses...) y que sí aparecen en los datos de una pantalla."""
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, (Decimal, UUID)):
        return str(valor)
    if is_dataclass(valor) and not isinstance(valor, type):
        return asdict(valor)
    if isinstance(valor, (set, frozenset, tuple)):
        return list(valor)
    raise TypeError(f"{type(valor).__name__} no se puede enviar a la pantalla: pásalo como dict o lista")


def mapa_de_rutas(aplicacion=None):
    """``{endpoint: [{"patron": "/usuarios/{id_usuario}/editar", "args": ["id_usuario"]}]}`` para armar URLs en el navegador."""
    aplicacion = aplicacion or current_app
    cache = aplicacion.extensions.setdefault("mapa_de_rutas", {})
    if not cache:
        for regla in aplicacion.url_map.iter_rules():
            if regla.endpoint == "static":
                continue
            patron = _PARAMETRO.sub(lambda m: "{" + m.group(1) + "}", regla.rule)
            cache.setdefault(regla.endpoint, []).append({"patron": patron, "args": sorted(regla.arguments)})
    # Solo las rutas que el rol del usuario puede usar: la pantalla de un kinesiólogo no recibe las del administrador.
    rol = (_usuario() or {}).get("rol")
    visibles = {}
    for endpoint, reglas in cache.items():
        permitidos = getattr(aplicacion.view_functions.get(endpoint), "roles_permitidos", None)
        if permitidos is None or rol in permitidos:
            visibles[endpoint] = reglas
    return visibles


def _usuario():
    # Las páginas de error usan esto: no pueden fallar aunque la base de datos esté caída.
    try:
        if not getattr(current_user, "is_authenticated", False):
            return None
        return {"nombre": getattr(current_user, "nombre_completo", None) or getattr(current_user, "username", ""),
                "rol": getattr(current_user, "rol", None)}
    except Exception:
        return None


def _avisos():
    try:
        return [{"categoria": c, "texto": t} for c, t in get_flashed_messages(with_categories=True)]
    except Exception:
        return []


def videos_de_ayuda():
    """Videos de referencia de la pantalla de evaluación, por tipo de movimiento (los demás aún no tienen uno propio grabado)."""
    from flask import url_for
    return {"squat": url_for("static", filename="videos/squat2.mp4"), "pushup": url_for("static", filename="videos/push1.mp4"),
            "dibujar_articulaciones": url_for("static", filename="videos/abs3.mp4")}


def pagina(componente, titulo, *, layout="app", css=(), scripts=(), **datos):
    """Respuesta HTML de una pantalla Vue.

    layout: ``app`` (barra de navegación y pie), ``simple`` (sin barra: acceso y errores) o ``paciente`` (pantalla de la persona mayor).
    css / scripts: archivos de ``static/`` que esa pantalla necesita además de los comunes (scripts clásicos que cargan antes del módulo).
    """
    from app.context import construir_nav_items, marca_actual  # evita el import circular
    paquete = {
        "componente": componente, "layout": layout, "titulo": titulo, "props": datos,
        "global": {"usuario": _usuario(), "nav": construir_nav_items(), "brand": marca_actual(current_app), "csrf": generate_csrf(),
                   "avisos": _avisos(), "rutas": mapa_de_rutas(), "ruta_actual": request.endpoint, "anio": date.today().year},
    }
    return render_template(
        "layouts/pagina.html", titulo=titulo, layout=layout, css=list(css), scripts=list(scripts), componente=componente,
        paquete=htmlsafe_json_dumps(paquete, dumps=lambda o, **kw: json.dumps(o, default=_a_json, ensure_ascii=False, **kw)),
    )
