import logging

from flask import Blueprint
from flask_login import login_required

from app.auth import roles_required
from app.pagina import pagina
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("admin", __name__)


@bp.route("/administrador_main", methods=["GET"])
@login_required
@roles_required("Administrador")
def inicio():
    try:
        usuarios_activos = len(get_repo().listar_usuarios(None, None, "activo"))
    except Exception:
        log.exception("No se pudo contar los usuarios activos")
        usuarios_activos = None
    return pagina("InicioAdmin", "Inicio", usuarios_activos=usuarios_activos)
