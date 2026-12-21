"""V4 (integridad): la evaluacion en vivo asignada a un paciente (modulo 4) atacada de punta a punta, sin base real.

Va por HTTP (cliente de Flask) y por el canal de tiempo real (cliente de Socket.IO) sobre el doble en memoria de ``tests/conftest.py``; lo
que necesita Postgres de verdad (el CHECK ``registros_modo_chk``, ids de mas de 31 bits en la auditoria, el indice unico, las politicas de
fila, el tope de 1000 filas) esta en ``tests/test_integracion_integridad_presencial.py``.

Que se ataca:
  (a) a quien se le emite un token (ficha ajena, dada de baja, que no existe, administrador, persona mayor, anonimo, ids raros, cuerpo
      JSON con claves repetidas, sesion revocada, CSRF);
  (b) que el token ata paciente, ejercicio y modo, y que el navegador no puede cambiarlos (firma alterada, token de otro proposito,
      vencido, de otra persona, datos extra al iniciar la sesion);
  (c) que el resultado cae en el paciente elegido y UNA sola vez (cambiar de paciente sin recargar, reconectar, dos conexiones a la vez,
      cierre y desconexion juntos);
  (d) que sin paciente no se guarda nada;
  (e) que el historial lo marca «Presencial» y que los lectores existentes (reporte, Excel, panel, ficha) no se rompen con el modo nuevo;
  (g) la pantalla cuando el movimiento no tiene ejercicio en la biblioteca.

Los defectos van como ``xfail(strict=True)`` con la etiqueta DEFECTO y los limites aceptados como LIMITE.
"""

import json
import re
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import cv2 as cv
import numpy as np
import pytest
from itsdangerous import TimestampSigner

from app import app as flask_app
from app import socket_events
from app.blueprints import vision
from app.constants import EJERCICIOS_CAMARA
from app.extensions import socketio
from app.repositories import Repositorio, get_repo
from app.services import evaluacion, grabaciones
from tests.conftest import ADMIN, KINE_A, KINE_B, RAIZ, datos_de_pagina, texto
from tests.test_csrf import entrar, token_de

URL = "/evaluacion/en-vivo/sesion"
JPEG = cv.imencode(".jpg", np.zeros((48, 64, 3), np.uint8))[1].tobytes()
WEBM = b"\x1a\x45\xdf\xa3" + b"v" * 400                    # cabecera de un WebM de verdad + relleno
EJERCICIO_SQUAT = 50
NO_ESTA = "Ese movimiento aún no está en la biblioteca de ejercicios"


# --------------------------------------------------------------------------------------------------------------- ayudas
def biblioteca(fake_db, *tipos):
    """Un ejercicio de la biblioteca por cada movimiento dado (ids 50, 51, ...); devuelve ``{tipo: id}``."""
    ids = {}
    for n, tipo in enumerate(tipos):
        ids[tipo] = EJERCICIO_SQUAT + n
        fake_db.rows("Ejercicios").append({"id": ids[tipo], "nombre": f"Ejercicio {tipo}", "tipo": "fuerza", "unidad_dosis": "repeticiones",
                                           "tipo_evaluacion": tipo})
    return ids


def paciente(fake_db, id_paciente):
    return next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)


def pedir(cliente, id_paciente=1, tipo="squat", **extra):
    return cliente.post(URL, json={"id_paciente": id_paciente, "tipo": tipo, **extra})


def no_hay_token(respuesta):
    """La respuesta no trae ningun token de evaluacion: ni la clave ``token`` de la ruta ni un texto firmado en ningun lado (las paginas de error son HTML)."""
    cuerpo = respuesta.get_data(as_text=True)
    if '"token"' in cuerpo:
        return False
    firmados = re.findall(r"[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{16,}", cuerpo)
    return not any(evaluacion.verificar(flask_app.secret_key, t, u) for t in firmados for u in (KINE_A, KINE_B, ADMIN))


def token_de_sesion(cliente, id_paciente=1, tipo="squat"):
    r = pedir(cliente, id_paciente, tipo)
    assert r.status_code == 200, (r.status_code, r.data[:200])
    return r.get_json()["token"]


class Motor:
    """El motor de vision falso: cuenta un cuadro por ``procesar``. ``creados`` guarda el movimiento con que se creo cada uno."""

    creados = []
    detectado = True            # False: ningun cuadro con persona (la sesion no tiene actividad)

    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=True):
        self.tipo, self.n, self.incluir_landmarks = tipo, 0, True
        Motor.creados.append(tipo)

    def procesar(self, frame):
        self.n += 1
        return frame, {"detectado": Motor.detectado, "count": self.n}

    def cerrar(self):
        pass


def _limpiar():
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()
    Motor.creados.clear()
    Motor.detectado = True


@pytest.fixture
def canal(app, login_as, monkeypatch):
    """``abrir(cliente, payload_o_token, frames)``: abre una conexion de tiempo real y manda ``frames`` cuadros. Devuelve el cliente de Socket.IO."""
    _limpiar()
    monkeypatch.setattr(socket_events, "EjercicioSession", Motor)
    abiertos = []

    def abrir(cliente, payload=None, frames=3, zona=None):
        """``zona="paciente"``: lo que declara la pantalla de la persona mayor para usar SU sesion y no la del personal (app/zonas.py)."""
        c = socketio.test_client(flask_app, flask_test_client=cliente, query_string=f"zona={zona}" if zona else None)
        abiertos.append(c)
        c.get_received()
        if payload is not None:
            c.emit("iniciar_sesion", {"token": payload} if isinstance(payload, str) else payload)
        for _ in range(frames):
            c.emit("frame", JPEG)
        return c
    yield abrir
    for c in abiertos:
        if c.is_connected():
            c.disconnect()
    _limpiar()


def registros(fake_db):
    return fake_db.rows("Registros")


def filas_de(fake_db, id_paciente):
    return [r for r in registros(fake_db) if r["fk_id_paciente"] == id_paciente]


def eventos(c):
    return [e["name"] for e in c.get_received()]


@contextmanager
def reloj_en(segundos_atras):
    """Mientras dura, los tokens que se firman salen con la hora de hace ``segundos_atras`` (simula que se emitieron antes)."""
    original = TimestampSigner.get_timestamp
    TimestampSigner.get_timestamp = lambda self: int(time.time()) - segundos_atras
    try:
        yield
    finally:
        TimestampSigner.get_timestamp = original


# ============================================================================================================ (a) a quien se le emite
# (usuario que entra, paciente pedido) -> estado esperado. kinea tiene los pacientes 1 y 2; kineb, el 3; el 999 no existe.
PRUEBAS_DE_ACCESO = [
    ("kinea", 1, 200), ("kinea", 2, 200), ("kinea", 3, 404), ("kinea", 999, 404),
    ("kineb", 3, 200), ("kineb", 1, 404), ("kineb", 2, 404), ("kineb", 999, 404),
    ("admin", 1, 403), ("admin", 3, 403), ("admin", 999, 403),
    ("paciente", 1, 302), ("paciente", 3, 302), ("paciente", 999, 302),     # la persona mayor no tiene sesion en la zona del personal: al login
    (None, 1, 302), (None, 999, 302),
]


@pytest.mark.parametrize("usuario,id_paciente,esperado", PRUEBAS_DE_ACCESO)
def test_el_token_solo_sale_para_el_kinesiologo_de_una_ficha_activa(app, login_as, fake_db, usuario, id_paciente, esperado):
    biblioteca(fake_db, "squat")
    cliente = login_as(usuario) if usuario else app.test_client()
    r = pedir(cliente, id_paciente, "squat")
    assert r.status_code == esperado
    if esperado == 200:
        assert r.get_json()["token"]
        assert evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], KINE_A if usuario == "kinea" else KINE_B)["paciente"] == id_paciente
    else:
        assert no_hay_token(r)
    assert registros(fake_db) == []                                                    # pedir la sesion no guarda nada


def test_ficha_ajena_inactiva_o_inexistente_dan_exactamente_la_misma_respuesta(kine_a, fake_db):
    """Quien prueba numeros no debe poder distinguir «es de otro» de «esta dada de baja» o «no existe»."""
    biblioteca(fake_db, "squat")
    paciente(fake_db, 2)["activo"] = False
    respuestas = [pedir(kine_a, i, "squat") for i in (3, 2, 999)]
    assert [r.status_code for r in respuestas] == [404, 404, 404]
    assert len({(r.content_type, r.get_data()) for r in respuestas}) == 1


def test_un_kinesiologo_dado_de_baja_con_la_sesion_abierta_ya_no_obtiene_token(kine_a, fake_db):
    biblioteca(fake_db, "squat")
    assert pedir(kine_a).status_code == 200
    fake_db.usuario("kinea")["activo"] = False                          # el administrador lo desactiva mientras tiene la pantalla abierta
    r = pedir(kine_a)
    assert r.status_code in (302, 401) and no_hay_token(r)


def test_si_el_paciente_pasa_a_otro_kinesiologo_el_anterior_ya_no_obtiene_token(kine_a, kine_b, fake_db):
    biblioteca(fake_db, "squat")
    assert pedir(kine_a, 1).status_code == 200
    paciente(fake_db, 1)["fk_id_kinesiologo"] = KINE_B
    assert pedir(kine_a, 1).status_code == 404
    assert pedir(kine_b, 1).status_code == 200


@pytest.mark.parametrize("id_paciente,esperado", [
    (0, 400), (-1, 400), (-(2 ** 31), 400), (2 ** 63, 400), (2 ** 64, 400), (10 ** 30, 400),            # no pueden ser ids
    (2 ** 31 - 1, 404), (2 ** 31, 404), (2 ** 63 - 1, 404),                                            # caben en un bigint: no existe -> 404
    ("1", 400), (1.0, 400), (1.5, 400), (True, 400), (False, 400), (None, 400), ([1], 400), ({"id": 1}, 400), ("1 OR 1=1", 400), ("", 400),
])
def test_los_ids_raros_nunca_dan_token_ni_error_de_servidor(kine_a, fake_db, id_paciente, esperado):
    biblioteca(fake_db, "squat")
    r = kine_a.post(URL, json={"id_paciente": id_paciente, "tipo": "squat"})
    assert r.status_code == esperado and "token" not in r.get_json()


def test_un_json_con_la_clave_repetida_se_autoriza_con_el_mismo_valor_que_se_usa(kine_a, fake_db):
    """Dos analizadores que leen distinto (el primero vs el ultimo) permitirian pedir el 3 (ajeno) y que se firme el 1, o al reves."""
    biblioteca(fake_db, "squat")
    ajeno_al_final = '{"id_paciente": 1, "id_paciente": 3, "tipo": "squat"}'
    propio_al_final = '{"id_paciente": 3, "id_paciente": 1, "tipo": "squat"}'
    r = kine_a.post(URL, data=ajeno_al_final, content_type="application/json")
    assert r.status_code == 404 and "token" not in r.get_json()
    r = kine_a.post(URL, data=propio_al_final, content_type="application/json")
    assert r.status_code == 200
    assert evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], KINE_A)["paciente"] == 1


TIPOS_RAROS = ["", " squat", "squat ", "SQUAT", "Squat", "squat\n", "squat\x00", "squat,pushup", "squat)", "*", "%", "squat&select=*", "squat' OR '1'='1",
               "in.(squat)", "eq.squat", "moonwalk", "dibujar_articulaciones", "../squat", "ß" * 5000]


@pytest.mark.parametrize("tipo", TIPOS_RAROS)
def test_un_movimiento_que_la_camara_no_conoce_ni_llega_a_la_base_ni_da_token(kine_a, fake_db, monkeypatch, tipo):
    """El movimiento se comprueba contra la lista cerrada de la camara ANTES de consultar la biblioteca: nada del navegador forma parte de un filtro."""
    biblioteca(fake_db, "squat")
    consultados = []
    original = Repositorio.get_ejercicio_de_movimiento
    monkeypatch.setattr(Repositorio, "get_ejercicio_de_movimiento", lambda self, t: consultados.append(t) or original(self, t))
    r = pedir(kine_a, 1, tipo)
    assert r.status_code in (400, 422) and "token" not in r.get_json()
    assert consultados == []


def test_la_ruta_no_firma_un_token_para_un_movimiento_que_no_esta_en_la_biblioteca(kine_a, fake_db):
    biblioteca(fake_db, "pushup")
    r = pedir(kine_a, 1, "squat")
    assert r.status_code == 422 and r.get_json()["mensaje"].startswith(NO_ESTA) and "token" not in r.get_json()
    assert registros(fake_db) == []


def test_con_csrf_un_formulario_de_otro_sitio_no_obtiene_token(app_csrf, client_csrf, fake_db):
    """Un sitio ajeno solo puede mandar formularios (urlencoded, multipart o texto plano) con las cookies de la persona: ninguno pasa."""
    biblioteca(fake_db, "squat")
    entrar(app_csrf, client_csrf, "kinea")
    cuerpo = '{"id_paciente": 1, "tipo": "squat"}'
    intentos = [
        client_csrf.post(URL, data={"id_paciente": "1", "tipo": "squat"}),
        client_csrf.post(URL, data={"id_paciente": "1", "tipo": "squat"}, content_type="multipart/form-data"),
        client_csrf.post(URL, data=cuerpo, content_type="text/plain"),
        client_csrf.post(URL, data=cuerpo, content_type="application/json"),
        client_csrf.post(URL, data=cuerpo, content_type="application/json", headers={"X-CSRFToken": "falso"}),
    ]
    assert [r.status_code for r in intentos] == [400] * 5
    assert all(no_hay_token(r) for r in intentos)
    # Aun con el token CSRF correcto, el cuerpo tiene que ser JSON de verdad: un texto plano no se interpreta.
    bueno = {"X-CSRFToken": token_de(client_csrf, "/video_template")}
    assert client_csrf.post(URL, data=cuerpo, content_type="text/plain", headers=bueno).status_code == 400
    assert client_csrf.post(URL, data=cuerpo, content_type="application/json", headers=bueno).status_code == 200


# ============================================================================================================ (b) el token ata todo
def test_el_token_trae_exactamente_paciente_ejercicio_tipo_y_modo(kine_a, fake_db):
    ids = biblioteca(fake_db, "squat")
    datos = evaluacion.verificar(flask_app.secret_key, token_de_sesion(kine_a, 2, "squat"), KINE_A)
    assert datos == {"usuario": KINE_A, "paciente": 2, "ejercicio": ids["squat"], "tipo": "squat", "modo": "presencial"}


def test_cambiar_un_solo_caracter_del_token_lo_invalida(kine_a, fake_db):
    """Mutacion de la firma: ningun token con un caracter distinto (en cualquier posicion) pasa la verificacion."""
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    assert evaluacion.verificar(flask_app.secret_key, token, KINE_A)
    from itsdangerous.encoding import base64_decode
    alfabeto = "AZaz09-_."
    aceptados = []
    for i, original in enumerate(token):
        for c in alfabeto:
            if c != original and evaluacion.verificar(flask_app.secret_key, token[:i] + c + token[i + 1:], KINE_A) is not None:
                aceptados.append((i, c))
    # La unica excepcion posible es el ULTIMO caracter: sus dos bits sobrantes (base64 de 20 bytes) no llevan informacion, asi que
    # algunas variantes decodifican a LA MISMA firma. No es una falsificacion (la firma y el contenido son identicos).
    ultimo = len(token) - 1
    assert [a for a in aceptados if a[0] != ultimo] == []
    firma = token.rsplit(".", 1)[1]
    assert all(base64_decode(firma[:-1] + c) == base64_decode(firma) for i, c in aceptados if i == ultimo)
    for raro in (token[:-1], token + "A", token + ".", "." + token, token.split(".")[0], token.upper(), token[::-1], token * 2, ""):
        assert evaluacion.verificar(flask_app.secret_key, raro, KINE_A) is None, raro[:20]


def test_un_token_con_el_contenido_cambiado_pero_firmado_con_otra_clave_o_sal_no_sirve(kine_a, fake_db):
    from itsdangerous import URLSafeTimedSerializer
    datos = {"usuario": KINE_A, "paciente": 3, "ejercicio": 9, "tipo": "squat", "modo": "presencial"}      # el paciente 3 es de otro
    for firmado in (URLSafeTimedSerializer("otra-clave-" * 4, salt=evaluacion.SAL).dumps(datos),            # otra clave
                    URLSafeTimedSerializer(flask_app.secret_key, salt="otra-sal").dumps(datos),             # la clave buena, otra sal
                    URLSafeTimedSerializer(flask_app.secret_key).dumps(datos)):                             # la clave buena, sin sal
        assert evaluacion.verificar(flask_app.secret_key, firmado, KINE_A) is None
    # Y el mismo contenido con la sal y la clave buenas SI sirve: la prueba muerde la firma, no el contenido.
    assert evaluacion.verificar(flask_app.secret_key, URLSafeTimedSerializer(flask_app.secret_key, salt=evaluacion.SAL).dumps(datos), KINE_A) == datos


def test_el_token_de_evaluacion_y_el_ticket_de_video_no_se_confunden(kine_a, fake_db):
    biblioteca(fake_db, "squat")
    paciente(fake_db, 1)["autoriza_video"] = True
    token = token_de_sesion(kine_a, 1, "squat")
    ticket = grabaciones.emitir_ticket(flask_app.secret_key, usuario=KINE_A, paciente=1, ejercicio=EJERCICIO_SQUAT, sesion_camara="s-1")
    assert evaluacion.verificar(flask_app.secret_key, ticket, KINE_A) is None            # un ticket no abre una sesion de evaluacion
    assert grabaciones.verificar_ticket(flask_app.secret_key, token, KINE_A) is None     # y el token de evaluacion no sube videos
    import io
    r = kine_a.post("/grabaciones/subir", data={"ticket": token, "duracion": "5", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                    content_type="multipart/form-data")
    assert r.status_code == 401 and fake_db.rows("Grabaciones") == []


def test_un_token_vencido_no_inicia_sesion_y_uno_casi_vencido_si(kine_a, canal, fake_db):
    ids = biblioteca(fake_db, "squat")
    firmar = dict(usuario=KINE_A, paciente=1, ejercicio=ids["squat"], tipo="squat", modo="presencial")          # lo mismo que firma la ruta
    with reloj_en(evaluacion.VIGENCIA_SEGUNDOS + 60):             # (el reloj falso solo vale al firmar: la cookie de sesion tambien lo usa)
        vencido = evaluacion.emitir(flask_app.secret_key, **firmar)
    with reloj_en(evaluacion.VIGENCIA_SEGUNDOS - 60):
        casi = evaluacion.emitir(flask_app.secret_key, **firmar)
    c = canal(kine_a, vencido, frames=3)
    assert "error_sesion" in eventos(c)
    c.emit("finalizar_sesion", callback=True)
    assert registros(fake_db) == []
    c2 = canal(kine_a, casi, frames=3)
    assert c2.emit("finalizar_sesion", callback=True)["guardado"] is True
    assert len(filas_de(fake_db, 1)) == 1


def test_el_token_de_un_kinesiologo_no_sirve_al_administrador_ni_a_la_persona_mayor_ni_a_otro_kinesiologo(kine_a, login_as, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    for quien in ("admin", "kineb", "paciente"):
        c = canal(login_as(quien), token, frames=2, zona="paciente" if quien == "paciente" else None)
        assert "error_sesion" in eventos(c), quien
        c.emit("finalizar_sesion", callback=True)
        c.disconnect()
    assert registros(fake_db) == []


def test_el_navegador_no_puede_forzar_nada_al_iniciar_la_sesion(kine_a, canal, fake_db):
    """Todo lo que el navegador agrega al iniciar la sesion se ignora: el paciente, el ejercicio, el modo, la cápsula y hasta la sesion de camara."""
    ids = biblioteca(fake_db, "squat")
    fake_db.rows("Registros").append({"id": 1, "fk_id_paciente": 2, "sesion_camara": "sesion-ya-guardada", "modo": "autoguiado", "repeticiones": 99,
                                      "fk_id_ejercicio": 9})
    token = token_de_sesion(kine_a, 1, "squat")
    c = canal(kine_a, {"token": token, "paciente": 2, "id_paciente": 2, "fk_id_paciente": 2, "ejercicio": 9, "fk_id_ejercicio": 9, "modo": "autoguiado",
                       "rutina": 1, "capsula": 1, "item_capsula": 1, "asignacion": 1, "serie": 5, "medicion": "tiempo", "objetivo": 50,
                       "sesion_camara": "sesion-ya-guardada", "sesion": "sesion-ya-guardada", "tipo": "pushup", "tipo_ejercicio": "pushup",
                       "autoriza_video": True, "usuario": ADMIN}, frames=3)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is True
    previa, nueva = registros(fake_db)
    assert previa["sesion_camara"] == "sesion-ya-guardada" and previa["repeticiones"] == 99          # lo que ya estaba no se tocó ni se "reutilizó"
    assert (nueva["fk_id_paciente"], nueva["modo"], nueva["fk_id_ejercicio"], nueva["medicion"]) == (1, "presencial", ids["squat"], "camara")
    assert (nueva["fk_id_rutina"], nueva["fk_id_capsula"], nueva["fk_id_item_capsula"], nueva["fk_id_asignacion"], nueva["serie"]) == (None,) * 5
    assert nueva["sesion_camara"] != "sesion-ya-guardada" and nueva["repeticiones_objetivo"] is None
    assert nueva["detalle"]["tipo"] == "squat"
    assert Motor.creados == ["squat"]                                                    # el motor midio el movimiento del token, no el que pidio el navegador


def test_el_movimiento_del_motor_es_el_del_token_aunque_el_navegador_pida_otro(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat", "pushup")
    c = canal(kine_a, {"token": token_de_sesion(kine_a, 1, "pushup"), "tipo_ejercicio": "squat"}, frames=2)
    c.emit("finalizar_sesion", callback=True)
    assert Motor.creados == ["pushup"]


def test_la_bandera_de_video_del_token_no_la_puede_poner_el_navegador(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")                                           # la ficha NO autoriza video
    c = canal(kine_a, {"token": token, "autoriza_video": True, "grabacion": True}, frames=0)
    sesion_lista = [e for e in c.get_received() if e["name"] == "sesion_lista"]
    assert sesion_lista and "grabacion" not in sesion_lista[0]["args"][0]                 # sin autorizacion en el token no hay ticket


def test_una_autorizacion_retirada_despues_de_emitir_el_token_no_deja_subir_el_video(kine_a, canal, fake_db):
    """La bandera viaja en el token (6 h). Si se retira el consentimiento en ese lapso, el ticket puede salir, pero la subida lo vuelve a comprobar."""
    import io
    biblioteca(fake_db, "squat")
    paciente(fake_db, 1)["autoriza_video"] = True
    token = token_de_sesion(kine_a, 1, "squat")
    paciente(fake_db, 1)["autoriza_video"] = False                                       # el kinesiologo retira la autorizacion
    c = socketio.test_client(flask_app, flask_test_client=kine_a)
    c.get_received()
    c.emit("iniciar_sesion", {"token": token})
    lista = [e for e in c.get_received() if e["name"] == "sesion_lista"][0]["args"][0]
    ticket = lista["grabacion"]["ticket"]                                                  # (bandera desactualizada: inofensiva)
    r = kine_a.post("/grabaciones/subir", data={"ticket": ticket, "duracion": "5", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                    content_type="multipart/form-data")
    assert r.status_code == 403 and r.get_json()["motivo"] == "sin_autorizacion"
    assert fake_db.rows("Grabaciones") == []
    c.disconnect()


def test_una_autorizacion_dada_despues_de_emitir_el_token_no_graba(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")                                           # sin autorizacion
    paciente(fake_db, 1)["autoriza_video"] = True                                          # la dan despues
    c = canal(kine_a, token, frames=0)
    lista = [e for e in c.get_received() if e["name"] == "sesion_lista"]
    assert lista == [] or "grabacion" not in lista[0]["args"][0]                           # el token manda: esta sesion no se graba


# ============================================================================================================ (c) a quien y cuantas veces
def test_cambiar_de_paciente_en_la_misma_conexion_guarda_cada_resultado_en_el_suyo(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    a, b = token_de_sesion(kine_a, 1, "squat"), token_de_sesion(kine_a, 2, "squat")
    c = canal(kine_a, a, frames=3)                       # tres cuadros para el 1...
    c.emit("iniciar_sesion", {"token": b})               # ...y SIN recargar ni reconectar, se pasa al 2
    for _ in range(5):
        c.emit("frame", JPEG)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is True
    c.disconnect()
    uno, dos = filas_de(fake_db, 1), filas_de(fake_db, 2)
    assert [r["repeticiones"] for r in uno] == [3] and [r["repeticiones"] for r in dos] == [5]        # nada del 2 en el 1 ni al reves
    assert len(registros(fake_db)) == 2 and {r["modo"] for r in registros(fake_db)} == {"presencial"}
    assert uno[0]["sesion_camara"] != dos[0]["sesion_camara"]


def test_pasar_de_un_paciente_al_modo_libre_en_la_misma_conexion_no_guarda_lo_libre(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    c = canal(kine_a, token_de_sesion(kine_a, 1, "squat"), frames=2)
    c.emit("iniciar_sesion", {"tipo_ejercicio": "squat"})                # «Ninguno»: sin token
    for _ in range(6):
        c.emit("frame", JPEG)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is False
    c.disconnect()
    assert [(r["fk_id_paciente"], r["repeticiones"]) for r in registros(fake_db)] == [(1, 2)]          # lo del paciente, una vez; lo libre, nada


def test_un_token_malo_a_mitad_de_la_sesion_no_mezcla_resultados(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    c = canal(kine_a, token_de_sesion(kine_a, 1, "squat"), frames=2)
    c.emit("iniciar_sesion", {"token": "basura"})
    assert "error_sesion" in eventos(c)
    c.emit("frame", JPEG)
    c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert [(r["fk_id_paciente"], r["modo"]) for r in registros(fake_db)] == [(1, "presencial")]       # una sola fila, la del paciente de la sesion


def test_una_rafaga_de_reconexiones_deja_una_fila_por_conexion_sin_perder_ni_repetir_cuadros(kine_a, login_as, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    for cuadros in (1, 2, 3, 4, 5):
        c = canal(login_as("kinea"), token, frames=cuadros)               # el mismo token en cada reconexion
        c.disconnect()
    filas = filas_de(fake_db, 1)
    assert sorted(r["repeticiones"] for r in filas) == [1, 2, 3, 4, 5]    # cada cuadro se cuenta una vez
    assert len({r["sesion_camara"] for r in filas}) == 5 and all(r["motivo_fin"] == "desconexion" for r in filas)


def test_el_cierre_y_la_desconexion_a_la_vez_guardan_una_sola_fila(kine_a, canal, fake_db, monkeypatch):
    """Detener y cerrar la pestaña casi juntos: lo que impide la fila doble es el candado de guardado, aunque la base tarde en contestar."""
    biblioteca(fake_db, "squat")
    original = Repositorio.get_registro_de_camara

    def lenta(self, sesion):
        fila = original(self, sesion)
        time.sleep(0.02)                                      # la ventana entre «ya existe?» y «insertar» queda abierta
        return fila
    monkeypatch.setattr(Repositorio, "get_registro_de_camara", lenta)
    canal(kine_a, token_de_sesion(kine_a, 1, "squat"), frames=4)
    (sid,) = list(socket_events._contextos)
    resultados = []
    hilos = [threading.Thread(target=lambda m=m: resultados.append(socket_events._guardar_sesion(sid, m)))
             for m in ("finalizada", "desconexion") * 4]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert len(filas_de(fake_db, 1)) == 1 and all(ok for ok, _ in resultados)
    assert len([e for e in fake_db.rows("Auditoria") if e["accion"] == "evaluacion.guardada"]) == 1       # y la auditoria tampoco se duplica


def test_dos_conexiones_a_la_vez_no_mezclan_sus_cuadros_ni_sus_pacientes(kine_a, kine_b, canal, fake_db):
    biblioteca(fake_db, "squat")
    c1 = canal(kine_a, token_de_sesion(kine_a, 1, "squat"), frames=0)
    c2 = canal(kine_b, token_de_sesion(kine_b, 3, "squat"), frames=0)
    for _ in range(4):                                         # los cuadros se alternan
        c1.emit("frame", JPEG)
        c2.emit("frame", JPEG)
        c2.emit("frame", JPEG)
    c2.emit("finalizar_sesion", callback=True)
    c1.emit("finalizar_sesion", callback=True)
    assert [r["repeticiones"] for r in filas_de(fake_db, 1)] == [4] and [r["repeticiones"] for r in filas_de(fake_db, 3)] == [8]
    assert len(registros(fake_db)) == 2 and filas_de(fake_db, 2) == []


def test_una_sesion_sin_ningun_cuadro_con_persona_no_deja_registro(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    Motor.detectado = False                                     # la camara ve una pared
    c = canal(kine_a, token_de_sesion(kine_a, 1, "squat"), frames=10)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is False
    c.disconnect()
    assert registros(fake_db) == [] and [e for e in fake_db.rows("Auditoria") if e["accion"] == "evaluacion.guardada"] == []


def test_si_la_base_falla_al_guardar_se_reintenta_al_cerrar_y_no_se_duplica(kine_a, canal, fake_db, monkeypatch):
    biblioteca(fake_db, "squat")
    original, intentos = Repositorio.guardar_registro_de_camara, []

    def falla_una_vez(self, datos):
        intentos.append(1)
        if len(intentos) == 1:
            raise RuntimeError("base caida")
        return original(self, datos)
    monkeypatch.setattr(Repositorio, "guardar_registro_de_camara", falla_una_vez)
    c = canal(kine_a, token_de_sesion(kine_a, 1, "squat"), frames=3)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is False                # el acuse dice la verdad: no se guardo
    assert registros(fake_db) == []
    c.disconnect()                                                                        # al cerrar se reintenta
    assert [(r["fk_id_paciente"], r["repeticiones"], r["motivo_fin"]) for r in registros(fake_db)] == [(1, 3, "desconexion")]


# ============================================================================================================ (d) sin paciente no se guarda
SIN_TOKEN_VALIDO = [None, {}, {"token": ""}, {"token": None}, {"token": 0}, {"token": []}, {"token": False},
                    {"tipo_ejercicio": "squat", "paciente": 1, "id_paciente": 1, "modo": "presencial", "ejercicio": 9, "rutina": 1}]


@pytest.mark.parametrize("payload", SIN_TOKEN_VALIDO)
def test_el_modo_libre_no_guarda_nada_diga_el_navegador_lo_que_diga(kine_a, canal, fake_db, payload):
    biblioteca(fake_db, "squat")
    c = socketio.test_client(flask_app, flask_test_client=kine_a)
    c.get_received()
    c.emit("iniciar_sesion", payload if payload is not None else {"tipo_ejercicio": "squat"})
    if isinstance(payload, dict) and "tipo_ejercicio" not in payload:
        c.emit("iniciar_sesion", {**payload, "tipo_ejercicio": "squat"})
    for _ in range(4):
        c.emit("frame", JPEG)
    acuse = c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert acuse["guardado"] is False and registros(fake_db) == []
    assert [e for e in fake_db.rows("Auditoria") if e["accion"] in ("evaluacion.guardada", "vision.sesion_asignada")] == []


@pytest.mark.parametrize("token", [123, {"a": 1}, ["x"], True, "x" * 10_000])
def test_un_token_que_no_es_un_texto_valido_se_rechaza_sin_romper_el_canal(kine_a, canal, fake_db, token):
    c = canal(kine_a, {"token": token}, frames=2)
    assert "error_sesion" in eventos(c)
    c.emit("finalizar_sesion", callback=True)
    assert registros(fake_db) == [] and c.is_connected()


def test_la_pantalla_ignora_el_token_y_el_paciente_que_vengan_en_la_direccion(kine_a, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    for r in (kine_a.get(f"/video_template?token={token}&paciente=1&modo=presencial&contexto=1"),
              kine_a.post("/video_template", data={"token": token, "paciente": "1"})):
        props = datos_de_pagina(r)["props"]
        assert props["token"] is None and props["contexto"] is None


def test_la_persona_mayor_y_el_anonimo_no_ven_la_pantalla_ni_el_selector(app, login_as, fake_db):
    assert login_as("paciente").get("/video_template").status_code == 302          # sin sesion en la zona del personal: al login
    r = app.test_client().get("/video_template")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


# ============================================================================================================ (e) historial, plan y lectores
def _hacer_una_sesion(kine, canal, id_paciente, frames=4):
    c = canal(kine, token_de_sesion(kine, id_paciente, "squat"), frames=frames)
    c.emit("finalizar_sesion", callback=True)
    c.disconnect()


def test_el_historial_dice_presencial_y_nunca_en_casa_para_una_sesion_presencial(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    _hacer_una_sesion(kine_a, canal, 1)
    r = kine_a.get("/paciente/1?pestana=historial")
    html = texto(r)
    assert "Presencial" in html and "En casa" not in html
    from app.services import historial
    pagina = historial.pagina_de_historial(get_repo(), 1, 1)
    assert [f["lugar"] for f in pagina.filas] == ["presencial"]


def test_los_lectores_existentes_aguantan_un_registro_presencial_sin_capsula_ni_rutina(kine_a, canal, fake_db):
    """El registro nuevo no tiene rutina, capsula, asignacion ni serie: nada de lo que lee Registros puede suponer que alguno esta."""
    biblioteca(fake_db, "squat")
    _hacer_una_sesion(kine_a, canal, 1)
    for ruta in ("/paciente/1", "/paciente/1?pestana=historial", "/paciente/1?pestana=evolucion", "/paciente/1?pestana=rutinas",
                 "/paciente/1?pestana=programa", "/panel", "/kinesiologo_main", "/pacientes"):
        r = kine_a.get(ruta)
        assert r.status_code == 200, ruta
    pdf = kine_a.get("/paciente/1/reporte.pdf")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    xlsx = kine_a.get("/paciente/1/datos.xlsx")
    assert xlsx.status_code == 200 and xlsx.data[:2] == b"PK"
    assert kine_a.get("/panel/datos.xlsx").status_code == 200


def test_el_excel_del_paciente_dice_presencial_en_la_columna_de_donde(kine_a, canal, fake_db):
    import io

    import openpyxl
    biblioteca(fake_db, "squat")
    _hacer_una_sesion(kine_a, canal, 1)
    libro = openpyxl.load_workbook(io.BytesIO(kine_a.get("/paciente/1/datos.xlsx").data))
    celdas = [c.value for hoja in libro for fila in hoja.iter_rows() for c in fila if c.value is not None]
    assert "presencial" in celdas                                      # la columna «modo»
    assert any(str(v).strip().lower() == "presencial" for v in celdas)


def test_los_dias_de_evaluacion_presencial_cuentan_como_presenciales_en_el_panel_y_no_en_casa(kine_a, canal, fake_db):
    """El modo nuevo se lee como «presencial» en el panel de semanas: lo hecho en la consulta no se hace pasar por entrenamiento en casa."""
    from app.services import panel
    from app.utils import formato
    biblioteca(fake_db, "squat")
    for _ in range(panel.MIN_DIAS_PRESENCIALES):
        _hacer_una_sesion(kine_a, canal, 1)
    filas = registros(fake_db)
    # Los dos registros salieron hoy: se reparten en dos dias para que haya un patron que mirar.
    filas[0]["finalizado_en"] = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    semanas = panel.por_semana(filas, formato.hoy())
    donde = panel.lugares(semanas)
    assert donde["casa"] == 0 and donde["presencial"] == panel.MIN_DIAS_PRESENCIALES and donde["solo_presencial"] is True


# ============================================================================================================ (g) sin ejercicio en la biblioteca
def test_sentadilla_en_una_base_nueva_no_da_token_pero_la_pagina_avisa_y_no_atrapa(kine_a, fake_db):
    """Una biblioteca sin sentadilla ni flexion de brazos (como la base local recien creada): la pantalla lo dice ANTES, con las opciones marcadas."""
    biblioteca(fake_db, "ankle_pump")
    r = pedir(kine_a, 1, "squat")                                                                   # la opcion por defecto de la pantalla
    assert r.status_code == 422 and "Pide a un administrador" in r.get_json()["mensaje"]
    pag = kine_a.get("/video_template")
    assert datos_de_pagina(pag)["props"]["movimientos_en_biblioteca"] == ["ankle_pump"]
    html = texto(pag)
    assert 'id="selectorPaciente"' in html and "Ninguno (solo probar la cámara)" in html                # la salida: el modo libre sigue ahi
    assert pedir(kine_a, 1, "ankle_pump").status_code == 200


def test_con_la_biblioteca_vacia_la_pagina_dice_que_ningun_movimiento_sirve_y_el_modo_libre_sigue(kine_a, fake_db):
    props = datos_de_pagina(kine_a.get("/video_template"))["props"]
    assert props["movimientos_en_biblioteca"] == [] and len(props["pacientes"]) == 2
    assert all(pedir(kine_a, 1, tipo).status_code == 422 for tipo, _ in EJERCICIOS_CAMARA)


def test_el_nombre_de_un_paciente_con_codigo_no_se_ejecuta_en_la_pantalla(kine_a, fake_db):
    """El selector muestra el nombre de la ficha: viaja en el bloque de datos y se dibuja como texto, nunca como HTML."""
    malo = '</script><img src=x onerror=alert(1)>"\'&'
    paciente(fake_db, 2)["nombre_completo"] = malo
    r = kine_a.get("/video_template")
    html = texto(r)
    assert "<img src=x" not in html and "</script><img" not in html
    assert any(p["nombre_completo"] == malo for p in datos_de_pagina(r)["props"]["pacientes"])           # el dato llega intacto, solo escapado
    assert "&lt;img" in html


# ============================================================================================================ ids grandes y auditoria
def test_el_id_mas_grande_que_acepta_la_ruta_cabe_en_la_columna_de_la_auditoria():
    """``marcar_paciente`` anota el id pedido en ``Auditoria.paciente_id`` ANTES de decidir. Si la ruta acepta ids que esa columna no guarda, el
    intento ajeno (justo el que mas interesa auditar) se pierde sin que nadie lo vea. Aqui se compara la ruta con lo que declara la migracion."""
    sql = open(f"{RAIZ}/supabase/migrations/20261021120000_auditoria_accesos.sql", encoding="utf-8").read()
    tipo = re.search(r"paciente_id\s+(\w+)", sql).group(1).lower()
    maximo = {"integer": 2 ** 31 - 1, "int": 2 ** 31 - 1, "int4": 2 ** 31 - 1, "bigint": 2 ** 63 - 1, "int8": 2 ** 63 - 1}[tipo]
    assert vision._MAX_ID <= maximo


@pytest.mark.parametrize("id_paciente", [2 ** 31, 2 ** 40, 2 ** 63 - 1])
def test_un_id_que_no_cabe_en_la_auditoria_es_404_sin_tocar_la_base_y_el_intento_queda_auditado_sin_paciente(kine_a, fake_db, monkeypatch, caplog, id_paciente):
    """F7: un id que la columna de la auditoria no guarda se rechaza antes de la base, y la fila de auditoria se escribe (sin paciente) en vez de perderse."""
    biblioteca(fake_db, "squat")
    leidos = []
    original = Repositorio.get_paciente
    monkeypatch.setattr(Repositorio, "get_paciente", lambda self, i: leidos.append(i) or original(self, i))
    antes = len(fake_db.rows("Auditoria"))
    with caplog.at_level("WARNING"):
        r = pedir(kine_a, id_paciente)
    assert r.status_code == 404 and no_hay_token(r) and leidos == []
    nuevas = fake_db.rows("Auditoria")[antes:]
    assert [(e["accion"], e["estado_http"], e["paciente_id"]) for e in nuevas] == [("vision.sesion_asignada", 404, None)]
    assert any(str(id_paciente) in m for m in caplog.messages)                         # el numero pedido no se pierde: queda en el registro del servidor


def test_el_ultimo_id_que_cabe_en_la_auditoria_se_busca_y_se_anota_con_su_numero(kine_a, fake_db):
    biblioteca(fake_db, "squat")
    antes = len(fake_db.rows("Auditoria"))
    assert pedir(kine_a, 2 ** 31 - 1).status_code == 404
    assert [e["paciente_id"] for e in fake_db.rows("Auditoria")[antes:]] == [2 ** 31 - 1]


def test_una_ruta_con_un_id_de_paciente_enorme_tampoco_pierde_su_fila_de_auditoria(kine_a, fake_db):
    """El mismo patron en cualquier ruta ``<int:id_paciente>``: la auditoria lo toma de la URL; si no cabe en la columna lo deja en blanco."""
    antes = len(fake_db.rows("Auditoria"))
    assert kine_a.get(f"/paciente/{2 ** 40}").status_code in (403, 404)
    nuevas = fake_db.rows("Auditoria")[antes:]
    assert len(nuevas) == 1 and nuevas[0]["accion"] == "pacientes.ficha" and nuevas[0]["paciente_id"] is None


# ============================================================================================================ vigencia de 6 h del token
@pytest.mark.xfail(strict=True, reason="LIMITE (Menor): el token vale 6 h sin volver a mirar la ficha; si el paciente pasa a otro kinesiologo en ese lapso, "
                                       "el anterior todavia puede guardarle un resultado. Es el mismo patron de rutinas.evaluar y lo cierra la expiracion del token.")
def test_un_paciente_reasignado_no_recibe_resultados_del_kinesiologo_anterior(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    paciente(fake_db, 1)["fk_id_kinesiologo"] = KINE_B                    # la ficha cambia de manos despues de pedir la sesion
    c = canal(kine_a, token, frames=3)
    c.emit("finalizar_sesion", callback=True)
    assert filas_de(fake_db, 1) == []


@pytest.mark.xfail(strict=True, reason="LIMITE (Menor): el token vale 6 h sin volver a mirar la ficha; una ficha dada de baja en ese lapso todavia recibe el "
                                       "resultado de la sesion ya pedida (su historial se conserva, asi que no se pierde ni se mezcla con otro paciente).")
def test_una_ficha_dada_de_baja_no_recibe_resultados_nuevos(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    paciente(fake_db, 1)["activo"] = False
    c = canal(kine_a, token, frames=3)
    c.emit("finalizar_sesion", callback=True)
    assert filas_de(fake_db, 1) == []


def test_un_kinesiologo_dado_de_baja_pierde_el_canal_aunque_su_token_siga_vigente(kine_a, canal, fake_db):
    biblioteca(fake_db, "squat")
    token = token_de_sesion(kine_a, 1, "squat")
    fake_db.usuario("kinea")["activo"] = False
    c = socketio.test_client(flask_app, flask_test_client=kine_a)
    assert not c.is_connected()                                           # el canal solo lo abre quien tiene sesion valida
    assert registros(fake_db) == [] and token


def test_cuando_el_paciente_pasa_a_otro_kinesiologo_el_nuevo_si_obtiene_su_propia_sesion_y_los_resultados_van_al_paciente(kine_a, kine_b, canal, fake_db):
    """Lo que se conserva pase lo que pase con la ficha: el resultado nunca cae en un paciente distinto del elegido."""
    biblioteca(fake_db, "squat")
    paciente(fake_db, 1)["fk_id_kinesiologo"] = KINE_B
    c = canal(kine_b, token_de_sesion(kine_b, 1, "squat"), frames=2)
    c.emit("finalizar_sesion", callback=True)
    assert [(r["fk_id_paciente"], r["modo"]) for r in registros(fake_db)] == [(1, "presencial")]
    assert [e["username"] for e in fake_db.rows("Auditoria") if e["accion"] == "evaluacion.guardada"] == ["kineb"]


# ============================================================================================================ auditoria de la ruta
def test_cada_intento_queda_auditado_con_el_paciente_pedido_y_sin_el_token(kine_a, login_as, fake_db):
    biblioteca(fake_db, "squat")
    pedir(kine_a, 1, "squat")                                              # bien
    pedir(kine_a, 3, "squat")                                              # ajeno
    pedir(kine_a, 999, "squat")                                            # no existe
    pedir(kine_a, 1, "moonwalk")                                           # movimiento fuera de la camara
    pedir(login_as("admin"), 1, "squat")                                   # administrador
    pedir(login_as("paciente"), 1, "squat")                                # persona mayor
    visto = [(e["paciente_id"], e["estado_http"], e["resultado"], e["username"]) for e in fake_db.rows("Auditoria") if e["accion"] == "vision.sesion_asignada"]
    assert (1, 200, "ok", "kinea") in visto and (3, 404, "fallido", "kinea") in visto and (999, 404, "fallido", "kinea") in visto
    assert (1, 422, "fallido", "kinea") in visto
    assert [v[1:3] for v in visto if v[3] in ("admin",)] == [(403, "denegado")]          # el rechazo por rol tambien queda
    assert "token" not in json.dumps(fake_db.rows("Auditoria"))
