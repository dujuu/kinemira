"""Paginas de error. No consultan la base: deben renderizar aunque ella falle."""

from flask import Blueprint
from flask import redirect, request, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError

from app.pagina import pagina
from app.utils.web import home_url
from app.zonas import ZONA_PACIENTE, zona_de

bp = Blueprint("errores", __name__)


def _contexto():
    try:
        rol = getattr(current_user, "rol", None) if current_user.is_authenticated else None
        if rol is None and zona_de() == ZONA_PACIENTE:
            # La persona mayor sin sesion vuelve a escribir su codigo, no al inicio de sesion del personal.
            return {"inicio_url": url_for("ingreso.formulario"), "con_sesion": False, "es_paciente": True}
        return {"inicio_url": home_url(rol), "con_sesion": rol is not None}
    except Exception:
        return {"inicio_url": "/login", "con_sesion": False}


# codigo -> (titulo de la pestaña, icono, titulo, texto, ¿lleva barra de navegacion?, boton con sesion, boton sin sesion)
_TEXTOS = {
    400: ("400: solicitud no válida", "fa-solid fa-hourglass-end", "La página caducó",
          "No se guardó nada: la página estuvo abierta mucho rato o en este navegador entró otra cuenta. Revisa con qué cuenta estás y vuelve a abrirla.", False),
    403: ("403: sin permiso", "fa-solid fa-lock", "No tienes permiso para ver esta página",
          "Tu cuenta no tiene acceso a esta sección. Si crees que es un error, contacta a un administrador.", True),
    404: ("404: página no encontrada", "fa-solid fa-compass", "No encontramos esta página",
          "La dirección puede estar mal escrita o la página ya no existe.", True),
    405: ("405: acción no disponible", "fa-solid fa-ban", "Esta acción no está disponible", "Vuelve al inicio e inténtalo desde allí.", True),
    410: ("410: video ya no disponible", "fa-solid fa-hourglass-end", "Este video ya no está disponible",
          "Los videos de los ejercicios se borran solos pasado su plazo para cuidar la privacidad de la persona. Los resultados de la sesión siguen en el historial.", True),
    429: ("429: demasiados intentos", "fa-solid fa-hourglass-half", "Demasiados intentos",
          "Hiciste muchas solicitudes en poco tiempo. Espera un minuto e inténtalo de nuevo.", True),
    503: ("503: servicio no disponible", "fa-solid fa-triangle-exclamation", "No pudimos traer el video",
          "El lugar donde se guardan los videos no responde por ahora. Intenta de nuevo en unos minutos.", True),
    500: ("500: error del servidor", "fa-solid fa-triangle-exclamation", "Algo salió mal de nuestro lado",
          "No pudimos completar la solicitud. Intenta de nuevo en unos minutos. Si el problema continúa, avísale a un administrador.", False),
}


# Lo mismo para la persona mayor: sin numero de error, sin «administrador» y con lo que puede hacer ella.
_TEXTOS_PACIENTE = {
    400: ("fa-solid fa-hourglass-end", "La página caducó", "Estuvo abierta mucho rato. Vuelve a empezar y toca el botón de nuevo."),
    403: ("fa-solid fa-lock", "No puedes ver esta página", "Vuelve al inicio para seguir con tus ejercicios."),
    404: ("fa-solid fa-compass", "No encontramos esta página", "Vuelve al inicio y toca el botón que necesites."),
    405: ("fa-solid fa-ban", "Esta acción no está disponible", "Vuelve al inicio y toca el botón que necesites."),
    410: ("fa-solid fa-compass", "No encontramos esta página", "Vuelve al inicio y toca el botón que necesites."),
    429: ("fa-solid fa-hourglass-half", "Probaste muchas veces",
          "Espera un minuto y vuelve a escribir tu código. Si no te resulta, pídele un código nuevo a tu kinesiólogo."),
    500: ("fa-solid fa-triangle-exclamation", "Algo salió mal de nuestro lado",
          "Intenta de nuevo en un rato. Si sigue igual, avísale a tu kinesiólogo."),
    503: ("fa-solid fa-triangle-exclamation", "Algo salió mal de nuestro lado",
          "Intenta de nuevo en un rato. Si sigue igual, avísale a tu kinesiólogo."),
}


def _pagina_paciente(codigo):
    from flask import url_for
    icono, encabezado, texto = _TEXTOS_PACIENTE[codigo]
    dentro = _contexto()["con_sesion"]
    return pagina("ErrorPaciente", "Aviso", layout="paciente", icono=icono, titulo_error=encabezado, texto=texto,
                  etiqueta_boton="Volver al inicio" if dentro else "Escribir mi código",
                  inicio_url=url_for("mi.inicio") if dentro else url_for("ingreso.formulario")), codigo


def _pagina(codigo):
    if zona_de() == ZONA_PACIENTE:
        return _pagina_paciente(codigo)
    titulo, icono, encabezado, texto, con_barra = _TEXTOS[codigo]
    ctx = _contexto()
    sin_sesion = "Escribir mi código" if ctx.get("es_paciente") else "Ir a iniciar sesión"
    if codigo == 429:
        boton = "Volver" if ctx["con_sesion"] else sin_sesion
    else:
        boton = "Ir al inicio" if ctx["con_sesion"] else sin_sesion
    return pagina("ErrorPagina", titulo, layout="app" if con_barra else "simple", codigo=codigo, icono=icono, titulo_error=encabezado,
                  texto=texto, etiqueta_boton=boton, inicio_url=ctx["inicio_url"]), codigo


@bp.app_errorhandler(CSRFError)
def csrf_vencido(e):
    """El saludo del enlace (``/ingreso/<codigo>``) se puede dejar abierto horas: al pulsar el boton el token ya caduco. En vez de
    un error, vuelve a mostrarse el mismo saludo (con un token nuevo) para que la persona pulse otra vez."""
    if request.method == "POST" and (request.path or "").startswith("/ingreso/") and "expired" in str(e.description):
        return redirect(request.path)
    return _pagina(400)


@bp.app_errorhandler(400)
def bad_request(e):
    return _pagina(400)


@bp.app_errorhandler(403)
def forbidden(e):
    return _pagina(403)


@bp.app_errorhandler(404)
def page_not_found(e):
    return _pagina(404)


@bp.app_errorhandler(410)
def gone(e):
    return _pagina(410)


@bp.app_errorhandler(503)
def service_unavailable(e):
    return _pagina(503)


@bp.app_errorhandler(405)
def method_not_allowed(e):
    return _pagina(405)


@bp.app_errorhandler(500)
def server_error(e):
    return _pagina(500)


@bp.app_errorhandler(429)
def too_many_requests(e):
    cuerpo, codigo = _pagina(429)
    return cuerpo, codigo, {"Retry-After": str(getattr(e, "retry_after", None) or 60)}
