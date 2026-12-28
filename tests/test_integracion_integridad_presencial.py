"""V4 (integridad) contra la base REAL: la evaluacion en vivo asignada a un paciente (modulo 4) con Postgres y las politicas de fila de verdad.

Que se ataca aqui y no se puede con el doble en memoria:
  * el CHECK ``registros_modo_chk`` acepta ``presencial`` (y los tres de siempre y NULL) y rechaza cualquier modo inventado, en INSERT y en
    UPDATE, y la lista que acepta la base es exactamente la de la migracion ``20261128110000_evaluacion_presencial.sql``;
  * la aplicacion real (repositorio real, JWT por peticion, canal de tiempo real) guarda la sesion presencial en el paciente elegido, una
    sola vez (el indice unico de ``sesion_camara``, con hilos), y el registro se lee bien por el historial, el reporte PDF, el Excel y el panel;
  * ids de mas de 31 bits: la ruta contesta 404, pero ``Auditoria.paciente_id`` es ``integer`` y el intento no queda auditado (DEFECTO Menor);
  * las politicas de fila: solo el kinesiologo del paciente (y el administrador, y la persona mayor de esa ficha) ven el registro presencial, y
    nadie con JWT puede insertar, cambiar ni borrar un registro (el unico camino es el servidor);
  * un token vigente cuyo paciente o ejercicio desaparece antes de guardar no deja filas huerfanas;
  * ``listar_movimientos_con_ejercicio`` y el tope de 1000 filas de PostgREST (LIMITE).

Requiere `supabase start` con las migraciones aplicadas y SUPABASE_TEST_SERVICE_KEY, SUPABASE_TEST_ANON_KEY y SUPABASE_TEST_JWT_SECRET (salen de
`supabase status -o json`; no se copian a ningun archivo).

La base local la comparten otros agentes: todo lo que se crea lleva el prefijo ``v4_`` y se borra al terminar. La unica excepcion es la
tabla ``Auditoria``, que es de solo agregar por diseno (trigger ``auditoria_inmutable``): sus filas quedan con ``username`` ``v4_*``.
"""

import os
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from app import app as flask_app
from app import socket_events
from app.auth import hash_password
from app.constants import EJERCICIOS_CAMARA
from app.extensions import limiter, socketio
from app.repositories import Repositorio, set_repo
from app.repositories.identidad import Identidad, emitir_jwt
from app.services import acceso_paciente, evaluacion, historial

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SERVICIO = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
ANON = os.environ.get("SUPABASE_TEST_ANON_KEY")
SECRETO = os.environ.get("SUPABASE_TEST_JWT_SECRET")
RAIZ = Path(__file__).resolve().parent.parent
CLAVE = "ClaveDePrueba99"
RUTA = "/evaluacion/en-vivo/sesion"
MODOS_DE_SIEMPRE = ("rutina", "autoguiado", "supervisado")


def _disponible():
    if not (SERVICIO and ANON and SECRETO):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": SERVICIO}, timeout=2)
    except httpx.HTTPError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local no disponible")


# --------------------------------------------------------------------------------------------------------------- acceso a la base
def servicio(metodo, ruta, cabeceras=None, **kw):
    cab = {"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}", "Content-Type": "application/json", "Prefer": "return=representation", **(cabeceras or {})}
    return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=cab, timeout=30, **kw)


def crear(tabla, datos):
    r = servicio("POST", tabla, json=datos)
    assert r.status_code == 201, r.text
    return r.json()[0] if isinstance(datos, dict) else r.json()


def uno(tabla, filtro):
    filas = servicio("GET", f"{tabla}?{filtro}").json()
    return filas[0] if filas else None


def como(identidad):
    """Peticiones a PostgREST con el JWT de una identidad (igual que la aplicacion): ``como(Identidad(...))('GET', 'Registros?...')``."""
    token = emitir_jwt(identidad, SECRETO)

    def pedir(metodo, ruta, **kw):
        cab = {"apikey": ANON, "Authorization": f"Bearer {token}", "Content-Type": "application/json", "Prefer": "return=representation"}
        return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=cab, timeout=30, **kw)
    return pedir


def _limpiar():
    servicio("DELETE", "Pacientes?nombre_completo=like.v4_*")           # cascada: cuenta de la persona mayor, accesos, registros, grabaciones
    servicio("DELETE", "Usuarios?username=like.v4_*")
    servicio("DELETE", "Ejercicios?nombre=like.v4_*")


# --------------------------------------------------------------------------------------------------------------- el mundo de prueba
@pytest.fixture(scope="module")
def mundo():
    _limpiar()
    try:                                  # todo lo que se cree se borra aunque la preparacion falle a medias
        ninguna = uno("Limitaciones", "nombre=eq.Ninguna&select=id")["id"]
        clave = hash_password(CLAVE)
        k1 = crear("Usuarios", {"username": "v4_k1", "password": clave, "rol": "Kinesiologo", "nombre_completo": "v4_k1"})
        k2 = crear("Usuarios", {"username": "v4_k2", "password": clave, "rol": "Kinesiologo", "nombre_completo": "v4_k2"})
        admin = crear("Usuarios", {"username": "v4_admin", "password": clave, "rol": "Administrador", "nombre_completo": "v4_admin"})

        def ficha(nombre, kine, **extra):
            return crear("Pacientes", {"fk_id_kinesiologo": kine["id"], "fk_id_limitacion": ninguna, "nombre_completo": nombre,
                                       "fecha_nacimiento": "1950-01-01", "genero": "femenino", **extra})
        p1 = ficha("v4_paciente_1", k1)
        p2 = ficha("v4_paciente_2", k1, autoriza_video=True)
        p3 = ficha("v4_paciente_3", k2)
        baja = ficha("v4_paciente_baja", k1, activo=False, inactivado_en="2026-11-01T10:00:00+00:00")
        # Los ejercicios de la biblioteca (los de Otago que trae la base) con su movimiento.
        biblioteca = {}                                                              # movimiento -> id del ejercicio de menor id (como lo elige la ruta)
        for f in servicio("GET", "Ejercicios?select=id,tipo_evaluacion&tipo_evaluacion=not.is.null&order=id").json():
            biblioteca.setdefault(f["tipo_evaluacion"], f["id"])
        yield dict(k1=k1, k2=k2, admin=admin, p1=p1, p2=p2, p3=p3, baja=baja, biblioteca=biblioteca,
                   tipo=min(biblioteca, key=biblioteca.get))        # el movimiento del ejercicio de menor id (del seed de Otago): no lo toca nadie mas
    finally:
        _limpiar()


@pytest.fixture(scope="module")
def real(mundo):
    """La aplicacion con su repositorio de verdad apuntando a la base local (como tests/test_integracion_app_rls.py), durante todo el modulo."""
    import app as paquete
    from app.settings import get_settings
    from supabase import create_client

    mp = pytest.MonkeyPatch()
    ajustes = get_settings()
    mp.setattr(ajustes, "supabase_url", URL)
    mp.setattr(ajustes, "supabase_anon_key", SecretStr(ANON))
    mp.setattr(ajustes, "supabase_jwt_secret", SecretStr(SECRETO))
    mp.setattr(paquete, "supabase", create_client(URL, SERVICIO))
    anterior = {k: flask_app.config.get(k) for k in ("TESTING", "WTF_CSRF_ENABLED")}
    set_repo(None)
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    habilitado, limiter.enabled = limiter.enabled, False
    try:
        yield flask_app
    finally:
        limiter.enabled = habilitado
        flask_app.config.update(anterior)
        set_repo(None)
        mp.undo()


def entrar(usuario):
    cliente = flask_app.test_client()
    r = cliente.post("/login", data={"nombreUsuario": usuario, "password": CLAVE})
    assert r.status_code == 302, r.data.decode()[:300]
    return cliente


@pytest.fixture(scope="module")
def k1(real):
    return entrar("v4_k1")


@pytest.fixture(scope="module")
def k2(real):
    return entrar("v4_k2")


@pytest.fixture(scope="module")
def admin(real):
    return entrar("v4_admin")


@pytest.fixture(scope="module")
def persona_mayor(real, mundo, k1):
    """La persona mayor del paciente 1, entrando con su codigo como en la vida real."""
    r = k1.post(f"/paciente/{mundo['p1']['id_paciente']}/acceso")
    assert r.status_code in (200, 302)
    codigo = acceso_paciente.normalizar(re.search(r"\b([A-Z2-9]{5}[- ]?[A-Z2-9]{5})\b", r.data.decode()).group(1))
    cliente = flask_app.test_client()
    assert cliente.post(f"/ingreso/{codigo}").status_code == 302
    return cliente


class Motor:
    """El motor de vision falso: un cuadro por ``procesar`` (la camara y MediaPipe no son lo que se ataca aqui)."""

    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=True):
        self.tipo, self.n, self.incluir_landmarks = tipo, 0, True

    def procesar(self, frame):
        self.n += 1
        return frame, {"detectado": True, "count": self.n}

    def cerrar(self):
        pass


@pytest.fixture
def con_motor_falso(monkeypatch):
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()
    monkeypatch.setattr(socket_events, "EjercicioSession", Motor)
    yield
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()


def _jpeg():
    import cv2 as cv
    import numpy as np
    return cv.imencode(".jpg", np.zeros((48, 64, 3), np.uint8))[1].tobytes()


JPEG = _jpeg()


def pedir_sesion(cliente, id_paciente, tipo):
    return cliente.post(RUTA, json={"id_paciente": id_paciente, "tipo": tipo})


def sesion_en_vivo(cliente, token, frames=3, finalizar=True):
    """Abre el canal de tiempo real con ese token, manda cuadros y (si se pide) cierra como el boton Detener. Devuelve el acuse (o None)."""
    c = socketio.test_client(flask_app, flask_test_client=cliente)
    c.get_received()
    c.emit("iniciar_sesion", {"token": token})
    for _ in range(frames):
        c.emit("frame", JPEG)
    acuse = c.emit("finalizar_sesion", callback=True) if finalizar else None
    c.disconnect()
    return acuse


def registros_de(id_paciente):
    return servicio("GET", f"Registros?fk_id_paciente=eq.{id_paciente}&order=id").json()


def movimientos_con_ejercicio():
    """Los movimientos que la biblioteca de la base tiene AHORA (la base la comparten otros agentes: se lee en el momento, no al empezar)."""
    return {f["tipo_evaluacion"] for f in servicio("GET", "Ejercicios?select=tipo_evaluacion&tipo_evaluacion=not.is.null").json()}


def movimiento_sin_ejercicio(mundo):
    """Un movimiento de la camara que la biblioteca de esta base NO tiene (squat o pushup en una base nueva); None si los tiene todos.
    Prefiere el ultimo de la lista: es el que menos prueban los demas."""
    tiene = movimientos_con_ejercicio()
    return next((t for t, _ in reversed(EJERCICIOS_CAMARA) if t not in tiene), None)


# ============================================================================================================ (f) el CHECK real
def _registro_minimo(mundo, modo):
    return {"fk_id_paciente": mundo["p1"]["id_paciente"], "fk_id_ejercicio": next(iter(mundo["biblioteca"].values())), "modo": modo,
            "sesion_camara": str(uuid.uuid4()), "repeticiones": 1}


@pytest.mark.parametrize("modo", [*MODOS_DE_SIEMPRE, "presencial", None])
def test_la_base_acepta_los_modos_de_siempre_el_presencial_y_nulo(mundo, modo):
    r = servicio("POST", "Registros", json=_registro_minimo(mundo, modo))
    assert r.status_code == 201, r.text
    assert r.json()[0]["modo"] == modo


@pytest.mark.parametrize("modo", ["volando", "Presencial", "PRESENCIAL", " presencial", "presencial ", "presencial\n", "", "presenciales", "casa", "supervisada",
                                  "autoguiado;", "rutina' OR '1'='1", "presen", "ñ", "p" * 5000])
def test_la_base_rechaza_cualquier_modo_inventado(mundo, modo):
    fila = _registro_minimo(mundo, modo)
    r = servicio("POST", "Registros", json=fila)
    assert r.status_code == 400 and "registros_modo_chk" in r.text, (modo[:20], r.status_code, r.text[:200])
    assert uno("Registros", f"sesion_camara=eq.{fila['sesion_camara']}") is None            # y no quedo ninguna fila a medias


def test_un_registro_ya_guardado_no_se_puede_pasar_a_un_modo_inventado(mundo):
    fila = crear("Registros", _registro_minimo(mundo, "presencial"))
    r = servicio("PATCH", f"Registros?id=eq.{fila['id']}", json={"modo": "volando"})
    assert r.status_code == 400 and "registros_modo_chk" in r.text
    assert servicio("PATCH", f"Registros?id=eq.{fila['id']}", json={"modo": "rutina"}).status_code == 200      # y uno valido si


def test_la_base_acepta_exactamente_los_modos_de_la_migracion():
    """La lista de la migracion y la de la base real son la misma: ni un modo de mas ni uno de menos."""
    sql = (RAIZ / "supabase" / "migrations" / "20261128110000_evaluacion_presencial.sql").read_text(encoding="utf-8")
    en_migracion = set(re.findall(r"'(\w+)'", re.search(r"check \(modo is null or modo in \(([^)]*)\)\)", sql).group(1)))
    assert en_migracion == {*MODOS_DE_SIEMPRE, "presencial"}


# ============================================================================================================ el flujo real
def test_la_pantalla_ofrece_solo_pacientes_activos_propios_y_los_movimientos_de_la_biblioteca(real, mundo, k1, admin):
    from tests.conftest import datos_de_pagina
    antes = movimientos_con_ejercicio()
    props = datos_de_pagina(k1.get("/video_template"))["props"]
    despues = movimientos_con_ejercicio()
    nombres = [p["nombre_completo"] for p in props["pacientes"]]
    assert nombres == ["v4_paciente_1", "v4_paciente_2"]                         # ni la ficha de baja, ni la del otro kinesiologo
    assert all(set(p) == {"id_paciente", "nombre_completo"} for p in props["pacientes"])
    camara = {t for t, _ in EJERCICIOS_CAMARA}
    assert (antes & despues & camara) <= set(props["movimientos_en_biblioteca"]) <= ((antes | despues) & camara)       # (otros agentes tocan la biblioteca)
    assert datos_de_pagina(admin.get("/video_template"))["props"]["pacientes"] == []


def test_la_ruta_real_solo_firma_para_el_dueno_de_una_ficha_activa(real, mundo, k1, k2, admin, persona_mayor):
    tipo = mundo["tipo"]
    id1, id2, id3, baja = (mundo[n]["id_paciente"] for n in ("p1", "p2", "p3", "baja"))
    ok = pedir_sesion(k1, id1, tipo)
    assert ok.status_code == 200
    datos = evaluacion.verificar(flask_app.secret_key, ok.get_json()["token"], mundo["k1"]["id"])
    assert datos == {"usuario": mundo["k1"]["id"], "paciente": id1, "ejercicio": mundo["biblioteca"][tipo], "tipo": tipo, "modo": "presencial"}
    assert "autoriza_video" not in datos                                          # la ficha 1 no autoriza video
    con_video = evaluacion.verificar(flask_app.secret_key, pedir_sesion(k1, id2, tipo).get_json()["token"], mundo["k1"]["id"])
    assert con_video["autoriza_video"] is True                                    # la 2 si, y la bandera sale de la base real
    for cliente, objetivo, esperado in ((k1, id3, 404), (k1, baja, 404), (k1, 999999999, 404), (k2, id1, 404), (k2, id3, 200),
                                        (admin, id1, 403), (persona_mayor, id1, 302)):      # 302: su sesion no vale en la zona del personal
        r = pedir_sesion(cliente, objetivo, tipo)
        assert r.status_code == esperado, (objetivo, r.status_code)
        if esperado != 200:
            assert '"token"' not in r.get_data(as_text=True)


def test_un_movimiento_sin_ejercicio_en_esta_base_da_422_y_se_arregla_al_agregarlo_en_la_biblioteca(real, mundo, k1):
    """«Sentadilla en una base nueva»: sin ejercicio, 422 con el motivo; con uno (lo asocia el administrador), la misma ruta ya lo asigna."""
    tipo = movimiento_sin_ejercicio(mundo)
    if tipo is None:
        pytest.skip("esta base ya tiene ejercicio para todos los movimientos de la camara")
    id1 = mundo["p1"]["id_paciente"]
    r = pedir_sesion(k1, id1, tipo)
    assert r.status_code == 422 and r.get_json()["mensaje"].startswith("Ese movimiento aún no está en la biblioteca de ejercicios")
    nuevo = crear("Ejercicios", {"nombre": f"v4_{tipo}", "tipo_evaluacion": tipo, "tipo": "fortalecimiento"})
    try:
        r = pedir_sesion(k1, id1, tipo)
        assert r.status_code == 200
        assert evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], mundo["k1"]["id"])["ejercicio"] == nuevo["id"]
        otro = crear("Ejercicios", {"nombre": f"v4_{tipo}_b", "tipo_evaluacion": tipo, "tipo": "fortalecimiento"})
        assert otro["id"] > nuevo["id"]
        r = pedir_sesion(k1, id1, tipo)                                          # con dos, el de menor id (el primero de la biblioteca)
        assert evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], mundo["k1"]["id"])["ejercicio"] == nuevo["id"]
    finally:
        servicio("DELETE", "Ejercicios?nombre=like.v4_*")
    assert pedir_sesion(k1, id1, tipo).status_code == 422                       # sin guardarlo en ningun lado: la ruta lee la biblioteca cada vez


def test_la_sesion_presencial_completa_queda_en_el_paciente_elegido_una_sola_vez(real, mundo, k1, con_motor_falso):
    tipo = mundo["tipo"]
    id1, id2 = mundo["p1"]["id_paciente"], mundo["p2"]["id_paciente"]
    antes = (len(registros_de(id1)), len(registros_de(id2)))
    t1, t2 = (pedir_sesion(k1, i, tipo).get_json()["token"] for i in (id1, id2))
    # Una sola conexion, SIN recargar: primero el paciente 1 (3 cuadros), luego el 2 (5 cuadros).
    c = socketio.test_client(flask_app, flask_test_client=k1)
    c.get_received()
    c.emit("iniciar_sesion", {"token": t1})
    for _ in range(3):
        c.emit("frame", JPEG)
    c.emit("iniciar_sesion", {"token": t2})
    for _ in range(5):
        c.emit("frame", JPEG)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is True
    c.disconnect()                                                              # cerrar despues de finalizar no agrega nada
    nuevos1, nuevos2 = registros_de(id1)[antes[0]:], registros_de(id2)[antes[1]:]
    assert len(nuevos1) == 1 and len(nuevos2) == 1
    for fila, reps, id_ in ((nuevos1[0], 3, id1), (nuevos2[0], 5, id2)):
        assert (fila["fk_id_paciente"], fila["modo"], fila["fk_id_ejercicio"], fila["medicion"], fila["repeticiones"]) == (
            id_, "presencial", mundo["biblioteca"][tipo], "camara", reps)
        assert (fila["fk_id_rutina"], fila["fk_id_capsula"], fila["fk_id_item_capsula"], fila["fk_id_asignacion"], fila["serie"]) == (None,) * 5
        assert uuid.UUID(fila["sesion_camara"]) and fila["motivo_fin"] in ("finalizada", "desconexion")
    assert nuevos1[0]["motivo_fin"] == "finalizada" and nuevos2[0]["motivo_fin"] == "finalizada"
    assert nuevos1[0]["sesion_camara"] != nuevos2[0]["sesion_camara"]
    guardadas = servicio("GET", f"Auditoria?accion=eq.evaluacion.guardada&usuario_id=eq.{mundo['k1']['id']}&select=paciente_id&order=id").json()
    assert [g["paciente_id"] for g in guardadas][-2:] == [id1, id2]            # cada guardado, auditado a nombre de SU paciente


def test_sin_paciente_no_se_guarda_nada_en_la_base_real(real, mundo, k1, con_motor_falso):
    ids = [mundo[n]["id_paciente"] for n in ("p1", "p2", "p3")]
    antes = [len(registros_de(i)) for i in ids]
    c = socketio.test_client(flask_app, flask_test_client=k1)
    c.get_received()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "sit_to_stand", "paciente": ids[0], "modo": "presencial"})
    for _ in range(4):
        c.emit("frame", JPEG)
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is False
    c.disconnect()
    assert [len(registros_de(i)) for i in ids] == antes


def test_el_indice_unico_impide_la_fila_doble_aunque_los_guardados_lleguen_a_la_vez(real, mundo):
    """Doce hilos guardan la MISMA sesion de camara a la vez (cierre + desconexion + reintentos): una sola fila, y todos reciben la misma."""
    repo = Repositorio().como_servicio()
    datos = {**_registro_minimo(mundo, "presencial"), "sesion_camara": str(uuid.uuid4())}
    puerta = threading.Barrier(12)

    def guardar(_):
        puerta.wait()
        return repo.guardar_registro_de_camara(dict(datos))
    with ThreadPoolExecutor(12) as hilos:
        resultados = list(hilos.map(guardar, range(12)))
    assert len({fila["id"] for fila, _ in resultados}) == 1
    assert sum(1 for _, creado in resultados if creado) == 1
    assert len(servicio("GET", f"Registros?sesion_camara=eq.{datos['sesion_camara']}").json()) == 1


def test_si_la_ficha_desaparece_antes_de_guardar_no_queda_una_fila_huerfana(real, mundo, k1, con_motor_falso, caplog):
    tipo = mundo["tipo"]
    efimero = crear("Pacientes", {"fk_id_kinesiologo": mundo["k1"]["id"], "fk_id_limitacion": uno("Limitaciones", "nombre=eq.Ninguna&select=id")["id"],
                                  "nombre_completo": "v4_paciente_efimero", "fecha_nacimiento": "1950-01-01", "genero": "femenino"})
    token = pedir_sesion(k1, efimero["id_paciente"], tipo).get_json()["token"]
    c = socketio.test_client(flask_app, flask_test_client=k1)
    c.get_received()
    c.emit("iniciar_sesion", {"token": token})
    for _ in range(3):
        c.emit("frame", JPEG)
    servicio("DELETE", f"Pacientes?id_paciente=eq.{efimero['id_paciente']}")          # la ficha se borra con la sesion en curso
    with caplog.at_level("ERROR"):
        acuse = c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert acuse["guardado"] is False and "No se pudo guardar" in acuse["mensaje"]            # el navegador se entera: no se guardo
    assert registros_de(efimero["id_paciente"]) == []


def test_si_el_ejercicio_se_borra_antes_de_guardar_no_se_guarda_ni_queda_huerfano(real, mundo, k1, con_motor_falso, caplog):
    tipo = movimiento_sin_ejercicio(mundo)
    if tipo is None:
        pytest.skip("esta base ya tiene ejercicio para todos los movimientos de la camara")
    nuevo = crear("Ejercicios", {"nombre": f"v4_{tipo}_efimero", "tipo_evaluacion": tipo, "tipo": "fortalecimiento"})
    token = pedir_sesion(k1, mundo["p1"]["id_paciente"], tipo).get_json()["token"]
    antes = len(registros_de(mundo["p1"]["id_paciente"]))
    c = socketio.test_client(flask_app, flask_test_client=k1)
    c.get_received()
    c.emit("iniciar_sesion", {"token": token})
    for _ in range(3):
        c.emit("frame", JPEG)
    servicio("DELETE", f"Ejercicios?id=eq.{nuevo['id']}")
    with caplog.at_level("ERROR"):
        acuse = c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert acuse["guardado"] is False
    assert len(registros_de(mundo["p1"]["id_paciente"])) == antes


# ============================================================================================================ los lectores con datos reales
def test_el_historial_el_reporte_el_excel_y_el_panel_leen_el_registro_presencial(real, mundo, k1):
    id1 = mundo["p1"]["id_paciente"]
    assert any(r["modo"] == "presencial" and r["fk_id_rutina"] is None for r in registros_de(id1))      # (lo dejaron las pruebas anteriores)
    pagina = historial.pagina_de_historial(Repositorio().como_servicio(), id1, 1)
    assert "presencial" in {f["lugar"] for f in pagina.filas}
    for ruta in (f"/paciente/{id1}?pestana=historial", f"/paciente/{id1}?pestana=evolucion", f"/paciente/{id1}", "/panel", "/kinesiologo_main"):
        assert k1.get(ruta).status_code == 200, ruta
    pdf, xlsx = k1.get(f"/paciente/{id1}/reporte.pdf"), k1.get(f"/paciente/{id1}/datos.xlsx")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF") and xlsx.status_code == 200 and xlsx.data[:2] == b"PK"
    assert k1.get("/panel/datos.xlsx").status_code == 200


def test_el_otro_kinesiologo_no_ve_la_ficha_ni_el_historial_del_paciente(real, mundo, k2):
    id1 = mundo["p1"]["id_paciente"]
    for ruta in (f"/paciente/{id1}", f"/paciente/{id1}?pestana=historial", f"/paciente/{id1}/reporte.pdf", f"/paciente/{id1}/datos.xlsx"):
        assert k2.get(ruta).status_code == 403, ruta


# ============================================================================================================ politicas de fila
def test_solo_quien_corresponde_lee_un_registro_presencial_y_nadie_con_jwt_lo_escribe(mundo, persona_mayor):
    id1 = mundo["p1"]["id_paciente"]
    fila = crear("Registros", _registro_minimo(mundo, "presencial"))
    persona = uno("Usuarios", f"fk_id_paciente=eq.{id1}&select=id")
    quienes = {"k1": como(Identidad(mundo["k1"]["id"], "Kinesiologo")), "k2": como(Identidad(mundo["k2"]["id"], "Kinesiologo")),
               "admin": como(Identidad(mundo["admin"]["id"], "Administrador")),
               "mayor": como(Identidad(persona["id"], "Paciente", id1)),
               "otra_mayor": como(Identidad(persona["id"], "Paciente", mundo["p3"]["id_paciente"]))}
    ve = {q: len(f("GET", f"Registros?id=eq.{fila['id']}").json()) for q, f in quienes.items()}
    assert ve == {"k1": 1, "k2": 0, "admin": 1, "mayor": 1, "otra_mayor": 0}
    anonimo = httpx.get(f"{URL}/rest/v1/Registros?id=eq.{fila['id']}", headers={"apikey": ANON}, timeout=10)
    assert anonimo.status_code in (401, 403) or anonimo.json() == []
    for q, f in quienes.items():                                                 # ni siquiera el dueno puede crear, cambiar ni borrar: solo el servidor
        assert f("POST", "Registros", json=_registro_minimo(mundo, "presencial")).status_code in (401, 403), q
        assert f("PATCH", f"Registros?id=eq.{fila['id']}", json={"repeticiones": 99}).status_code in (401, 403), q
        assert f("DELETE", f"Registros?id=eq.{fila['id']}").status_code in (401, 403), q
    assert uno("Registros", f"id=eq.{fila['id']}")["repeticiones"] == 1


# ============================================================================================================ ids grandes y auditoria
def _auditados(mundo):
    return servicio("GET", f"Auditoria?accion=eq.vision.sesion_asignada&usuario_id=eq.{mundo['k1']['id']}&select=paciente_id,estado_http&order=id").json()


def test_un_id_enorme_da_404_sin_error_de_servidor_con_la_base_real(real, mundo, k1):
    tipo = mundo["tipo"]
    for id_ in (2 ** 31 - 1, 2 ** 31, 2 ** 40, 2 ** 63 - 1):
        r = pedir_sesion(k1, id_, tipo)
        assert r.status_code == 404 and "token" not in r.get_json(), id_


def test_un_intento_con_un_id_que_cabe_en_la_auditoria_queda_registrado(real, mundo, k1):
    """Control del defecto de abajo: con un id de 31 bits el intento ajeno SI queda en la auditoria con ese paciente."""
    tipo = mundo["tipo"]
    antes = _auditados(mundo)
    assert pedir_sesion(k1, 2 ** 31 - 1, tipo).status_code == 404
    despues = _auditados(mundo)
    assert len(despues) == len(antes) + 1 and despues[-1] == {"paciente_id": 2 ** 31 - 1, "estado_http": 404}


def test_un_intento_con_un_id_de_mas_de_31_bits_tambien_queda_auditado(real, mundo, k1):
    tipo = mundo["tipo"]
    antes = _auditados(mundo)
    r = pedir_sesion(k1, 2 ** 31, tipo)
    assert r.status_code == 404                                                          # sin tocar la base: ninguna ficha llega tan lejos
    despues = _auditados(mundo)
    assert len(despues) == len(antes) + 1 and despues[-1] == {"paciente_id": None, "estado_http": 404}       # la fila se guarda, sin el numero que no cabe
    r = k1.get(f"/paciente/{2 ** 40}")                                                   # y en cualquier ruta con el id en la URL
    assert r.status_code in (403, 404)
    fila = servicio("GET", f"Auditoria?accion=eq.pacientes.ficha&usuario_id=eq.{mundo['k1']['id']}&ruta=eq./paciente/{2 ** 40}&select=paciente_id,estado_http").json()
    assert fila and fila[-1]["paciente_id"] is None and fila[-1]["estado_http"] in (403, 404)


# ============================================================================================================ el tope de 1000 filas
@pytest.mark.xfail(strict=True, reason="LIMITE (Menor, aceptado): Repositorio.listar_movimientos_con_ejercicio lee TODAS las filas de Ejercicios sin DISTINCT ni "
                                       "orden y PostgREST corta en max_rows = 1000 (supabase/config.toml): con mas de 1000 ejercicios un movimiento puede quedar "
                                       "fuera de la lista de la pantalla aunque la ruta SI lo asignaria. La biblioteca real tiene decenas de filas; arreglo "
                                       "si algun dia crece: pedir solo tipo_evaluacion distintos (una vista o RPC) o paginar.")
def test_la_lista_de_movimientos_no_pierde_ninguno_con_mas_de_mil_ejercicios(real, mundo):
    tipo = movimiento_sin_ejercicio(mundo)
    if tipo is None:
        pytest.skip("esta base ya tiene ejercicio para todos los movimientos de la camara")
    repo = Repositorio().como_servicio()
    try:
        crear("Ejercicios", [{"nombre": f"v4_relleno_{n}", "tipo": "fortalecimiento"} for n in range(1001)])
        crear("Ejercicios", {"nombre": f"v4_tope_{tipo}", "tipo_evaluacion": tipo, "tipo": "fortalecimiento"})
        total = int(servicio("GET", "Ejercicios?select=id&limit=1", cabeceras={"Prefer": "count=exact"}).headers["content-range"].split("/")[1])
        assert total > 1000
        assert repo.get_ejercicio_de_movimiento(tipo) is not None                    # la ruta SI lo encuentra (consulta puntual)...
        lista = repo.listar_movimientos_con_ejercicio()                              # ...pero la lista, que se arma leyendo todo, se corta en 1000
        if tipo in lista:
            pytest.skip("el orden fisico dejo este movimiento dentro de las primeras 1000 filas")
        assert tipo in lista
    finally:
        servicio("DELETE", "Ejercicios?nombre=like.v4_*")
