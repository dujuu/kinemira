"""
Manejadores de WebSocket para la retroalimentación de cámara en tiempo real.

ARQUITECTURA: el navegador captura el video con `getUserMedia` (ver
front/src/evaluacion.js) y envía cada frame como JPEG **binario** (no
base64) por este canal — Socket.IO empaqueta automáticamente los `bytes`/
`Blob` como adjuntos binarios del mensaje, tanto acá como en el cliente JS.
El backend nunca abre un dispositivo de cámara directamente — por eso puede
correr dentro de un contenedor Docker sin necesitar passthrough de hardware
USB, algo que en Windows no está bien soportado todavía.

Se mantiene una `EjercicioSession` (app/functions.py) por cliente
conectado, indexada por el `sid` (session id) que asigna Flask-SocketIO.
"""
import json
import logging
import threading
import time
import traceback
import uuid

import cv2 as cv
import numpy as np
from flask import current_app, request
from flask_login import current_user
from flask_socketio import ConnectionRefusedError, emit

from app.extensions import socketio
from app.functions import EjercicioSession, EJERCICIOS_VALIDOS
from app.repositories import get_repo
from app.services import evaluacion, frases_guia, grabaciones, plan_paciente, progreso, registros
from app.services.resumen_sesion import ResumenSesion
from app.services.tope_cuadros import TopeCuadros
from app.settings import get_settings

log = logging.getLogger("evaluacion")

# sid -> EjercicioSession
_sesiones: dict[str, EjercicioSession] = {}
# sid -> contexto verificado de la evaluacion (paciente, rutina, ejercicio); ausente = modo libre
_contextos: dict[str, dict] = {}
# sid -> ResumenSesion que acumula el resultado de la sesion (solo sesiones de rutina)
_resumenes: dict[str, ResumenSesion] = {}
# Evita guardar dos veces la misma sesion cuando "finalizar" y la desconexion llegan juntas.
_candado_guardado = threading.Lock()
# sid -> caudal acumulado de la conexion (HT-27): solo contadores, nunca contenido.
_caudal: dict[str, dict] = {}

# HU-28: el navegador puede mandar varios cuadros sin esperar la respuesta del anterior. Cada conexion tiene UN motor, que no
# admite dos cuadros a la vez ni que se cierre mientras procesa: los cuadros, el inicio y el cierre de una conexion se
# serializan con un candado propio (sid -> RLock) y se descartan los que se acumulan mas alla de lo razonable.
_candados: dict[str, threading.RLock] = {}
_cola_cuadros: dict[str, int] = {}
_MAX_COLA_CUADROS = 4
_candado_tablas = threading.Lock()


def _candado_de(sid):
    with _candado_tablas:
        return _candados.setdefault(sid, threading.RLock())


# HT-09: tope de cuadros por segundo de cada conexion (el navegador legitimo manda ~20).
_tope_cuadros = TopeCuadros(get_settings().limite_cuadros)
_MAX_BYTES_CUADRO = get_settings().socket_max_bytes
# sid de las conexiones a las que ya se les aviso el exceso (para registrar una sola vez).
_avisadas: set[str] = set()


@socketio.on("connect")
def on_connect(auth=None):
    """HT-09: el canal solo lo abre quien tiene sesion; un visitante anonimo ni siquiera llega a conectarse."""
    if not current_user.is_authenticated:
        raise ConnectionRefusedError("no autenticado")


# OPTIMIZACIÓN DE FLUIDEZ: distintas cámaras (webcam integrada, Obsbot USB,
# etc.) negocian con el navegador resoluciones muy distintas — el selector de
# cámara del frontend solo pide un tamaño "ideal", no garantizado. Sin este
# tope, una cámara que entrega p. ej. 1920x1080 multiplica por ~3 el peso del
# JPEG (y el tiempo de codificarlo/transmitirlo) frente a 640x480, medido con
# `scripts` de referencia: ~193KB vs ~430KB en base64 por frame. Se achica acá,
# en el único punto por el que pasan todos los frames sin importar la cámara
# ni el navegador del cliente, para que el costo de procesar cada frame no
# dependa de qué cámara eligió el usuario.
_ANCHO_MAX_PROCESAMIENTO = 640

# Calidad JPEG del frame ya anotado que vuelve al navegador. El default de
# OpenCV (95) genera un archivo ~2x más pesado que 80 sin diferencia visible
# perceptible para un video con esqueleto/flechas superpuestas (no es
# fotografía fina) — medido: 640x480 pasa de ~193KB a ~96KB en base64.
_CALIDAD_JPEG_SALIDA = 80


def _decodificar_frame(datos_jpeg: bytes):
    """Convierte los bytes JPEG crudos que manda el navegador (Blob binario
    por WebSocket — ver evaluacion.js) en un frame BGR, reducido a
    `_ANCHO_MAX_PROCESAMIENTO` si la cámara de origen entregó algo más
    grande.

    OPTIMIZACIÓN DE FLUIDEZ (2026-07-28): antes venía como data URL en
    base64 (~33% más pesado en bytes por la propia codificación base64, más
    el costo de decodificarlo acá). Medido con el diagnóstico en vivo
    (`tiempo_backend_ms`), el tramo de "captura navegador" (dibujar el
    canvas + codificar) y el de red sumaban ~1/3 del tiempo total de ida y
    vuelta con la webcam integrada — de ahí pasar a binario en ambas
    direcciones."""
    arreglo = np.frombuffer(datos_jpeg, dtype=np.uint8)
    frame = cv.imdecode(arreglo, cv.IMREAD_COLOR)
    if frame is None:
        return None
    alto, ancho = frame.shape[:2]
    if ancho > _ANCHO_MAX_PROCESAMIENTO:
        escala = _ANCHO_MAX_PROCESAMIENTO / ancho
        frame = cv.resize(frame, (_ANCHO_MAX_PROCESAMIENTO, round(alto * escala)))
    return frame


def _codificar_frame(frame_bgr) -> bytes:
    """Devuelve los bytes JPEG crudos del frame anotado; se emiten como
    adjunto binario del evento (ver `on_frame`), no como data URL."""
    ok, buffer = cv.imencode(".jpg", frame_bgr, [cv.IMWRITE_JPEG_QUALITY, _CALIDAD_JPEG_SALIDA])
    if not ok:
        return b""
    return buffer.tobytes()


# DIAGNÓSTICO DE FLUIDEZ (2026-07-28): el fps real medido en el navegador
# (ver diagnosticoCamaraTexto en evaluacion.js) puede ser mucho más bajo que lo
# que sugieren los benchmarks aislados de `EjercicioSession.procesar`, porque
# en vivo el contenedor compite por CPU con el propio navegador (captura y
# codificación del lado del cliente) en la misma máquina. Esto imprime, cada
# `_TIMING_VENTANA` frames, dónde se va el tiempo *dentro del contenedor real
# corriendo* (decodificar/reducir, detectar+dibujar, codificar la salida) —
# se lee con `docker logs`, sin necesidad de un profiler aparte.
_TIMING_VENTANA = 20
_timings: list[tuple[float, float, float]] = []


def _registrar_timing(decode_ms, procesar_ms, encode_ms):
    _timings.append((decode_ms, procesar_ms, encode_ms))
    if len(_timings) < _TIMING_VENTANA:
        return
    n = len(_timings)
    avg_decode = sum(t[0] for t in _timings) / n
    avg_procesar = sum(t[1] for t in _timings) / n
    avg_encode = sum(t[2] for t in _timings) / n
    avg_total = avg_decode + avg_procesar + avg_encode
    fps = 1000 / avg_total if avg_total else 0
    log.info("diagnostico-fps decode=%.1fms procesar=%.1fms encode=%.1fms total=%.1fms (~%.1f fps backend, n=%d)",
             avg_decode, avg_procesar, avg_encode, avg_total, fps, n)
    _timings.clear()


def _logro(fila, contexto):
    """Frase para felicitar al terminar la serie de una capsula, comparada con la vez anterior (HU-19); nunca falla el guardado."""
    if not contexto.get("capsula"):
        return None
    try:
        return progreso.logro_de(get_repo().como_servicio(), frases_guia.cargar(), fila, plan_paciente.inicio_de_hoy())
    except Exception:
        log.exception("No se pudo comparar la serie con la anterior")
        return None


def _guardar_sesion(sid, motivo):
    """Guarda el resultado de la sesion de ``sid`` si es de una rutina y hubo actividad.

    Devuelve ``(guardado, repeticiones)``. Si la base falla no se marca como guardada, para
    que el cierre de la conexion lo reintente; el error nunca llega a cortar el canal."""
    with _candado_guardado:
        contexto = _contextos.get(sid)
        resumen = _resumenes.get(sid)
        if contexto is None or resumen is None:
            return False, 0
        if contexto.get("guardada"):
            return True, resumen.repeticiones
        try:
            fila, creado = registros.guardar(get_repo().como_servicio(), contexto, resumen, motivo)   # el token firmado ya dijo de quien es
        except Exception:
            log.exception("No se pudo guardar el resultado de la evaluacion (sesion %s)",
                          contexto.get("sesion_camara"))
            return False, resumen.repeticiones
        if fila is None:
            return False, resumen.repeticiones   # sin actividad: no hay nada que guardar
        contexto["guardada"] = True
        contexto["logro"] = _logro(fila, contexto)
        if creado:
            try:
                repo = get_repo().como_servicio()
                repo.registrar_auditoria({
                    "usuario_id": contexto["usuario"], "username": contexto.get("username"),
                    "rol": contexto.get("rol"), "accion": "evaluacion.guardada", "metodo": "WS",
                    "ruta": "/socket.io", "paciente_id": contexto["paciente"], "estado_http": 200,
                    "resultado": "ok", "ip": contexto.get("ip"),
                })
            except Exception:
                log.exception("No se pudo auditar el guardado de la evaluacion")
        return True, resumen.repeticiones


def _contar_caudal(sid, bytes_subida, bytes_bajada):
    c = _caudal.setdefault(sid, {"inicio": time.monotonic(), "cuadros": 0, "subida": 0, "bajada": 0})
    c["cuadros"] += 1
    c["subida"] += bytes_subida
    c["bajada"] += bytes_bajada


def _resumir_caudal(sid):
    """Una linea de log con el caudal medio de la conexion que se cierra (HT-27)."""
    c = _caudal.pop(sid, None)
    if not c or c["cuadros"] < 2:
        return
    segundos = max(time.monotonic() - c["inicio"], 1e-6)
    log.info("caudal cuadros=%d duracion=%.1fs fps=%.1f subida=%.0fKB/s (%.0fKB/cuadro) bajada=%.1fKB/s",
             c["cuadros"], segundos, c["cuadros"] / segundos, c["subida"] / 1024 / segundos,
             c["subida"] / 1024 / c["cuadros"], c["bajada"] / 1024 / segundos)


def _ticket_de_grabacion(contexto):
    """``{ticket, max_segundos}`` para que el navegador suba el video de esta sesión, o None si no corresponde grabar.

    Solo con una sesión de un paciente (el modo libre del profesional no lo tiene) cuyo token dice que autoriza el video y con las
    grabaciones encendidas. NO lee la base: la bandera viaja en el token firmado (la ruta que lo emitió ya tenía la ficha), así iniciar
    una serie no espera un viaje a la base. Un token sin la bandera (anterior a este cambio) cuenta como «no autoriza». La bandera puede
    estar desactualizada (la retiraron hace poco), pero es segura: ``grabaciones.guardar`` vuelve a comprobar la autorización al subir.
    El ticket ata la sesión verificada: su usuario, paciente, ejercicio y sesión de cámara. Si algo falla se responde sin ticket: grabar
    nunca puede impedir ni demorar el ejercicio."""
    if not contexto or contexto.get("autoriza_video") is not True or not get_settings().grabaciones_activas:
        return None
    try:
        ticket = grabaciones.emitir_ticket(
            current_app.secret_key, usuario=current_user.id, paciente=contexto["paciente"], ejercicio=contexto["ejercicio"],
            sesion_camara=contexto["sesion_camara"])
    except Exception:
        log.exception("No se pudo preparar la grabación de la sesión %s", (contexto or {}).get("sesion_camara"))
        return None
    return {"ticket": ticket, "max_segundos": grabaciones.max_segundos()}


def _olvidar_sesion(sid):
    _contextos.pop(sid, None)
    _resumenes.pop(sid, None)


@socketio.on("iniciar_sesion")
def on_iniciar_sesion(payload):
    with _candado_de(request.sid):
        return _iniciar_sesion(payload)


def _iniciar_sesion(payload):
    if not current_user.is_authenticated:
        emit("error_sesion", {"mensaje": "No autenticado"})
        return

    token = (payload or {}).get("token")
    contexto = None
    if token:
        # Sesion ligada a una rutina: manda el token firmado por el servidor; el tipo de
        # ejercicio que declare el navegador se ignora (no se puede forzar otro).
        contexto = evaluacion.verificar(current_app.secret_key, token, current_user.get_id())
        if contexto is None:
            emit("error_sesion", {"mensaje": "La sesión de evaluación no es válida o venció. "
                                              "Vuelve a abrirla desde la rutina del paciente."})
            return
        tipo_ejercicio = contexto["tipo"]
    else:
        tipo_ejercicio = (payload or {}).get("tipo_ejercicio")
    if tipo_ejercicio not in EJERCICIOS_VALIDOS:
        emit("error_sesion", {"mensaje": f"Ejercicio inválido: {tipo_ejercicio}"})
        return

    usar_filtro = bool((payload or {}).get("usar_filtro", True))
    # MODO OVERLAY: el navegador dibuja el esqueleto sobre su propio <video>
    # y el backend solo devuelve coordenadas (~1KB) en vez del JPEG anotado
    # (~148KB). Se deja conmutable —igual que el toggle del filtro OneEuro—
    # para poder comparar en vivo ambos modos durante la defensa.
    modo_overlay = bool((payload or {}).get("modo_overlay", True))

    sid = request.sid
    anterior = _sesiones.pop(sid, None)
    if anterior:
        anterior.cerrar()
    # Reiniciar la sesion en la misma conexion guarda lo realizado hasta ese punto.
    _guardar_sesion(sid, "finalizada")
    _olvidar_sesion(sid)
    try:
        _sesiones[sid] = EjercicioSession(
            tipo_ejercicio, usar_filtro=usar_filtro, incluir_landmarks=modo_overlay
        )
    except Exception:
        # Sin esto el navegador esperaba para siempre un «sesion_lista» que nunca llegaba: la pantalla quedaba con la cámara
        # prendida, sin contar y sin decir nada. Ahora responde y la persona puede seguir el ejercicio sin cámara.
        log.exception("No se pudo iniciar el motor de visión para %s", tipo_ejercicio)
        emit("error_sesion", {"mensaje": "No se pudo iniciar el contador de la cámara."})
        return
    if contexto:
        contexto.update(sesion_camara=str(uuid.uuid4()), username=current_user.username,
                        rol=current_user.rol, ip=request.remote_addr, guardada=False)
        _contextos[sid] = contexto
        _resumenes[sid] = ResumenSesion(tipo_ejercicio)
    lista = {
        "tipo_ejercicio": tipo_ejercicio,
        "usar_filtro": usar_filtro,
        "modo_overlay": modo_overlay,
    }
    grabacion = _ticket_de_grabacion(contexto)
    if grabacion:
        lista["grabacion"] = grabacion
    emit("sesion_lista", lista)


@socketio.on("toggle_filtro")
def on_toggle_filtro(payload):
    with _candado_de(request.sid):
        return _toggle_filtro(payload)


def _toggle_filtro(payload):
    """Activa/desactiva el filtro OneEuro en vivo, sin reiniciar la sesión
    ni perder el contador — permite comparar con/sin suavizado sobre el
    mismo ejercicio (estudio de ablación, ver app/vision_filters.py)."""
    sesion = _sesiones.get(request.sid)
    if sesion is None:
        return
    sesion.set_filtro(bool((payload or {}).get("activo", True)))


@socketio.on("frame")
def on_frame(datos_jpeg):
    sid = request.sid
    with _candado_tablas:
        if _cola_cuadros.get(sid, 0) >= _MAX_COLA_CUADROS:      # el motor no da abasto: se descarta en vez de acumular
            emit("error_frame", {"mensaje": "Demasiados cuadros pendientes, se descarta."})
            return
        _cola_cuadros[sid] = _cola_cuadros.get(sid, 0) + 1
    try:
        with _candado_de(sid):
            _procesar_cuadro(datos_jpeg)
    finally:
        with _candado_tablas:
            _cola_cuadros[sid] = max(0, _cola_cuadros.get(sid, 1) - 1)


def _procesar_cuadro(datos_jpeg):
    """`datos_jpeg` llega como `bytes` — Flask-SocketIO decodifica solo el
    adjunto binario que manda `evaluacion.js` (`socket.emit("frame", blob)`),
    ya no un dict con un data URL en base64."""
    sid = request.sid
    sesion = _sesiones.get(sid)
    if sesion is None:
        emit("error_sesion", {"mensaje": "Sesión no inicializada. Envía 'iniciar_sesion' primero."})
        return
    # HT-09: solo bytes y de tamano razonable, y no mas cuadros por segundo de los que manda un navegador de verdad.
    if not isinstance(datos_jpeg, (bytes, bytearray)) or not datos_jpeg or len(datos_jpeg) > _MAX_BYTES_CUADRO:
        emit("error_frame", {"mensaje": "Cuadro inválido, se descarta."})
        return
    if not _tope_cuadros.permitir(sid):
        if sid not in _avisadas:
            _avisadas.add(sid)
            log.warning("Conexion %s sobrepasa el tope de cuadros por segundo; se descartan los excedentes", sid)
        emit("error_frame", {"mensaje": "Demasiados cuadros por segundo, se descarta."})
        return

    t0 = time.perf_counter()
    frame = _decodificar_frame(datos_jpeg)
    t1 = time.perf_counter()
    if frame is None:
        return

    # FIX: antes esta llamada no estaba protegida. Una excepción acá (p. ej.
    # ZeroDivisionError/math domain error en la ley de cosenos con landmarks
    # degenerados, ver _angulo_ley_cosenos en app/functions.py) cortaba el
    # handler sin emitir "frame_procesado" — el cliente nunca se enteraba
    # (`enviandoFrame` en evaluacion.js quedaba en true para siempre) y la
    # sesión se congelaba en silencio. Se descarta el frame problemático y
    # se avisa al navegador para que reanude el envío en vez de quedar
    # colgado.
    try:
        frame_anotado, info = sesion.procesar(frame)
    except Exception:
        traceback.print_exc()
        emit("error_frame", {"mensaje": "No se pudo procesar ese frame, se descarta."})
        return
    t2 = time.perf_counter()
    resumen = _resumenes.get(sid)
    if resumen is not None:
        try:
            resumen.registrar(info)
        except Exception:
            log.exception("No se pudo acumular el resumen de la sesion")
    # En modo overlay no se codifica ni se envía la imagen: el navegador ya
    # tiene el video local y solo necesita las coordenadas para dibujar
    # encima. Es lo que elimina el tramo más caro del transporte.
    imagen = None if sesion.incluir_landmarks else _codificar_frame(frame_anotado)
    t3 = time.perf_counter()
    _registrar_timing((t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000)

    respuesta = {
        # DIAGNÓSTICO DE FLUIDEZ: tiempo real de este frame dentro del
        # backend (decodificar+reducir, detectar+dibujar, codificar salida).
        # El frontend lo resta del tiempo total de ida y vuelta que él mismo
        # mide para aislar cuánto es backend vs. cuánto es captura/red del
        # lado del navegador (ver diagnosticoCamaraTexto en evaluacion.js).
        "tiempo_backend_ms": round((t3 - t0) * 1000, 1),
        **info,
    }
    if imagen is not None:
        respuesta["image"] = imagen
    _contar_caudal(sid, len(datos_jpeg),
                   len(imagen) if imagen is not None else len(json.dumps(info, separators=(",", ":"))))
    emit("frame_procesado", respuesta)


@socketio.on("finalizar_sesion")
def on_finalizar_sesion():
    with _candado_de(request.sid):
        return _finalizar_sesion()


def _finalizar_sesion():
    """Cierre normal desde el boton Detener; responde por acuse para que el navegador
    sepa si el resultado quedo guardado antes de soltar la conexion."""
    guardado, repeticiones = _guardar_sesion(request.sid, "finalizada")
    if guardado:
        mensaje = f"Resultado guardado ({repeticiones} repeticiones)."
    elif request.sid in _contextos:
        mensaje = ("No se pudo guardar el resultado." if _resumenes[request.sid].tiene_actividad
                   else "Sin actividad registrada: no se guardó nada.")
    else:
        mensaje = ""   # modo libre: no se guarda
    return {"guardado": guardado, "repeticiones": repeticiones, "mensaje": mensaje,
            "logro": (_contextos.get(request.sid) or {}).get("logro") if guardado else None}


@socketio.on("disconnect")
def on_disconnect():
    with _candado_de(request.sid):       # espera a que termine el cuadro que se esté procesando
        _desconectar()
    with _candado_tablas:
        _candados.pop(request.sid, None)
        _cola_cuadros.pop(request.sid, None)


def _desconectar():
    _tope_cuadros.olvidar(request.sid)
    _avisadas.discard(request.sid)
    _guardar_sesion(request.sid, "desconexion")
    _olvidar_sesion(request.sid)
    _resumir_caudal(request.sid)
    sesion = _sesiones.pop(request.sid, None)
    if sesion:
        sesion.cerrar()
