from flask import Blueprint
from flask_login import login_required

from app.auth import roles_required
from app.pagina import pagina

bp = Blueprint("kine", __name__)


@bp.route("/kinesiologo_main", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def inicio():
    return pagina("InicioKine", "Inicio")
