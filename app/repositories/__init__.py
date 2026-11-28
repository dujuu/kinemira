"""Capa de acceso a datos (patron Repository), un modulo por tema.

El repositorio recibe el cliente de Supabase por inyeccion; si no se indica,
usa el cliente de la aplicacion (importado de forma perezosa para que este
modulo se pueda cargar y probar sin arrancar Flask). Los tests pueden:

* construir ``Repositorio(cliente_fake)`` y usarlo directamente, o
* llamar ``set_repo(repo_fake)`` para que ``get_repo()`` lo devuelva a todo el
  codigo de la aplicacion (``set_repo(None)`` restablece el valor por defecto).

Todas las lecturas devuelven ``None`` o ``[]`` cuando no hay resultados.
Cada tema vive en su modulo como un mixin; ``Repositorio`` los compone.
"""

from app.repositories.accesos import AccesosMixin
from app.repositories.asignaciones import CAMPOS_ASIGNACION, AsignacionesMixin
from app.repositories.auditoria import CAMPOS_AUDITORIA, AuditoriaMixin
from app.repositories.base import RepositorioBase
from app.repositories.capsulas import CapsulasMixin
from app.repositories.ejercicios import CAMPOS_EJERCICIO, EjerciciosMixin
from app.repositories.grabaciones import CAMPOS_GRABACION, GrabacionesMixin
from app.repositories.incompatibilidades import IncompatibilidadesMixin
from app.repositories.observaciones import ObservacionesMixin
from app.repositories.pacientes import CAMPOS_PACIENTE, PacientesMixin
from app.repositories.registros import CAMPOS_REGISTRO, RegistrosMixin
from app.repositories.rutinas import CAMPOS_RUTINA, RutinasMixin
from app.repositories.sesiones import CAMPOS_SESION, SesionesMixin
from app.repositories.usuarios import CAMPOS_USUARIO_EDITABLES, UsuariosMixin

__all__ = ["Repositorio", "get_repo", "set_repo", "CAMPOS_ASIGNACION", "CAMPOS_AUDITORIA", "CAMPOS_EJERCICIO", "CAMPOS_GRABACION",
           "CAMPOS_PACIENTE", "CAMPOS_REGISTRO", "CAMPOS_RUTINA", "CAMPOS_SESION", "CAMPOS_USUARIO_EDITABLES"]


class Repositorio(UsuariosMixin, PacientesMixin, SesionesMixin, RutinasMixin, EjerciciosMixin, CapsulasMixin,
                  AsignacionesMixin, AccesosMixin, RegistrosMixin, ObservacionesMixin, IncompatibilidadesMixin, AuditoriaMixin,
                  GrabacionesMixin, RepositorioBase):
    """Acceso a datos con cliente de Supabase inyectable."""


_repo = None


def get_repo():
    """Repositorio compartido de la aplicacion (o el inyectado con set_repo)."""
    global _repo
    if _repo is None:
        _repo = Repositorio()
    return _repo


def set_repo(repo):
    """Reemplaza el repositorio compartido (tests); None lo restablece."""
    global _repo
    _repo = repo
