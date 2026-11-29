"""Video de los ejercicios: la subida del archivo que graba el navegador y, para el kinesiólogo, verlo y descargarlo.

SUBIR. El navegador graba su propia cámara y sube UN archivo por serie con el ticket que el servidor le dio al iniciar la sesión
(``socket_events``). Aquí no se decide nada con lo que diga el navegador salvo el archivo y la duración: de quién es el video, a qué
ejercicio y sesión pertenece y cuándo vence salen del ticket firmado y de los ajustes. Un video que no se puede guardar nunca debe
molestar a quien hace el ejercicio: el navegador ignora cualquier respuesta que no sea un 200, así que aquí solo importa ser estricto.

VER Y DESCARGAR. Solo el kinesiólogo DEL PACIENTE (no el administrador, no la persona mayor, no otro kinesiólogo) y solo mientras el
video no venció. Todo el que no cumple recibe 404, como si la grabación no existiera (cambiar el número de la dirección no enseña
nada); sin sesión, el login; vencida, 410 aunque la purga no haya corrido (``grabaciones.esta_vigente``); también 410 si la fila sigue pero
su archivo ya no está en el almacén (el 503 queda solo para un almacén que no responde). El archivo sale por la aplicación, nunca por una
dirección del almacén, con el tipo que dice la FILA (jamás el que pida la petición), ``nosniff`` y sin caché. Cada vista, reproducción y
descarga queda en la auditoría con el paciente (``marcar_paciente``).
"""

import io
import logging
from datetime import datetime, timezone
from functools import wraps

from flask import Blueprint, abort, current_app, jsonify, request, send_file
from flask_login import current_user, login_required

from app.auditoria import marcar_paciente
from app.auth import puede_acceder_paciente, roles_required
from app.constants import ROL_PACIENTE
from app.pagina import pagina
from app.repositories import get_repo
from app.services import almacen_video, grabaciones, historial
from app.settings import get_settings

log = logging.getLogger(__name__)
bp = Blueprint("grabaciones", __name__)

# Por qué no se guardó (``grabaciones.MOTIVOS``) -> estado HTTP. «ya_subida» es 204 y lo resuelve la ruta.
ESTADOS = {"ticket": 401, "formato": 415, "vacio": 400, "demasiado_grande": 413, "sin_autorizacion": 403, "desactivado": 403,
           "almacen": 503, "base": 503}


def _ahora():
    return datetime.now(timezone.utc)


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
    marcar_paciente(ticket["paciente"])                                                # la auditoría dice de qué paciente era el video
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


# ---------------------------------------------------------------------------------------------------- ver y descargar
# El número más grande que cabe en el ``bigint`` de la base: un id mayor no puede existir (y la base fallaría en vez de decir «no hay»).
_ID = "<int(max=9223372036854775807):id_grabacion>"


def _solo_kinesiologo(vista):
    """Como ``roles_required("Kinesiologo")`` pero cualquier otro rol recibe 404 y no 403: no se confirma que el video existe."""
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if getattr(current_user, "rol", None) != "Kinesiologo":
            abort(404)
        return vista(*args, **kwargs)
    envoltura.roles_permitidos = ("Kinesiologo",)        # lo lee app/pagina.py: la pantalla de otro rol no recibe estas rutas
    return envoltura


def _grabacion_del_kinesiologo(id_grabacion):
    """La fila, si el usuario es el kinesiólogo de ese paciente y el video sigue vigente; si no, aborta (404 o 410)."""
    fila = get_repo().get_grabacion(id_grabacion)
    if fila is None:
        abort(404)
    marcar_paciente(fila.get("fk_id_paciente"))          # antes de decidir: un intento ajeno también queda con su paciente
    if not puede_acceder_paciente(fila.get("fk_id_paciente")):
        abort(404)
    if not grabaciones.esta_vigente(fila, _ahora()):
        abort(410)
    return fila


def _servir(fila, *, adjunto):
    """El archivo, con ``Range`` (206) para que el reproductor pueda saltar. Tipo fijo de la fila y sin caché."""
    tipo = almacen_video.normalizar_mime(fila.get("mime"))
    if tipo not in almacen_video.EXTENSIONES:                           # la base lo impide con un check; no se sirve nada raro
        log.error("La grabación %s tiene un tipo que no es video (%r)", fila.get("id"), fila.get("mime"))
        abort(404)
    try:
        datos = almacen_video.get_almacen().bajar(fila["ruta"])
    except almacen_video.ArchivoAusente:
        # El almacén responde, pero el archivo ya no está (la fila sigue viva): no es una caída, y reintentar no lo trae de vuelta.
        log.error("La grabación %s tiene fila pero su archivo ya no está en el almacén", fila.get("id"))
        abort(410)
    except Exception:
        log.exception("No se pudo traer el video %s del almacén", fila.get("id"))
        abort(503)
    respuesta = send_file(io.BytesIO(datos), mimetype=tipo, as_attachment=adjunto, download_name=grabaciones.nombre_de_descarga(fila),
                          conditional=True, etag=False, max_age=0)
    respuesta.headers["Content-Type"] = tipo
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Cache-Control"] = "private, no-store"            # un video de salud no se queda en ningún caché
    return respuesta


@bp.route(f"/grabaciones/{_ID}", methods=["GET"])
@login_required
@_solo_kinesiologo
def ver(id_grabacion):
    """La página del video: reproductor, ejercicio, fecha y cuándo se elimina."""
    fila = _grabacion_del_kinesiologo(id_grabacion)
    repo = get_repo()
    paciente = repo.get_paciente(fila["fk_id_paciente"]) or {}
    ejercicio = repo.get_ejercicio(fila["fk_id_ejercicio"]) or {}
    duracion = fila.get("duracion")
    return pagina("VerGrabacion", "Video del ejercicio", css=["css/paciente.css", "css/grabacion.css"], grabacion={
        "id": fila["id"], "id_paciente": fila["fk_id_paciente"], "paciente": paciente.get("nombre_completo") or "Paciente",
        "ejercicio": ejercicio.get("nombre") or "Ejercicio", "creado_en": fila.get("creado_en"),
        "duracion": historial.duracion_texto(duracion) if duracion is not None else "", "elimina": grabaciones.dia_de_eliminacion(fila)})


@bp.route(f"/grabaciones/{_ID}/archivo", methods=["GET"])
@login_required
@_solo_kinesiologo
def archivo(id_grabacion):
    """El video para el reproductor de la página (en línea, con ``Range``)."""
    return _servir(_grabacion_del_kinesiologo(id_grabacion), adjunto=False)


@bp.route(f"/grabaciones/{_ID}/descargar", methods=["GET"])
@login_required
@_solo_kinesiologo
def descargar(id_grabacion):
    """El video como descarga (``Content-Disposition: attachment``) con un nombre armado solo con números y la fecha."""
    return _servir(_grabacion_del_kinesiologo(id_grabacion), adjunto=True)
