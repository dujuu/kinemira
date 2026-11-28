"""Sesiones de una capsula: tokens por serie y registro de las series sin camara (sin Flask).

Cada serie del recorrido pide al servidor un TOKEN firmado que ata usuario, paciente, capsula, ejercicio, serie y modo:
el navegador no puede declarar que mide otro ejercicio ni a otro paciente. Las series con camara las guarda el canal
de tiempo real (``socket_events``); las de tiempo y las declaradas, ``registrar_sin_camara``."""

import uuid
from datetime import datetime, timezone

from app.services import evaluacion, recorrido, registros

MODOS = ("autoguiado", "supervisado")
HOLGURA_TIEMPO = 0.8        # una cuenta regresiva completa no puede ser mas corta que el 80 % de lo pedido


def paso_de(plan, indice):
    """El paso ``indice`` del plan, o None si no existe."""
    pasos = plan["pasos"]
    return pasos[indice] if isinstance(indice, int) and 0 <= indice < len(pasos) else None


def serie_valida(paso, serie):
    return isinstance(serie, int) and 1 <= serie <= paso["series"]


def objetivo_de(paso):
    """Lo que se pide en una serie: repeticiones totales (camara), segundos (tiempo) o la cantidad declarada."""
    if paso["tipo"] == "camara":
        return paso["objetivo_camara"]
    if paso["tipo"] == "tiempo":
        return paso["cantidad"] * 60 if paso["unidad"] == "minutos" else paso["cantidad"]
    return paso["cantidad"]


def emitir_token(secreto, plan, paso, serie, lado, *, usuario, modo, autoriza_video=False):
    """Token de una serie (y lado) de un paso del plan de hoy. ``autoriza_video``: el paciente lo autoriza (solo cuenta en series con camara)."""
    if modo not in MODOS:
        raise ValueError(f"Modo no valido: {modo}")
    sin_camara = paso["tipo"] != "camara"
    return evaluacion.emitir(
        secreto, usuario=usuario, paciente=plan["asignacion"]["fk_id_paciente"], ejercicio=paso["id_ejercicio"],
        tipo=paso["tipo_evaluacion"] if paso["tipo"] == "camara" else paso["tipo"],
        capsula=plan["capsula"]["id"], item_capsula=paso["id_item"], asignacion=plan["asignacion"]["id"], serie=serie,
        modo=modo, objetivo=objetivo_de(paso), medicion=recorrido.MEDICION_POR_TIPO[paso["tipo"]],
        sesion=str(uuid.uuid4()) if sin_camara else None, lado=lado if sin_camara else None,
        autoriza_video=True if autoriza_video and not sin_camara else None)


def registrar_sin_camara(repo, secreto, token, usuario, ahora=None):
    """Guarda una serie de tiempo o declarada. Devuelve ``(fila, creado)`` o ``(None, motivo)`` si no corresponde.

    Idempotente (la fila lleva el uuid del token); una cuenta regresiva no se acepta si paso menos del 80 % del tiempo
    desde que el servidor emitio el token."""
    verificado = evaluacion.verificar(secreto, token, usuario, max_age=6 * 3600, con_marca=True)
    if verificado is None:
        return None, "token"
    contexto, marca = verificado
    medicion = contexto.get("medicion")
    if medicion not in ("tiempo", "declarada") or not contexto.get("sesion"):
        return None, "tipo"
    ahora = ahora or datetime.now(timezone.utc)
    emitido = marca if marca.tzinfo else marca.replace(tzinfo=timezone.utc)
    transcurrido = (ahora - emitido).total_seconds()
    pedido = float(contexto.get("objetivo") or 0)
    if medicion == "tiempo" and transcurrido < pedido * HOLGURA_TIEMPO:
        return None, "muy_corto"
    valor = pedido          # nunca se guarda un valor que mande el navegador: lo pedido, ya comprobado
    fila = registros.construir_registro_sin_camara(contexto, valor, emitido, ahora)
    return repo.guardar_registro_de_camara(fila)
