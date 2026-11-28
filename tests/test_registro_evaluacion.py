"""HU-04: el resultado de una sesión de cámara se guarda en ``Registros``."""

import cv2 as cv
import numpy as np
import pytest

from app import app as flask_app
from app import socket_events
from app.extensions import socketio
from app.repositories import get_repo
from app.services import evaluacion, registros
from app.services.resumen_sesion import ResumenSesion
from tests.conftest import KINE_A


def cuadro(**cambios):
    info = {"detectado": True, "count": 0}
    info.update(cambios)
    return info


# ------------------------------------------------------------ ResumenSesion
def test_las_alertas_se_cuentan_como_episodios_y_no_como_cuadros():
    r = ResumenSesion("squat")
    for brusco in (False, True, True, True, False, True):
        r.registrar(cuadro(movimiento_brusco=brusco))
    assert r.movimientos_bruscos == 2


def test_repeticiones_incompletas_y_rango_medio():
    r = ResumenSesion("squat")
    r.registrar(cuadro(count=1, rango_movimiento=80.0))
    r.registrar(cuadro(count=1, rango_movimiento=80.0))      # misma repetición: no se repite
    r.registrar(cuadro(count=2, rango_movimiento=40.0, repeticion_incompleta=True))
    assert (r.repeticiones, r.repeticiones_incompletas, r.rango_medio) == (2, 1, 60.0)


def test_asimetria_maxima_y_errores_de_forma():
    r = ResumenSesion("pushup")
    r.registrar(cuadro(asimetria_codo=10, alerta_asimetria=True,
                       errores_forma=[{"nombre": "cadera", "alerta": True}]))
    r.registrar(cuadro(asimetria_codo=25, alerta_asimetria=True,
                       errores_forma=[{"nombre": "cadera", "alerta": True}]))
    assert (r.asimetria_maxima, r.alertas_asimetria, r.errores_forma) == (25, 1, {"cadera": 1})


def test_sin_persona_a_la_vista_no_hay_actividad():
    r = ResumenSesion("squat")
    r.registrar({"detectado": False, "count": 0})
    assert not r.tiene_actividad and r.rango_medio is None and r.duracion_segundos >= 0


def test_la_pausa_no_cuenta_como_tiempo_de_ejercicio():
    from datetime import datetime, timedelta, timezone

    cero = datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc)
    marcas = iter([0, 0, 1, 2, 62, 63])                       # inicio; cuadros a 0, 1 y 2 s; 60 s de pausa; cuadros a 62 y 63 s
    r = ResumenSesion("squat", ahora=lambda: cero + timedelta(seconds=next(marcas)))
    for _ in range(5):
        r.registrar(cuadro())
    # 0 + 1 + 1 + (60 s de pausa -> tope de 2 s) + 1 = 5 s, no 63
    assert r.duracion_segundos == 5.0


# ------------------------------------------------------- servicio y repositorio
CONTEXTO = {"paciente": 1, "rutina": 1, "ejercicio": 9, "sesion_camara": "11111111-1111-4111-8111-111111111111"}


def resumen_con_actividad():
    r = ResumenSesion("squat")
    r.registrar(cuadro(count=1, rango_movimiento=70.0))
    return r


def test_motivo_invalido_se_rechaza():
    with pytest.raises(ValueError):
        registros.construir_registro(CONTEXTO, resumen_con_actividad(), "otro")


def test_guardar_es_idempotente_por_sesion_camara(app, fake_db):
    repo = get_repo()
    fila, creado = registros.guardar(repo, CONTEXTO, resumen_con_actividad(), "finalizada")
    otra, creado2 = registros.guardar(repo, CONTEXTO, resumen_con_actividad(), "desconexion")
    assert creado and not creado2 and otra["id"] == fila["id"]
    assert len(fake_db.rows("Registros")) == 1 and fila["motivo_fin"] == "finalizada"


def test_sin_actividad_no_se_guarda(app, fake_db):
    assert registros.guardar(get_repo(), CONTEXTO, ResumenSesion("squat"), "finalizada") == (None, False)
    assert fake_db.rows("Registros") == []


# -------------------------------------------------------------------- canal
class _SesionConPersona:
    incluir_landmarks = True

    def __init__(self, tipo, usar_filtro=True, incluir_landmarks=True):
        self.tipo = tipo
        self.n = 0

    def procesar(self, frame):
        self.n += 1
        return frame, {"detectado": True, "count": self.n}

    def cerrar(self):
        pass


class _SesionSinPersona(_SesionConPersona):
    def procesar(self, frame):
        return frame, {"detectado": False, "count": 0}


JPEG = cv.imencode(".jpg", np.zeros((48, 64, 3), np.uint8))[1].tobytes()


def _limpiar():
    for d in (socket_events._sesiones, socket_events._contextos, socket_events._resumenes):
        d.clear()


@pytest.fixture
def sesion(app, login_as, monkeypatch):
    _limpiar()

    def abrir(clase=_SesionConPersona, con_token=True, frames=3):
        monkeypatch.setattr(socket_events, "EjercicioSession", clase)
        c = socketio.test_client(flask_app, flask_test_client=login_as("kinea"))
        c.get_received()
        payload = {"tipo_ejercicio": "squat"}
        if con_token:
            payload = {"token": evaluacion.emitir(flask_app.secret_key, usuario=KINE_A, paciente=1,
                                                  rutina=1, item=1, ejercicio=9, tipo="squat")}
        c.emit("iniciar_sesion", payload)
        for _ in range(frames):
            c.emit("frame", JPEG)
        c.get_received()
        return c
    yield abrir
    _limpiar()


def test_finalizar_guarda_y_responde_por_acuse(sesion, fake_db):
    c = sesion()
    acuse = c.emit("finalizar_sesion", callback=True)
    assert acuse["guardado"] and acuse["repeticiones"] == 3 and "guardado" in acuse["mensaje"]
    (fila,) = fake_db.rows("Registros")
    assert fila["fk_id_paciente"] == 1 and fila["fk_id_rutina"] == 1 and fila["motivo_fin"] == "finalizada"


def test_finalizar_y_desconectar_dejan_un_solo_registro(sesion, fake_db):
    c = sesion()
    c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert len(fake_db.rows("Registros")) == 1


def test_cerrar_la_pestana_a_mitad_guarda_lo_realizado(sesion, fake_db):
    c = sesion()
    c.disconnect()
    (fila,) = fake_db.rows("Registros")
    assert fila["motivo_fin"] == "desconexion" and fila["repeticiones"] == 3


def test_sin_actividad_no_guarda_nada(sesion, fake_db):
    c = sesion(_SesionSinPersona)
    acuse = c.emit("finalizar_sesion", callback=True)
    assert not acuse["guardado"] and "Sin actividad" in acuse["mensaje"]
    c.disconnect()
    assert fake_db.rows("Registros") == []


def test_el_modo_libre_no_guarda(sesion, fake_db):
    c = sesion(con_token=False)
    acuse = c.emit("finalizar_sesion", callback=True)
    c.disconnect()
    assert acuse["guardado"] is False and fake_db.rows("Registros") == []


def test_si_la_base_falla_se_reintenta_al_desconectar(sesion, fake_db, monkeypatch):
    c = sesion()
    repo = get_repo()
    original = repo.guardar_registro_de_camara
    monkeypatch.setattr(repo, "guardar_registro_de_camara", lambda d: (_ for _ in ()).throw(RuntimeError("caída")))
    assert c.emit("finalizar_sesion", callback=True)["guardado"] is False
    monkeypatch.setattr(repo, "guardar_registro_de_camara", original)
    c.disconnect()
    assert len(fake_db.rows("Registros")) == 1


def test_guardar_queda_auditado(sesion, fake_db):
    sesion().emit("finalizar_sesion", callback=True)
    (evento,) = [e for e in fake_db.rows("Auditoria") if e["accion"] == "evaluacion.guardada"]
    assert evento["paciente_id"] == 1 and evento["username"] == "kinea" and evento["metodo"] == "WS"


def test_reiniciar_la_sesion_guarda_la_anterior(sesion, fake_db):
    c = sesion()
    c.emit("iniciar_sesion", {"tipo_ejercicio": "squat"})
    assert len(fake_db.rows("Registros")) == 1
