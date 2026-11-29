"""Retroalimentacion en tiempo real.

La camara la captura el navegador (getUserMedia) y envia los frames por
WebSocket; el procesamiento ocurre en ``app/socket_events.py``. Las rutas
``/video_feed`` y ``/dibujar_articulacion`` (VideoCapture en el servidor) se
retiraron: no funcionan en un contenedor Docker sin acceso a la camara.

La pantalla de tiempo real tiene dos formas de uso. Sin paciente (el modo libre) solo prueba la camara y no guarda nada. Con un paciente
elegido, el kinesiologo pide aqui la sesion (``sesion_asignada``): el servidor comprueba que la ficha es suya y esta activa, decide que
ejercicio de la biblioteca se mide y firma un token con ``modo = 'presencial'``. De ahi en adelante es la misma ruta que cualquier
evaluacion con token: el canal de tiempo real guarda el resultado en ``Registros`` a nombre de ese paciente.
"""

import logging

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required

from app.auditoria import marcar_paciente
from app.auth import puede_acceder_paciente, roles_required
from app.constants import EJERCICIOS_CAMARA
from app.pagina import SCRIPTS_CAMARA, pagina, videos_de_ayuda
from app.repositories import get_repo
from app.services import evaluacion, frases_guia
from app.utils.texto import normalizar

log = logging.getLogger(__name__)
bp = Blueprint("vision", __name__)

_MAX_ID = 2 ** 31 - 1                    # el mayor id que se busca y se anota en la auditoria: ``Auditoria.paciente_id`` es ``integer``
_MAX_BIGINT = 2 ** 63 - 1                # el mayor ``bigint``: un numero mayor ni siquiera puede ser un id
SIN_EJERCICIO = "Ese movimiento aún no está en la biblioteca de ejercicios. Pide a un administrador que lo asocie en Ejercicios."


def _pacientes_para_elegir():
    """Los pacientes ACTIVOS del kinesiologo, solo ``id_paciente`` y ``nombre_completo``, por orden alfabetico.

    Es lo unico de ellos que la pantalla necesita (el selector y el aviso «Se guardara en la ficha de ...»). Vacio para el administrador (no
    asigna) y si la lista no se puede leer: el modo libre no depende de la base y no debe caerse por esto."""
    if getattr(current_user, "rol", None) != "Kinesiologo":
        return []
    try:
        filas = get_repo().listar_pacientes_de(current_user.id)
    except Exception:
        log.exception("No se pudo leer la lista de pacientes para la evaluacion en vivo")
        return []
    pacientes = [{"id_paciente": p["id_paciente"], "nombre_completo": p.get("nombre_completo") or ""} for p in filas]
    return sorted(pacientes, key=lambda p: normalizar(p["nombre_completo"]))


def _movimientos_en_biblioteca():
    """Los movimientos de la camara que tienen ejercicio en la biblioteca: los unicos que se le pueden asignar a un paciente (la ruta usa la
    misma biblioteca). La pantalla marca los demas. ``None`` (no ``[]``) si no se pudo leer: «no se sabe», y la pantalla no marca nada."""
    try:
        return [m for m in get_repo().listar_movimientos_con_ejercicio() if m in dict(EJERCICIOS_CAMARA)]
    except Exception:
        log.exception("No se pudo leer que movimientos tienen ejercicio en la biblioteca")
        return None


@bp.route("/video_template", methods=["GET", "POST"])
@login_required
@roles_required("Administrador", "Kinesiologo")      # modo libre del profesional; la persona mayor tiene su propia pantalla
def camara():
    pacientes = _pacientes_para_elegir()
    return pagina("EvaluacionKine", "Retroalimentación en tiempo real", css=["css/camara.css"], scripts=SCRIPTS_CAMARA,
                  contexto=None, token=None, pacientes=pacientes, movimientos_en_biblioteca=_movimientos_en_biblioteca() if pacientes else None,
                  frases=frases_guia.para_el_navegador(), videos=videos_de_ayuda())


def _es_un_id(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and 0 < valor <= _MAX_BIGINT


def _sin_sesion(mensaje, estado):
    return jsonify({"mensaje": mensaje}), estado


@bp.route("/evaluacion/en-vivo/sesion", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def sesion_asignada():
    """POST JSON ``{id_paciente, tipo}`` -> ``{token, paciente}``: la sesion de tiempo real de ESE paciente, medida como ``tipo``.

    Del navegador solo salen el paciente y el movimiento; nada mas se toma de el. El paciente tiene que ser del kinesiologo y estar activo
    (si no, 404 igual que una ficha que no existe: no se confirma cual hay), el ejercicio es el primero de la biblioteca que la camara mide
    como ``tipo`` (si no hay, 422: no se inventa uno) y el modo es siempre «presencial». El intento queda en la auditoria con el paciente
    pedido, tambien cuando se rechaza."""
    datos = request.get_json(silent=True)
    datos = datos if isinstance(datos, dict) else {}
    id_paciente, tipo = datos.get("id_paciente"), datos.get("tipo")
    if not _es_un_id(id_paciente) or not isinstance(tipo, str) or not tipo:
        return _sin_sesion("Elige un paciente y un movimiento.", 400)
    if id_paciente > _MAX_ID:
        # Ninguna ficha llega tan lejos y la auditoria no guarda un numero asi en su columna: es un «no existe» (404) sin tocar la base. El intento
        # igual queda en la auditoria (usuario, ip, 404), sin paciente, y el numero pedido queda en el registro del servidor.
        log.warning("Evaluacion en vivo pedida con un id de paciente fuera de rango (%d) por el usuario %s", id_paciente, current_user.id)
        return _sin_sesion("No encontramos a ese paciente.", 404)
    marcar_paciente(id_paciente)
    repo = get_repo()
    paciente = repo.get_paciente(id_paciente) if puede_acceder_paciente(id_paciente) else None
    if paciente is None:
        return _sin_sesion("No encontramos a ese paciente.", 404)
    ejercicio = repo.get_ejercicio_de_movimiento(tipo) if tipo in dict(EJERCICIOS_CAMARA) else None
    if ejercicio is None:
        return _sin_sesion(SIN_EJERCICIO, 422)
    token = evaluacion.emitir(
        current_app.secret_key, usuario=current_user.id, paciente=paciente["id_paciente"], ejercicio=ejercicio["id"], tipo=tipo,
        modo=evaluacion.MODO_PRESENCIAL,
        autoriza_video=True if paciente.get("autoriza_video") else None)          # ya cargo la ficha: la bandera evita leerla al iniciar la sesion
    return jsonify({"token": token, "paciente": {"id_paciente": paciente["id_paciente"], "nombre_completo": paciente.get("nombre_completo")}})
