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


class EnteroDeLaBase(IntegerConverter):
    """``<int:id>`` que no pasa del bigint de Postgres: un id como /paciente/99999999999999999999 llegaba a la base, que
    respondia «out of range» y la pantalla daba 500. Con el tope es una ruta que no existe (404), como cualquier otra direccion."""

    def __init__(self, map, **opciones):
        opciones.setdefault("max", 9223372036854775807)
        super().__init__(map, **opciones)


def create_app() -> Flask:
    aplicacion = Flask(__name__)
    aplicacion.url_map.converters["int"] = EnteroDeLaBase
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
        from flask import flash, redirect, request, url_for
        from flask_login.utils import login_url
        if request.blueprint == "mi":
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
