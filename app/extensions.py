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
# Sin cors_allowed_origins solo se aceptan conexiones del mismo origen; para
# otros origenes (p. ej. un front separado) listarlos en ALLOWED_ORIGINS.
def origenes_permitidos():
    crudo = os.environ.get("ALLOWED_ORIGINS", "")
    return [o.strip() for o in crudo.split(",") if o.strip()] or None


socketio = SocketIO(async_mode="threading", cors_allowed_origins=origenes_permitidos())


def crear_cliente_supabase() -> Client:
    """Cliente apuntando a la instancia definida en .env (`supabase start` en local).

    Usa la clave service_role: las tablas tienen RLS sin politicas, de modo que
    la anon key publica no puede leer ni escribir nada (ver migracion
    20261021000000_seguridad_rls.sql). Esta clave nunca debe llegar al navegador.
    """
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
