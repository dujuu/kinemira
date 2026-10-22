"""Punto de entrada de desarrollo. En contenedor se sirve con gunicorn (ver Dockerfile)."""

from app import app, socketio
from app.settings import get_settings

if __name__ == "__main__":
    # socketio.run() sirve HTTP y el WebSocket de retroalimentacion de camara
    # (ver app/socket_events.py). El depurador de Werkzeug permite ejecutar
    # codigo arbitrario: solo con FLASK_DEBUG=1 y en 127.0.0.1 por defecto.
    ajustes = get_settings()
    depurar = ajustes.flask_debug
    socketio.run(
        app,
        host=ajustes.app_host,
        port=5000,
        debug=depurar,
        allow_unsafe_werkzeug=depurar,
    )
