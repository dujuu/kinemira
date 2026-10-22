"""Retroalimentacion en tiempo real.

La camara la captura el navegador (getUserMedia) y envia los frames por
WebSocket; el procesamiento ocurre en ``app/socket_events.py``. Las rutas
``/video_feed`` y ``/dibujar_articulacion`` (VideoCapture en el servidor) se
retiraron: no funcionan en un contenedor Docker sin acceso a la camara.
"""

from flask import Blueprint, render_template
from flask_login import login_required

bp = Blueprint("vision", __name__)


@bp.route("/video_template", methods=["GET", "POST"])
@login_required
def camara():
    return render_template("views/kine/cam.html", contexto=None, token=None)
