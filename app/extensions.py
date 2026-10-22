"""Extensiones de Flask y cliente de Supabase, sin enlazar a ninguna app.

Se instancian aqui y ``app/__init__.py`` las inicializa; asi los modulos que las
necesitan (modelos, eventos de WebSocket, repositorio) no dependen del objeto
``app`` ni crean importaciones circulares.
"""

from flask import request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_socketio import SocketIO
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFProtect

from supabase import Client, create_client

from app.settings import get_settings

csrf = CSRFProtect()
login_manager = LoginManager()
talisman = Talisman()
limiter = Limiter(key_func=get_remote_address)


@limiter.request_filter
def _omitir_estaticos():
    return request.endpoint == "static"


# La camara la captura el navegador (getUserMedia) y envia los frames por
# WebSocket; el backend nunca abre la camara (ver app/socket_events.py).
# Sin lista de origenes solo se aceptan conexiones del mismo origen; con URL_PUBLICA el canal queda atado a ese dominio y
# para otros origenes (p. ej. un front separado) se listan en ALLOWED_ORIGINS (HT-09). El tamano del mensaje esta acotado.
_ajustes = get_settings()
socketio = SocketIO(async_mode="threading", cors_allowed_origins=_ajustes.origenes_websocket or None,
                    max_http_buffer_size=_ajustes.socket_max_bytes)


def crear_cliente_supabase() -> Client:
    """Cliente apuntando a la instancia definida en .env (`supabase start` en local).

    Usa la clave service_role: las tablas tienen RLS sin politicas, de modo que
    la anon key publica no puede leer ni escribir nada (ver migracion
    20261021000000_seguridad_rls.sql). Esta clave nunca debe llegar al navegador.
    """
    cfg = get_settings()
    return create_client(cfg.supabase_url, cfg.supabase_service_role_key.get_secret_value())
