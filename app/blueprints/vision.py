"""Retroalimentacion en tiempo real.

La camara la captura el navegador (getUserMedia) y envia los frames por
WebSocket; el procesamiento ocurre en ``app/socket_events.py``. Las rutas
``/video_feed`` y ``/dibujar_articulacion`` (VideoCapture en el servidor) se
retiraron: no funcionan en un contenedor Docker sin acceso a la camara.
"""

from flask import Blueprint, render_template
from flask_login import login_required

from app.auth import roles_required
from app.services import frases_guia

bp = Blueprint("vision", __name__)


@bp.route("/video_template", methods=["GET", "POST"])
@login_required
@roles_required("Administrador", "Kinesiologo")      # modo libre del profesional; la persona mayor tiene su propia pantalla
def camara():
    return render_template("views/kine/cam.html", contexto=None, token=None, frases=frases_guia.para_el_navegador())
