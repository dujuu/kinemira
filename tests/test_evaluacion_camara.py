"""HU-03: la cámara evalúa el ejercicio real de la rutina, y el servidor decide cuál."""

import json
import os
import re

import pytest

from app import app as flask_app
from app import socket_events
from app.constants import EJERCICIOS_CAMARA
from app.extensions import socketio
from app.functions import EJERCICIOS_VALIDOS
from app.services import evaluacion
from tests.conftest import KINE_A, KINE_B, texto

SECRETO = "secreto-de-prueba-para-el-token"
TIPOS = [k for k, _ in EJERCICIOS_CAMARA]


def token_de(html):
    """El token firmado que el servidor entrega a la pantalla de evaluación (va en los datos de la pantalla)."""
    m = re.search(r'<script type="application/json" id="datos-pagina">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))["props"]["token"]


def nuevo_item(fake_db, tipo, rutina=1, nombre=None, id_ej=None):
    """Agrega un ejercicio al catalogo (con ``tipo``) y a la rutina; devuelve el id del item."""
    id_ej = id_ej or max(e["id"] for e in fake_db.rows("Ejercicios")) + 1
    fake_db.rows("Ejercicios").append({"id": id_ej, "nombre": nombre or f"Ejercicio {tipo}", "tipo": "fuerza",
                                       "dificultad": "baja", "tipo_evaluacion": tipo})
    id_item = max(i["id"] for i in fake_db.rows("RutinaEjercicios")) + 1
    fake_db.rows("RutinaEjercicios").append({"id": id_item, "fk_id_rutina": rutina, "fk_id_ejercicio": id_ej,
                                             "orden": 100 + id_item})
    return id_item


@pytest.fixture
def kine(login_as):
    return login_as("kinea")


# ------------------------------------------------------- catálogo ↔ motor
def test_los_movimientos_del_catalogo_son_exactamente_los_del_motor():
    assert set(TIPOS) == set(EJERCICIOS_VALIDOS) - {"dibujar_articulaciones"}


# ------------------------------------------------------------------ token
def _emitir(**cambios):
    datos = dict(usuario=KINE_A, paciente=1, rutina=1, item=1, ejercicio=9, tipo="squat")
    return evaluacion.emitir(SECRETO, **{**datos, **cambios})


def test_token_valido_devuelve_los_datos_firmados():
    datos = evaluacion.verificar(SECRETO, _emitir(), KINE_A)
    assert datos == {"usuario": KINE_A, "paciente": 1, "rutina": 1, "item": 1, "ejercicio": 9, "tipo": "squat"}


def test_token_de_otro_usuario_se_rechaza():
    assert evaluacion.verificar(SECRETO, _emitir(), KINE_B) is None


def test_token_manipulado_o_con_otra_clave_se_rechaza():
    t = _emitir()
    assert evaluacion.verificar(SECRETO, t[:-3] + "xxx", KINE_A) is None
    assert evaluacion.verificar("otra-clave", t, KINE_A) is None


def test_token_vencido_se_rechaza():
    assert evaluacion.verificar(SECRETO, _emitir(), KINE_A, max_age=-1) is None


@pytest.mark.parametrize("basura", [None, "", "abc", 123, b"bytes", {"a": 1}])
def test_basura_en_lugar_de_token_se_rechaza(basura):
    assert evaluacion.verificar(SECRETO, basura, KINE_A) is None


def test_token_con_campos_faltantes_se_rechaza():
    s = evaluacion._serializador(SECRETO).dumps({"usuario": KINE_A, "tipo": "squat"})
    assert evaluacion.verificar(SECRETO, s, KINE_A) is None


# -------------------------------------------------------- ruta de evaluación
@pytest.mark.parametrize("tipo", TIPOS)
def test_los_cuatro_movimientos_del_motor_se_pueden_evaluar_desde_la_rutina(kine, fake_db, tipo):
    item = nuevo_item(fake_db, tipo, nombre=f"Mov {tipo}")
    r = kine.get(f"/rutina/1/ejercicios/{item}/evaluar")
    html = texto(r)
    assert r.status_code == 200
    assert f'"tipo": "{tipo}"' in html or f'"tipo":"{tipo}"' in html
    assert "Evaluar: Mov " + tipo in html and "Paciente: " in html
    assert f"<title>Evaluar: Mov {tipo} · " in html
    datos = evaluacion.verificar(flask_app.secret_key, token_de(html), KINE_A)
    assert (datos["tipo"], datos["paciente"], datos["rutina"], datos["item"]) == (tipo, 1, 1, item)


def test_el_selector_de_ejercicio_queda_fijo_y_sin_otras_opciones(kine, fake_db):
    html = texto(kine.get(f"/rutina/1/ejercicios/{nuevo_item(fake_db, 'pushup')}/evaluar"))
    selector = html.split('id="selectorEjercicio"')[1].split("</select>")[0]
    assert "disabled" in selector and selector.count("<option") == 1 and 'value="pushup"' in selector
    assert 'value="squat"' not in selector


def test_ya_no_hay_un_tipo_fijo_en_el_codigo_del_cliente():
    ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "front", "src", "conexiones", "evaluacion.js")
    js = open(ruta, encoding="utf-8").read()
    # El token que viaja es el de la rutina o el que el SERVIDOR firma para el paciente elegido; su ciclo de vida vive en la lib
    # (crearTokenDeSesion, con sus pruebas en tests/js/evaluacion_presencial.test.js) y aqui solo se conecta: no queda una copia suelta
    # del token en esta pantalla, que seria justo lo que podria arrastrarse de una sesion a otra.
    assert "tokenFijo: tokenEvaluacion" in js and "token: sesion.token || undefined" in js and "sesion.preparar(ui.pacienteId)" in js
    assert "let token" not in js


def test_ejercicio_sin_movimiento_asociado_avisa_y_vuelve_a_la_rutina(kine, fake_db):
    item = nuevo_item(fake_db, None, nombre="Caminata guiada")
    r = kine.get(f"/rutina/1/ejercicios/{item}/evaluar", follow_redirects=True)
    assert "«Caminata guiada» aún no se evalúa con cámara" in texto(r)


def test_la_url_no_permite_forzar_un_ejercicio_de_otra_rutina(kine, fake_db):
    ajeno = nuevo_item(fake_db, "squat", rutina=2)
    assert kine.get(f"/rutina/1/ejercicios/{ajeno}/evaluar").status_code == 404


def test_rutina_ajena_inexistente_y_item_inexistente(kine):
    assert kine.get("/rutina/2/ejercicios/3/evaluar").status_code == 403   # rutina de otro kinesiologo
    assert kine.get("/rutina/999/ejercicios/1/evaluar").status_code == 404
    assert kine.get("/rutina/1/ejercicios/9999/evaluar").status_code == 404


def test_solo_el_kinesiologo_dueno_puede_evaluar(client, login_as, fake_db):
    item = nuevo_item(fake_db, "squat")
    assert client.get(f"/rutina/1/ejercicios/{item}/evaluar").status_code == 302
    assert login_as("admin").get(f"/rutina/1/ejercicios/{item}/evaluar").status_code == 403
    assert login_as("kineb").get(f"/rutina/1/ejercicios/{item}/evaluar").status_code == 403


def test_la_pagina_con_token_no_se_guarda_en_cache(kine, fake_db):
    r = kine.get(f"/rutina/1/ejercicios/{nuevo_item(fake_db, 'squat')}/evaluar")
    assert r.headers["Cache-Control"] == "no-store"


def test_la_rutina_ofrece_evaluar_solo_si_el_ejercicio_tiene_movimiento(kine, fake_db):
    nuevo_item(fake_db, "squat", nombre="Con camara")
    nuevo_item(fake_db, None, nombre="Sin camara")
    html = texto(kine.get("/seleccionar_ejercicio/1"))
    assert 'aria-label="Evaluar Con camara con la cámara' in html
    assert "Evaluar Sin camara" not in html and "Sin evaluación por cámara" in html


def test_el_modo_libre_no_se_asocia_a_nadie(kine):
    html = texto(kine.get("/video_template"))
    assert "configuracionCamara" not in html and "Modo libre" in html
    assert 'value="dibujar_articulaciones"' in html


def test_la_evaluacion_queda_auditada_con_el_paciente(kine, fake_db):
    kine.get(f"/rutina/1/ejercicios/{nuevo_item(fake_db, 'squat')}/evaluar")
    e = [x for x in fake_db.db["Auditoria"] if x["accion"] == "rutinas.evaluar"][-1]
    assert (e["paciente_id"], e["resultado"], e["username"]) == (1, "ok", "kinea")


# --------------------------------------------------------- formulario del admin
DATOS = {"nombre": "Marcha", "tipo": "flexibilidad", "descripcion": "Camine con cuidado."}


def test_el_administrador_asocia_un_movimiento_al_ejercicio(login_as, fake_db):
    login_as("admin").post("/listar_ejercicios", data={**DATOS, "tipoEvaluacion": "knee_extension"})
    assert fake_db.rows("Ejercicios")[-1]["tipo_evaluacion"] == "knee_extension"


def test_sin_movimiento_se_guarda_vacio_y_uno_invalido_se_rechaza(login_as, fake_db):
    admin = login_as("admin")
    admin.post("/listar_ejercicios", data={**DATOS, "tipoEvaluacion": ""})
    assert fake_db.rows("Ejercicios")[-1]["tipo_evaluacion"] is None
    antes = len(fake_db.rows("Ejercicios"))
    r = admin.post("/listar_ejercicios", data={**DATOS, "tipoEvaluacion": "moonwalk"})
    assert r.status_code == 200 and len(fake_db.rows("Ejercicios")) == antes
    assert "Elige un movimiento de la lista." in texto(r)


def test_editar_muestra_el_movimiento_actual(login_as, fake_db):
    fake_db.rows("Ejercicios")[0]["tipo_evaluacion"] = "pushup"
    html = texto(login_as("admin").get("/editar_ejercicio/9"))
    assert '<option value="pushup" selected>' in html


# ------------------------------------------------------- canal de tiempo real
class _SesionFalsa:
    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=False):
        self.tipo, self.cerrada = tipo, False

    def cerrar(self):
        self.cerrada = True


@pytest.fixture
def canal(app, login_as, monkeypatch):
    monkeypatch.setattr(socket_events, "EjercicioSession", _SesionFalsa)
    socket_events._sesiones.clear(), socket_events._contextos.clear()

    def conectar(usuario="kinea"):
        c = socketio.test_client(flask_app, flask_test_client=login_as(usuario))
        c.get_received()
        return c
    yield conectar
    socket_events._sesiones.clear(), socket_events._contextos.clear()


def respuesta(cliente, evento):
    return [m["args"][0] for m in cliente.get_received() if m["name"] == evento]


def test_con_token_manda_el_tipo_del_servidor_aunque_el_navegador_declare_otro(canal):
    c = canal()
    token = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, rutina=1, item=1,
                              ejercicio=9, tipo="squat")
    c.emit("iniciar_sesion", {"token": token, "tipo_ejercicio": "pushup"})   # intento de forzar otro
    assert respuesta(c, "sesion_lista")[0]["tipo_ejercicio"] == "squat"
    (sesion,) = socket_events._sesiones.values()
    assert sesion.tipo == "squat"
    assert next(iter(socket_events._contextos.values()))["paciente"] == 1


def test_token_invalido_o_de_otro_usuario_no_inicia_la_sesion(canal):
    c = canal("kineb")
    ajeno = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, rutina=1, item=1,
                              ejercicio=9, tipo="squat")
    for token in (ajeno, "token-falso"):
        c.emit("iniciar_sesion", {"token": token, "tipo_ejercicio": "squat"})
        assert "no es válida o venció" in respuesta(c, "error_sesion")[0]["mensaje"]
    assert socket_events._sesiones == {} and socket_events._contextos == {}


def test_sin_token_funciona_el_modo_libre_sin_contexto(canal):
    c = canal()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "knee_extension"})
    assert respuesta(c, "sesion_lista")[0]["tipo_ejercicio"] == "knee_extension"
    assert socket_events._contextos == {}


def test_sin_token_un_ejercicio_invalido_se_rechaza(canal):
    c = canal()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "moonwalk"})
    assert "Ejercicio inválido" in respuesta(c, "error_sesion")[0]["mensaje"]


def test_si_el_motor_no_arranca_se_responde_con_un_error_y_no_queda_nada(canal, monkeypatch):
    """Antes la excepción cortaba el manejador sin responder: el navegador esperaba «sesion_lista» para siempre, sin decir nada."""
    def roto(*a, **k):
        raise RuntimeError("no se pudo abrir el modelo")
    monkeypatch.setattr(socket_events, "EjercicioSession", roto)
    c = canal()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "squat"})
    recibidos = [m["name"] for m in c.get_received()]
    assert "error_sesion" in recibidos and "sesion_lista" not in recibidos
    assert socket_events._sesiones == {} and socket_events._contextos == {}


def test_sin_sesion_iniciada_no_hay_canal(client):
    # HT-09: el visitante anonimo ni siquiera logra conectarse.
    c = socketio.test_client(flask_app, flask_test_client=client)
    assert not c.is_connected()


def test_al_desconectar_se_limpia_el_contexto(canal):
    c = canal()
    token = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, rutina=1, item=1,
                              ejercicio=9, tipo="pushup")
    c.emit("iniciar_sesion", {"token": token})
    assert socket_events._contextos
    c.disconnect()
    assert socket_events._contextos == {} and socket_events._sesiones == {}


# ---------------------------------------------------------- HT-09: canal endurecido
def _sesion_con_frame(canal, monkeypatch):
    c = canal()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "squat"})
    c.get_received()
    monkeypatch.setattr(socket_events, "_decodificar_frame", lambda datos: None)   # el contenido no importa aqui
    return c


def test_un_cuadro_que_no_son_bytes_o_es_enorme_se_descarta(canal, monkeypatch):
    c = _sesion_con_frame(canal, monkeypatch)
    llamadas = []
    monkeypatch.setattr(socket_events, "_decodificar_frame", lambda datos: llamadas.append(1))
    for malo in ("texto", 123, b"", b"x" * (socket_events._MAX_BYTES_CUADRO + 1)):
        c.emit("frame", malo)
        assert "inválido" in respuesta(c, "error_frame")[0]["mensaje"]
    assert llamadas == []
    c.emit("frame", b"jpeg")
    assert llamadas == [1]


def test_pasado_el_tope_por_segundo_los_cuadros_sobrantes_se_descartan(canal, monkeypatch):
    c = _sesion_con_frame(canal, monkeypatch)
    monkeypatch.setattr(socket_events, "_tope_cuadros", socket_events.TopeCuadros("3 per minute"))
    procesados = []
    monkeypatch.setattr(socket_events, "_decodificar_frame", lambda datos: procesados.append(1))
    for _ in range(5):
        c.emit("frame", b"jpeg")
    avisos = respuesta(c, "error_frame")
    assert len(procesados) == 3 and len(avisos) == 2 and "Demasiados" in avisos[0]["mensaje"]


def test_el_tope_es_por_conexion(canal, monkeypatch):
    monkeypatch.setattr(socket_events, "_tope_cuadros", socket_events.TopeCuadros("1 per minute"))
    a, b = _sesion_con_frame(canal, monkeypatch), _sesion_con_frame(canal, monkeypatch)
    for c in (a, b):
        c.emit("frame", b"jpeg")
        c.emit("frame", b"jpeg")
        assert len(respuesta(c, "error_frame")) == 1


def test_el_canal_rechaza_un_origen_ajeno_y_acepta_el_propio(client):
    """Apreton de manos real de Engine.IO por el WSGI de la app (no un cliente simulado)."""
    url = "/socket.io/?EIO=4&transport=polling"
    assert client.get(url, headers={"Origin": "https://sitio-malicioso.example"}).status_code in (400, 403)
    assert client.get(url, headers={"Origin": "http://localhost"}).status_code == 200


def test_con_url_publica_el_canal_queda_atado_a_ese_dominio(monkeypatch):
    from app.settings import Settings
    base = {"_env_file": None, "flask_secret_key": "x" * 40, "supabase_url": "http://x", "supabase_service_role_key": "k"}
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("URL_PUBLICA", raising=False)
    assert Settings(**base).origenes_websocket == []
    assert Settings(**base, url_publica="https://kinemira.cl/").origenes_websocket == ["https://kinemira.cl"]
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://kinemira.cl,https://otro.cl")
    assert Settings(**base, url_publica="https://kinemira.cl").origenes_websocket == ["https://kinemira.cl", "https://otro.cl"]


# ------------------------------------------------- HU-28: varios cuadros en vuelo, un solo motor por conexion
def test_los_cuadros_de_una_conexion_nunca_se_procesan_a_la_vez(canal, monkeypatch):
    import threading
    import time

    activos, maximo, procesados = [0], [0], []

    class SesionLenta(_SesionFalsa):
        incluir_landmarks = True

        def procesar(self, frame):
            activos[0] += 1
            maximo[0] = max(maximo[0], activos[0])
            time.sleep(0.03)
            activos[0] -= 1
            procesados.append(1)
            return frame, {"count": len(procesados), "detectado": True}

    monkeypatch.setattr(socket_events, "EjercicioSession", SesionLenta)
    monkeypatch.setattr(socket_events, "_decodificar_frame", lambda datos: object())
    c = canal()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "squat"})
    c.get_received()
    hilos = [threading.Thread(target=c.emit, args=("frame", b"jpeg")) for _ in range(3)]    # tres en vuelo, como el navegador
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert maximo[0] == 1 and len(procesados) == 3                       # uno a la vez, y ninguno se perdio
    assert [m["args"][0]["count"] for m in c.get_received() if m["name"] == "frame_procesado"] == [1, 2, 3]


def test_si_se_acumulan_mas_cuadros_de_los_razonables_se_descartan_en_vez_de_encolar(canal, monkeypatch):
    c = canal()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "squat"})
    c.get_received()
    sid = next(iter(socket_events._sesiones))
    monkeypatch.setitem(socket_events._cola_cuadros, sid, socket_events._MAX_COLA_CUADROS)
    c.emit("frame", b"jpeg")
    assert "pendientes" in respuesta(c, "error_frame")[0]["mensaje"]
