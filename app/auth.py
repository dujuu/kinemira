"""Autenticacion y autorizacion: contrasenas, politica, decoradores y helpers.

Este modulo no importa ``app`` al cargarse (solo de forma perezosa dentro de
las funciones que lo necesitan), de modo que las funciones de contrasenas se
pueden usar desde scripts y tests sin arrancar el servidor.
"""

import hmac
import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort
from flask_login import current_user
from werkzeug.security import check_password_hash, generate_password_hash

MIN_LARGO_PASSWORD = 8
MAX_LARGO_PASSWORD = 128
MSG_PASSWORD_LARGA = f"La contraseña no puede superar {MAX_LARGO_PASSWORD} caracteres."
LARGO_PASSWORD_TEMPORAL = 12
PREFIJOS_HASH = ("scrypt:", "pbkdf2:")
METODO_POR_DEFECTO = "scrypt"

_LETRAS = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz"
_DIGITOS = "23456789"


def _repo():
    from app.repositories import get_repo
    return get_repo()


# ---------------------------------------------------------------- Contrasenas
def hash_password(plain):
    """Hash con el metodo por defecto de werkzeug (scrypt en 3.x)."""
    return generate_password_hash(plain)


def is_hashed(stored):
    return isinstance(stored, str) and stored.startswith(PREFIJOS_HASH)


def check_password(stored, plain):
    """True si ``plain`` coincide con un hash (nunca con texto plano legado)."""
    if not is_hashed(stored) or not isinstance(plain, str):
        return False
    return check_password_hash(stored, plain)


def _necesita_rehash(stored):
    return not stored.startswith(METODO_POR_DEFECTO + ":")


def verify_and_upgrade(stored, plain):
    """Verifica y devuelve ``(ok, nuevo_hash)``.

    ``nuevo_hash`` es un hash para persistir cuando la contrasena es correcta y
    el valor almacenado era texto plano legado o un metodo de hash anterior;
    en cualquier otro caso es ``None``.
    """
    if not stored or not isinstance(plain, str):
        return False, None
    if is_hashed(stored):
        if not check_password_hash(stored, plain):
            return False, None
        return True, (hash_password(plain) if _necesita_rehash(stored) else None)
    coincide = hmac.compare_digest(stored.encode("utf-8"), plain.encode("utf-8"))
    return (True, hash_password(plain)) if coincide else (False, None)


def _coincide_con_actual(current_hash, plain):
    ok, _ = verify_and_upgrade(current_hash, plain)
    return ok


def validate_password_policy(plain, username=None, current_hash=None):
    """Lista de mensajes de error en espanol; vacia si la contrasena es valida."""
    errores = []
    plain = plain or ""
    if len(plain) > MAX_LARGO_PASSWORD:
        return [MSG_PASSWORD_LARGA]
    if len(plain) < MIN_LARGO_PASSWORD:
        errores.append(f"La contraseña debe tener al menos {MIN_LARGO_PASSWORD} caracteres.")
    if not any(c.isalpha() for c in plain):
        errores.append("La contraseña debe incluir al menos una letra.")
    if not any(c.isdigit() for c in plain):
        errores.append("La contraseña debe incluir al menos un número.")
    if username and username.strip().lower() in plain.lower():
        errores.append("La contraseña no puede contener el nombre de usuario.")
    if current_hash and plain and _coincide_con_actual(current_hash, plain):
        errores.append("La nueva contraseña debe ser distinta de la actual.")
    return errores


def generate_temporary_password():
    """12 caracteres sin ambiguos (0/O, 1/l/I), con al menos una letra y un numero."""
    azar = secrets.SystemRandom()
    caracteres = [secrets.choice(_LETRAS), secrets.choice(_DIGITOS)]
    caracteres += [secrets.choice(_LETRAS + _DIGITOS) for _ in range(LARGO_PASSWORD_TEMPORAL - 2)]
    azar.shuffle(caracteres)
    return "".join(caracteres)


# -------------------------------------------------------------- Redireccion
def safe_next_url(target):
    """Devuelve ``target`` solo si es una ruta interna relativa; si no, None."""
    if not target or not isinstance(target, str):
        return None
    if not target.startswith("/") or target.startswith("//"):
        return None
    if "\\" in target or any(ord(c) < 32 for c in target):
        return None
    partes = urlparse(target)
    if partes.scheme or partes.netloc:
        return None
    return target


# -------------------------------------------------------------- Autorizacion
def _mismo_id(a, b):
    return a is not None and b is not None and str(a) == str(b)


def _es_admin():
    return getattr(current_user, "rol", None) == "Administrador"


def _autenticado():
    return bool(getattr(current_user, "is_authenticated", False))


def _decision_paciente(id_paciente):
    """Devuelve 200, 403 o 404 segun el acceso del usuario actual al paciente."""
    paciente = _repo().get_paciente(id_paciente)
    if paciente is None or paciente.get("activo", True) is False:
        return 404   # una ficha dada de baja deja de existir para la aplicacion (su historial se conserva)
    if _es_admin():
        return 200
    if (getattr(current_user, "rol", None) == "Kinesiologo"
            and _mismo_id(paciente.get("fk_id_kinesiologo"), current_user.id)):
        return 200
    return 403


def puede_acceder_paciente(id_paciente):
    return _autenticado() and _decision_paciente(id_paciente) == 200


def puede_acceder_sesion(id_sesion):
    id_paciente = _repo().get_paciente_id_de_sesion(id_sesion)
    return id_paciente is not None and puede_acceder_paciente(id_paciente)


def puede_acceder_rutina(id_rutina):
    id_paciente = _repo().get_paciente_id_de_rutina(id_rutina)
    return id_paciente is not None and puede_acceder_paciente(id_paciente)


def kinesiologo_id_valido(id_kinesiologo):
    """True si el id es el del propio usuario o el usuario es administrador."""
    if not _autenticado():
        return False
    return _es_admin() or _mismo_id(current_user.id, id_kinesiologo)


def roles_required(*roles):
    """Exige sesion y uno de los roles indicados (401 -> login, 403 si no)."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if not _autenticado():
                from app.extensions import login_manager
                return login_manager.unauthorized()
            if getattr(current_user, "rol", None) not in roles:
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def owns_paciente(vista):
    """Exige que la vista (con ``id_paciente`` en la URL) sea del usuario o admin."""
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if not _autenticado():
            from app.extensions import login_manager
            return login_manager.unauthorized()
        decision = _decision_paciente(kwargs.get("id_paciente"))
        if decision != 200:
            abort(decision)
        return vista(*args, **kwargs)
    return envoltura
