"""Rutas heredadas del proyecto de 2023: solo redirigen a su equivalente actual.

Se conservan por los enlaces y marcadores antiguos; la autorizacion se aplica
antes de redirigir y ninguna ejecuta acciones (las eliminaciones por GET ya no
borran nada).
"""

from flask import Blueprint, abort, redirect, url_for
from flask_login import login_required

from app.auth import kinesiologo_id_valido, owns_paciente, roles_required
from app.blueprints._ficha import rutina_autorizada, sesion_autorizada, url_ficha

bp = Blueprint("legacy", __name__)


def _legacy(ruta, rol, metodos=("GET",), con_paciente=False):
    """Registra una ruta heredada con login, rol y (opcional) propiedad del paciente."""
    def decorador(vista):
        if con_paciente:
            vista = owns_paciente(vista)
        vista = login_required(roles_required(rol)(vista))
        bp.add_url_rule(ruta, vista.__name__, vista, methods=list(metodos))
        return vista
    return decorador


@_legacy("/listar_usuarios", "Administrador", ("GET", "POST"))
def listar_usuarios():
    return redirect(url_for("usuarios.listar"))


@_legacy("/listar_pacientes/<int:id_kinesiologo>", "Kinesiologo")
def listar_pacientes(id_kinesiologo):
    if not kinesiologo_id_valido(id_kinesiologo):
        abort(403)
    return redirect(url_for("pacientes.listar"))


@_legacy("/info_paciente/<int:id_paciente>", "Kinesiologo", con_paciente=True)
def info_paciente(id_paciente):
    return redirect(url_ficha(id_paciente))


@_legacy("/editar_paciente/<int:id_paciente>", "Kinesiologo", con_paciente=True)
def editar_paciente(id_paciente):
    return redirect(url_for("pacientes.editar", id_paciente=id_paciente))


@_legacy("/eliminar_paciente/<int:id_paciente>", "Kinesiologo", con_paciente=True)
def eliminar_paciente(id_paciente):
    return redirect(url_ficha(id_paciente))


@_legacy("/listar_sesiones/<int:id_paciente>", "Kinesiologo", con_paciente=True)
def listar_sesiones(id_paciente):
    return redirect(url_ficha(id_paciente, "sesiones"))


@_legacy("/editar_sesion/<int:id_sesion>", "Kinesiologo")
def editar_sesion(id_sesion):
    sesion_autorizada(id_sesion)
    return redirect(url_for("sesiones.editar", id_sesion=id_sesion))


@_legacy("/eliminar_sesion/<int:id_sesion>/<int:id_paciente>", "Kinesiologo")
def eliminar_sesion(id_sesion, id_paciente):
    return redirect(url_ficha(sesion_autorizada(id_sesion).get("fk_id_paciente"), "sesiones"))


@_legacy("/crear_rutina/<int:id_paciente>", "Kinesiologo", con_paciente=True)
def crear_rutina(id_paciente):
    return redirect(url_ficha(id_paciente, "rutinas"))


@_legacy("/eliminar_rutina/<int:id_rutina>/<int:id_paciente>", "Kinesiologo")
def eliminar_rutina(id_rutina, id_paciente):
    return redirect(url_ficha(rutina_autorizada(id_rutina).get("fk_id_paciente"), "rutinas"))
