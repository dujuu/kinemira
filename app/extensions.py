"""Extensiones de Flask y cliente de Supabase, sin enlazar a ninguna app.

Se instancian aqui y ``app/__init__.py`` las inicializa; asi los modulos que las
necesitan (modelos, eventos de WebSocket, repositorio) no dependen del objeto
``app`` ni crean importaciones circulares.
"""

import os

from flask_login import LoginManager
from flask_socketio import SocketIO
from flask_wtf.csrf import CSRFProtect
from supabase import Client, create_client

csrf = CSRFProtect()
login_manager = LoginManager()
# La camara la captura el navegador (getUserMedia) y envia los frames por
# WebSocket; el backend nunca abre la camara (ver app/socket_events.py).
socketio = SocketIO(async_mode="threading", cors_allowed_origins="*")


def crear_cliente_supabase() -> Client:
    """Cliente apuntando a la instancia definida en .env (`supabase start` en local)."""
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
