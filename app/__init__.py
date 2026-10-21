"""Aplicacion Adult-Trainer: fabrica de la app Flask y registro de modulos.

Las credenciales de Supabase y la clave secreta se leen de variables de entorno
(.env, no versionado; ver .env.example).
"""

import os

from dotenv import load_dotenv
from flask import Flask

from app.extensions import crear_cliente_supabase, csrf, login_manager, socketio

load_dotenv()

# Cliente compartido (lo usa el repositorio; los tests lo reemplazan con set_repo).
supabase = crear_cliente_supabase()


def create_app() -> Flask:
    aplicacion = Flask(__name__)
    aplicacion.secret_key = os.environ["FLASK_SECRET_KEY"]

    csrf.init_app(aplicacion)
    login_manager.init_app(aplicacion)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicia sesión para continuar."
    login_manager.login_message_category = "info"
    socketio.init_app(aplicacion)

    from app.context import register_context
    register_context(aplicacion)

    from app.blueprints import register_blueprints
    register_blueprints(aplicacion)

    from app import models  # noqa: F401  (registra user_loader)
    from app import socket_events  # noqa: F401  (manejadores de WebSocket)
    return aplicacion


app = create_app()
