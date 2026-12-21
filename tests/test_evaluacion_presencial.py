"""M4: la evaluación en vivo del kinesiólogo se puede asignar a un paciente (queda guardada con ``modo = 'presencial'``).

La ruta ``POST /evaluacion/en-vivo/sesion`` decide TODO lo que el navegador no puede decidir: que el paciente es del kinesiólogo y está activo,
qué ejercicio de la biblioteca se mide (el que tiene ese movimiento, no uno que mande el navegador) y de quién es el resultado. Lo demás
es el token firmado de siempre (``services/evaluacion.py``) y el canal de tiempo real (``socket_events.py``).

Nada de esto toca la base real: el repositorio va sobre el doble en memoria (tests/conftest.py).
"""

import os
import re

import cv2 as cv
import numpy as np
import pytest

from app import app as flask_app
from app import socket_events
from app.extensions import socketio
from app.services import evaluacion, plan_paciente, recorrido
from app.utils import formato
from tests.conftest import KINE_A, KINE_B, RAIZ, datos_de_pagina, texto
from tests.test_csrf import entrar, token_de
from tests.test_recorrido import mundo  # noqa: F401  (fixture: paciente 1 con una capsula vigente; su ejercicio 21 es «sit_to_stand»)

URL = "/evaluacion/en-vivo/sesion"
NO_ESTA = "Ese movimiento aún no está en la biblioteca de ejercicios"
NO_ESTA_COMPLETO = NO_ESTA + ". Pide a un administrador que lo asocie en Ejercicios."      # el texto pedido y, detrás, qué hacer
JPEG = cv.imencode(".jpg", np.zeros((48, 64, 3), np.uint8))[1].tobytes()


def en_biblioteca(fake_db, tipo, id_=50, nombre=None):
    """Un ejercicio de la biblioteca que la cámara sabe medir como ``tipo``."""
    fake_db.rows("Ejercicios").append({"id": id_, "nombre": nombre or f"Ejercicio {tipo}", "tipo": "fuerza", "unidad_dosis": "repeticiones",
                                       "tipo_evaluacion": tipo})
    return id_


def autorizar_video(fake_db, id_paciente=1):
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)["autoriza_video"] = True


def dar_de_baja(fake_db, id_paciente):
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)["activo"] = False


def asignar(cliente, id_paciente=1, tipo="squat", **extra):
    return cliente.post(URL, json={"id_paciente": id_paciente, "tipo": tipo, **extra})


# ============================================================================================ la ruta
def test_el_token_ata_paciente_ejercicio_y_modo_presencial(kine_a, fake_db):
    ejercicio = en_biblioteca(fake_db, "squat")
    r = asignar(kine_a, 1, "squat")
    assert r.status_code == 200
    cuerpo = r.get_json()
    assert set(cuerpo) == {"token", "paciente"}
    assert cuerpo["paciente"] == {"id_paciente": 1, "nombre_completo": "María González"}      # solo lo que la pantalla necesita para el aviso
    datos = evaluacion.verificar(flask_app.secret_key, cuerpo["token"], KINE_A)
    assert datos == {"usuario": KINE_A, "paciente": 1, "ejercicio": ejercicio, "tipo": "squat", "modo": "presencial"}   # sin rutina ni capsula
    assert evaluacion.verificar(flask_app.secret_key, cuerpo["token"], KINE_B) is None            # el token es de quien lo pidio


def test_el_ejercicio_es_el_de_la_biblioteca_y_no_el_que_diga_el_navegador(kine_a, fake_db):
    en_biblioteca(fake_db, "squat", id_=50)
    r = asignar(kine_a, 1, "squat", ejercicio=9, fk_id_ejercicio=9, paciente=2, modo="rutina", rutina=1)      # intentos de forzar otro
    datos = evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], KINE_A)
    assert (datos["ejercicio"], datos["paciente"], datos["modo"]) == (50, 1, "presencial") and "rutina" not in datos


def test_con_varios_ejercicios_del_mismo_movimiento_se_toma_el_primero_de_la_biblioteca(kine_a, fake_db):
    en_biblioteca(fake_db, "squat", id_=70, nombre="Sentadilla B")
    en_biblioteca(fake_db, "squat", id_=60, nombre="Sentadilla A")
    en_biblioteca(fake_db, "pushup", id_=5)
    datos = evaluacion.verificar(flask_app.secret_key, asignar(kine_a, 1, "squat").get_json()["token"], KINE_A)
    assert datos["ejercicio"] == 60


def test_tipo_sin_ejercicio_en_la_biblioteca_da_422(kine_a, fake_db):
    en_biblioteca(fake_db, "pushup")                                       # hay otro movimiento, pero no el pedido
    for tipo in ("squat", "dibujar_articulaciones", "moonwalk"):
        r = asignar(kine_a, 1, tipo)
        assert r.status_code == 422, tipo
        assert r.get_json() == {"mensaje": NO_ESTA_COMPLETO}               # sin token: no se inventa un ejercicio
        assert r.get_json()["mensaje"].startswith(NO_ESTA)
    assert fake_db.rows("Registros") == []


@pytest.mark.parametrize("cuerpo", [
    {}, {"tipo": "squat"}, {"id_paciente": 1}, {"id_paciente": "1", "tipo": "squat"}, {"id_paciente": True, "tipo": "squat"},
    {"id_paciente": 1.5, "tipo": "squat"}, {"id_paciente": None, "tipo": "squat"}, {"id_paciente": [1], "tipo": "squat"},
    {"id_paciente": 1, "tipo": 7}, {"id_paciente": 1, "tipo": ["squat"]}, {"id_paciente": 1, "tipo": ""}, {"id_paciente": 10 ** 30, "tipo": "squat"},
])
def test_un_cuerpo_mal_formado_da_400_sin_token(kine_a, fake_db, cuerpo):
    en_biblioteca(fake_db, "squat")
    r = kine_a.post(URL, json=cuerpo)
    assert r.status_code == 400 and "token" not in r.get_json()


def test_un_cuerpo_que_no_es_json_da_400(kine_a, fake_db):
    en_biblioteca(fake_db, "squat")
    for r in (kine_a.post(URL), kine_a.post(URL, data="no es json", content_type="application/json"),
              kine_a.post(URL, data={"id_paciente": "1", "tipo": "squat"}), kine_a.post(URL, json=[1, "squat"])):
        assert r.status_code == 400 and "token" not in (r.get_json(silent=True) or {})


# --------------------------------------------------------------------------- a quién se puede asignar
def test_no_se_puede_asignar_un_paciente_ajeno(kine_a, fake_db):
    en_biblioteca(fake_db, "squat")
    r = asignar(kine_a, 3, "squat")                                        # el paciente 3 es de otro kinesiólogo
    assert r.status_code == 404 and "token" not in r.get_json()            # como si no existiera: no se confirma que esa ficha esté
    r = asignar(kine_a, 999, "squat")
    assert r.status_code == 404 and "token" not in r.get_json()            # y es la misma respuesta que para una ficha que no existe


def test_no_se_puede_asignar_un_paciente_inactivo(kine_a, fake_db):
    en_biblioteca(fake_db, "squat")
    dar_de_baja(fake_db, 2)                                                # es de kinea, pero la ficha esta dada de baja
    r = asignar(kine_a, 2, "squat")
    assert r.status_code == 404 and "token" not in r.get_json()


def test_el_administrador_y_la_persona_mayor_no_pueden_asignar(login_as, fake_db):
    en_biblioteca(fake_db, "squat")
    for usuario, estado in (("admin", 403), ("paciente", 302)):    # la persona mayor no tiene sesion en la zona del personal: va al login
        r = asignar(login_as(usuario), 1, "squat")
        assert r.status_code == estado, usuario
        assert b'"token"' not in r.data


def test_sin_sesion_va_al_login(client, fake_db):
    en_biblioteca(fake_db, "squat")
    r = asignar(client, 1, "squat")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_cada_kinesiologo_asigna_solo_a_los_suyos(login_as, fake_db):
    en_biblioteca(fake_db, "squat")
    assert asignar(login_as("kineb"), 3, "squat").status_code == 200
    assert asignar(login_as("kineb"), 1, "squat").status_code == 404


def test_la_bandera_de_video_solo_viaja_si_la_ficha_autoriza(kine_a, fake_db):
    en_biblioteca(fake_db, "squat")
    sin = evaluacion.verificar(flask_app.secret_key, asignar(kine_a, 1, "squat").get_json()["token"], KINE_A)
    assert "autoriza_video" not in sin                                     # sin autorizacion el token no la trae: el canal no da ticket
    autorizar_video(fake_db, 1)
    con = evaluacion.verificar(flask_app.secret_key, asignar(kine_a, 1, "squat").get_json()["token"], KINE_A)
    assert con["autoriza_video"] is True                                   # (ver los ticket de grabacion en tests/test_subida_grabaciones.py)


def test_asignar_queda_auditado_con_el_paciente_incluso_el_intento_ajeno(kine_a, fake_db):
    en_biblioteca(fake_db, "squat")
    asignar(kine_a, 1, "squat")
    asignar(kine_a, 3, "squat")
    asignar(kine_a, 1, "moonwalk")
    eventos = [e for e in fake_db.rows("Auditoria") if e["accion"] == "vision.sesion_asignada"]
    assert [(e["paciente_id"], e["estado_http"], e["resultado"], e["username"]) for e in eventos] == [
        (1, 200, "ok", "kinea"), (3, 404, "fallido", "kinea"), (1, 422, "fallido", "kinea")]
    assert "token" not in str(fake_db.rows("Auditoria"))                   # el token firmado no se guarda en la auditoria


def test_exige_csrf_y_rol_kinesiologo(app_csrf, client_csrf, fake_db):
    en_biblioteca(fake_db, "squat")
    entrar(app_csrf, client_csrf, "kinea")
    sin = client_csrf.post(URL, json={"id_paciente": 1, "tipo": "squat"})                  # sin la cabecera del token
    falso = client_csrf.post(URL, json={"id_paciente": 1, "tipo": "squat"}, headers={"X-CSRFToken": "falso"})
    assert sin.status_code == 400 and falso.status_code == 400 and b'"token"' not in sin.data + falso.data
    bueno = client_csrf.post(URL, json={"id_paciente": 1, "tipo": "squat"}, headers={"X-CSRFToken": token_de(client_csrf, "/video_template")})
    assert bueno.status_code == 200 and bueno.get_json()["token"]
    # El administrador, con su propio token CSRF valido, tampoco: la ruta es del kinesiologo.
    otro = app_csrf.test_client()
    entrar(app_csrf, otro, "admin")
    r = otro.post(URL, json={"id_paciente": 1, "tipo": "squat"}, headers={"X-CSRFToken": token_de(otro, "/video_template")})
    assert r.status_code == 403 and b'"token"' not in r.data


# ============================================================================================ el canal y lo que se guarda
class _SesionConPersona:
    incluir_landmarks = True

    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=True):
        self.tipo, self.n = tipo, 0

    def procesar(self, frame):
        self.n += 1
        return frame, {"detectado": True, "count": self.n}

    def cerrar(self):
        pass


def _limpiar():
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()


@pytest.fixture
def canal(app, login_as, monkeypatch):
    """``abrir(cliente, token, frames)``: abre una conexion de tiempo real con ese token y manda ``frames`` cuadros."""
    _limpiar()
    monkeypatch.setattr(socket_events, "EjercicioSession", _SesionConPersona)

    def abrir(cliente, token=None, frames=3, tipo="squat"):
        c = socketio.test_client(flask_app, flask_test_client=cliente)
        c.get_received()
        c.emit("iniciar_sesion", {"token": token} if token else {"tipo_ejercicio": tipo})
        for _ in range(frames):
            c.emit("frame", JPEG)
        c.get_received()
        return c
    yield abrir
    _limpiar()


def test_el_resultado_se_guarda_en_el_paciente_elegido(kine_a, canal, fake_db):
    ejercicio = en_biblioteca(fake_db, "squat")
    c = canal(kine_a, asignar(kine_a, 2, "squat").get_json()["token"])            # José, no María
    acuse = c.emit("finalizar_sesion", callback=True)
    assert acuse["guardado"] is True and acuse["repeticiones"] == 3
    (fila,) = fake_db.rows("Registros")
    assert (fila["fk_id_paciente"], fila["modo"], fila["fk_id_ejercicio"], fila["medicion"]) == (2, "presencial", ejercicio, "camara")
    assert (fila["fk_id_rutina"], fila["fk_id_capsula"], fila["fk_id_item_capsula"], fila["fk_id_asignacion"], fila["serie"]) == (None,) * 5
    assert fila["repeticiones"] == 3 and fila["motivo_fin"] == "finalizada"
    (evento,) = [e for e in fake_db.rows("Auditoria") if e["accion"] == "evaluacion.guardada"]
    assert evento["paciente_id"] == 2 and evento["username"] == "kinea"           # el guardado tambien queda a nombre de ese paciente


def test_cerrar_la_pestana_guarda_lo_hecho_en_el_paciente_elegido(kine_a, canal, fake_db):
    en_biblioteca(fake_db, "squat")
    c = canal(kine_a, asignar(kine_a, 1, "squat").get_json()["token"])
    c.disconnect()
    (fila,) = fake_db.rows("Registros")
    assert (fila["fk_id_paciente"], fila["modo"], fila["motivo_fin"]) == (1, "presencial", "desconexion")


def test_sin_paciente_no_guarda_nada(kine_a, canal, fake_db):
    en_biblioteca(fake_db, "squat")
    c = canal(kine_a, None)                                                # el modo libre de siempre: sin token
    acuse = c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert acuse["guardado"] is False and fake_db.rows("Registros") == []
    assert [e for e in fake_db.rows("Auditoria") if e["accion"] == "vision.sesion_asignada"] == []      # ni siquiera se pidio la ruta


def test_el_navegador_no_puede_cambiar_el_paciente_con_el_canal(kine_a, canal, fake_db):
    en_biblioteca(fake_db, "squat")
    token = asignar(kine_a, 1, "squat").get_json()["token"]
    c = socketio.test_client(flask_app, flask_test_client=kine_a)
    c.get_received()
    c.emit("iniciar_sesion", {"token": token, "paciente": 2, "id_paciente": 2, "modo": "rutina", "tipo_ejercicio": "pushup"})
    for _ in range(2):
        c.emit("frame", JPEG)
    c.emit("finalizar_sesion", callback=True)
    (fila,) = fake_db.rows("Registros")
    assert (fila["fk_id_paciente"], fila["modo"]) == (1, "presencial")


def test_el_token_de_otro_kinesiologo_no_sirve_en_el_canal(kine_a, login_as, canal, fake_db):
    en_biblioteca(fake_db, "squat")
    token = asignar(kine_a, 1, "squat").get_json()["token"]
    ajeno = login_as("kineb")
    c = socketio.test_client(flask_app, flask_test_client=ajeno)
    c.get_received()
    c.emit("iniciar_sesion", {"token": token})
    assert [e["name"] for e in c.get_received()] == ["error_sesion"]
    c.emit("frame", JPEG)
    c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert fake_db.rows("Registros") == []


def test_sin_actividad_no_se_guarda_una_sesion_presencial(kine_a, canal, fake_db):
    en_biblioteca(fake_db, "squat")
    c = canal(kine_a, asignar(kine_a, 1, "squat").get_json()["token"], frames=0)
    c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert fake_db.rows("Registros") == []


# --------------------------------------------------------------------------- reconectar
def test_reconectar_no_duplica_el_registro(kine_a, login_as, canal, fake_db):
    en_biblioteca(fake_db, "squat")
    token = asignar(kine_a, 1, "squat").get_json()["token"]

    c = canal(kine_a, token, frames=3)
    c.emit("finalizar_sesion", callback=True)             # el acuse y la desconexion llegan juntos: sigue siendo UNA fila
    c.disconnect()
    assert len(fake_db.rows("Registros")) == 1

    otra = canal(login_as("kinea"), token, frames=0)       # el navegador reconecta con el MISMO token, pero aun sin actividad
    otra.emit("finalizar_sesion", callback=True)
    otra.disconnect()
    assert len(fake_db.rows("Registros")) == 1

    # Reiniciar la sesion en la misma conexion guarda lo anterior una sola vez.
    c2 = canal(kine_a, token, frames=2)
    c2.emit("iniciar_sesion", {"token": token})
    c2.emit("finalizar_sesion", callback=True)
    c2.disconnect()
    assert len(fake_db.rows("Registros")) == 2             # la segunda conexion (2 cuadros) es otra sesion de camara, no una copia


def test_una_reconexion_con_actividad_es_otra_sesion_del_mismo_paciente_y_no_una_copia(kine_a, login_as, canal, fake_db):
    """Cortar y reconectar reinicia el contador: la parte anterior queda guardada UNA vez («desconexion») y la nueva es otra fila,
    con otra ``sesion_camara``, del mismo paciente y en el mismo modo. Ninguna fila repite a la otra."""
    en_biblioteca(fake_db, "squat")
    token = asignar(kine_a, 1, "squat").get_json()["token"]
    primera = canal(kine_a, token, frames=3)
    primera.disconnect()                                   # se cae la conexion
    segunda = canal(login_as("kinea"), token, frames=2)    # y el navegador vuelve con el mismo token
    segunda.emit("finalizar_sesion", callback=True)
    segunda.disconnect()
    filas = fake_db.rows("Registros")
    assert len(filas) == 2 and len({f["sesion_camara"] for f in filas}) == 2
    assert sorted(f["repeticiones"] for f in filas) == [2, 3]
    assert {(f["fk_id_paciente"], f["modo"]) for f in filas} == {(1, "presencial")}


def test_guardar_dos_veces_la_misma_sesion_de_camara_deja_una_sola_fila(kine_a, canal, fake_db):
    """La garantia de fondo: el mismo ``sesion_camara`` nunca da dos filas, ni aunque el guardado se repita (base lenta, reintento)."""
    from app.repositories import get_repo
    from app.services import registros
    from app.services.resumen_sesion import ResumenSesion
    en_biblioteca(fake_db, "squat")
    c = canal(kine_a, asignar(kine_a, 1, "squat").get_json()["token"])
    c.emit("finalizar_sesion", callback=True)
    (fila,) = fake_db.rows("Registros")
    resumen = ResumenSesion("squat")
    resumen.registrar({"detectado": True, "count": 1, "rango_movimiento": 70.0})
    contexto = {"paciente": 1, "ejercicio": fila["fk_id_ejercicio"], "sesion_camara": fila["sesion_camara"], "modo": "presencial"}
    guardada, creado = registros.guardar(get_repo().como_servicio(), contexto, resumen, "finalizada")
    assert guardada is not None and creado is False and len(fake_db.rows("Registros")) == 1


# ============================================================================================ el historial y el plan del dia
def test_el_historial_marca_la_sesion_como_presencial(kine_a, canal, fake_db):
    en_biblioteca(fake_db, "squat", nombre="Sentadilla con cámara")
    c = canal(kine_a, asignar(kine_a, 1, "squat").get_json()["token"])
    c.emit("finalizar_sesion", callback=True)
    html = texto(kine_a.get("/paciente/1?pestana=historial"))
    assert "Sentadilla con cámara" in html and "Presencial" in html and "En casa" not in html
    # Y la fila que arma el servicio (lo que el historial dibuja) dice lo mismo.
    from app.repositories import get_repo
    from app.services import historial
    pagina = historial.pagina_de_historial(get_repo(), 1, 1)
    assert [f["lugar"] for f in pagina.filas] == ["presencial"]


def test_la_sesion_de_otro_paciente_no_aparece_en_el_historial_de_este(kine_a, canal, fake_db):
    en_biblioteca(fake_db, "squat", nombre="Sentadilla con cámara")
    canal(kine_a, asignar(kine_a, 2, "squat").get_json()["token"]).emit("finalizar_sesion", callback=True)
    assert "Sentadilla con cámara" not in texto(kine_a.get("/paciente/1?pestana=historial"))
    assert "Sentadilla con cámara" in texto(kine_a.get("/paciente/2?pestana=historial"))


def test_el_registro_presencial_no_cuenta_para_el_plan_del_dia(kine_a, canal, mundo):    # noqa: F811
    """La capsula de hoy del paciente 1 pide «Sentarse y pararse» (ejercicio 21, movimiento sit_to_stand), y la sesion presencial mide justo
    ese ejercicio: aun asi no es una serie de la capsula (no tiene capsula ni asignacion) y el plan sigue como estaba."""
    from app.repositories import get_repo
    antes = plan_paciente.plan_de_hoy(get_repo(), 1, formato.hoy())
    assert antes["resumen"]["completados"] == 0 and antes["resumen"]["actual_numero"] == 1

    c = canal(kine_a, asignar(kine_a, 1, "sit_to_stand").get_json()["token"], frames=12)      # mas repeticiones que las 5 que pide el paso
    c.emit("finalizar_sesion", callback=True)
    (fila,) = mundo.rows("Registros")
    assert fila["fk_id_ejercicio"] == 21 and fila["modo"] == "presencial" and fila["repeticiones"] == 12
    assert (fila["fk_id_capsula"], fila["fk_id_item_capsula"], fila["fk_id_asignacion"], fila["serie"]) == (None,) * 4

    despues = plan_paciente.plan_de_hoy(get_repo(), 1, formato.hoy())
    assert despues["registros"] == []                                     # ni siquiera se junta con las series de la capsula
    assert despues["resumen"] == antes["resumen"] and despues["resumen"]["completados"] == 0
    assert [p["series_hechas"] for p in despues["pasos"]] == [0, 0, 0]


def test_aunque_un_registro_presencial_trajera_la_capsula_el_recorrido_no_lo_cuenta():
    """Cinturon: la regla del recorrido mira el modo, no solo que el registro traiga el item de la capsula."""
    pasos = recorrido.armar([{"id": 31, "fk_id_ejercicio": 21, "series": 1, "cantidad": 5, "descanso_seg": 0, "nivel": None, "apoyo": None,
                              "tobillera_kg": None}],
                            {21: {"id": 21, "nombre": "Sentarse y pararse", "unidad_dosis": "repeticiones", "tipo_evaluacion": "sit_to_stand",
                                  "tipo": "equilibrio", "por_lado": False, "usa_tobillera": False, "cantidad_base": 10, "descanso_base_seg": 0,
                                  "equipamiento": "", "grupo_muscular": "", "link_video": "", "descripcion": ""}}, {})
    registro = {"modo": "presencial", "fk_id_item_capsula": 31, "serie": 1, "medicion": "camara", "repeticiones": 9, "repeticiones_objetivo": 5}
    _, resumen = recorrido.con_progreso(pasos, [registro])
    assert resumen["completados"] == 0
    _, resumen = recorrido.con_progreso(pasos, [{**registro, "modo": "autoguiado"}])
    assert resumen["completados"] == 1                                    # (la misma fila, hecha en casa, sí cuenta: la prueba no es vacía)


# ============================================================================================ la base de datos
def test_la_migracion_permite_el_modo_presencial_y_conserva_los_anteriores():
    ruta = os.path.join(RAIZ, "supabase", "migrations", "20261128110000_evaluacion_presencial.sql")
    sql = open(ruta, encoding="utf-8").read()
    assert 'drop constraint if exists registros_modo_chk' in sql                  # idempotente: se puede correr dos veces
    comprobacion = re.search(r"check \(modo is null or modo in \(([^)]*)\)\)", sql)
    assert comprobacion, "falta la comprobacion de modo"
    modos = set(re.findall(r"'(\w+)'", comprobacion.group(1)))
    assert modos == {"rutina", "autoguiado", "supervisado", "presencial"}          # los tres de siempre y el nuevo
    assert "modo text" not in sql and "drop column" not in sql.lower()             # no toca los datos


# ============================================================================================ la pantalla
def _pacientes_de(respuesta):
    return datos_de_pagina(respuesta)["props"]["pacientes"]


def test_el_selector_ofrece_solo_los_pacientes_activos_del_kinesiologo(kine_a, fake_db):
    r = kine_a.get("/video_template")
    html = texto(r)
    assert 'for="selectorPaciente"' in html and "Paciente (opcional)" in html
    assert _pacientes_de(r) == [{"id_paciente": 2, "nombre_completo": "José Pérez"}, {"id_paciente": 1, "nombre_completo": "María González"}]
    assert "Pedro Ajeno" not in html                                       # el paciente de otro kinesiólogo
    dar_de_baja(fake_db, 2)
    assert [p["id_paciente"] for p in _pacientes_de(kine_a.get("/video_template"))] == [1]


def test_la_pagina_no_entrega_mas_datos_del_paciente_que_el_id_y_el_nombre(kine_a, fake_db):
    crudo = texto(kine_a.get("/video_template"))
    for dato in ("fecha_nacimiento", "1948-03-14", "62.5", "genero", "fk_id_limitacion", "autoriza_video"):
        assert dato not in crudo, dato


def test_el_selector_no_aparece_al_administrador_ni_al_evaluar_desde_una_rutina(login_as, fake_db):
    html = texto(login_as("admin").get("/video_template"))
    assert "Paciente (opcional)" not in html and "Modo libre" in html
    fake_db.rows("Ejercicios")[0]["tipo_evaluacion"] = "squat"
    html = texto(login_as("kinea").get("/rutina/1/ejercicios/1/evaluar"))
    assert "Paciente (opcional)" not in html and "selectorPaciente" not in html


def test_sin_pacientes_el_modo_libre_queda_como_hoy(kine_a, fake_db):
    for p in fake_db.rows("Pacientes"):
        p["activo"] = False
    html = texto(kine_a.get("/video_template"))
    assert "Paciente (opcional)" not in html and "Modo libre" in html


def test_si_no_se_pueden_leer_los_pacientes_el_modo_libre_sigue_funcionando(kine_a, monkeypatch):
    from app.repositories import Repositorio

    def falla(self, *a, **k):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "listar_pacientes_de", falla)
    r = kine_a.get("/video_template")
    assert r.status_code == 200 and _pacientes_de(r) == [] and "Modo libre" in texto(r)


def test_el_modo_libre_sin_paciente_sigue_diciendo_que_no_se_guarda(kine_a):
    html = texto(kine_a.get("/video_template"))
    assert "Modo libre" in html and "ni se guarda" in html and 'value="dibujar_articulaciones"' in html


def test_la_ruta_aparece_en_el_mapa_solo_para_el_kinesiologo(kine_a, login_as):
    assert "vision.sesion_asignada" in datos_de_pagina(kine_a.get("/video_template"))["global"]["rutas"]
    assert "vision.sesion_asignada" not in datos_de_pagina(login_as("admin").get("/video_template"))["global"]["rutas"]


# --------------------------------------------------------------------------- los movimientos que la biblioteca sí tiene (ronda de arreglos 1)
def _movimientos_de(respuesta):
    return datos_de_pagina(respuesta)["props"]["movimientos_en_biblioteca"]


def test_la_pagina_dice_que_movimientos_tienen_ejercicio_en_la_biblioteca(kine_a, fake_db):
    assert _movimientos_de(kine_a.get("/video_template")) == []            # biblioteca sin movimientos asociados: ninguno sirve
    en_biblioteca(fake_db, "squat", id_=50)
    en_biblioteca(fake_db, "ankle_pump", id_=51)
    en_biblioteca(fake_db, "squat", id_=52, nombre="Otra sentadilla")      # repetido: una sola vez
    en_biblioteca(fake_db, "raro", id_=53)                                 # un valor que la camara no conoce no cuenta
    assert _movimientos_de(kine_a.get("/video_template")) == ["ankle_pump", "squat"]


def test_el_movimiento_que_se_ofrece_es_el_que_la_ruta_aceptaria(kine_a, fake_db):
    """La pantalla y la ruta salen de la misma biblioteca: todo lo que la pagina marca con ejercicio, la ruta lo asigna; lo demas da 422."""
    en_biblioteca(fake_db, "ankle_pump", id_=51)
    en_biblioteca(fake_db, "sit_to_stand", id_=52)
    ofrecidos = _movimientos_de(kine_a.get("/video_template"))
    from app.constants import EJERCICIOS_CAMARA
    for tipo, _ in EJERCICIOS_CAMARA:
        assert (asignar(kine_a, 1, tipo).status_code == 200) is (tipo in ofrecidos), tipo


def test_sin_pacientes_o_para_el_administrador_no_hay_lista_y_el_modo_libre_queda_igual(login_as, fake_db):
    en_biblioteca(fake_db, "squat")
    assert _movimientos_de(login_as("admin").get("/video_template")) is None       # no asigna: la pantalla no usa la lista
    for p in fake_db.rows("Pacientes"):
        p["activo"] = False
    assert _movimientos_de(login_as("kinea").get("/video_template")) is None


def test_si_no_se_puede_leer_la_biblioteca_la_pantalla_ofrece_todo_como_antes(kine_a, monkeypatch):
    """Una lista desconocida (null) no es una lista vacia: con ella la pantalla no marca nada y el servidor responde con el motivo."""
    from app.repositories import Repositorio

    def falla(self, *a, **k):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "listar_movimientos_con_ejercicio", falla)
    r = kine_a.get("/video_template")
    assert r.status_code == 200 and _movimientos_de(r) is None and len(_pacientes_de(r)) == 2


def test_la_evaluacion_desde_una_rutina_no_trae_la_lista(login_as, fake_db):
    fake_db.rows("Ejercicios")[0]["tipo_evaluacion"] = "squat"
    props = datos_de_pagina(login_as("kinea").get("/rutina/1/ejercicios/1/evaluar"))["props"]
    assert props.get("movimientos_en_biblioteca") is None and not props.get("pacientes")      # el ejercicio ya viene fijado por la rutina
