"""Video de los ejercicios: ticket firmado, vencimiento a los 14 días, guardado y purga (sin Flask; solo los ajustes).

El navegador graba su propia cámara y sube UN archivo por ejercicio con un ticket que el servidor emitió al iniciar la sesión
(mismo patrón que el token de evaluación): el ticket ata usuario, paciente, ejercicio y sesión, así que el navegador no puede
elegir a qué paciente ni a qué sesión pertenece lo que sube. El video se guarda en un bucket privado y la fila de
``Grabaciones`` dice de quién es y cuándo vence (``creado_en + GRABACIONES_DIAS``). Lo vencido no se sirve aunque la purga no
haya corrido (``Repositorio.listar_grabaciones_de``); la purga solo libera el espacio.
"""

import logging
import math
import threading
from datetime import datetime, timedelta, timezone

from itsdangerous import BadData, URLSafeTimedSerializer

from app.services import almacen_video
from app.settings import get_settings
from app.utils.formato import ZONA

log = logging.getLogger("grabaciones")

SAL = "grabacion-video"                  # distinta de la del token de evaluación: uno no sirve en lugar del otro
VIGENCIA_SEGUNDOS = 6 * 3600             # lo que dura una sesión de ejercicio, con holgura
CLAVES = ("usuario", "paciente", "ejercicio", "sesion_camara")
DURACION_MAXIMA = 6 * 3600               # segundos: más que esto no es una grabación creíble
# Cuánto graba el navegador (el mismo número está en static/js/nucleo/grabador.js). El servidor le dice cuántos segundos puede
# grabar para que, a ese ritmo, el archivo quepa en GRABACIONES_MAX_MB con holgura (el codificador no respeta el ritmo al milímetro).
BITS_POR_SEGUNDO = 600_000
HOLGURA_DEL_TAMANO = 0.7
MAX_SEGUNDOS_POR_VIDEO = 600             # aunque el tope de tamaño dé para más: una serie de ejercicio no dura tanto
MARGEN_DEL_CUERPO = 64 * 1024            # lo que ocupan el borde del multipart y los demás campos además del video
TOPE_SIN_SESION = 64 * 1024              # lo máximo que se lee de una subida sin sesión (el rechazo no necesita el cuerpo)
INTERVALO_PURGA = timedelta(hours=1)
LIMITE_EN_PETICION = 50                  # una purga dentro de una petición no se demora; el comando del cron barre todo

# Por qué ``guardar`` no guardó (el ``motivo`` de su respuesta; ``None`` = guardada ahora, ``"ya_subida"`` = ya estaba).
MOTIVOS = ("desactivado", "ticket", "formato", "vacio", "demasiado_grande", "sin_autorizacion", "ya_subida", "almacen", "base")

_candado = threading.Lock()
_ultima_purga = None


# ------------------------------------------------------------------------------------------------------- ticket

def _serializador(secreto):
    return URLSafeTimedSerializer(secreto, salt=SAL)


def _entero(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _ticket_completo(datos):
    return (isinstance(datos, dict) and all(k in datos for k in CLAVES) and _entero(datos["paciente"])
            and _entero(datos["ejercicio"]) and almacen_video.sesion_valida(datos["sesion_camara"]))


def emitir_ticket(secreto, *, usuario, paciente, ejercicio, sesion_camara):
    """Ticket firmado para subir el video de UNA sesión de cámara. Solo se emite si el paciente autoriza video."""
    return _serializador(secreto).dumps(
        {"usuario": usuario, "paciente": paciente, "ejercicio": ejercicio, "sesion_camara": sesion_camara})


def verificar_ticket(secreto, ticket, usuario, max_age=VIGENCIA_SEGUNDOS):
    """Los datos del ticket si la firma es válida, no venció (6 h) y es del ``usuario``; si no, None."""
    if not ticket or not isinstance(ticket, str):
        return None
    try:
        datos = _serializador(secreto).loads(ticket, max_age=max_age)
    except BadData:                      # firma mala, vencido, mal formado: todo es «no sirve»
        return None
    if not _ticket_completo(datos) or str(datos["usuario"]) != str(usuario):
        return None
    return datos


# --------------------------------------------------------------------------------------------------- vencimiento

def vence_en(ahora, dias=None):
    """Instante (UTC) en que vence una grabación hecha en ``ahora``: 14 días después por defecto (``GRABACIONES_DIAS``)."""
    dias = get_settings().grabaciones_dias if dias is None else dias
    return _utc(ahora) + timedelta(days=dias)


def _instante(valor):
    """Instante UTC de un ``timestamptz`` (texto ISO-8601, con «Z» o sin zona = UTC) o de un datetime; None si no se entiende."""
    if isinstance(valor, str):
        try:
            valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        except ValueError:
            return None
    return _utc(valor) if isinstance(valor, datetime) else None


def esta_vigente(fila, ahora):
    """¿La grabación todavía se puede servir? Solo si ``eliminar_en`` es POSTERIOR a ``ahora``: en el instante en que vence ya no existe.

    Es la misma regla que ``listar_grabaciones_de`` (``eliminar_en > ahora``) y la contraria de la purga (``eliminar_en <= ahora``).
    ``get_grabacion`` devuelve las vencidas a propósito (para poder decir 410), así que quien sirva el archivo tiene que preguntar
    aquí: un video vencido no se sirve aunque la purga no haya corrido. Si la fecha falta o no se entiende, no se sirve."""
    vence = _instante((fila or {}).get("eliminar_en"))
    return vence is not None and vence > _utc(ahora)


def dia_de_eliminacion(fila):
    """«dd/mm» en que se elimina el video, en hora de Chile (el día que la persona ve en su calendario); vacío si no hay fecha."""
    vence = _instante((fila or {}).get("eliminar_en"))
    return vence.astimezone(ZONA).strftime("%d/%m") if vence else ""


def nombre_de_descarga(fila):
    """Nombre del archivo que se descarga: ``video-paciente-<id>-ejercicio-<id>-<aaaa-mm-dd>.<webm|mp4>``.

    Solo números, la fecha en que se hizo (en hora de Chile) y la extensión que corresponde al tipo permitido: ningún texto que
    haya escrito una persona (nombre del paciente o del ejercicio, ruta, sesión) llega a la cabecera ``Content-Disposition``."""
    creado = _instante((fila or {}).get("creado_en"))
    dia = creado.astimezone(ZONA).strftime("%Y-%m-%d") if creado else "sin-fecha"
    extension = almacen_video.EXTENSIONES.get(almacen_video.normalizar_mime(fila.get("mime")), "bin")
    return f"video-paciente-{int(fila['fk_id_paciente'])}-ejercicio-{int(fila['fk_id_ejercicio'])}-{dia}.{extension}"


def autorizacion(actual, quiere, ahora):
    """La casilla «autoriza que se grabe video»: ``(campos, cambio)``.

    ``actual`` es la ficha como está hoy (None si es un paciente nuevo) y ``quiere`` lo que dice la casilla. ``campos`` es lo que hay
    que guardar en ``Pacientes`` (vacío si no cambió nada) y ``cambio`` es ``"autorizada"``, ``"retirada"`` o None.

    ``autoriza_video_en`` es desde cuándo está autorizado: se pone al encender, se CONSERVA mientras siga encendida (guardar otros
    datos de la ficha no lo mueve) y se BORRA al apagar, para que la ficha nunca diga «autoriza» y «desde» a la vez que «no». La
    historia de cada cambio (quién y cuándo) queda en la auditoría. Apagarla no borra nada de lo ya grabado: esos videos siguen su
    plazo de ``GRABACIONES_DIAS``."""
    antes = bool((actual or {}).get("autoriza_video"))
    if quiere and not antes:
        return {"autoriza_video": True, "autoriza_video_en": _utc(ahora).isoformat()}, "autorizada"
    if antes and not quiere:
        return {"autoriza_video": False, "autoriza_video_en": None}, "retirada"
    return {}, None


def max_segundos():
    """Segundos que el navegador puede grabar por video: lo que cabe en ``GRABACIONES_MAX_MB`` a ``BITS_POR_SEGUNDO``, con holgura."""
    cabe = get_settings().grabaciones_max_mb * 1024 * 1024 * 8 * HOLGURA_DEL_TAMANO / BITS_POR_SEGUNDO
    return max(1, int(min(MAX_SEGUNDOS_POR_VIDEO, cabe)))


def bytes_maximos():
    """Lo que puede pesar un video (``GRABACIONES_MAX_MB``)."""
    return get_settings().grabaciones_max_mb * 1024 * 1024


def tope_de_subida(autenticado=True):
    """Lo que puede pesar el CUERPO de una subida: el video más el borde del multipart y el ticket. Lo que declare pesar más se
    rechaza (413) sin leerlo. Sin sesión (``autenticado=False``) solo cabe un cuerpo diminuto: no hay video que recibir de nadie que ni
    siquiera inició sesión, y leer 30 MB antes de decirle que no sería trabajo regalado."""
    return bytes_maximos() + MARGEN_DEL_CUERPO if autenticado else TOPE_SIN_SESION


def _utc(instante):
    return (instante if instante.tzinfo else instante.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


# -------------------------------------------------------------------------------------------------------- guardar

def mime_permitido(mime):
    """Solo ``video/webm`` y ``video/mp4`` (el navegador puede agregar ``;codecs=...``, que no cuenta)."""
    return almacen_video.normalizar_mime(mime) in almacen_video.EXTENSIONES


_CAJAS_MP4 = (b"ftyp", b"styp", b"moov", b"mdat", b"free", b"skip", b"wide")      # con lo que puede empezar un MP4 (ISO BMFF)


def contenido_coincide(datos, mime):
    """¿Los primeros bytes son de lo que dice el tipo? Un WebM empieza con la marca EBML y un MP4 con una caja (casi siempre
    ``ftyp``). Un navegador de verdad siempre cumple; sirve para no guardar como video un HTML con el tipo cambiado."""
    tipo = almacen_video.normalizar_mime(mime)
    cabeza = bytes(datos[:12])
    if tipo == "video/webm":
        return cabeza[:4] == b"\x1a\x45\xdf\xa3"
    if tipo == "video/mp4":
        return cabeza[4:8] in _CAJAS_MP4
    return False


def _duracion(valor):
    """Segundos con un decimal; None si el navegador mandó algo que no es creíble (no se inventa)."""
    if isinstance(valor, bool):
        return None
    try:
        segundos = float(valor)
    except (TypeError, ValueError):
        return None
    return round(segundos, 1) if math.isfinite(segundos) and 0 <= segundos <= DURACION_MAXIMA else None


def guardar(repo, almacen, ticket, datos, mime, duracion, ahora, *, max_bytes=None):
    """Guarda el video de una sesión: sube el archivo y deja la fila. Devuelve ``(fila, motivo)``.

    ``ticket`` es lo que devolvió ``verificar_ticket`` (nunca algo que mande el navegador). El paciente y la ruta salen del
    ticket; el archivo se rechaza si no es WebM o MP4, está vacío o pasa de ``GRABACIONES_MAX_MB``, y el paciente tiene que
    seguir autorizando el video (pudo retirarlo después de emitido el ticket). ``motivo`` es ``None`` si se guardó ahora,
    ``"ya_subida"`` si esa sesión ya tenía su video (se devuelve el que había, si ya tiene fila, y no se toca el archivo) o uno de ``MOTIVOS``
    si no se guardó nada: nunca queda un archivo sin fila ni una fila sin archivo."""
    ajustes = get_settings()
    if not ajustes.grabaciones_activas:
        return None, "desactivado"
    if not _ticket_completo(ticket):
        return None, "ticket"
    tipo = almacen_video.normalizar_mime(mime)
    if tipo not in almacen_video.EXTENSIONES:
        return None, "formato"
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        return None, "vacio"
    if len(datos) > (bytes_maximos() if max_bytes is None else max_bytes):
        return None, "demasiado_grande"

    repo = repo.como_servicio()          # el ticket firmado ya dijo de quién es: no hay identidad de usuario que lo respalde
    paciente = repo.get_paciente(ticket["paciente"])
    if not paciente or not paciente.get("autoriza_video"):
        return None, "sin_autorizacion"
    existente = repo.get_grabacion_de_sesion(ticket["sesion_camara"])
    if existente:
        # Un ticket reutilizado no reemplaza el video; y una sesión de otro paciente no se reasigna.
        return (existente, "ya_subida") if existente.get("fk_id_paciente") == ticket["paciente"] else (None, "ticket")

    ruta = almacen_video.ruta_de(ticket["paciente"], ticket["sesion_camara"], tipo)
    try:
        almacen.subir(ruta, bytes(datos), tipo)
    except almacen_video.YaExiste:
        # Otro envío de esta misma sesión pasó la comprobación de arriba al mismo tiempo y subió primero: su archivo no se pisa y la
        # fila es la suya (puede que todavía no la haya insertado; no es asunto de este envío).
        existente = repo.get_grabacion_de_sesion(ticket["sesion_camara"])
        if existente and existente.get("fk_id_paciente") != ticket["paciente"]:
            return None, "ticket"
        return existente, "ya_subida"
    except Exception:
        log.exception("No se pudo subir el video de la sesión %s", ticket["sesion_camara"])
        return None, "almacen"
    instante = _utc(ahora)
    fila = {"fk_id_paciente": ticket["paciente"], "fk_id_usuario": ticket["usuario"], "fk_id_ejercicio": ticket["ejercicio"],
            "sesion_camara": ticket["sesion_camara"], "ruta": ruta, "mime": tipo, "bytes": len(datos),
            "duracion": _duracion(duracion), "creado_en": instante.isoformat(), "eliminar_en": vence_en(instante).isoformat()}
    try:
        guardada, creada = repo.guardar_grabacion(fila)
    except Exception:
        log.exception("No se pudo registrar el video de la sesión %s; se borra el archivo", ticket["sesion_camara"])
        _borrar_sin_error(almacen, ruta)
        return None, "base"
    if guardada is None:
        return None, "base"
    return guardada, (None if creada else "ya_subida")


def _borrar_sin_error(almacen, ruta):
    try:
        almacen.borrar(ruta)
    except Exception:
        log.exception("No se pudo borrar el archivo %s que quedó sin fila", ruta)


# --------------------------------------------------------------------------------------------------------- purga

def purgar(repo, almacen, ahora, limite=200, *, simular=False, intentadas=None):
    """Borra el archivo y la fila de hasta ``limite`` grabaciones vencidas; devuelve ``(borradas, fallidas)``.

    El archivo se borra primero: si falla, la fila queda (vencida, así que ya no se sirve) y el próximo pase lo reintenta; nunca
    queda un archivo sin fila. Repetirla no hace daño. Con ``simular`` solo cuenta lo que borraría: ``(cuántas, 0)``.

    ``intentadas``: conjunto de ids para varias rondas seguidas (el comando de la purga). Lo que ya contiene no se vuelve a pedir y
    lo que falla se agrega: una fila que falla siempre se cuenta una sola vez y no tapa a las que vienen detrás."""
    vencidas = (repo.listar_grabaciones_vencidas(ahora, limite, intentadas) if intentadas
                else repo.listar_grabaciones_vencidas(ahora, limite))
    if simular:
        return len(vencidas), 0
    borradas = fallidas = 0
    for fila in vencidas:
        try:
            almacen.borrar(fila["ruta"])
            repo.eliminar_grabacion(fila["id"])
        except Exception:
            fallidas += 1
            if intentadas is not None:
                intentadas.add(fila["id"])
            log.exception("No se pudo purgar la grabación %s", fila.get("id"))
        else:
            borradas += 1
    return borradas, fallidas


def purgar_si_toca(repo, almacen, ahora):
    """Purga, pero a lo más una vez por hora por proceso. No lanza nunca: se llama al subir y al listar, y eso no puede fallar
    por la purga. Devuelve ``(borradas, fallidas)`` si corrió y None si no tocaba o falló."""
    global _ultima_purga
    try:
        with _candado:
            if _ultima_purga is not None and timedelta(0) <= ahora - _ultima_purga < INTERVALO_PURGA:
                return None
            _ultima_purga = ahora
        return purgar(repo, almacen, ahora, LIMITE_EN_PETICION)
    except Exception:
        log.exception("La purga de grabaciones falló")
        return None


def reiniciar_purga():
    """Olvida cuándo corrió la última purga (para las pruebas: el estado es del proceso)."""
    global _ultima_purga
    with _candado:
        _ultima_purga = None
