"""Ingreso de la persona mayor con su codigo personal (HU-12).

Sin usuario ni contrasena y sin segundo factor (RFN-2: la cuenta solo alcanza su propia informacion). La seguridad
esta en el codigo (azar, huella en la base, caduca, se revoca), en el limite de intentos por IP y en un unico
mensaje de error que no dice si el codigo existio. Ver ``app/services/acceso_paciente.py``."""

import logging
from datetime import datetime, timezone

from flask import Blueprint, current_app, redirect, request, session, url_for
from flask_login import current_user, login_user, logout_user

from app.auditoria import marcar_paciente
from app.constants import ROL_PACIENTE
from app.extensions import limiter
from app.models import usuario_desde_fila
from app.pagina import pagina
from app.repositories import get_repo
from app.services import acceso_paciente as acceso
from app.utils.web import sin_cache

log = logging.getLogger(__name__)
bp = Blueprint("ingreso", __name__)

MSG_CODIGO = "No reconocemos ese código. Revisa que esté bien escrito o pídele uno nuevo a tu kinesiólogo."
MSG_TECNICO = "No pudimos entrar en este momento. Intenta de nuevo en un rato."


def _esta_dentro():
    return current_user.is_authenticated and getattr(current_user, "rol", None) == ROL_PACIENTE


def _limite():
    return current_app.config["LIMITE_INGRESO_IP"]


def _resolver(codigo_escrito):
    """``(acceso, paciente, usuario)`` si el codigo sirve; None si no (por cualquier motivo: mismo mensaje)."""
    codigo = acceso.normalizar(codigo_escrito)
    if codigo is None:
        return None
    repo = get_repo().como_servicio()      # aun no hay identidad: el codigo es lo que la establece
    fila = repo.get_acceso_por_huella(acceso.huella(codigo, current_app.secret_key))
    if not acceso.esta_vigente(fila, datetime.now(timezone.utc)):
        return None
    paciente = repo.get_paciente(fila["fk_id_paciente"])
    usuario = repo.get_usuario_de_paciente(fila["fk_id_paciente"])
    if (paciente is None or paciente.get("activo", True) is False or usuario is None
            or not usuario.get("activo", True) or usuario.get("rol") != ROL_PACIENTE):
        return None
    return fila, paciente, usuario


def _pagina(componente, estado=200, **contexto):
    """Pantalla de la persona mayor (sin barra de navegación, sin guardarse en el historial del navegador)."""
    return sin_cache(current_app.make_response((pagina(componente, "Entrar", layout="paciente", **contexto), estado)))


def _entrar(codigo_escrito, plantilla_error, **contexto_error):
    try:
        resuelto = _resolver(codigo_escrito)
    except Exception:
        log.exception("Error al validar un codigo de acceso")
        return _pagina(plantilla_error, 500, error=MSG_TECNICO, **contexto_error)
    if resuelto is None:
        return _pagina(plantilla_error, 401, error=MSG_CODIGO, **contexto_error)
    fila, paciente, usuario = resuelto
    if _esta_dentro() and str(current_user.get_id()) != str(usuario["id"]):
        logout_user()
        session.clear()    # otra persona usa este navegador: se cierra la sesion anterior ANTES de abrir la nueva, nunca se mezclan
    login_user(usuario_desde_fila(usuario))
    # Sesion «permanente» (30 dias, en la cookie propia de la zona del paciente, app/zonas.py): Flask-Login en modo
    # estricto cierra la sesion si cambian la IP o el navegador, y la IP de una casa cambia. La cuenta de la persona
    # mayor solo alcanza su propia informacion; las cuentas clinicas siguen en modo estricto. No se usa ``remember``:
    # esa cookie es una sola por navegador y pisaria a la del personal.
    session.permanent = True
    session["acceso_id"] = fila["id"]      # la sesion vale mientras ESTE codigo siga vigente (app/models.py)
    try:
        get_repo().como_servicio().registrar_uso_de_acceso(fila["id"])
    except Exception:
        log.warning("No se pudo registrar el uso del acceso %s", fila.get("id"))
    marcar_paciente(paciente["id_paciente"])
    return redirect(url_for("mi.inicio"))


@bp.route("/ingreso", methods=["GET", "POST"])
@limiter.limit(_limite, methods=["POST"])
def formulario():
    if request.method == "GET":
        if _esta_dentro():
            # Una tableta puede ser de varias personas: sin preguntar, la siguiente haria sus ejercicios en la ficha de la anterior.
            return _pagina("SeguirSesion", nombre=current_user.nombre_completo)
        return _pagina("IngresoPaciente", error=None, escrito="")
    escrito = (request.form.get("codigo") or "")[:40]
    return _entrar(escrito, "IngresoPaciente", escrito=escrito)


@bp.route("/ingreso/<codigo>", methods=["GET", "POST"])
@limiter.limit(_limite)
def enlace(codigo):
    """El enlace personal: muestra un saludo con UN boton y recien al pulsarlo se inicia la sesion (abrir un enlace,
    p. ej. una vista previa de mensajeria, no inicia sesion por si solo)."""
    if request.method == "POST":
        return _entrar(codigo, "IngresoPaciente", escrito="")
    try:
        resuelto = _resolver(codigo)
    except Exception:
        log.exception("Error al validar un enlace de acceso")
        return _pagina("IngresoPaciente", 500, error=MSG_TECNICO, escrito="")
    if resuelto is None:
        return _pagina("IngresoPaciente", 401, error=MSG_CODIGO, escrito="")
    _, paciente, usuario = resuelto
    if _esta_dentro() and str(current_user.get_id()) == str(usuario["id"]):
        return redirect(url_for("mi.inicio"))      # ya esta dentro con este mismo enlace
    # Si dentro hay OTRA persona, se le muestra el saludo de quien trae el enlace: no se entra a ciegas a la sesion ajena.
    primer_nombre = (paciente.get("nombre_completo") or "").split(" ")[0]
    return _pagina("ConfirmarIngreso", nombre=primer_nombre, codigo=codigo)
