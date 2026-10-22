from flask import Blueprint, render_template
from flask_login import login_required

from app.auth import roles_required

bp = Blueprint("kine", __name__)


@bp.route("/kinesiologo_main", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def inicio():
    return render_template("views/kine/kine.html")
