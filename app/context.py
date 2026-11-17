"""Contexto global de plantillas: marca, navegación por rol y helpers de UI.

Punto único de configuración de la marca (spec UX 0.3): ninguna plantilla
escribe el nombre ni el logo de la institución; todo sale de ``brand``.
Para cambiar de marca basta editar ``BRAND_DEFAULT`` o definir
``app.config["BRAND"]`` (dict que se fusiona sobre el valor por defecto).

Este módulo NO importa ``app`` (evita imports circulares): ``app/__init__.py``
lo importa y llama ``register_context(app)``.
"""

import logging
import zlib

from flask import request, url_for
from flask_login import current_user
from werkzeug.routing import BuildError

from app.utils import formato

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Marca (fuente única). Rutas de imagen relativas a app/static/.
# El cliente es Hogar de Cristo (Programa Más Adultos Mayores Autovalentes).
# Sin logo la interfaz muestra el nombre como texto; cuando el cliente entregue
# su logo basta con fijar "logo" (y "favicon") aqui o en app.config["BRAND"].
# --------------------------------------------------------------------------
BRAND_DEFAULT = {
    "nombre": "Kinemira",
    "logo": None,
    "favicon": None,
    "sitio_url": "https://www.hogardecristo.cl/",
    # Pie opcional: si es None/vacío no se renderiza.
    "pie": {
        "titulo": "Hogar de Cristo · Programa Más Adultos Mayores Autovalentes",
        "logo": None,
        "enlaces": [],
    },
}

# --------------------------------------------------------------------------
# Navegación por rol (spec UX 2.1 y 9.1). Un solo mapa de configuración.
#
# destino: endpoint al que apunta el ítem.
# activo_en: blueprints cuyas rutas marcan el ítem como activo.
# --------------------------------------------------------------------------
NAV_ITEMS = {
    "Kinesiologo": [
        {"etiqueta": "Inicio", "icono": "fa-solid fa-house",
         "destino": "kine.inicio", "activo_en": ("kine",)},
        {"etiqueta": "Pacientes", "icono": "fa-solid fa-users",
         "destino": "pacientes.listar", "activo_en": ("pacientes", "sesiones", "rutinas")},
        {"etiqueta": "Panel", "titulo": "Panel de pacientes: a quién mirar primero",
         "icono": "fa-solid fa-chart-column", "destino": "panel.resumen", "activo_en": ("panel",)},
        {"etiqueta": "Cápsulas", "titulo": "Cápsulas de entrenamiento",
         "icono": "fa-solid fa-capsules", "destino": "capsulas.listar", "activo_en": ("capsulas",)},
        {"etiqueta": "Tiempo real", "titulo": "Retroalimentación en tiempo real",
         "icono": "fa-solid fa-video", "destino": "vision.camara", "activo_en": ("vision",)},
    ],
    "Administrador": [
        {"etiqueta": "Inicio", "icono": "fa-solid fa-house",
         "destino": "admin.inicio", "activo_en": ("admin",)},
        {"etiqueta": "Usuarios", "icono": "fa-solid fa-user-gear",
         "destino": "usuarios.listar", "activo_en": ("usuarios",)},
        {"etiqueta": "Ejercicios", "icono": "fa-solid fa-dumbbell",
         "destino": "ejercicios.listar", "activo_en": ("ejercicios",)},
        {"etiqueta": "Auditoría", "icono": "fa-solid fa-clipboard-list",
         "destino": "auditoria.listar", "activo_en": ("auditoria",)},
    ],
}


def safe_url(endpoint, **values):
    """url_for que devuelve '#' si el endpoint (o sus parámetros) no existe.

    Permite que componentes enlacen a rutas que se crean en fases
    posteriores (/perfil, /usuarios) sin producir BuildError.
    """
    try:
        return url_for(endpoint, **values)
    except BuildError:
        return "#"


def iniciales(nombre):
    """Hasta 2 iniciales en mayúscula: 'Juan Meneses' -> 'JM'."""
    partes = str(nombre or "").split()
    if not partes:
        return "?"
    return "".join(p[0] for p in partes[:2]).upper()


def tono_avatar(nombre):
    """Tono estable 1-4 derivado del nombre (crc32, no el hash() aleatorio)."""
    base = str(nombre or "").strip().lower().encode("utf-8")
    return zlib.crc32(base) % 4 + 1


def _es_activo(item, endpoint):
    return bool(endpoint) and endpoint.split(".", 1)[0] in item["activo_en"]


def construir_nav_items():
    """Ítems de navegación del usuario en sesión (lista vacía si no hay)."""
    try:
        return _construir_nav_items()
    except Exception:
        log.exception("No se pudo construir la navegacion")
        return []


def _construir_nav_items():
    if not getattr(current_user, "is_authenticated", False):
        return []
    items = []
    for item in NAV_ITEMS.get(getattr(current_user, "rol", None), []):
        items.append({
            "etiqueta": item["etiqueta"],
            "titulo": item.get("titulo", item["etiqueta"]),
            "icono": item["icono"],
            "url": url_for(item["destino"]),
            "activo": _es_activo(item, request.endpoint),
        })
    return items


def marca_actual(app):
    """La marca vigente: la de fábrica con lo que ``app.config["BRAND"]`` le sobrescriba."""
    return {**BRAND_DEFAULT, **app.config.get("BRAND", {})}


def register_context(app):
    """Registra context processor, globals y filtros de Jinja."""

    @app.context_processor
    def inject_ui_context():
        return {"brand": marca_actual(app), "nav_items": construir_nav_items()}

    # Visibles también dentro de macros importados sin "with context".
    app.jinja_env.globals["safe_url"] = safe_url
    app.jinja_env.filters["iniciales"] = iniciales
    app.jinja_env.filters["tono_avatar"] = tono_avatar
    app.jinja_env.filters.update(formato.FILTROS)
