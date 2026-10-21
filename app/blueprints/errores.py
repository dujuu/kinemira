"""Paginas de error. No consultan la base: deben renderizar aunque ella falle."""

from flask import Blueprint, render_template
from flask_login import current_user
from flask_wtf.csrf import CSRFError

from app.utils.web import home_url

bp = Blueprint("errores", __name__)


def _contexto():
    try:
        rol = getattr(current_user, "rol", None) if current_user.is_authenticated else None
        return {"inicio_url": home_url(rol), "con_sesion": rol is not None}
    except Exception:
        return {"inicio_url": "/login", "con_sesion": False}


def _pagina(plantilla, codigo):
    return render_template(f"views/otros/{plantilla}.html", **_contexto()), codigo


@bp.app_errorhandler(CSRFError)
@bp.app_errorhandler(400)
def bad_request(e):
    return _pagina("400", 400)


@bp.app_errorhandler(403)
def forbidden(e):
    return _pagina("403", 403)


@bp.app_errorhandler(404)
def page_not_found(e):
    return _pagina("404", 404)


@bp.app_errorhandler(405)
def method_not_allowed(e):
    return _pagina("405", 405)


@bp.app_errorhandler(500)
def server_error(e):
    return _pagina("500", 500)


@bp.app_errorhandler(429)
def too_many_requests(e):
    cuerpo, codigo = _pagina("429", 429)
    return cuerpo, codigo, {"Retry-After": str(getattr(e, "retry_after", None) or 60)}
