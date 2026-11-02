"""Retroalimentacion en tiempo real.

La camara la captura el navegador (getUserMedia) y envia los frames por
WebSocket; el procesamiento ocurre en ``app/socket_events.py``. Las rutas
``/video_feed`` y ``/dibujar_articulacion`` (VideoCapture en el servidor) se
retiraron: no funcionan en un contenedor Docker sin acceso a la camara.
"""

from flask import Blueprint
from flask_login import login_required

from app.auth import roles_required
from app.pagina import SCRIPTS_CAMARA, pagina, videos_de_ayuda
from app.services import frases_guia

bp = Blueprint("vision", __name__)


@bp.route("/video_template", methods=["GET", "POST"])
@login_required
@roles_required("Administrador", "Kinesiologo")      # modo libre del profesional; la persona mayor tiene su propia pantalla
def camara():
    return pagina("EvaluacionKine", "Retroalimentación en tiempo real", css=["css/camara.css"], scripts=SCRIPTS_CAMARA,
                  contexto=None, token=None, frases=frases_guia.para_el_navegador(), videos=videos_de_ayuda())
