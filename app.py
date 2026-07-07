# Importación de app:
from app import app, socketio
from config import config

# Ejecución de la aplicación:
if __name__ == '__main__':
    app.config.from_object(config['development'])
    # ADAPTACIÓN: se usa socketio.run() en vez de app.run() para servir tanto
    # las rutas HTTP normales como el canal WebSocket de retroalimentación
    # de cámara (ver app/socket_events.py).
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)