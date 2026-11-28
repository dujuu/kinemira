"""Video de los ejercicios: la subida del archivo que graba el navegador (ver y descargar los videos va aparte).

El navegador graba su propia cámara y sube UN archivo por serie con el ticket que el servidor le dio al iniciar la sesión
(``socket_events``). Aquí no se decide nada con lo que diga el navegador salvo el archivo y la duración: de quién es el video, a qué
ejercicio y sesión pertenece y cuándo vence salen del ticket firmado y de los ajustes. Un video que no se puede guardar nunca debe
molestar a quien hace el ejercicio: el navegador ignora cualquier respuesta que no sea un 200, así que aquí solo importa ser estricto.
"""

import logging
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required

from app.auth import roles_required
from app.constants import ROL_PACIENTE
from app.repositories import get_repo
from app.services import almacen_video, grabaciones
from app.settings import get_settings

log = logging.getLogger(__name__)
bp = Blueprint("grabaciones", __name__)

# Por qué no se guardó (``grabaciones.MOTIVOS``) -> estado HTTP. «ya_subida» es 204 y lo resuelve la ruta.
ESTADOS = {"ticket": 401, "formato": 415, "vacio": 400, "demasiado_grande": 413, "sin_autorizacion": 403, "desactivado": 403,
           "almacen": 503, "base": 503}


def _no_guardado(motivo):
    return jsonify({"ok": False, "motivo": motivo}), ESTADOS[motivo]


@bp.route("/grabaciones/subir", methods=["POST"])
@login_required
@roles_required("Kinesiologo", ROL_PACIENTE)
def subir():
    """POST multipart ``ticket``, ``video`` y ``duracion`` -> 200 si se guardó, 204 si esa sesión ya tenía su video.

    Antes de llegar aquí, ``app/seguridad.py`` ya acotó el largo del cuerpo (la verificación CSRF lee el formulario entero, así que el
    tope tiene que ir antes que ella)."""
    ticket = grabaciones.verificar_ticket(current_app.secret_key, request.form.get("ticket"), current_user.get_id())
    if ticket is None:
        return _no_guardado("ticket")
    repo, almacen, ahora = get_repo(), almacen_video.get_almacen(), datetime.now(timezone.utc)
    try:
        return _guardar(repo, almacen, ticket, ahora)
    finally:
        grabaciones.purgar_si_toca(repo, almacen, ahora)         # nunca lanza; lo vencido se libera con el uso, sin esperar al cron


def _guardar(repo, almacen, ticket, ahora):
    if not get_settings().grabaciones_activas:
        return _no_guardado("desactivado")
    archivo = request.files.get("video")
    if archivo is None:
        return _no_guardado("vacio")
    mime = archivo.mimetype
    if not grabaciones.mime_permitido(mime):
        return _no_guardado("formato")
    # Se lee a lo más un byte por encima del tope: si pesa más, ``guardar`` lo rechaza sin que se cargue de más.
    datos = archivo.stream.read(grabaciones.bytes_maximos() + 1)
    if datos and not grabaciones.contenido_coincide(datos, mime):
        return _no_guardado("formato")
    _, motivo = grabaciones.guardar(repo, almacen, ticket, datos, mime, request.form.get("duracion"), ahora)
    if motivo is None:
        return jsonify({"ok": True})
    if motivo == "ya_subida":
        return "", 204
    if motivo in ("almacen", "base"):
        log.warning("No se guardó el video de la sesión %s (%s)", ticket["sesion_camara"], motivo)
    return _no_guardado(motivo)
