"""V2 (integridad de la subida del video) contra la base, el almacén y un gunicorn REALES.

Arranca la app como en el contenedor (gunicorn con hilos, un solo proceso) en un puerto propio, contra el Supabase local, y la ataca por
HTTP de verdad: ticket falso o ajeno, cuerpos enormes (largo declarado falso y ``Transfer-Encoding: chunked``), archivos que no son video,
sin sesión, sin CSRF, campos de más en el multipart y retiro de la autorización. Cada caso comprueba la FILA y el ARCHIVO guardados (lo
que el navegador diga no cuenta).

Requiere ``supabase start`` y en el entorno SUPABASE_TEST_ANON_KEY, SUPABASE_TEST_SERVICE_KEY y SUPABASE_TEST_JWT_SECRET (como
tests/test_integracion_rls.py). Todo lo que crea lleva el prefijo ``v2_`` y se borra al terminar (la tabla ``Auditoria`` es de solo
agregar: las filas de auditoría de estas pruebas no se pueden borrar y se reconocen por el usuario ``v2_*``).
"""

import hashlib
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from itsdangerous import TimestampSigner, URLSafeTimedSerializer

from app.auth import hash_password
from app.services import acceso_paciente, evaluacion, grabaciones

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SERVICIO = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
ANON = os.environ.get("SUPABASE_TEST_ANON_KEY")
SECRETO_JWT = os.environ.get("SUPABASE_TEST_JWT_SECRET")
BUCKET = "grabaciones"
PREFIJO = "v2_"
CLAVE = "v2-clave-de-prueba-12345"
UNA_VEZ = 1024 * 1024
# Un WebM mínimo de verdad (VP8, 2 s, 320x240) para las pruebas que miran el contenido con ffprobe: lo arma ffmpeg una vez.
CABECERA_WEBM = b"\x1a\x45\xdf\xa3"
CABECERA_MP4 = b"\x00\x00\x00\x18ftypisom"


def _disponible():
    if not (SERVICIO and ANON and SECRETO_JWT):
        return False
    try:
        r = httpx.get(f"{URL}/storage/v1/bucket/{BUCKET}", headers={"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}"}, timeout=3)
    except httpx.HTTPError:
        return False
    return r.status_code == 200


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local (con el bucket «grabaciones») no disponible")


# ------------------------------------------------------------------------------------------------- base y almacén
def _cab():
    return {"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}"}


def servicio(metodo, ruta, **kw):
    return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers={**_cab(), "Content-Type": "application/json", "Prefer": "return=representation"},
                         timeout=30, **kw)


def _crear(tabla, datos):
    r = servicio("POST", tabla, json=datos)
    assert r.status_code == 201, r.text
    return r.json()[0]


def filas_de(paciente):
    r = servicio("GET", f"Grabaciones?fk_id_paciente=eq.{paciente}&select=*&order=id")
    assert r.status_code == 200, r.text
    return r.json()


def objetos_de(paciente):
    """Los archivos del bucket en la carpeta de ese paciente, ``[{name, metadata}]``."""
    r = httpx.post(f"{URL}/storage/v1/object/list/{BUCKET}", headers=_cab(), json={"prefix": str(paciente), "limit": 1000, "offset": 0}, timeout=30)
    assert r.status_code == 200, r.text
    return [o for o in r.json() if o.get("name")]


def bajar(ruta):
    r = httpx.get(f"{URL}/storage/v1/object/authenticated/{BUCKET}/{ruta}", headers=_cab(), timeout=60)
    return r.content if r.status_code == 200 else None


def borrar_objetos(rutas):
    if rutas:
        httpx.request("DELETE", f"{URL}/storage/v1/object/{BUCKET}", headers=_cab(), json={"prefixes": list(rutas)}, timeout=30)


def sha(datos):
    return hashlib.sha256(datos).hexdigest()


def _con_prefijo(tabla, columna, pk):
    """Ids de las filas cuyo ``columna`` empieza por «v2_» (se filtra aquí: en un LIKE el «_» es comodín y alcanzaría filas ajenas)."""
    filas = servicio("GET", f"{tabla}?select={pk},{columna}&limit=5000").json()
    return [f[pk] for f in filas if str(f.get(columna) or "").startswith(PREFIJO)]


def _borrar(tabla, pk, ids):
    if ids:
        servicio("DELETE", f"{tabla}?{pk}=in.({','.join(str(i) for i in ids)})")


def limpiar():
    """Borra TODO lo que llevan los prefijos ``v2_`` (filas, archivos, cuentas). Se puede repetir; no toca nada que no empiece así."""
    pacientes = _con_prefijo("Pacientes", "nombre_completo", "id_paciente")
    for p in pacientes:
        borrar_objetos([f"{p}/{o['name']}" for o in objetos_de(p)])
        servicio("DELETE", f"Grabaciones?fk_id_paciente=eq.{p}")
    _borrar("Pacientes", "id_paciente", pacientes)                             # cascada: cuenta, registros, accesos, asignaciones
    _borrar("Capsulas", "id", _con_prefijo("Capsulas", "nombre", "id"))
    _borrar("Ejercicios", "id", _con_prefijo("Ejercicios", "nombre", "id"))
    _borrar("Usuarios", "id", _con_prefijo("Usuarios", "username", "id"))


# ------------------------------------------------------------------------------------------------------ el mundo
@pytest.fixture(scope="module")
def mundo():
    """Dos kinesiólogos, un administrador, tres pacientes (uno que no autoriza y uno ajeno) con cuenta de persona mayor y un ejercicio."""
    limpiar()
    ninguna = servicio("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    clave = hash_password(CLAVE)
    k1 = _crear("Usuarios", {"username": "v2_kine1", "password": clave, "rol": "Kinesiologo", "nombre_completo": "v2_ Kine Uno"})
    k2 = _crear("Usuarios", {"username": "v2_kine2", "password": clave, "rol": "Kinesiologo", "nombre_completo": "v2_ Kine Dos"})
    admin = _crear("Usuarios", {"username": "v2_admin", "password": clave, "rol": "Administrador", "nombre_completo": "v2_ Admin"})

    def paciente(nombre, kine, autoriza):
        p = _crear("Pacientes", {"fk_id_kinesiologo": kine["id"], "fk_id_limitacion": ninguna, "nombre_completo": f"v2_ {nombre}",
                                 "autoriza_video": autoriza, "autoriza_video_en": datetime.now(timezone.utc).isoformat() if autoriza else None})
        u = _crear("Usuarios", {"username": f"v2_pac{p['id_paciente']}", "password": clave, "rol": "Paciente",
                                "nombre_completo": f"v2_ Persona {nombre}", "fk_id_paciente": p["id_paciente"]})
        return p["id_paciente"], u["id"]
    p1, u1 = paciente("Con permiso", k1, True)
    p2, u2 = paciente("Sin permiso", k1, False)
    p3, u3 = paciente("De otro kine", k2, True)
    ejercicio = _crear("Ejercicios", {"nombre": "v2_ Sentadilla", "tipo": "fortalecimiento", "unidad_dosis": "repeticiones",
                                      "tipo_evaluacion": "squat", "descripcion": "v2"})["id"]
    try:
        yield {"k1": k1["id"], "k2": k2["id"], "admin": admin["id"], "p1": p1, "u1": u1, "p2": p2, "u2": u2, "p3": p3, "u3": u3, "ejercicio": ejercicio}
    finally:
        limpiar()


@pytest.fixture(autouse=True)
def _sin_residuos_entre_pruebas(mundo):
    """Cada prueba parte sin videos de los pacientes del mundo (lo que sube una no cuenta para la otra)."""
    for p in (mundo["p1"], mundo["p2"], mundo["p3"]):
        borrar_objetos([f"{p}/{o['name']}" for o in objetos_de(p)])
        servicio("DELETE", f"Grabaciones?fk_id_paciente=eq.{p}")
    servicio("PATCH", f"Pacientes?id_paciente=eq.{mundo['p1']}", json={"autoriza_video": True})
    yield


# ---------------------------------------------------------------------------------------------------- el servidor
def _puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def servidor():
    """La app con gunicorn (como en el contenedor) en un puerto propio y con un secreto que conoce la prueba: así puede firmar tickets."""
    puerto = _puerto_libre()
    secreto = secrets.token_urlsafe(48)
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("SUPABASE_", "FLASK_", "PASSWORD_SCRYPT"))}
    entorno.update({"FLASK_SECRET_KEY": secreto, "SUPABASE_URL": URL, "SUPABASE_SERVICE_ROLE_KEY": SERVICIO, "SUPABASE_ANON_KEY": ANON,
                    "SUPABASE_JWT_SECRET": SECRETO_JWT, "LIMITE_LOGIN_IP": "1000 per minute", "LIMITE_INGRESO_IP": "1000 per minute",
                    "LIMITE_LOGIN_USUARIO": "1000 per hour", "PYTHONUNBUFFERED": "1"})
    proceso = subprocess.Popen([sys.executable, "-m", "gunicorn", "--worker-class", "gthread", "--workers", "1", "--threads", "50",
                                "--bind", f"127.0.0.1:{puerto}", "app:app"], cwd=RAIZ, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    base = f"http://127.0.0.1:{puerto}"
    limite = time.monotonic() + 40
    while time.monotonic() < limite:
        try:
            if httpx.get(f"{base}/login", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.3)
    else:
        proceso.terminate()
        pytest.fail("El servidor no arrancó: " + proceso.stderr.read().decode(errors="replace")[-2000:])
    yield {"base": base, "puerto": puerto, "secreto": secreto}
    proceso.terminate()
    proceso.wait(timeout=10)


_TOKEN = re.compile(r'<meta\s+name="csrf-token"\s+content="([^"]+)"')
_TOKEN_FORM = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


class Navegador:
    """Un cliente HTTP con su propia cookie de sesión (no sigue redirecciones: se ve lo que el servidor contesta)."""

    def __init__(self, servidor):
        self.base = servidor["base"]
        self.secreto = servidor["secreto"]
        self.http = httpx.Client(base_url=self.base, timeout=120, follow_redirects=False)
        self._csrf = None
        self.zona = {}

    def cerrar(self):
        self.http.close()

    def csrf(self, pagina="/login", refrescar=False):
        if self._csrf is None or refrescar:
            html = self.http.get(pagina).text
            hallado = _TOKEN.search(html) or _TOKEN_FORM.search(html)
            assert hallado, f"{pagina} no trae el token CSRF"
            self._csrf = hallado.group(1)
        return self._csrf

    def entrar(self, usuario, clave=CLAVE):
        r = self.http.post("/login", data={"nombreUsuario": usuario, "password": clave, "csrf_token": self.csrf("/login")})
        assert r.status_code == 302 and "/login" not in r.headers["location"], (usuario, r.status_code, r.text[:200])
        self._csrf = None
        self.csrf("/video_template", refrescar=True)
        return self

    def entrar_con_codigo(self, codigo):
        token = self.csrf(f"/ingreso/{codigo}")
        r = self.http.post(f"/ingreso/{codigo}", data={"csrf_token": token})
        assert r.status_code == 302, r.text[:300]
        self._csrf = None
        self.csrf("/mi", refrescar=True)
        self.zona = {"zona": "paciente"}      # como lo declara la pantalla del ejercicio (app/zonas.py)
        return self

    def subir(self, ticket, datos=None, mime="video/webm", *, csrf=True, campos=None, nombre="grabacion.webm", duracion="12.5", archivo=True):
        formulario = {"ticket": ticket, "duracion": duracion, **(campos or {})}
        archivos = {"video": (nombre, datos if datos is not None else VIDEO_VALIDO, mime)} if archivo else None
        cabeceras = {"X-CSRFToken": self.csrf()} if csrf is True else ({"X-CSRFToken": csrf} if csrf else {})
        return self.http.post("/grabaciones/subir", params=self.zona, data=formulario, files=archivos, headers=cabeceras)


VIDEO_VALIDO = CABECERA_WEBM + b"v" * 3000


def ticket(servidor, *, usuario, paciente, ejercicio, sesion=None, secreto=None, antiguedad=0):
    """Un ticket como el que da el canal de tiempo real, firmado con el secreto del servidor de prueba (``antiguedad`` en segundos)."""
    sesion = sesion or str(uuid.uuid4())

    class Firmador(TimestampSigner):
        def get_timestamp(self):
            return int(time.time()) - antiguedad
    serializador = URLSafeTimedSerializer(secreto or servidor["secreto"], salt=grabaciones.SAL, signer=Firmador)
    return serializador.dumps({"usuario": usuario, "paciente": paciente, "ejercicio": ejercicio, "sesion_camara": sesion}), sesion


@pytest.fixture
def kine1(servidor, mundo):
    n = Navegador(servidor).entrar("v2_kine1")
    yield n
    n.cerrar()


@pytest.fixture
def kine2(servidor, mundo):
    n = Navegador(servidor).entrar("v2_kine2")
    yield n
    n.cerrar()


def _ningun_rastro(paciente, antes_filas=0, antes_objetos=0):
    assert len(filas_de(paciente)) == antes_filas, filas_de(paciente)
    assert len(objetos_de(paciente)) == antes_objetos, objetos_de(paciente)


# ============================================================================================ una subida buena (referencia)
def test_una_subida_buena_deja_fila_y_archivo_iguales_a_lo_enviado(servidor, mundo, kine1):
    """Referencia de todo lo demás: el archivo guardado es byte por byte el enviado y la fila lo dice (paciente, usuario, ticket, 14 días)."""
    t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    r = kine1.subir(t, VIDEO_VALIDO)
    assert r.status_code == 200 and r.json() == {"ok": True}
    (fila,) = filas_de(mundo["p1"])
    assert (fila["fk_id_paciente"], fila["fk_id_usuario"], fila["fk_id_ejercicio"], fila["sesion_camara"]) == (mundo["p1"], mundo["k1"], mundo["ejercicio"], sesion)
    assert fila["ruta"] == f"{mundo['p1']}/{sesion}.webm" and fila["mime"] == "video/webm" and fila["bytes"] == len(VIDEO_VALIDO)
    creado, vence = (datetime.fromisoformat(fila[c]) for c in ("creado_en", "eliminar_en"))
    assert vence - creado == timedelta(days=14)
    assert bajar(fila["ruta"]) == VIDEO_VALIDO and [o["name"] for o in objetos_de(mundo["p1"])] == [f"{sesion}.webm"]


# ================================================================================================ ayudas de bajo nivel
BORDE = "v2borde7d1f9c"


def multipart(ticket_, datos, mime="video/webm", campos=None, duracion="12.5", nombre="grabacion.webm"):
    """El cuerpo multipart a mano, como PIEZAS (un video de 31 MB no se arma de una vez); devuelve ``(piezas, tipo_de_contenido)``."""
    cab = b""
    for clave, valor in {"ticket": ticket_, "duracion": duracion, **(campos or {})}.items():
        cab += f'--{BORDE}\r\nContent-Disposition: form-data; name="{clave}"\r\n\r\n{valor}\r\n'.encode()
    cab += f'--{BORDE}\r\nContent-Disposition: form-data; name="video"; filename="{nombre}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
    cola = f"\r\n--{BORDE}--\r\n".encode()
    return cab, datos, cola, f"multipart/form-data; boundary={BORDE}"


def _en_trozos(cab, datos, cola, trozo=256 * 1024):
    yield cab
    for i in range(0, len(datos), trozo):
        yield datos[i:i + trozo]
    yield cola


def cruda(navegador, piezas, tipo, *, largo=None, chunked=False, sin_cookie=False, esperar=20.0, detenerse_tras=None, csrf=True):
    """Una petición POST escrita en un socket, sin ningún cliente HTTP de por medio.

    ``largo``: el valor de ``Content-Length`` que se DECLARA (puede ser mentira); ``chunked``: ``Transfer-Encoding: chunked`` y sin largo.
    ``detenerse_tras``: se deja de enviar tras tantos bytes y se espera ``esperar`` s por una respuesta (el servidor sigue esperando el resto).
    Devuelve ``(estado | None, cuerpo_de_la_respuesta, bytes_enviados)``: ``estado`` es None si no hubo respuesta."""
    base = navegador.base.split("//", 1)[1]
    cookies = "; ".join(f"{c.name}={c.value}" for c in navegador.http.cookies.jar) if not sin_cookie else ""
    cabecera = ["POST /grabaciones/subir HTTP/1.1", f"Host: {base}", f"Content-Type: {tipo}", "Connection: close",
                f"User-Agent: {navegador.http.headers['user-agent']}"]          # la sesión estricta se ata al navegador: el mismo agente que inició sesión
    if csrf:
        cabecera.append(f"X-CSRFToken: {navegador.csrf() if csrf is True else csrf}")
    if cookies:
        cabecera.append(f"Cookie: {cookies}")
    cabecera.append("Transfer-Encoding: chunked" if chunked else f"Content-Length: {largo}")
    anfitrion, puerto = base.split(":")
    conexion = socket.create_connection((anfitrion, int(puerto)), timeout=esperar)
    recibido = bytearray()

    def leer():
        try:
            while True:
                datos = conexion.recv(65536)
                if not datos:
                    break
                recibido.extend(datos)
        except OSError:
            pass
    lector = threading.Thread(target=leer, daemon=True)
    lector.start()
    enviados = 0
    try:
        conexion.sendall(("\r\n".join(cabecera) + "\r\n\r\n").encode())
        for pieza in piezas:
            if detenerse_tras is not None and enviados >= detenerse_tras:
                break
            conexion.sendall((f"{len(pieza):x}\r\n".encode() + pieza + b"\r\n") if chunked else pieza)
            enviados += len(pieza)
        else:
            if chunked:
                conexion.sendall(b"0\r\n\r\n")
        if detenerse_tras is not None:
            time.sleep(esperar)
        else:
            lector.join(esperar)
    except OSError:
        lector.join(5)                       # el servidor contestó y cerró antes de que termináramos de enviar
    finally:
        conexion.close()
    lector.join(2)
    m = re.match(rb"HTTP/1\.[01] (\d{3})", bytes(recibido))
    return (int(m.group(1)) if m else None), bytes(recibido), enviados


# ====================================================================================================== (a) el ticket
def _rechazado(kine, t, paciente, codigo, **kw):
    r = kine.subir(t, **kw)
    assert r.status_code == codigo, (r.status_code, r.text[:200])
    _ningun_rastro(paciente)


def test_un_ticket_de_otro_usuario_no_sirve(servidor, mundo, kine2):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])     # es del kinesiólogo 1
    _rechazado(kine2, t, mundo["p1"], 401)


def _firmado_con_otra_sal(servidor, mundo):
    return evaluacion.emitir(servidor["secreto"], usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"], tipo="squat")


def test_los_tickets_falsos_se_rechazan_y_no_dejan_rastro(servidor, mundo, kine1):
    bueno, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    cambiado = bueno[:-3] + ("AAA" if not bueno.endswith("AAA") else "BBB")
    otro_secreto, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"], secreto="otro-secreto-" * 4)
    falsos = {
        "firmado con otro secreto": otro_secreto,
        "es un token de evaluación (otra sal, misma clave)": _firmado_con_otra_sal(servidor, mundo),
        "firma alterada": cambiado,
        "sin la firma": bueno.rsplit(".", 1)[0],
        "solo el contenido": bueno.split(".")[0],
        "vacío": "",
        "basura": "no-es-un-ticket",
        "cero": "0",
        "un megabyte de texto": "A" * 400_000,
    }
    for motivo, t in falsos.items():
        r = kine1.subir(t)
        assert r.status_code in (400, 401, 413), (motivo, r.status_code)
    _ningun_rastro(mundo["p1"])


def test_un_ticket_vencido_se_rechaza_y_uno_casi_vencido_sirve(servidor, mundo, kine1):
    vencido, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"], antiguedad=grabaciones.VIGENCIA_SEGUNDOS + 30)
    _rechazado(kine1, vencido, mundo["p1"], 401)
    casi, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"], antiguedad=grabaciones.VIGENCIA_SEGUNDOS - 120)
    assert kine1.subir(casi).status_code == 200


def test_un_ticket_reutilizado_no_reemplaza_el_video_ni_duplica_la_fila(servidor, mundo, kine1):
    t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    primero = CABECERA_WEBM + b"primero" * 500
    assert kine1.subir(t, primero).status_code == 200
    for intento in range(3):
        r = kine1.subir(t, CABECERA_WEBM + b"OTRO-CONTENIDO" * 900, duracion="99")
        assert r.status_code == 204, (intento, r.status_code, r.text[:100])
    (fila,) = filas_de(mundo["p1"])
    assert fila["bytes"] == len(primero) and fila["duracion"] == 12.5
    assert bajar(f"{mundo['p1']}/{sesion}.webm") == primero                                   # el archivo sigue siendo el primero


def test_el_ticket_de_una_sesion_no_toca_el_archivo_de_otra(servidor, mundo, kine1):
    t1, s1 = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    t2, s2 = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    a, b = CABECERA_WEBM + b"A" * 2000, CABECERA_WEBM + b"B" * 3000
    assert kine1.subir(t2, a).status_code == 200
    assert kine1.subir(t1, b).status_code == 200
    assert kine1.subir(t1, CABECERA_WEBM + b"C" * 10).status_code == 204
    assert bajar(f"{mundo['p1']}/{s2}.webm") == a and bajar(f"{mundo['p1']}/{s1}.webm") == b
    assert {f["sesion_camara"]: f["bytes"] for f in filas_de(mundo["p1"])} == {s1: len(b), s2: len(a)}


# ======================================================================================== (c) la autorización del paciente
def test_sin_autorizacion_la_subida_directa_se_rechaza_aunque_haya_ticket(servidor, mundo, kine1):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p2"], ejercicio=mundo["ejercicio"])    # el paciente 2 no autoriza
    _rechazado(kine1, t, mundo["p2"], 403)


def test_la_autorizacion_retirada_antes_de_subir_corta_la_subida_y_al_volver_a_darla_se_acepta(servidor, mundo, kine1):
    t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    servicio("PATCH", f"Pacientes?id_paciente=eq.{mundo['p1']}", json={"autoriza_video": False, "autoriza_video_en": None})
    _rechazado(kine1, t, mundo["p1"], 403)
    servicio("PATCH", f"Pacientes?id_paciente=eq.{mundo['p1']}", json={"autoriza_video": True})
    assert kine1.subir(t).status_code == 200 and [f["sesion_camara"] for f in filas_de(mundo["p1"])] == [sesion]


# ====================================================================================================== (d) sin sesión ni CSRF
def test_un_anonimo_no_sube_nada_con_o_sin_csrf(servidor, mundo):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    anonimo = Navegador(servidor)
    try:
        sin_csrf = anonimo.subir(t, csrf=False)
        assert sin_csrf.status_code == 400
        con_csrf = anonimo.subir(t)                                                                      # el token de la página de login es válido para esa cookie
        assert con_csrf.status_code == 302 and "/login" in con_csrf.headers["location"]
    finally:
        anonimo.cerrar()
    _ningun_rastro(mundo["p1"])


def test_sin_csrf_o_con_el_de_otra_sesion_no_se_sube(servidor, mundo, kine1, kine2):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    assert kine1.subir(t, csrf=False).status_code == 400
    assert kine1.subir(t, csrf=kine2.csrf()).status_code == 400                                          # el token de OTRA sesión
    assert kine1.subir(t, csrf="x" * 40).status_code == 400
    _ningun_rastro(mundo["p1"])


def test_el_administrador_no_sube_aunque_el_ticket_sea_suyo(servidor, mundo):
    admin = Navegador(servidor).entrar("v2_admin")
    try:
        t, _ = ticket(servidor, usuario=mundo["admin"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        assert admin.subir(t).status_code == 403
    finally:
        admin.cerrar()
    _ningun_rastro(mundo["p1"])


def _persona(servidor, mundo, paciente):
    codigo = acceso_paciente.generar_codigo()
    _crear("AccesosPaciente", {"fk_id_paciente": paciente, "huella": acceso_paciente.huella(codigo, servidor["secreto"]),
                               "expira_en": (date.today() + timedelta(days=2)).isoformat() + "T00:00:00+00:00"})
    return Navegador(servidor).entrar_con_codigo(codigo)


def test_la_persona_mayor_sube_su_video_y_el_de_otra_persona_no_le_sirve(servidor, mundo):
    ella, otra = _persona(servidor, mundo, mundo["p1"]), _persona(servidor, mundo, mundo["p3"])
    try:
        suyo, sesion = ticket(servidor, usuario=mundo["u1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        assert otra.subir(suyo).status_code == 401                                                       # el ticket es de la cuenta de ella
        _ningun_rastro(mundo["p1"])
        assert ella.subir(suyo).status_code == 200
        (fila,) = filas_de(mundo["p1"])
        assert fila["fk_id_usuario"] == mundo["u1"] and fila["sesion_camara"] == sesion
        _ningun_rastro(mundo["p3"])
    finally:
        ella.cerrar()
        otra.cerrar()


# ================================================================================================ (e) lo que manda el navegador
def test_los_campos_de_mas_del_multipart_no_cambian_a_quien_pertenece_el_video(servidor, mundo, kine1):
    t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    otra_sesion = str(uuid.uuid4())
    r = kine1.subir(t, nombre="../../../../etc/cron.d/x.webm", campos={
        "fk_id_paciente": str(mundo["p3"]), "fk_id_usuario": str(mundo["k2"]), "fk_id_ejercicio": "1", "paciente": str(mundo["p3"]),
        "ruta": f"{mundo['p3']}/robado.webm", "eliminar_en": "2099-01-01T00:00:00+00:00", "creado_en": "2000-01-01T00:00:00+00:00",
        "sesion_camara": otra_sesion, "mime": "video/mp4", "bytes": "1", "id": "1"})
    assert r.status_code == 200
    (fila,) = filas_de(mundo["p1"])
    assert (fila["fk_id_paciente"], fila["fk_id_usuario"], fila["fk_id_ejercicio"]) == (mundo["p1"], mundo["k1"], mundo["ejercicio"])
    assert fila["sesion_camara"] == sesion and fila["ruta"] == f"{mundo['p1']}/{sesion}.webm" and fila["mime"] == "video/webm"
    assert fila["bytes"] == len(VIDEO_VALIDO) and fila["id"] != 1
    creado, vence = (datetime.fromisoformat(fila[c]) for c in ("creado_en", "eliminar_en"))
    assert vence - creado == timedelta(days=14) and abs(creado - datetime.now(timezone.utc)) < timedelta(minutes=2)
    assert [o["name"] for o in objetos_de(mundo["p1"])] == [f"{sesion}.webm"]
    _ningun_rastro(mundo["p3"])


@pytest.mark.parametrize("duracion", ["nan", "inf", "-inf", "-5", "1e999", "abc", "", "0x10", "99999999", "1" * 5000, "12,5", " 7 "])
def test_una_duracion_rara_nunca_rompe_la_fila(servidor, mundo, kine1, duracion):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    r = kine1.subir(t, duracion=duracion)
    assert r.status_code == 200, (r.status_code, r.text[:200])
    (fila,) = filas_de(mundo["p1"])
    assert fila["duracion"] is None or 0 <= fila["duracion"] <= 6 * 3600


# ==================================================================================================== (b) tipo y cuerpo
HTML = b"<html><script>alert(1)</script></html>" + b" " * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 300


@pytest.mark.parametrize("datos,mime,estado", [
    (HTML, "video/webm", 415), (PNG, "video/webm", 415), (HTML, "video/mp4", 415),
    (VIDEO_VALIDO, "video/mp4", 415),                                   # el contenido es WebM y dice MP4
    (CABECERA_MP4 + b"x" * 300, "video/webm", 415),                     # el contenido es MP4 y dice WebM
    (VIDEO_VALIDO, "text/html", 415), (VIDEO_VALIDO, "image/png", 415), (VIDEO_VALIDO, "application/octet-stream", 415),
    (VIDEO_VALIDO, "video/x-matroska", 415), (VIDEO_VALIDO, "video/webm/../x", 415), (VIDEO_VALIDO, "", 415),
    (b"", "video/webm", 400),
])
def test_lo_que_no_es_un_video_se_rechaza_sin_dejar_rastro(servidor, mundo, kine1, datos, mime, estado):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    _rechazado(kine1, t, mundo["p1"], estado, datos=datos, mime=mime)


def test_sin_parte_de_video_o_con_el_video_como_texto_se_rechaza(servidor, mundo, kine1):
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    _rechazado(kine1, t, mundo["p1"], 400, archivo=False)
    _rechazado(kine1, t, mundo["p1"], 400, archivo=False, campos={"video": CABECERA_WEBM.decode("latin-1") + "x" * 300})


def test_mp4_con_su_tipo_y_webm_con_parametros_de_codec_se_aceptan_y_se_guarda_el_tipo_limpio(servidor, mundo, kine1):
    t1, s1 = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    t2, s2 = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    assert kine1.subir(t1, CABECERA_MP4 + b"m" * 500, "video/mp4", nombre="g.mp4").status_code == 200
    assert kine1.subir(t2, VIDEO_VALIDO, "Video/WebM; codecs=vp9").status_code == 200
    por_sesion = {f["sesion_camara"]: f for f in filas_de(mundo["p1"])}
    assert (por_sesion[s1]["mime"], por_sesion[s1]["ruta"]) == ("video/mp4", f"{mundo['p1']}/{s1}.mp4")
    assert (por_sesion[s2]["mime"], por_sesion[s2]["ruta"]) == ("video/webm", f"{mundo['p1']}/{s2}.webm")


def _intento_de_tamano(servidor, mundo, kine, *, largo, datos, chunked=False, tipo_pieza="video/webm", **kw):
    t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    cab, cuerpo, cola, tipo = multipart(t, datos, tipo_pieza)
    declarado = len(cab) + len(cuerpo) + len(cola) if largo is None else largo
    return cruda(kine, _en_trozos(cab, cuerpo, cola), tipo, largo=declarado, chunked=chunked, **kw), sesion


def test_un_largo_declarado_enorme_se_rechaza_sin_leer_el_cuerpo(servidor, mundo, kine1):
    """Dice traer 5 GiB y manda unos pocos bytes: la respuesta es 413 enseguida y no se espera el resto."""
    inicio = time.monotonic()
    (estado, _, _), _ = _intento_de_tamano(servidor, mundo, kine1, largo=5 * 1024 ** 3, datos=VIDEO_VALIDO, detenerse_tras=1, esperar=3)
    assert estado == 413 and time.monotonic() - inicio < 8
    _ningun_rastro(mundo["p1"])


def test_un_cuerpo_real_mas_grande_que_el_tope_se_rechaza_con_su_largo_verdadero(servidor, mundo, kine1):
    grande = CABECERA_WEBM + b"\0" * (31 * UNA_VEZ)
    (estado, _, _), _ = _intento_de_tamano(servidor, mundo, kine1, largo=None, datos=grande)
    assert estado == 413
    _ningun_rastro(mundo["p1"])


def test_un_largo_declarado_falso_menor_que_el_real_no_cuela_nada(servidor, mundo, kine1):
    """Declara 300 bytes y manda 6 MB de video: el servidor solo lee lo declarado y lo demás no se guarda."""
    (estado, _, _), _ = _intento_de_tamano(servidor, mundo, kine1, largo=300, datos=CABECERA_WEBM + b"\0" * (6 * UNA_VEZ))
    assert estado in (400, 401, 413, None)                                                                # lo leído no trae un ticket entero
    _ningun_rastro(mundo["p1"])
    assert httpx.get(f"{servidor['base']}/login", timeout=5).status_code == 200                           # y el servidor sigue atendiendo


def _reposar():
    """Da tiempo a que el servidor termine lo que haya empezado con una conexión que el cliente cortó (si no, se miraría a medias)."""
    time.sleep(1.5)


def test_un_cuerpo_cortado_a_la_mitad_no_deja_ni_fila_ni_archivo(servidor, mundo, kine1):
    """Declara 6 MB, manda la cabecera y 100 KB del video y corta la conexión: ni respuesta de éxito, ni fila, ni archivo a medias."""
    (estado, _, _), _ = _intento_de_tamano(servidor, mundo, kine1, largo=6 * UNA_VEZ, datos=CABECERA_WEBM + b"\0" * (6 * UNA_VEZ),
                                           detenerse_tras=100 * 1024, esperar=1)
    assert estado != 200
    _reposar()
    _ningun_rastro(mundo["p1"])


def test_un_multipart_completo_con_el_largo_exagerado_se_guarda_tal_cual_se_envio(servidor, mundo, kine1):
    """Declara 6 MB pero el multipart (con su borde final) cabe en 100 KB y corta: el servidor lo da por completo y guarda lo que llegó,
    sin mezclar nada: la fila, el archivo y lo enviado dicen lo mismo."""
    enviado = CABECERA_WEBM + b"\1" * (100 * 1024)
    (estado, _, _), sesion = _intento_de_tamano(servidor, mundo, kine1, largo=6 * UNA_VEZ, datos=enviado, esperar=2)
    _reposar()
    filas, objetos = filas_de(mundo["p1"]), objetos_de(mundo["p1"])
    assert len(filas) == len(objetos) <= 1
    if filas:
        assert filas[0]["sesion_camara"] == sesion and filas[0]["bytes"] == len(enviado) and bajar(filas[0]["ruta"]) == enviado


def test_chunked_enorme_se_corta_en_el_tope(servidor, mundo, kine1):
    """Sin ``Content-Length`` (chunked) el servidor no puede saber el largo de antemano: el tope se aplica mientras lee."""
    grande = CABECERA_WEBM + b"\0" * (32 * UNA_VEZ)
    (estado, _, enviados), _ = _intento_de_tamano(servidor, mundo, kine1, largo=None, datos=grande, chunked=True)
    assert estado == 413, (estado, enviados)
    _ningun_rastro(mundo["p1"])


def test_chunked_pequeno_o_se_guarda_entero_o_no_se_guarda(servidor, mundo, kine1):
    (estado, _, _), sesion = _intento_de_tamano(servidor, mundo, kine1, largo=None, datos=VIDEO_VALIDO, chunked=True)
    filas, objetos = filas_de(mundo["p1"]), objetos_de(mundo["p1"])
    assert len(filas) == len(objetos) <= 1
    if estado == 200:
        assert bajar(filas[0]["ruta"]) == VIDEO_VALIDO and filas[0]["sesion_camara"] == sesion
    else:
        assert estado in (400, 411, 413, 415, 501), estado


def test_el_borde_del_tope_pesa_exacto_30_mb_se_guarda_y_un_byte_mas_no(servidor, mundo, kine1):
    tope = 30 * UNA_VEZ
    ok = CABECERA_WEBM + b"\0" * (tope - len(CABECERA_WEBM))
    t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    assert kine1.subir(t, ok).status_code == 200
    (fila,) = filas_de(mundo["p1"])
    assert fila["bytes"] == tope and len(bajar(fila["ruta"])) == tope
    otro, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    assert kine1.subir(otro, ok + b"\0").status_code == 413
    assert len(filas_de(mundo["p1"])) == 1 and len(objetos_de(mundo["p1"])) == 1


# ======================================================================================= carrera: dos subidas a la vez del mismo ticket
def test_dos_subidas_simultaneas_del_mismo_ticket_dejan_una_sola_fila_y_su_archivo(servidor, mundo, kine1):
    """En vivo (no depende de quién gane): una fila, un archivo, cada respuesta es 200 o 204 y el tamaño del archivo coincide con ``bytes``
    de la fila (el almacén sube sin ``upsert``: el que llega segundo no pisa). El entrelazado forzado está en
    ``test_el_segundo_envio_que_pasa_la_comprobacion_...`` (tests/test_integridad_subida.py)."""
    desacuerdos = 0
    rondas = 3
    for ronda in range(rondas):
        for p in (mundo["p1"],):
            borrar_objetos([f"{p}/{o['name']}" for o in objetos_de(p)])
            servicio("DELETE", f"Grabaciones?fk_id_paciente=eq.{p}")
        t, sesion = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        cuerpos = [CABECERA_WEBM + bytes([65 + i]) * ((1 + i) * 700_000) for i in range(6)]
        estados = [None] * len(cuerpos)
        puerta = threading.Barrier(len(cuerpos))
        csrf = kine1.csrf()

        def subir(i, estados=estados, puerta=puerta, cuerpos=cuerpos, t=t, csrf=csrf):
            puerta.wait()
            estados[i] = kine1.http.post("/grabaciones/subir", data={"ticket": t, "duracion": "5"}, files={"video": ("g.webm", cuerpos[i], "video/webm")},
                                         headers={"X-CSRFToken": csrf}).status_code
        hilos = [threading.Thread(target=subir, args=(i,)) for i in range(len(cuerpos))]
        [h.start() for h in hilos]
        [h.join(120) for h in hilos]
        assert set(estados) <= {200, 204}, estados
        filas, objetos = filas_de(mundo["p1"]), objetos_de(mundo["p1"])
        assert len(filas) == 1 and len(objetos) == 1 and filas[0]["sesion_camara"] == sesion
        archivo = bajar(filas[0]["ruta"])
        assert archivo in cuerpos                                              # es uno de los enviados, no una mezcla
        coincide = len(archivo) == filas[0]["bytes"]
        desacuerdos += 0 if coincide else 1
        assert coincide, f"la fila dice {filas[0]['bytes']} bytes y el archivo tiene {len(archivo)}"          # F4: el almacen no pisa, la fila describe el archivo
        print(f"\n[v2] carrera {ronda + 1}/{rondas}: estados={sorted(estados)} fila.bytes={filas[0]['bytes']} archivo={len(archivo)} coincide={coincide}")
    print(f"[v2] carrera: la fila y el archivo no coincidieron en {desacuerdos} de {rondas} rondas")


# ==================================================================================== lo que NO se verifica del archivo
def test_un_archivo_que_solo_empieza_como_webm_se_guarda_aunque_no_se_pueda_reproducir(servidor, mundo, kine1):
    """LÍMITE: la ruta solo mira los primeros bytes (marca EBML / caja ftyp). Quien tenga un ticket puede guardar 30 MB de basura que
    empiece así; ffprobe confirma que no es un video. Lo sirve la app con tipo fijo y ``nosniff``, así que no es un riesgo de ejecución."""
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe no está instalado")
    t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
    assert kine1.subir(t, CABECERA_WEBM + secrets.token_bytes(4000)).status_code == 200
    (fila,) = filas_de(mundo["p1"])
    donde = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"v2_{uuid.uuid4().hex}.webm")
    try:
        with open(donde, "wb") as f:
            f.write(bajar(fila["ruta"]))
        sonda = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", donde], capture_output=True, text=True)
    finally:
        if os.path.exists(donde):
            os.remove(donde)
    assert sonda.returncode != 0 or "video" not in sonda.stdout                  # lo guardado NO es un video


# ======================================================================== (d) un anónimo no debería hacer trabajar al servidor
def test_a_un_anonimo_se_le_responde_sin_esperar_a_que_termine_de_mandar_un_cuerpo_de_30_mb(servidor, mundo):
    """Antes el tope de 30 MB era el mismo para todos y se ponía antes que CSRF y ``login_required``: un anónimo que declaraba 30 MB hacía
    que el servidor LEYERA (y guardara en disco temporal) todo el cuerpo antes de decirle que no. Ahora sin sesión el tope es de 64 KB. Se mide así: se envían los encabezados y 100 KB y se espera 2 s por una
    respuesta; lo esperable es un rechazo inmediato (sin sesión no hay por qué leer el cuerpo)."""
    anonimo = Navegador(servidor)
    try:
        t, _ = ticket(servidor, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        cab, cuerpo, cola, tipo = multipart(t, CABECERA_WEBM + b"\0" * (30 * UNA_VEZ))
        estado, _, enviados = cruda(anonimo, _en_trozos(cab, cuerpo, cola), tipo, largo=len(cab) + len(cuerpo) + len(cola), sin_cookie=True,
                                    detenerse_tras=100 * 1024, esperar=2.0, csrf=False)
    finally:
        anonimo.cerrar()
    assert estado is not None, f"el servidor siguió esperando el cuerpo (se le mandaron {enviados} bytes de 30 MB) en vez de rechazar al anónimo"


# ============================================================================ el proxy de producción (deploy/Caddyfile, de verdad)
def _hay_caddy():
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "image", "inspect", "caddy:2-alpine"], capture_output=True).returncode == 0


@pytest.fixture(scope="module")
def caddy(servidor):
    """El Caddyfile REAL de ``deploy/`` (con el proxy apuntando a la app de prueba y sin TLS ni API de administración) en un contenedor."""
    if not _hay_caddy():
        pytest.skip("no hay docker con la imagen caddy:2-alpine (docker pull caddy:2-alpine)")
    with open(os.path.join(RAIZ, "deploy", "Caddyfile"), encoding="utf-8") as f:
        texto = f.read()
    assert "kinemira:5000" in texto
    texto = re.sub(r"^\{\n.*?^\}\n", "", texto, count=1, flags=re.M | re.S)      # el bloque global de producción
    texto = "{\n\tadmin off\n\tauto_https off\n}\n\n" + texto.replace("kinemira:5000", f"127.0.0.1:{servidor['puerto']}")
    puerto = _puerto_libre()
    nombre = f"v2_caddy_{puerto}"
    import tempfile
    with tempfile.TemporaryDirectory() as carpeta:
        archivo = os.path.join(carpeta, "Caddyfile")
        with open(archivo, "w", encoding="utf-8") as f:
            f.write(texto)
        subprocess.run(["docker", "run", "-d", "--rm", "--name", nombre, "--network", "host", "-e", f"PROXY_SITIO=http://127.0.0.1:{puerto}",
                        "-v", f"{archivo}:/etc/caddy/Caddyfile:ro", "caddy:2-alpine"], check=True, capture_output=True)
        base = f"http://127.0.0.1:{puerto}"
        try:
            limite = time.monotonic() + 30
            while time.monotonic() < limite:
                try:
                    if httpx.get(f"{base}/login", timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.3)
            else:
                pytest.fail("Caddy no arrancó: " + subprocess.run(["docker", "logs", nombre], capture_output=True, text=True).stderr[-1500:])
            yield {"base": base, "puerto": puerto, "secreto": servidor["secreto"]}
        finally:
            subprocess.run(["docker", "rm", "-f", nombre], capture_output=True)


def test_por_el_proxy_pasa_un_video_de_verdad_y_se_guarda_igual_que_sin_el(caddy, mundo):
    """Antes del arreglo de T2 Caddy cortaba todo cuerpo de más de 3 MB: ningún video llegaba en producción."""
    kine = Navegador(caddy).entrar("v2_kine1")
    try:
        grande = CABECERA_WEBM + secrets.token_bytes(12 * UNA_VEZ)
        t, sesion = ticket(caddy, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        assert kine.subir(t, grande).status_code == 200
        (fila,) = filas_de(mundo["p1"])
        assert fila["sesion_camara"] == sesion and bajar(fila["ruta"]) == grande
    finally:
        kine.cerrar()


def test_por_el_proxy_las_otras_rutas_siguen_limitadas_a_3_mb_y_la_subida_a_53(caddy, mundo):
    kine = Navegador(caddy).entrar("v2_kine1")
    try:
        otra = kine.http.post("/login", data={"nombreUsuario": "x", "password": "y", "relleno": "a" * (4 * UNA_VEZ)})
        assert otra.status_code == 413                                       # Caddy la corta antes de que llegue a la app
        t, _ = ticket(caddy, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        cab, cuerpo, cola, tipo = multipart(t, CABECERA_WEBM + b"\0" * (54 * 1000 * 1000))
        estado, _, _ = cruda(kine, _en_trozos(cab, cuerpo, cola), tipo, largo=len(cab) + len(cuerpo) + len(cola))
        assert estado == 413
        t2, _ = ticket(caddy, usuario=mundo["k1"], paciente=mundo["p1"], ejercicio=mundo["ejercicio"])
        cab, cuerpo, cola, tipo = multipart(t2, CABECERA_WEBM + b"\0" * (60 * 1000 * 1000))
        estado, _, _ = cruda(kine, _en_trozos(cab, cuerpo, cola), tipo, chunked=True)
        assert estado == 413                                                 # sin Content-Length el proxy también lo corta
        _reposar()
        _ningun_rastro(mundo["p1"])
    finally:
        kine.cerrar()


def test_el_tope_del_proxy_cabe_el_mayor_tope_posible_de_la_app():
    """GRABACIONES_MAX_MB llega a 50: 50 MiB y el margen del multipart tienen que caber en los 53 MB (decimales) del proxy."""
    mayor = 50 * UNA_VEZ + grabaciones.MARGEN_DEL_CUERPO
    assert mayor < 53 * 1000 * 1000
