"""Usuario en sesion (Flask-Login) y su carga desde la base de datos."""

import logging

from flask_login import UserMixin

from app.constants import ROLES  # noqa: F401  (se reexporta por compatibilidad)
from app.extensions import login_manager
from app.repositories import get_repo

log = logging.getLogger(__name__)


@login_manager.user_loader
def load_user(id):
    """Carga el usuario de la sesion; None si no existe, es invalido o esta inactivo."""
    try:
        id = int(id)
    except (TypeError, ValueError):
        return None
    try:
        fila = get_repo().get_usuario(id)
    except Exception:
        log.exception("No se pudo cargar al usuario %s de la sesion", id)
        return None
    if fila is None or not fila.get("activo", True):
        return None
    return usuario_desde_fila(fila)


class Usuario(UserMixin):
    """Usuario en sesion. No guarda la contrasena ni su hash."""

    def __init__(self, id, username, rol, nombre_completo, activo=True,
                 debe_cambiar_password=False, ultimo_acceso=None):
        self.id = id
        self.username = username
        self.rol = rol
        self.nombre_completo = nombre_completo
        self.activo = True if activo is None else activo
        self.debe_cambiar_password = bool(debe_cambiar_password)
        self.ultimo_acceso = ultimo_acceso

    @property
    def is_active(self):
        return bool(self.activo)

    def get_id(self):
        return str(self.id)


def usuario_desde_fila(fila):
    """Construye un Usuario desde una fila de la tabla (None si no hay fila)."""
    if not fila:
        return None
    return Usuario(
        fila["id"], fila["username"], fila["rol"], fila["nombre_completo"],
        activo=fila.get("activo", True),
        debe_cambiar_password=bool(fila.get("debe_cambiar_password", False)),
        ultimo_acceso=fila.get("ultimo_acceso"),
    )
