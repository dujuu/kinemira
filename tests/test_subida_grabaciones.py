"""Video de los ejercicios (M2): el servidor emite el ticket al iniciar la sesion y recibe el video con el.

Nada de esto toca la base real: el repositorio va sobre el doble en memoria y el almacen es ``FakeAlmacen`` (tests/conftest.py).
"""

import io
import re
from datetime import datetime, timedelta, timezone

import pytest

from app import app as flask_app
from app import socket_events
from app.extensions import socketio
from app.services import almacen_video, evaluacion, grabaciones
from app.settings import get_settings
from tests.conftest import ADMIN, KINE_A, KINE_B, PACIENTE_USUARIO, texto
from tests.test_csrf import entrar, token_de

URL = "/grabaciones/subir"
SESION = "6f1c2a9e-3b7d-4c55-9a10-7d2e8b1f0c44"
OTRA_SESION = "0b9d4f6a-1e2c-4a3b-8c7d-5e6f7a8b9c0d"
WEBM = b"\x1a\x45\xdf\xa3" + b"v" * 400                    # cabecera de un WebM de verdad + relleno
MP4 = b"\x00\x00\x00\x18ftypisom" + b"v" * 400            # cabecera de un MP4 de verdad + relleno


def _autorizar(fake_db, id_paciente=1, valor=True):
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)["autoriza_video"] = valor


def _ticket(usuario=KINE_A, paciente=1, ejercicio=9, sesion=SESION, secreto=None):
    return grabaciones.emitir_ticket(secreto or flask_app.secret_key, usuario=usuario, paciente=paciente, ejercicio=ejercicio,
                                     sesion_camara=sesion)


def _subir(client, ticket, datos=WEBM, mime="video/webm", zona=None, **extra):
    """``zona="paciente"``: asi sube la pantalla de la persona mayor (usa su propia cookie de sesion, app/zonas.py)."""
    campos = {"ticket": ticket, "duracion": "12.5", **extra}
    if datos is not None:
        campos["video"] = (io.BytesIO(datos), "grabacion.webm", mime)
    return client.post(f"{URL}?zona={zona}" if zona else URL, data=campos, content_type="multipart/form-data")


@pytest.fixture
def autorizado(fake_db):
    _autorizar(fake_db)


# =================================================================================================== el ticket
class _SesionFalsa:
    incluir_landmarks = True

    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=True):
        self.n = 0

    def procesar(self, frame):
        self.n += 1
        return frame, {"detectado": True, "count": self.n}

    def cerrar(self):
        pass


def _limpiar():
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()


@pytest.fixture
def abrir(app, login_as, monkeypatch, fake_db):
    """Abre una sesion de camara por el canal y devuelve ``(sesion_lista, cliente_socket)``.

    ``autoriza_video``: lo que dice el TOKEN (lo emite la ruta que ya cargo la ficha del paciente); ``consultas``: una lista donde se
    anota cada tabla que la base recibe mientras el canal atiende ``iniciar_sesion``."""
    _limpiar()
    monkeypatch.setattr(socket_events, "EjercicioSession", _SesionFalsa)

    def token(id_usuario=KINE_A, paciente=1, autoriza_video=True):
        return evaluacion.emitir(flask_app.secret_key, usuario=id_usuario, paciente=paciente, ejercicio=9, tipo="squat",
                                 autoriza_video=True if autoriza_video else None)

    def _abrir(usuario="kinea", id_usuario=KINE_A, con_token=True, paciente=1, autoriza_video=True, consultas=None):
        c = socketio.test_client(flask_app, flask_test_client=login_as(usuario), query_string="zona=paciente" if usuario == "paciente" else None)
        c.get_received()
        carga = {"token": token(id_usuario, paciente, autoriza_video)} if con_token else {"tipo_ejercicio": "squat"}
        if consultas is not None:
            original = fake_db.table
            monkeypatch.setattr(fake_db, "table", lambda nombre: (consultas.append(nombre), original(nombre))[1])
        c.emit("iniciar_sesion", carga)
        if consultas is not None:
            monkeypatch.setattr(fake_db, "table", original)
        listas = [e["args"][0] for e in c.get_received() if e["name"] == "sesion_lista"]
        assert len(listas) == 1
        return listas[0], c
    _abrir.token = token
    yield _abrir
    _limpiar()


def test_sin_autorizacion_no_hay_ticket(abrir, fake_db):
    lista, _ = abrir(autoriza_video=False)                          # la ruta que emitio el token vio que el paciente no autoriza
    assert "grabacion" not in lista and lista["tipo_ejercicio"] == "squat"


def test_un_token_sin_la_bandera_cuenta_como_no_autorizado_aunque_la_ficha_hoy_si_autorice(abrir, fake_db):
    """Cierra por defecto: un token de antes de este cambio (o sin la clave) no da ticket; el canal no mira la ficha para corregirlo."""
    _autorizar(fake_db)
    lista, _ = abrir(autoriza_video=False)
    assert "grabacion" not in lista


def test_la_bandera_firmada_del_token_es_lo_unico_que_cuenta_no_la_ficha(abrir, fake_db):
    _autorizar(fake_db, 1, False)                                   # la ficha YA no autoriza, pero el token se emitio cuando si
    lista, _ = abrir(autoriza_video=True)
    assert "grabacion" in lista                                     # una bandera vieja no es un riesgo: guardar() vuelve a comprobar al subir


def test_iniciar_la_sesion_no_lee_los_datos_del_paciente_para_dar_el_ticket(abrir, fake_db, monkeypatch):
    """El cliente no manda cuadros hasta «sesion_lista»: ninguna lectura de la ficha puede interponerse entre «iniciar_sesion» y ella."""
    from app.repositories import Repositorio

    def prohibido(self, *a, **k):
        raise AssertionError("iniciar la sesion no debe leer la ficha del paciente")
    monkeypatch.setattr(Repositorio, "get_paciente", prohibido)
    lista, _ = abrir("kinea", KINE_A)
    assert "grabacion" in lista

    sin_video, con_video, modo_libre = [], [], []
    _, _ = abrir(autoriza_video=False, consultas=sin_video)
    _, _ = abrir(autoriza_video=True, consultas=con_video)
    _, _ = abrir(con_token=False, consultas=modo_libre)
    assert "Pacientes" not in con_video                              # (cargar al usuario de la sesion es de siempre; la ficha no)
    assert sorted(con_video) == sorted(sin_video) == sorted(modo_libre)      # dar el ticket no suma ni una consulta a lo de siempre


def test_con_autorizacion_la_sesion_lista_trae_un_ticket_del_usuario_y_del_paciente_de_la_sesion(abrir, fake_db):
    lista, c = abrir()
    grabacion = lista["grabacion"]
    assert set(grabacion) == {"ticket", "max_segundos"}
    datos = grabaciones.verificar_ticket(flask_app.secret_key, grabacion["ticket"], KINE_A)
    assert (datos["usuario"], datos["paciente"], datos["ejercicio"]) == (KINE_A, 1, 9)
    assert grabaciones.verificar_ticket(flask_app.secret_key, grabacion["ticket"], KINE_B) is None       # de nadie mas
    assert datos["sesion_camara"] == next(iter(socket_events._contextos.values()))["sesion_camara"]       # la misma sesion que se guarda
    assert 0 < grabacion["max_segundos"] <= 600
    for _ in range(3):
        c.emit("frame", _jpeg())
    c.get_received()
    c.emit("finalizar_sesion", callback=True)
    (registro,) = fake_db.rows("Registros")
    assert registro["sesion_camara"] == datos["sesion_camara"]      # el video se puede unir al registro de su serie


def test_el_ticket_es_de_la_persona_mayor_cuando_es_ella_quien_hace_el_ejercicio(abrir, fake_db):
    lista, _ = abrir("paciente", str(PACIENTE_USUARIO))             # el token de la persona mayor lleva su id como texto
    datos = grabaciones.verificar_ticket(flask_app.secret_key, lista["grabacion"]["ticket"], PACIENTE_USUARIO)
    assert datos["paciente"] == 1 and datos["usuario"] == PACIENTE_USUARIO
    assert grabaciones.verificar_ticket(flask_app.secret_key, lista["grabacion"]["ticket"], KINE_A) is None


def test_cada_serie_tiene_su_propio_ticket_y_su_propia_sesion(abrir, fake_db):
    primera, c = abrir()
    c.emit("iniciar_sesion", {"token": abrir.token()})
    segunda = [e["args"][0] for e in c.get_received() if e["name"] == "sesion_lista"][0]
    a = grabaciones.verificar_ticket(flask_app.secret_key, primera["grabacion"]["ticket"], KINE_A)
    b = grabaciones.verificar_ticket(flask_app.secret_key, segunda["grabacion"]["ticket"], KINE_A)
    assert a["sesion_camara"] != b["sesion_camara"]


def test_el_modo_libre_no_tiene_paciente_ni_ticket(abrir, fake_db):
    _autorizar(fake_db)
    lista, _ = abrir(con_token=False)
    assert "grabacion" not in lista


def test_con_las_grabaciones_apagadas_no_hay_ticket(abrir, fake_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "grabaciones_activas", False)
    lista, _ = abrir()
    assert "grabacion" not in lista


def test_si_la_base_esta_caida_el_ticket_igual_sale_porque_no_depende_de_ella(abrir, fake_db, monkeypatch):
    from app.repositories import Repositorio

    def explota(self, id_paciente):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "get_paciente", explota)
    lista, c = abrir()
    assert "grabacion" in lista and lista["tipo_ejercicio"] == "squat"
    c.emit("frame", _jpeg())
    assert [e["name"] for e in c.get_received()] == ["frame_procesado"]


def test_el_tope_de_duracion_cabe_en_el_tope_de_tamano(monkeypatch):
    for mb in (1, 10, 30, 50):
        monkeypatch.setattr(get_settings(), "grabaciones_max_mb", mb)
        segundos = grabaciones.max_segundos()
        assert 1 <= segundos <= 600
        assert segundos * grabaciones.BITS_POR_SEGUNDO / 8 < mb * 1024 * 1024             # grabando a ese ritmo no se pasa del tope


# ================================================================================ quien pone la bandera en el token
def test_el_token_acepta_la_bandera_y_sin_ella_es_no_autorizado():
    con = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, ejercicio=9, tipo="squat", autoriza_video=True)
    sin = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, ejercicio=9, tipo="squat")
    assert evaluacion.verificar(flask_app.secret_key, con, KINE_A)["autoriza_video"] is True
    assert "autoriza_video" not in evaluacion.verificar(flask_app.secret_key, sin, KINE_A)


def _token_de_la_persona(login_as_paciente):
    r = login_as_paciente.post("/mi/sesion/token", json={"indice": 0, "serie": 1, "lado": 1})
    assert r.status_code == 200, r.get_data(as_text=True)
    return evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], PACIENTE_USUARIO)


def test_el_token_de_la_persona_mayor_lleva_la_bandera_solo_si_su_ficha_autoriza(login_as, fake_db):
    _armar_capsula(fake_db)
    c = login_as("paciente")
    assert "autoriza_video" not in _token_de_la_persona(c)                   # la ficha nace sin autorizar
    _autorizar(fake_db)
    assert _token_de_la_persona(c)["autoriza_video"] is True
    _autorizar(fake_db, 1, False)
    assert "autoriza_video" not in _token_de_la_persona(c)


def test_una_serie_sin_camara_no_lleva_la_bandera(login_as, fake_db):
    _armar_capsula(fake_db)
    _autorizar(fake_db)
    c = login_as("paciente")
    r = c.post("/mi/sesion/token", json={"indice": 1, "serie": 1, "lado": 1})        # el segundo paso es de tiempo
    assert "autoriza_video" not in evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], PACIENTE_USUARIO)
    r = c.post("/mi/sesion/token", json={"indice": 0, "serie": 1, "lado": 1, "sin_camara": True})     # la camara no sirvio
    assert "autoriza_video" not in evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], PACIENTE_USUARIO)


def test_la_sesion_supervisada_no_graba_y_su_token_no_lleva_la_bandera(kine_a, fake_db):
    _armar_capsula(fake_db)
    _autorizar(fake_db)
    r = kine_a.post("/paciente/1/supervisada/token", json={"indice": 0, "serie": 1, "lado": 1})
    assert r.status_code == 200
    assert "autoriza_video" not in evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], KINE_A)


def test_el_token_de_la_evaluacion_del_profesional_lleva_la_bandera_de_la_ficha_que_ya_cargo(kine_a, fake_db):
    import json
    import re as _re
    fake_db.rows("Ejercicios")[0]["tipo_evaluacion"] = "squat"

    def token():
        r = kine_a.get("/rutina/1/ejercicios/1/evaluar")
        assert r.status_code == 200
        paquete = _re.search(r'<script type="application/json" id="datos-pagina">(.*?)</script>', r.get_data(as_text=True), _re.S)
        return evaluacion.verificar(flask_app.secret_key, json.loads(paquete.group(1))["props"]["token"], KINE_A)
    assert "autoriza_video" not in token()
    _autorizar(fake_db)
    assert token()["autoriza_video"] is True


def _armar_capsula(fake_db):
    """Paciente 1 con una capsula vigente: un paso con camara y otro de tiempo (los datos de tests/test_recorrido.py)."""
    from datetime import timedelta

    from app.utils import formato
    from tests.conftest import KINE_A as AUTOR
    from tests.test_recorrido import CATALOGO, item
    fake_db.rows("Ejercicios").extend(dict(e) for e in CATALOGO.values())
    fake_db.rows("Capsulas").append({"id": 20, "fk_id_usuario": AUTOR, "nombre": "Equilibrio base", "objetivo": "equilibrio", "notas": None,
                                     "modificado_en": "2026-10-01T10:00:00+00:00"})
    fake_db.rows("CapsulaEjercicios").extend([{**item(31, 21, series=2, cantidad=5, descanso=20), "fk_id_capsula": 20, "orden": 10},
                                              {**item(32, 22, series=1, cantidad=10), "fk_id_capsula": 20, "orden": 20}])
    hoy = formato.hoy()
    fake_db.rows("AsignacionesCapsula").append({"id": 5, "fk_id_capsula": 20, "fk_id_paciente": 1, "frecuencia_semanal": 3,
                                                "fecha_inicio": (hoy - timedelta(days=1)).isoformat(),
                                                "fecha_termino": (hoy + timedelta(days=30)).isoformat()})


def _jpeg():
    import cv2 as cv
    import numpy as np
    return cv.imencode(".jpg", np.zeros((48, 64, 3), np.uint8))[1].tobytes()


# ================================================================================================ la ruta de subida
def test_una_subida_buena_guarda_el_archivo_y_la_fila(kine_a, fake_db, almacen_fake, autorizado):
    r = _subir(kine_a, _ticket())
    assert r.status_code == 200 and r.get_json() == {"ok": True}
    (fila,) = fake_db.rows("Grabaciones")
    assert almacen_fake.archivos[fila["ruta"]] == (WEBM, "video/webm")
    assert fila["duracion"] == 12.5 and fila["bytes"] == len(WEBM)
    vence = datetime.fromisoformat(fila["eliminar_en"]) - datetime.fromisoformat(fila["creado_en"])
    assert vence == timedelta(days=14)


def test_acepta_mp4_y_el_tipo_con_codecs(kine_a, fake_db, almacen_fake, autorizado):
    assert _subir(kine_a, _ticket(), MP4, "video/mp4").status_code == 200
    assert _subir(kine_a, _ticket(sesion=OTRA_SESION), WEBM, "video/webm;codecs=vp9").status_code == 200
    assert sorted(f["mime"] for f in fake_db.rows("Grabaciones")) == ["video/mp4", "video/webm"]


def test_la_persona_mayor_sube_su_propio_video(login_as, fake_db, almacen_fake, autorizado):
    c = login_as("paciente")
    r = _subir(c, _ticket(usuario=PACIENTE_USUARIO), zona="paciente")
    assert r.status_code == 200
    (fila,) = fake_db.rows("Grabaciones")
    assert fila["fk_id_usuario"] == PACIENTE_USUARIO and fila["fk_id_paciente"] == 1


def test_sin_sesion_no_se_sube_nada(client, fake_db, almacen_fake, autorizado):
    r = _subir(client, _ticket())
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_el_administrador_no_sube_aunque_tenga_un_ticket_a_su_nombre(admin, fake_db, almacen_fake, autorizado):
    r = _subir(admin, _ticket(usuario=ADMIN))
    assert r.status_code == 403
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_ticket_ajeno_o_falso_se_rechaza(kine_a, fake_db, almacen_fake, autorizado):
    bueno = _ticket()
    evaluacion_token = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, ejercicio=9, tipo="squat")
    pruebas = {
        "de otro usuario": _ticket(usuario=KINE_B),
        "firmado con otra clave": _ticket(secreto="otra-clave-que-no-es-la-del-servidor"),
        "con la firma cambiada": bueno[:-4] + ("AAAA" if not bueno.endswith("AAAA") else "BBBB"),
        "inventado": "esto-no-es-un-ticket",
        "el token de evaluacion (otra sal)": evaluacion_token,
        "vacio": "",
        "con otro paciente adentro, sin firmar": bueno.replace(bueno.split(".")[0], "eyJwYWNpZW50ZSI6MywidXN1YXJpbyI6Mn0"),
    }
    for nombre, ticket in pruebas.items():
        r = _subir(kine_a, ticket)
        assert r.status_code == 401, nombre
    assert _subir(kine_a, None).status_code == 401                      # sin campo de ticket
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_un_ticket_vencido_se_rechaza(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    import time
    real = time.time
    with monkeypatch.context() as m:
        m.setattr(time, "time", lambda: real() - (grabaciones.VIGENCIA_SEGUNDOS + 60))          # emitido hace mas de seis horas
        viejo = _ticket()
    assert _subir(kine_a, viejo).status_code == 401
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_no_acepta_lo_que_no_es_video(kine_a, fake_db, almacen_fake, autorizado):
    html = b"<html><script>alert(1)</script></html>"
    casos = [
        ("html con su tipo", html, "text/html", 415),
        ("png", b"\x89PNG\r\n\x1a\n" + b"x" * 50, "image/png", 415),
        ("sin tipo", WEBM, "application/octet-stream", 415),
        ("audio", WEBM, "audio/webm", 415),
        ("html disfrazado de webm", html, "video/webm", 415),                      # el tipo declarado no basta: se mira el archivo
        ("webm disfrazado de mp4", WEBM, "video/mp4", 415),
        ("mp4 disfrazado de webm", MP4, "video/webm", 415),
        ("vacio", b"", "video/webm", 400),
    ]
    for nombre, datos, mime, esperado in casos:
        r = _subir(kine_a, _ticket(), datos, mime)
        assert r.status_code == esperado, (nombre, r.status_code)
    assert _subir(kine_a, _ticket(), None).status_code == 400                       # ni siquiera viene el archivo
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_no_acepta_mas_del_tope(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    monkeypatch.setattr(get_settings(), "grabaciones_max_mb", 1)
    tope = 1024 * 1024
    r = _subir(kine_a, _ticket(), WEBM[:4] + b"v" * (tope + 1 - 4))
    assert r.status_code == 413
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}
    r = _subir(kine_a, _ticket(), WEBM[:4] + b"v" * (tope - 4))                       # el tope mismo si cabe
    assert r.status_code == 200 and len(fake_db.rows("Grabaciones")) == 1


def test_el_cuerpo_enorme_se_rechaza_antes_de_leerlo(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    """El tope se pone sobre el largo declarado ANTES de tocar el formulario: ni la verificacion CSRF ni la ruta leen un cuerpo gigante."""
    monkeypatch.setattr(grabaciones, "guardar", lambda *a, **k: pytest.fail("no debia llegar a guardar"))
    r = kine_a.post(URL, data={"ticket": _ticket(), "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                    content_type="multipart/form-data", environ_overrides={"CONTENT_LENGTH": str(500 * 1024 * 1024)})
    assert r.status_code == 413
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_el_cuerpo_enorme_se_rechaza_tambien_con_proteccion_csrf_y_sin_sesion(app_csrf, client_csrf, fake_db, almacen_fake):
    r = client_csrf.post(URL, data={"ticket": "x"}, content_type="multipart/form-data",
                         environ_overrides={"CONTENT_LENGTH": str(500 * 1024 * 1024)})
    assert r.status_code == 413
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_subir_dos_veces_guarda_una_sola(kine_a, fake_db, almacen_fake, autorizado):
    ticket = _ticket()
    primera = _subir(kine_a, ticket)
    segunda = _subir(kine_a, ticket, MP4 + b"otro-contenido", "video/mp4")       # el mismo ticket con otro archivo
    assert (primera.status_code, segunda.status_code) == (200, 204)
    assert segunda.get_data() == b""
    (fila,) = fake_db.rows("Grabaciones")
    assert list(almacen_fake.archivos) == [fila["ruta"]] and almacen_fake.archivos[fila["ruta"]][0] == WEBM       # queda el primero


def test_la_grabacion_queda_a_nombre_del_paciente_del_ticket(kine_a, fake_db, almacen_fake, autorizado):
    _autorizar(fake_db, 3)
    r = _subir(kine_a, _ticket(paciente=1), paciente="3", fk_id_paciente="3", fk_id_usuario="3", sesion_camara=OTRA_SESION,
               ruta="3/robado.webm", eliminar_en="2099-01-01T00:00:00+00:00")        # nada de esto lo decide el navegador
    assert r.status_code == 200
    (fila,) = fake_db.rows("Grabaciones")
    assert (fila["fk_id_paciente"], fila["fk_id_usuario"], fila["fk_id_ejercicio"], fila["sesion_camara"]) == (1, KINE_A, 9, SESION)
    assert fila["ruta"] == f"1/{SESION}.webm" and list(almacen_fake.archivos) == [fila["ruta"]]
    assert datetime.fromisoformat(fila["eliminar_en"]) < datetime.now(timezone.utc) + timedelta(days=15)


def test_si_el_paciente_retiro_la_autorizacion_no_se_guarda(kine_a, fake_db, almacen_fake, autorizado):
    ticket = _ticket()
    _autorizar(fake_db, 1, False)                                   # la retiraron despues de emitir el ticket
    assert _subir(kine_a, ticket).status_code == 403
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_con_las_grabaciones_apagadas_no_se_acepta_lo_que_ya_venia(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    ticket = _ticket()
    monkeypatch.setattr(get_settings(), "grabaciones_activas", False)
    assert _subir(kine_a, ticket).status_code == 403
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_si_falla_el_almacen_responde_503_y_no_deja_fila(kine_a, fake_db, almacen_fake, autorizado):
    almacen_fake.fallar.add("subir")
    assert _subir(kine_a, _ticket()).status_code == 503
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_subir_purga_lo_vencido_si_toca(kine_a, fake_db, almacen_fake, autorizado):
    ahora = datetime.now(timezone.utc)
    ruta = almacen_video.ruta_de(1, OTRA_SESION, "video/webm")
    almacen_fake.archivos[ruta] = (WEBM, "video/webm")
    fake_db.rows("Grabaciones").append({
        "id": 77, "fk_id_paciente": 1, "fk_id_usuario": KINE_A, "fk_id_ejercicio": 9, "sesion_camara": OTRA_SESION, "ruta": ruta,
        "mime": "video/webm", "bytes": len(WEBM), "duracion": 3, "creado_en": (ahora - timedelta(days=20)).isoformat(),
        "eliminar_en": (ahora - timedelta(days=6)).isoformat()})
    assert _subir(kine_a, _ticket()).status_code == 200
    assert ruta in almacen_fake.borrados and ruta not in almacen_fake.archivos
    assert [f["id"] for f in fake_db.rows("Grabaciones")] != [77] and all(f["id"] != 77 for f in fake_db.rows("Grabaciones"))


def test_si_la_purga_falla_la_subida_igual_se_guarda(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    from app.repositories import Repositorio

    def explota(self, *a, **k):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "listar_grabaciones_vencidas", explota)
    assert _subir(kine_a, _ticket()).status_code == 200
    assert len(fake_db.rows("Grabaciones")) == 1


# ==================================================================================================== CSRF
def test_exige_csrf(app_csrf, client_csrf, fake_db, almacen_fake, autorizado):
    entrar(app_csrf, client_csrf, "kinea")
    r = _subir(client_csrf, _ticket())                                              # sin token: ni en el formulario ni en la cabecera
    assert r.status_code == 400 and "La página caducó" in texto(r)
    falso = client_csrf.post(URL, data={"ticket": _ticket(), "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                            content_type="multipart/form-data", headers={"X-CSRFToken": "token-falso"})
    assert falso.status_code == 400
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_con_el_token_de_la_pantalla_en_la_cabecera_se_acepta(app_csrf, client_csrf, fake_db, almacen_fake, autorizado):
    entrar(app_csrf, client_csrf, "kinea")
    token = token_de(client_csrf, "/perfil")
    r = client_csrf.post(URL, data={"ticket": _ticket(), "duracion": "9", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                         content_type="multipart/form-data", headers={"X-CSRFToken": token})
    assert r.status_code == 200 and len(fake_db.rows("Grabaciones")) == 1


# ================================================================================================= el proxy de produccion
def test_el_proxy_deja_pasar_el_video_solo_en_su_ruta_y_con_holgura_para_el_tope_de_la_app():
    """Caddy cortaba todo cuerpo de mas de 3 MB (los cuadros de camara pesan ~35 KB): sin una excepcion el video no llegaria nunca."""
    import os
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "deploy", "Caddyfile"), encoding="utf-8") as f:
        caddy = f.read()
    chico = re.search(r"@cuerpo_chico\s*\{\s*not path /grabaciones/subir\s*\}\s*request_body @cuerpo_chico\s*\{\s*max_size (\d+)MB", caddy)
    video = re.search(r"@subida_de_video path /grabaciones/subir\s*request_body @subida_de_video\s*\{\s*max_size (\d+)MB", caddy)
    assert chico and int(chico.group(1)) == 3                        # lo demas sigue como estaba
    assert video
    mayor_tope_posible = 50 * 1024 * 1024 + grabaciones.MARGEN_DEL_CUERPO       # GRABACIONES_MAX_MB admite hasta 50
    assert int(video.group(1)) * 1_000_000 >= mayor_tope_posible
    assert "request_body {" not in caddy                             # ningun limite global que pise a la ruta del video
