"""V2 (integridad de la captura y la subida del video): ataques a la ruta de subida, al ticket y al grabador del navegador.

Complementa a ``tests/test_subida_grabaciones.py`` (lo que el implementador ya cubrió) con lo que se intentó ROMPER después. Esta suite
corre sobre el doble en memoria de la base y el almacén (``tests/conftest.py``); su compañera
``tests/test_integracion_integridad_subida.py`` repite lo importante contra Supabase, el almacén y gunicorn reales.

Convención: lo que pasa demuestra una defensa que existe; lo que está ``xfail(strict=True)`` documenta un DEFECTO (o un LÍMITE) con su
prueba. Si alguien lo arregla la prueba pasa «de más» y ``strict`` hace fallar la suite: ahí se quita la marca.
"""

import io
import json
import os
import shutil
import subprocess
import time

import pytest

from app import app as flask_app
from app import socket_events
from app.extensions import socketio
from app.repositories import Repositorio
from app.services import almacen_video, evaluacion, grabaciones
from tests.conftest import KINE_A, KINE_B, PACIENTE_USUARIO
from tests.test_csrf import entrar, token_de

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "/grabaciones/subir"
SESION = "6f1c2a9e-3b7d-4c55-9a10-7d2e8b1f0c44"
WEBM = b"\x1a\x45\xdf\xa3" + b"v" * 400


def _autorizar(fake_db, id_paciente=1, valor=True):
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)["autoriza_video"] = valor


_SIN_DATOS = object()


def _ticket(usuario=KINE_A, paciente=1, ejercicio=9, sesion=SESION, datos=_SIN_DATOS):
    if datos is not _SIN_DATOS:
        return grabaciones._serializador(flask_app.secret_key).dumps(datos)
    return grabaciones.emitir_ticket(flask_app.secret_key, usuario=usuario, paciente=paciente, ejercicio=ejercicio, sesion_camara=sesion)


def _subir(client, ticket, datos=WEBM, mime="video/webm", **extra):
    campos = {"ticket": ticket, "duracion": "12.5", **extra}
    if datos is not None:
        campos["video"] = (io.BytesIO(datos), "grabacion.webm", mime)
    return client.post(URL, data=campos, content_type="multipart/form-data")


@pytest.fixture
def autorizado(fake_db):
    _autorizar(fake_db)


def _sin_rastro(fake_db, almacen_fake):
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


# ============================================================================ (a) un ticket bien firmado pero mal formado
MALFORMADOS = {
    "paciente como texto": {"usuario": KINE_A, "paciente": "1", "ejercicio": 9, "sesion_camara": SESION},
    "paciente booleano": {"usuario": KINE_A, "paciente": True, "ejercicio": 9, "sesion_camara": SESION},
    "paciente cero": {"usuario": KINE_A, "paciente": 0, "ejercicio": 9, "sesion_camara": SESION},
    "paciente negativo": {"usuario": KINE_A, "paciente": -1, "ejercicio": 9, "sesion_camara": SESION},
    "paciente decimal": {"usuario": KINE_A, "paciente": 1.0, "ejercicio": 9, "sesion_camara": SESION},
    "ejercicio nulo": {"usuario": KINE_A, "paciente": 1, "ejercicio": None, "sesion_camara": SESION},
    "ejercicio lista": {"usuario": KINE_A, "paciente": 1, "ejercicio": [9], "sesion_camara": SESION},
    "sesión con ../": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": "../../otro/paciente"},
    "sesión con barra": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": "1/abcdefgh"},
    "sesión con salto de línea": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": SESION + "\n"},
    "sesión corta": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": "abc"},
    "sesión enorme": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": "a" * 5000},
    "sesión numérica": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": 12345678},
    "sin la sesión": {"usuario": KINE_A, "paciente": 1, "ejercicio": 9},
    "sin el usuario": {"paciente": 1, "ejercicio": 9, "sesion_camara": SESION},
    "contenido que es una lista": [KINE_A, 1, 9, SESION],
    "contenido que es un texto": "ticket",
    "contenido nulo": None,
}


@pytest.mark.parametrize("motivo", sorted(MALFORMADOS))
def test_un_ticket_firmado_pero_mal_formado_se_rechaza_y_no_guarda_nada(kine_a, fake_db, almacen_fake, autorizado, motivo):
    """Defensa en profundidad: aunque algún día el servidor firmara un ticket raro, la ruta no arma una ruta de archivo con él."""
    r = _subir(kine_a, _ticket(datos=MALFORMADOS[motivo]))
    assert r.status_code == 401, (motivo, r.status_code)
    _sin_rastro(fake_db, almacen_fake)


def test_el_ticket_vale_solo_para_su_usuario_aunque_otro_tenga_acceso_al_mismo_paciente(kine_a, kine_b, fake_db, almacen_fake, autorizado):
    t = _ticket(usuario=KINE_A)
    assert _subir(kine_b, t).status_code == 401
    _sin_rastro(fake_db, almacen_fake)
    assert _subir(kine_a, t).status_code == 200


def test_un_ticket_de_la_persona_mayor_no_lo_usa_el_kinesiologo_ni_al_reves(kine_a, login_as, fake_db, almacen_fake, autorizado):
    persona = login_as("paciente")
    assert _subir(kine_a, _ticket(usuario=PACIENTE_USUARIO)).status_code == 401
    assert _subir(persona, _ticket(usuario=KINE_A)).status_code == 401
    _sin_rastro(fake_db, almacen_fake)


def test_la_subida_solo_acepta_post(kine_a, autorizado):
    for metodo in ("get", "put", "delete", "patch"):
        assert getattr(kine_a, metodo)(URL).status_code == 405, metodo


# ================================================================================ carrera: el segundo envío pisa el archivo
def test_el_segundo_envio_que_pasa_la_comprobacion_antes_que_el_primero_no_pisa_el_archivo(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    """Se fuerza el entrelazado: la comprobación del 2.º envío ve «no hay nada» (se hizo antes de que el 1.º insertara la fila).

    En vivo (gunicorn + Supabase, 6 envíos simultáneos del mismo ticket) pasa de verdad: ver ``test_dos_subidas_simultaneas_...`` en
    ``tests/test_integracion_integridad_subida.py`` (imprime ``fila.bytes`` contra el tamaño del archivo guardado)."""
    t = _ticket()
    primero, segundo = WEBM + b"1" * 100, WEBM + b"2" * 900
    assert _subir(kine_a, t, primero).status_code == 200
    original, llamadas = Repositorio.get_grabacion_de_sesion, {"n": 0}

    def rancia(self, sesion):
        llamadas["n"] += 1
        return None if llamadas["n"] == 1 else original(self, sesion)
    monkeypatch.setattr(Repositorio, "get_grabacion_de_sesion", rancia)
    assert _subir(kine_a, t, segundo).status_code == 204                      # la fila ya era del primero
    (fila,) = fake_db.rows("Grabaciones")
    assert almacen_fake.archivos[fila["ruta"]][0] == primero and fila["bytes"] == len(primero)


def test_el_envio_que_pierde_la_carrera_no_toca_el_archivo_aunque_la_fila_aun_no_exista(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    """El otro envio ya subio su archivo pero todavia no inserta la fila: este no lo pisa, responde «ya subida» (204) y no deja fila propia."""
    t = _ticket()
    ruta = almacen_video.ruta_de(1, SESION, "video/webm")
    almacen_fake.archivos[ruta] = (WEBM + b"1" * 100, "video/webm")
    assert _subir(kine_a, t, WEBM + b"2" * 900).status_code == 204
    assert almacen_fake.archivos[ruta][0] == WEBM + b"1" * 100 and fake_db.rows("Grabaciones") == []


# =================================================================================== fallas del almacén y de la base a medias
class _AlmacenQueEscribeYFalla:
    """Un almacén que guarda el archivo y luego lanza (un tiempo de espera después de escribir): pasa con redes lentas."""
    ruta_de = staticmethod(almacen_video.ruta_de)

    def __init__(self):
        self.archivos = {}

    def subir(self, ruta, datos, mime):
        self.archivos[ruta] = bytes(datos)
        raise TimeoutError("el almacén tardó demasiado en confirmar")

    def borrar(self, ruta):
        self.archivos.pop(ruta, None)

    def bajar(self, ruta):
        return self.archivos[ruta]


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): si el almacén escribe el archivo y luego falla, el archivo queda sin fila; nadie lo purga "
                                       "(la purga parte de las filas) y el video del paciente se queda más de los 14 días prometidos")
def test_si_el_almacen_falla_despues_de_escribir_no_queda_un_archivo_huerfano(kine_a, fake_db, autorizado):
    dudoso = _AlmacenQueEscribeYFalla()
    almacen_video.set_almacen(dudoso)
    r = _subir(kine_a, _ticket())
    assert r.status_code == 503 and fake_db.rows("Grabaciones") == []
    assert dudoso.archivos == {}


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): si el insert de la fila falla de forma ambigua (tiempo de espera DESPUÉS de insertar), "
                                       "se borra el archivo aunque la fila exista: queda una fila sin archivo (el kinesiólogo vería «Ver video» y un error)")
def test_si_el_insert_responde_con_error_pero_si_se_hizo_no_queda_una_fila_sin_archivo(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    original = Repositorio.guardar_grabacion

    def inserta_y_expira(self, fila):
        original(self, fila)
        raise TimeoutError("read timed out")                                  # la base lo guardó pero el cliente no recibió la respuesta
    monkeypatch.setattr(Repositorio, "guardar_grabacion", inserta_y_expira)
    _subir(kine_a, _ticket())
    filas = fake_db.rows("Grabaciones")
    assert len(filas) == len(almacen_fake.archivos), (len(filas), list(almacen_fake.archivos))


# ====================================================================================== el usuario ya no es el kinesiólogo
@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): el ticket dura 6 h y la subida no vuelve a comprobar que quien sube siga siendo el kinesiólogo "
                                       "del paciente: si la ficha pasó a otro profesional, el anterior aún puede agregarle un video")
def test_un_kinesiologo_que_ya_no_atiende_al_paciente_no_le_agrega_videos(kine_a, fake_db, almacen_fake, autorizado):
    t = _ticket(usuario=KINE_A, paciente=1)
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)["fk_id_kinesiologo"] = KINE_B                  # la ficha cambió de manos
    assert _subir(kine_a, t).status_code != 200
    _sin_rastro(fake_db, almacen_fake)


# ======================================================================================= sin tope por paciente (cuota)
_TOPE_SUGERIDO = 10


class _SesionFalsa:
    incluir_landmarks = True

    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=True):
        self.n = 0

    def procesar(self, frame):
        self.n += 1
        return frame, {"detectado": True, "count": self.n}

    def cerrar(self):
        pass


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): un token válido abre sesiones sin límite y cada una da un ticket de 30 MB: nada acota cuántos "
                                       "videos (ni MB) puede dejar un paciente en 14 días (solo el límite de peticiones por IP)")
def test_un_solo_token_no_puede_llenar_el_almacen_con_videos_de_un_paciente(kine_a, fake_db, almacen_fake, autorizado, monkeypatch):
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()
    monkeypatch.setattr(socket_events, "EjercicioSession", _SesionFalsa)
    cliente = socketio.test_client(flask_app, flask_test_client=kine_a)
    cliente.get_received()
    token = evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1, ejercicio=9, tipo="squat", autoriza_video=True)
    tickets = []
    for _ in range(_TOPE_SUGERIDO + 5):
        cliente.emit("iniciar_sesion", {"token": token})
        tickets += [e["args"][0]["grabacion"]["ticket"] for e in cliente.get_received() if e["name"] == "sesion_lista"]
    assert len(set(tickets)) == len(tickets) == _TOPE_SUGERIDO + 5                       # cada inicio da un ticket nuevo: esto es lo que hay hoy
    guardados = [_subir(kine_a, t).status_code for t in tickets].count(200)
    assert guardados <= _TOPE_SUGERIDO, f"se guardaron {guardados} videos del mismo paciente con un solo token"


# ================================================================================================= (d) el CSRF de la página
@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): el token CSRF de la página vale 1 h (valor por defecto de Flask-WTF): una pantalla abierta más tiempo "
                                       "(la evaluación del kinesiólogo, o la persona mayor que dejó la pestaña) pierde el video en silencio al subirlo")
def test_una_pantalla_abierta_dos_horas_igual_puede_subir_su_video(app_csrf, client_csrf, fake_db, almacen_fake, autorizado, monkeypatch):
    reloj = time.time
    monkeypatch.setattr(time, "time", lambda: reloj() - 2 * 3600)                    # la sesión y la página son de hace dos horas...
    entrar(app_csrf, client_csrf, "kinea")
    viejo = token_de(client_csrf, "/video_template")
    monkeypatch.setattr(time, "time", reloj)                                          # ...y ahora se sube
    r = client_csrf.post(URL, data={"ticket": _ticket(), "duracion": "5", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                         headers={"X-CSRFToken": viejo}, content_type="multipart/form-data")
    assert r.status_code == 200, r.status_code
    assert len(fake_db.rows("Grabaciones")) == 1


def test_con_el_token_de_hace_cinco_minutos_si_sube(app_csrf, client_csrf, fake_db, almacen_fake, autorizado, monkeypatch):
    """Contraparte de la anterior: el tiempo SÍ se mueve en esta prueba (el 400 de arriba no es un artefacto del reloj falso)."""
    reloj = time.time
    monkeypatch.setattr(time, "time", lambda: reloj() - 300)
    entrar(app_csrf, client_csrf, "kinea")
    reciente = token_de(client_csrf, "/video_template")
    monkeypatch.setattr(time, "time", reloj)
    r = client_csrf.post(URL, data={"ticket": _ticket(), "duracion": "5", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                         headers={"X-CSRFToken": reciente}, content_type="multipart/form-data")
    assert r.status_code == 200


# ===================================================================== (d) un anónimo no debería hacer leer 30 MB al servidor
class _FlujoQueCuenta(io.BytesIO):
    """El cuerpo de la petición: cuenta cuántos bytes se le piden leer (sirve para saber si el servidor lo consumió)."""

    def __init__(self, datos):
        super().__init__(datos)
        self.leidos = 0

    def read(self, n=-1):
        trozo = super().read(n)
        self.leidos += len(trozo)
        return trozo

    def readinto(self, b):
        n = super().readinto(b)
        self.leidos += n
        return n

    def readline(self, n=-1):
        trozo = super().readline(n)
        self.leidos += len(trozo)
        return trozo


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): sin sesión, la verificación CSRF lee y analiza el cuerpo entero (hasta 30 MB) antes de que "
                                       "login_required pueda decir que no; el tope previo (seguridad.py) es el mismo para anónimos y para quien sube")
def test_a_un_anonimo_no_se_le_lee_un_cuerpo_de_30_mb_para_decirle_que_no(app_csrf, client_csrf, fake_db, almacen_fake):
    borde = "v2borde"
    cuerpo = (f'--{borde}\r\nContent-Disposition: form-data; name="ticket"\r\n\r\nx\r\n--{borde}\r\nContent-Disposition: form-data; name="video"; '
              f'filename="g.webm"\r\nContent-Type: video/webm\r\n\r\n').encode() + WEBM[:4] + b"\0" * (29 * 1024 * 1024) + f"\r\n--{borde}--\r\n".encode()
    flujo = _FlujoQueCuenta(cuerpo)
    r = client_csrf.post(URL, input_stream=flujo, content_length=len(cuerpo), content_type=f"multipart/form-data; boundary={borde}")
    assert r.status_code in (302, 400, 401, 403, 413)                                  # se rechaza (esto ya es así)
    assert flujo.leidos < 1024 * 1024, f"se leyeron {flujo.leidos / 1024 / 1024:.1f} MB de una petición sin sesión"
    _sin_rastro(fake_db, almacen_fake)


# ====================================================================================== el grabador del navegador (con node)
pytestmark_node = pytest.mark.skipif(not shutil.which("node"), reason="Node no está instalado")


def _node(guion):
    """Corre un guion de node en la raíz del repo y devuelve el JSON de su última línea."""
    r = subprocess.run(["node", "-e", guion], capture_output=True, text=True, timeout=60, cwd=RAIZ)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


_SUBIR_CON_REDIRECCION = """
const G = require('./app/static/js/nucleo/grabador.js');
(async () => {
  // Lo que hace fetch de verdad cuando la sesión caducó: por defecto sigue el 302 al login y recibe 200 con esa página;
  // con redirect:'manual' devuelve una respuesta opaca (ok=false).
  const falso = async (url, o) => (o && o.redirect === 'manual'
    ? { ok: false, status: 0, type: 'opaqueredirect', redirected: false }
    : { ok: true, status: 200, type: 'basic', redirected: true, url: 'http://servidor/login?next=%2Fgrabaciones%2Fsubir' });
  const r = await G.subirGrabacion({ fetch: falso, FormData: class { append() {} }, ticket: 't', csrf: 'c', mime: 'video/webm',
    blob: { size: 10, type: 'video/webm', slice() { return this; } }, consola: null });
  console.log(JSON.stringify({ resultado: r }));
})();
"""


@pytestmark_node
@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): subirGrabacion devuelve true cuando la sesión caducó (fetch sigue el 302 al login y recibe 200); "
                                       "hoy nadie usa el valor, pero «subió» no es verdad")
def test_subir_con_la_sesion_caducada_no_se_da_por_subido():
    assert _node(_SUBIR_CON_REDIRECCION)["resultado"] is False


_SUBIR_SIN_RED = """
const G = require('./app/static/js/nucleo/grabador.js');
(async () => {
  const resultados = {};
  const base = { FormData: class { append() {} }, ticket: 't', csrf: 'c', mime: 'video/webm', blob: { size: 10, type: 'video/webm', slice() { return this; } }, consola: null };
  for (const [nombre, fetch] of Object.entries({
    red_caida: async () => { throw new TypeError('Failed to fetch'); },
    error_500: async () => ({ ok: false, status: 500 }),
    error_413: async () => ({ ok: false, status: 413 }),
    sin_respuesta_util: async () => undefined,
    ok: async () => ({ ok: true, status: 200 }),
    ya_estaba: async () => ({ ok: true, status: 204 }),
  })) {
    try { resultados[nombre] = await G.subirGrabacion({ ...base, fetch }); } catch (e) { resultados[nombre] = 'LANZO:' + e.message; }
  }
  console.log(JSON.stringify(resultados));
})();
"""


@pytestmark_node
def test_subir_nunca_lanza_y_solo_dice_que_si_cuando_el_servidor_lo_acepto():
    assert _node(_SUBIR_SIN_RED) == {"red_caida": False, "error_500": False, "error_413": False, "sin_respuesta_util": False, "ok": True, "ya_estaba": True}


_AVISO_TRAS_EL_CORTE = """
const T = require('./app/static/js/nucleo/transporte.js');
const G = require('./app/static/js/nucleo/grabador.js');
(async () => {
  class MR {
    static isTypeSupported(m) { return m === 'video/webm;codecs=vp8'; }
    constructor() { this.state = 'inactive'; }
    start() { this.state = 'recording'; } pause() {} resume() {}
    stop() { this.state = 'inactive'; setImmediate(() => { if (this.ondataavailable) this.ondataavailable({ data: new Blob([new Uint8Array(50)]) }); if (this.onstop) this.onstop(); }); }
  }
  const temporizadores = [];
  const temporizador = { poner(f) { temporizadores.push({ f, activo: true }); return temporizadores.length - 1; }, quitar(i) { if (temporizadores[i]) temporizadores[i].activo = false; } };
  const subidas = [];
  const grabacion = G.paraTransporte({ MediaRecorder: MR, temporizador, csrf: 'c', FormData: class { append() {} }, fetch: async (u, o) => { subidas.push(1); return { ok: true, status: 200 }; } });
  const emitidos = []; const manejadores = {};
  const socket = { connected: true, on(e, f) { manejadores[e] = f; return this; }, off() {}, emit(e) { emitidos.push(e); }, timeout() { return { emit() {} }; }, disconnect() {} };
  const avisos = [];
  const canvas = { width: 640, height: 480, getContext: () => ({ drawImage() {} }), toBlob(cb) { cb({ size: 1000 }); } };
  const video = { srcObject: null, videoWidth: 640, videoHeight: 480, play: async () => {} };
  const t = new T({ video, canvas, io: () => socket, payloadIniciar: () => ({ token: 't' }), fpsMax: 1000, adaptar: false, grabacion,
    hooks: new Proxy({}, { get: (_, n) => (...a) => avisos.push([n, ...a]) }) });
  t.stream = { getTracks: () => [], getVideoTracks: () => [] };
  t.conectar(); manejadores.connect && manejadores.connect();
  manejadores.sesion_lista({ grabacion: { ticket: 'tk', max_segundos: 5 } });
  await new Promise((r) => setTimeout(r, 20));
  const antes = emitidos.filter((e) => e === 'frame').length;
  temporizadores.filter((x) => x.activo).forEach((x) => x.f());                       // se cumplen los segundos máximos: el grabador se corta solo
  await new Promise((r) => setTimeout(r, 30));
  manejadores.frame_procesado && manejadores.frame_procesado({ count: 1 });
  await new Promise((r) => setTimeout(r, 30));
  const secuencia = avisos.filter((a) => a[0] === 'onGrabando').map((a) => a[1]);
  console.log(JSON.stringify({ secuencia, subidas: subidas.length, cuadros_antes: antes, cuadros_despues: emitidos.filter((e) => e === 'frame').length }));
})();
"""


@pytestmark_node
def test_al_llegar_al_maximo_el_ejercicio_sigue_y_el_video_hasta_ahi_se_sube():
    """Lo que SÍ pasa: el corte por máximo no frena los cuadros y lo grabado hasta ahí se sube."""
    visto = _node(_AVISO_TRAS_EL_CORTE)
    assert visto["cuadros_despues"] >= visto["cuadros_antes"] >= 1


@pytestmark_node
@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): al llegar a max_segundos el grabador se corta solo pero el transporte no se entera: la pantalla "
                                       "sigue diciendo «Se está grabando este ejercicio» hasta que termina la serie, y ya no se graba")
def test_tras_el_corte_por_maximo_la_pantalla_deja_de_decir_que_graba():
    secuencia = _node(_AVISO_TRAS_EL_CORTE)["secuencia"]
    assert secuencia and secuencia[-1] is False, secuencia


@pytestmark_node
def test_el_ritmo_de_grabacion_es_el_mismo_en_el_navegador_y_en_el_servidor():
    """El servidor calcula cuántos segundos caben en el tope con ``BITS_POR_SEGUNDO``; si el navegador grabara a otro ritmo el tope no serviría."""
    visto = _node("const G = require('./app/static/js/nucleo/grabador.js'); console.log(JSON.stringify({ bits: G.BITS_POR_SEGUNDO }));")
    assert visto["bits"] == grabaciones.BITS_POR_SEGUNDO
