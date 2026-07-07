import os

from dotenv import load_dotenv
from flask import Flask
from flask_login import LoginManager
from flask_socketio import SocketIO
from config import config
from flask_wtf.csrf import CSRFProtect
from supabase import create_client, Client

# ADAPTACIÓN (D4/D8 del diagnóstico): las credenciales de Supabase y la
# secret key de Flask estaban hardcodeadas en el código fuente. Ahora se
# leen de variables de entorno (archivo .env, no versionado en git). Ver
# .env.example para los valores por defecto de desarrollo local.
load_dotenv()

# Creación de la aplicación flask y su secret key
app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
csrf = CSRFProtect(app)
csrf.init_app(app)

# Canal en tiempo real para la retroalimentación de cámara (ver
# app/socket_events.py): el navegador captura el video con getUserMedia y
# envía los frames por WebSocket; el backend nunca abre la cámara
# directamente, así que corre igual en un contenedor Docker que fuera de él.
socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")

# Cliente de supabase. Por defecto apunta a la instancia local levantada
# con `supabase start` (ver docs/registro_cambios.md sobre por qué se
# eligió Supabase local en Docker en vez de un proyecto en la nube).
supabase_url = os.environ["SUPABASE_URL"]
supabase_key = os.environ["SUPABASE_KEY"]
supabase: Client = create_client(supabase_url, supabase_key)

login_manager = LoginManager()
login_manager.init_app(app)

# Importación de blueprint (Rutas):
from app.controllers import adultTrain
app.register_blueprint(adultTrain)

# Importación de los manejadores de WebSocket (retroalimentación en tiempo real)
from app import socket_events  # noqa: E402,F401