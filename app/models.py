"""Usuario en sesion (Flask-Login) y su carga desde la base de datos."""

import logging
from datetime import datetime, timezone

from flask import has_request_context, session
from flask_login import UserMixin

from app.constants import ROLES  # noqa: F401  (se reexporta por compatibilidad)
from app.extensions import login_manager
from app.repositories import get_repo
from app.services import acceso_paciente
from app.zonas import rol_permitido_en_la_zona

log = logging.getLogger(__name__)


@login_manager.user_loader
def load_user(id):
    """Carga el usuario de la sesion; None si no existe, es invalido o esta inactivo."""
    try:
        id = int(id)
    except (TypeError, ValueError):
        return None
    try:
        fila = get_repo().como_servicio().get_usuario(id)      # aun no se sabe quien es: cargar la sesion es del servidor
    except Exception:
        log.exception("No se pudo cargar al usuario %s de la sesion", id)
        return None
    if fila is None or not fila.get("activo", True):
        return None
    if has_request_context() and not rol_permitido_en_la_zona(fila.get("rol")):
        return None        # una cookie del otro tipo de cuenta (p. ej. un «remember» antiguo) no inicia sesion en esta zona
    if fila.get("rol") == "Paciente" and _paciente_dado_de_baja(fila.get("fk_id_paciente")):
        return None        # dar de baja la ficha cierra tambien la cuenta de la persona mayor
    if fila.get("rol") == "Paciente" and has_request_context() and not _acceso_sigue_vigente(fila.get("fk_id_paciente")):
        return None        # revocar, regenerar o dejar caducar el codigo cierra tambien la sesion abierta con el
    return usuario_desde_fila(fila)


def _acceso_sigue_vigente(id_paciente):
    """La sesion de la persona mayor vale mientras el codigo con el que entro (``acceso_id``, guardado al ingresar) siga
    vigente: sin revocar, sin caducar y de su misma ficha. Una cookie anterior a este control no trae ``acceso_id``: la
    persona vuelve a escribir su codigo (una vez)."""
    id_acceso = session.get("acceso_id")
    if id_acceso is None:
        return False
    try:
        fila = get_repo().como_servicio().get_acceso(id_acceso)
    except Exception:
        log.exception("No se pudo revisar el acceso %s de la sesion", id_acceso)
        return False
    return (fila is not None and fila.get("fk_id_paciente") == id_paciente
            and acceso_paciente.esta_vigente(fila, datetime.now(timezone.utc)))


def _paciente_dado_de_baja(id_paciente):
    try:
        paciente = get_repo().como_servicio().get_paciente(id_paciente)
    except Exception:
        log.exception("No se pudo revisar la ficha %s de la cuenta de la sesion", id_paciente)
        return True
    return paciente is None or paciente.get("activo", True) is False


class Usuario(UserMixin):
    """Usuario en sesion. No guarda la contrasena ni su hash."""

    def __init__(self, id, username, rol, nombre_completo, activo=True,
                 debe_cambiar_password=False, ultimo_acceso=None, fk_id_paciente=None):
        self.id = id
        self.username = username
        self.rol = rol
        self.nombre_completo = nombre_completo
        self.activo = True if activo is None else activo
        self.debe_cambiar_password = bool(debe_cambiar_password)
        self.ultimo_acceso = ultimo_acceso
        self.fk_id_paciente = fk_id_paciente   # solo la cuenta de la persona mayor (rol Paciente)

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
        fk_id_paciente=fila.get("fk_id_paciente"),
    )
