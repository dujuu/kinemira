"""Aplicacion Kinemira: fabrica de la app Flask y registro de modulos.

La configuracion se valida al arrancar (app/settings.py) desde variables de
entorno o .env (no versionado; ver .env.example).
"""

from flask import Flask
from werkzeug.routing import IntegerConverter

from app.extensions import crear_cliente_supabase, csrf, login_manager, socketio
from app.seguridad import configurar_seguridad
from app.settings import get_settings

# Cliente compartido (lo usa el repositorio; los tests lo reemplazan con set_repo).
supabase = crear_cliente_supabase()


class _IdBigint(IntegerConverter):
    """``<int:id>`` que no pasa de un ``bigint``: un id mayor no puede existir y llegaria a la base como un error 500."""
    def __init__(self, map, *args, **kwargs):
        kwargs.setdefault("max", 2 ** 63 - 1)
        super().__init__(map, *args, **kwargs)


def create_app() -> Flask:
    aplicacion = Flask(__name__)
    aplicacion.url_map.converters["int"] = _IdBigint
    ajustes = get_settings()
    from app.logs import configurar_logs
    configurar_logs(ajustes.log_nivel)
    aplicacion.secret_key = ajustes.flask_secret_key.get_secret_value()
    configurar_seguridad(aplicacion, ajustes)

    csrf.init_app(aplicacion)
    login_manager.init_app(aplicacion)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicia sesión para continuar."
    login_manager.login_message_category = "info"

    @login_manager.unauthorized_handler
    def _sin_sesion():
        """Quien no tiene sesión va a entrar. La persona mayor (/mi) entra con su código, no con el usuario y la clave del personal:
        si vuelve «atrás» después de salir, debe verse la pantalla de su código y no un formulario que no es para ella."""
        from flask import flash, jsonify, redirect, request, url_for
        from flask_login.utils import login_url
        if request.blueprint == "mi":
            texto = ("Tu sesión terminó. Escribe tu código para volver a entrar. "
                     "Si ya no te sirve, pídele uno nuevo a tu kinesiólogo.")
            if request.path == "/mi/salir":
                return redirect(url_for("ingreso.formulario"))      # ya salio: no hay nada que explicar
            if request.method != "GET":
                # Las pantallas del ejercicio piden sus datos por JSON: una redireccion a una pagina HTML las confundiria.
                return jsonify({"mensaje": texto, "ingreso": url_for("ingreso.formulario")}), 401
            flash(texto, "info")
            return redirect(url_for("ingreso.formulario"))
        flash(login_manager.login_message, login_manager.login_message_category)
        return redirect(login_url(login_manager.login_view, next_url=request.url))
    socketio.init_app(aplicacion)

    from app.context import register_context
    register_context(aplicacion)

    from app.auditoria import register_auditoria
    register_auditoria(aplicacion)

    from app.blueprints import register_blueprints
    register_blueprints(aplicacion)

    from app.cli import registrar_comandos
    registrar_comandos(aplicacion)

    from app import models  # noqa: F401  (registra user_loader)
    from app import socket_events  # noqa: F401  (manejadores de WebSocket)
    return aplicacion


app = create_app()
