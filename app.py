"""Punto de entrada de desarrollo. En contenedor se sirve con gunicorn (ver Dockerfile)."""

import os

from app import app, socketio

if __name__ == "__main__":
    # socketio.run() sirve HTTP y el WebSocket de retroalimentacion de camara
    # (ver app/socket_events.py). El depurador de Werkzeug permite ejecutar
    # codigo arbitrario: solo con FLASK_DEBUG=1 y en 127.0.0.1 por defecto.
    depurar = os.environ.get("FLASK_DEBUG") == "1"
    socketio.run(
        app,
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=5000,
        debug=depurar,
        allow_unsafe_werkzeug=depurar,
    )
