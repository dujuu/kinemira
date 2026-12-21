"""Piezas compartidas por la sesion de la persona mayor (autoguiada) y la del kinesiologo (supervisada).

Las dos conducen el MISMO recorrido de la capsula; cambia quien la controla y que datos se muestran. Aqui vive lo que
es igual: cargar el plan de hoy, entregarlo al navegador y atender las dos llamadas JSON de cada serie (pedir su token y
registrar las series que no cuenta la camara)."""

import logging
import os

from flask import current_app, jsonify, request, url_for
from flask_login import current_user

from app.repositories import get_repo
from app.services import evaluacion, frases_guia, plan_paciente, progreso, recorrido, sesion_capsula
from app.utils import formato

log = logging.getLogger(__name__)


def _existe_video(ruta):
    return os.path.isfile(os.path.join(current_app.static_folder, ruta))


def cargar_plan(id_paciente):
    """Plan de hoy del paciente (None si no tiene una capsula vigente)."""
    return plan_paciente.plan_de_hoy(get_repo(), id_paciente, formato.hoy(), _existe_video)


def plan_cliente(plan, permite_saltar=False):
    return recorrido.para_el_cliente(plan["pasos"], plan["resumen"], lambda ruta: url_for("static", filename=ruta),
                                     permite_saltar=permite_saltar)


def _json():
    datos = request.get_json(silent=True)
    return datos if isinstance(datos, dict) else {}


def _entero(valor):
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def responder_token(id_paciente, modo, paciente=None):
    """POST JSON ``{indice, serie, lado}`` -> ``{token}``: el servidor decide que ejercicio se mide, a partir del plan de hoy.

    ``paciente`` es la ficha que la ruta YA cargo (la de la persona mayor): de ella sale si autoriza el video, que viaja en el token para
    que el canal de tiempo real no tenga que leer la base al iniciar la serie. Sin ficha (la sesion supervisada, que no graba) no hay bandera."""
    datos = _json()
    plan = cargar_plan(id_paciente)
    if plan is None:
        return jsonify({"mensaje": "No hay una cápsula vigente."}), 409
    paso = sesion_capsula.paso_de(plan, _entero(datos.get("indice")))
    serie, lado = _entero(datos.get("serie")), _entero(datos.get("lado")) or 1
    if paso is None or not sesion_capsula.serie_valida(paso, serie) or not 1 <= lado <= paso["lados"]:
        return jsonify({"mensaje": "Ese ejercicio no está en tu cápsula."}), 400
    if datos.get("sin_camara") is True and paso["tipo"] == "camara":
        # La camara no sirvio: el ejercicio se hace como declarado, con el total de repeticiones de ambos lados.
        paso = {**paso, "tipo": "declarado", "cantidad": paso["objetivo_camara"], "lados": 1}
    token = sesion_capsula.emitir_token(current_app.secret_key, plan, paso, serie, lado, usuario=current_user.get_id(), modo=modo,
                                        autoriza_video=bool(paciente and paciente.get("autoriza_video")))
    return jsonify({"token": token})


def _plan_cambio_desde_el_token(token):
    """True si el token es valido pero la asignacion o el ejercicio al que apunta ya no estan en el plan de hoy (el
    kinesiologo quito o cambio la capsula mientras la persona hacia la serie): guardar apuntaria a algo que ya no existe."""
    ctx = evaluacion.verificar(current_app.secret_key, token, current_user.get_id(), max_age=6 * 3600)
    if ctx is None or ctx.get("asignacion") is None:
        return False          # un token que no sirve se rechaza mas abajo, con su propio mensaje
    plan = cargar_plan(ctx["paciente"])
    return (plan is None or str(plan["asignacion"]["id"]) != str(ctx["asignacion"])
            or all(str(p["id_item"]) != str(ctx.get("item_capsula")) for p in plan["pasos"]))


def responder_paso(modo):
    """POST JSON ``{token}`` -> registra la serie de tiempo o declarada. No acepta ningun valor del navegador."""
    datos = _json()
    token = datos.get("token")
    if _plan_cambio_desde_el_token(token):
        return jsonify({"mensaje": "Tu kinesiólogo cambió tus ejercicios. Vuelve al inicio para ver lo nuevo."}), 409
    try:
        fila, creado = sesion_capsula.registrar_sin_camara(get_repo().como_servicio(), current_app.secret_key, token, current_user.get_id())
    except Exception:
        log.exception("Error al guardar una serie sin camara")
        return jsonify({"mensaje": "No pudimos guardar este ejercicio."}), 500
    if fila is None:
        mensajes = {"token": "Esta sesión ya no sirve. Vuelve a empezar.", "tipo": "Este ejercicio se mide con la cámara.",
                    "muy_corto": "Aún no pasó el tiempo del ejercicio."}
        return jsonify({"mensaje": mensajes.get(creado, "No se pudo guardar.")}), 400
    if fila.get("modo") != modo:
        return jsonify({"mensaje": "Esta sesión no corresponde."}), 400
    logro = None
    try:
        logro = progreso.logro_de(get_repo().como_servicio(), frases_guia.cargar(), fila, plan_paciente.inicio_de_hoy())
    except Exception:
        log.exception("No se pudo comparar la serie con la anterior")
    return jsonify({"guardado": True, "nuevo": bool(creado), "logro": logro})
