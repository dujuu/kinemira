"""HU-30: la aplicacion REAL (repositorio de verdad, sin falsos) funciona con las politicas de fila.

Cada peticion consulta con la identidad de quien la hace; si alguna ruta pidiera algo que su rol no puede, la base lo negaria
y aqui aparecerian un error 500 o un registro de error. Recorre lo que hace cada rol con datos reales en Postgres.

Requiere `supabase start` y SUPABASE_TEST_SERVICE_KEY, SUPABASE_TEST_ANON_KEY y SUPABASE_TEST_JWT_SECRET (el CI las entrega).
"""

import logging
import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from pydantic import SecretStr

from app import app as flask_app
from app.auth import hash_password
from app.extensions import limiter
from app.repositories import set_repo
from app.services import acceso_paciente
from app.utils import formato

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SERVICIO = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
ANON = os.environ.get("SUPABASE_TEST_ANON_KEY")
SECRETO = os.environ.get("SUPABASE_TEST_JWT_SECRET")


def _disponible():
    if not (SERVICIO and ANON and SECRETO):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": SERVICIO}, timeout=2)
    except httpx.HTTPError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local no disponible")

CLAVE = "ClaveDePrueba99"
PACIENTE = {"nombrePaciente": "Paciente APP HU30", "fechaNacimiento": "1950-01-01", "genero": "femenino", "fkIdLimitacion": "1"}
SESION = {"fecha": "2026-09-30", "objetivo": "Marcha", "evaluacion": "No logrado", "comentarios": ""}
RUTINA = {"tituloRutina": "Rutina APP HU30", "objetivoRutina": "salud", "tiempoRutina": "30", "notasRutina": ""}
EJERCICIO = {"nombre": "Ejercicio APP HU30", "tipo": "flexibilidad", "descripcion": "Camine con cuidado."}


def servicio(metodo, ruta, **kw):
    cab = {"apikey": SERVICIO, "Authorization": f"Bearer {SERVICIO}", "Content-Type": "application/json", "Prefer": "return=representation"}
    return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=cab, timeout=10, **kw)


def uno(tabla, filtro):
    filas = servicio("GET", f"{tabla}?{filtro}").json()
    return filas[0] if filas else None


def _limpiar():
    servicio("DELETE", "Pacientes?nombre_completo=like.*APP HU30*")
    servicio("DELETE", "Capsulas?nombre=like.*APP HU30*")
    servicio("DELETE", "Ejercicios?nombre=like.*APP HU30*")
    servicio("DELETE", "Usuarios?username=like.app_hu30_*")
    servicio("DELETE", "Usuarios?username=like.nuevo.hu30*")


@pytest.fixture
def real(monkeypatch):
    """La aplicacion con su repositorio de verdad, apuntando a la base local."""
    import app as paquete
    from app.settings import get_settings
    from supabase import create_client

    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "supabase_url", URL)
    monkeypatch.setattr(ajustes, "supabase_anon_key", SecretStr(ANON))
    monkeypatch.setattr(ajustes, "supabase_jwt_secret", SecretStr(SECRETO))
    monkeypatch.setattr(paquete, "supabase", create_client(URL, SERVICIO))
    set_repo(None)
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    limiter.enabled = False
    _limpiar()
    yield flask_app
    _limpiar()


@pytest.fixture
def cuentas(real):
    clave = hash_password(CLAVE)
    for nombre, rol in (("admin", "Administrador"), ("kine", "Kinesiologo"), ("otro", "Kinesiologo")):
        servicio("POST", "Usuarios", json={"username": f"app_hu30_{nombre}", "password": clave, "rol": rol,
                                           "nombre_completo": f"{nombre} APP HU30"})
    return {n: uno("Usuarios", f"username=eq.app_hu30_{n}") for n in ("admin", "kine", "otro")}


def entrar(usuario):
    cliente = flask_app.test_client()
    r = cliente.post("/login", data={"nombreUsuario": f"app_hu30_{usuario}", "password": CLAVE})
    assert r.status_code == 302, r.data.decode()[:400]
    return cliente


@pytest.fixture(autouse=True)
def sin_errores(caplog):
    """Un error registrado (fallo de la base, permiso negado) es una falla aunque la ruta lo disimule con un aviso."""
    with caplog.at_level(logging.WARNING):
        yield
    errores = [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
    assert errores == []


def test_el_kinesiologo_lleva_a_un_paciente_de_principio_a_fin(cuentas):
    kine = entrar("kine")
    r = kine.post("/pacientes/nuevo", data=PACIENTE)
    assert r.status_code == 302, r.data.decode()[:400]
    paciente = uno("Pacientes", "nombre_completo=eq.Paciente APP HU30")
    pid = paciente["id_paciente"]
    assert paciente["fk_id_kinesiologo"] == cuentas["kine"]["id"]

    for ruta in ("/kinesiologo_main", "/pacientes", f"/paciente/{pid}", f"/paciente/{pid}/editar", f"/info_paciente/{pid}",
                 f"/listar_sesiones/{pid}", "/capsulas", "/capsulas/nueva", "/perfil", "/video_template"):
        assert kine.get(ruta).status_code in (200, 302), ruta

    assert kine.post(f"/paciente/{pid}/editar", data={**PACIENTE, "nombrePaciente": "Paciente APP HU30 editado"}).status_code == 302
    assert uno("Pacientes", f"id_paciente=eq.{pid}")["nombre_completo"] == "Paciente APP HU30 editado"

    # sesion
    assert kine.post(f"/paciente/{pid}/sesiones", data=SESION).status_code == 302
    sesion = uno("Sesiones", f"fk_id_paciente=eq.{pid}")
    assert kine.get(f"/sesion/{sesion['id']}/editar").status_code == 200
    assert kine.post(f"/sesion/{sesion['id']}/editar", data={**SESION, "objetivo": "Otro"}).status_code == 302
    assert uno("Sesiones", f"id=eq.{sesion['id']}")["objetivo"] == "Otro"
    assert kine.post(f"/sesion/{sesion['id']}/eliminar").status_code == 302
    assert uno("Sesiones", f"id=eq.{sesion['id']}") is None

    # rutina con ejercicios de la biblioteca
    assert kine.post(f"/paciente/{pid}/rutinas", data=RUTINA).status_code == 302
    rutina = uno("Rutinas", f"fk_id_paciente=eq.{pid}")
    rid = rutina["id"]
    ejercicios = servicio("GET", "Ejercicios?select=id&limit=2").json()
    for e in ejercicios:
        assert kine.post(f"/rutina/{rid}/ejercicios", data={"fkIdEjercicio": str(e["id"])}).status_code == 302
    items = servicio("GET", f"RutinaEjercicios?fk_id_rutina=eq.{rid}&order=orden").json()
    assert len(items) == 2
    assert kine.get(f"/seleccionar_ejercicio/{rid}").status_code == 200
    assert kine.get(f"/rutina/{rid}/editar").status_code == 200
    assert kine.post(f"/rutina/{rid}/ejercicios/{items[1]['id']}/mover", data={"direccion": "arriba"}).status_code == 302
    assert kine.get(f"/rutina/{rid}/ejercicios/{items[0]['id']}/evaluar").status_code in (200, 302, 404)
    assert kine.post(f"/rutina/{rid}/ejercicios/{items[0]['id']}/quitar").status_code == 302
    assert kine.post(f"/rutina/{rid}/editar", data={**RUTINA, "tituloRutina": "Rutina APP HU30 b"}).status_code == 302
    assert kine.post(f"/rutina/{rid}/eliminar").status_code == 302
    assert uno("Rutinas", f"id=eq.{rid}") is None

    # capsula propia, asignacion y acceso de la persona mayor
    capsula = servicio("POST", "Capsulas", json={"fk_id_usuario": cuentas["kine"]["id"], "nombre": "Capsula APP HU30", "objetivo": "salud"}).json()[0]
    servicio("POST", "CapsulaEjercicios", json={"fk_id_capsula": capsula["id"], "fk_id_ejercicio": ejercicios[0]["id"], "orden": 10,
                                                "series": 1, "cantidad": 5})
    assert kine.get(f"/capsulas/{capsula['id']}/editar").status_code == 200
    assert kine.post(f"/capsulas/{capsula['id']}/duplicar").status_code == 302
    hoy = formato.hoy()
    asignar = {"fkIdCapsula": str(capsula["id"]), "fechaInicio": hoy.isoformat(),
               "fechaTermino": (hoy + timedelta(days=30)).isoformat(), "frecuenciaSemanal": "3"}
    assert kine.post(f"/paciente/{pid}/programa", data=asignar).status_code == 302
    asignacion = uno("AsignacionesCapsula", f"fk_id_paciente=eq.{pid}")
    assert asignacion and kine.get(f"/paciente/{pid}/supervisada").status_code == 200

    r = kine.post(f"/paciente/{pid}/acceso")
    assert r.status_code in (200, 302)
    assert uno("Usuarios", f"fk_id_paciente=eq.{pid}")["rol"] == "Paciente"
    assert uno("AccesosPaciente", f"fk_id_paciente=eq.{pid}") is not None

    assert kine.post(f"/paciente/{pid}/programa/{asignacion['id']}/finalizar").status_code == 302
    assert kine.post(f"/paciente/{pid}/acceso/revocar").status_code in (200, 302)
    assert kine.post(f"/paciente/{pid}/eliminar").status_code == 302
    assert uno("Pacientes", f"id_paciente=eq.{pid}")["activo"] is False        # borrado logico


def test_la_persona_mayor_entra_con_su_codigo_y_solo_alcanza_lo_suyo(cuentas):
    kine = entrar("kine")
    kine.post("/pacientes/nuevo", data=PACIENTE)
    pid = uno("Pacientes", "nombre_completo=eq.Paciente APP HU30")["id_paciente"]
    r = kine.post(f"/paciente/{pid}/acceso")
    codigo = acceso_paciente.normalizar(__import__("re").search(r"\b([A-Z2-9]{5}[- ]?[A-Z2-9]{5})\b", r.data.decode()).group(1))
    assert codigo

    mayor = flask_app.test_client()
    assert mayor.post(f"/ingreso/{codigo}").status_code == 302
    assert mayor.get("/mi").status_code == 200
    assert mayor.get("/mi/sesion").status_code in (200, 302)
    for prohibida in ("/pacientes", f"/paciente/{pid}", "/capsulas", "/usuarios", "/auditoria", "/perfil"):
        assert mayor.get(prohibida).status_code in (302, 403), prohibida


def test_un_kinesiologo_no_alcanza_a_los_pacientes_de_otro(cuentas):
    kine = entrar("kine")
    kine.post("/pacientes/nuevo", data=PACIENTE)
    pid = uno("Pacientes", "nombre_completo=eq.Paciente APP HU30")["id_paciente"]
    otro = entrar("otro")
    for ruta in (f"/paciente/{pid}", f"/paciente/{pid}/editar", f"/listar_sesiones/{pid}", f"/info_paciente/{pid}"):
        assert otro.get(ruta).status_code == 403, ruta
    assert otro.post(f"/paciente/{pid}/sesiones", data=SESION).status_code == 403
    assert servicio("GET", f"Sesiones?fk_id_paciente=eq.{pid}").json() == []


def test_el_administrador_gestiona_cuentas_biblioteca_y_auditoria(cuentas):
    admin = entrar("admin")
    for ruta in ("/administrador_main", "/usuarios", "/usuarios/nuevo", "/listar_ejercicios", "/auditoria", "/perfil"):
        assert admin.get(ruta).status_code == 200, ruta
    assert admin.get("/capsulas").status_code == 403                                  # las capsulas son del kinesiologo

    r = admin.post("/usuarios/nuevo", data={"nombre_completo": "Nuevo HU30", "username": "nuevo.hu30", "rol": "Kinesiologo"})
    assert r.status_code == 200 and "Contraseña temporal" in r.data.decode()
    creado = uno("Usuarios", "username=eq.nuevo.hu30")
    assert creado and creado["debe_cambiar_password"] is True
    uid = creado["id"]
    assert admin.get(f"/usuarios/{uid}/editar").status_code == 200
    assert admin.post(f"/usuarios/{uid}/editar", data={"nombre_completo": "Nuevo HU30 editado", "rol": "Kinesiologo"}).status_code == 302
    assert admin.post(f"/usuarios/{uid}/desactivar").status_code == 302
    assert uno("Usuarios", f"id=eq.{uid}")["activo"] is False
    assert admin.post(f"/usuarios/{uid}/reactivar").status_code == 302
    assert admin.post(f"/usuarios/{uid}/restablecer").status_code in (200, 302)

    assert admin.post("/listar_ejercicios", data=EJERCICIO).status_code in (200, 302)
    ejercicio = uno("Ejercicios", "nombre=eq.Ejercicio APP HU30")
    assert ejercicio
    assert admin.get(f"/editar_ejercicio/{ejercicio['id']}").status_code == 200
    assert admin.post(f"/editar_ejercicio/{ejercicio['id']}", data={**EJERCICIO, "descripcion": "otra"}).status_code == 302
    assert admin.post(f"/eliminar_ejercicio/{ejercicio['id']}").status_code == 302


def test_cada_cual_cambia_su_perfil_y_su_contrasena(cuentas):
    kine = entrar("kine")
    assert kine.post("/perfil", data={"nombre_completo": "Kine Renombrado APP HU30"}).status_code == 302
    assert uno("Usuarios", f"id=eq.{cuentas['kine']['id']}")["nombre_completo"] == "Kine Renombrado APP HU30"
    nueva = "OtraClave12345"
    r = kine.post("/perfil/contrasena", data={"password_actual": CLAVE, "password_nueva": nueva, "password_repite": nueva})
    assert r.status_code == 302
    assert entrar_con("kine", nueva).status_code == 302
    assert entrar_con("kine", CLAVE).status_code == 200                               # la vieja ya no sirve


def entrar_con(usuario, clave):
    return flask_app.test_client().post("/login", data={"nombreUsuario": f"app_hu30_{usuario}", "password": clave})


def test_la_consulta_de_cada_peticion_lleva_la_identidad_y_sin_identidad_no_hay_acceso(cuentas):
    from flask_login import login_user
    from postgrest.exceptions import APIError

    from app.models import usuario_desde_fila
    from app.repositories import get_repo

    pid = servicio("POST", "Pacientes", json={"fk_id_kinesiologo": cuentas["kine"]["id"], "fk_id_limitacion": 1,
                                              "nombre_completo": "Paciente APP HU30 identidad"}).json()[0]["id_paciente"]
    with flask_app.test_request_context():
        login_user(usuario_desde_fila(cuentas["otro"]))
        assert get_repo().get_paciente(pid) is None                      # la base lo oculta al otro kinesiologo
        assert get_repo().como_servicio().get_paciente(pid) is not None  # el servidor, a proposito, si lo ve
    with flask_app.test_request_context():
        login_user(usuario_desde_fila(cuentas["kine"]))
        assert get_repo().get_paciente(pid)["id_paciente"] == pid
    with flask_app.test_request_context():                               # sin sesion: como anon, sin ningun permiso
        with pytest.raises(APIError):
            get_repo().listar_ejercicios(None, None)


def test_evolucion_observaciones_y_ajuste_del_plan_con_la_app_real(cuentas):
    kine = entrar("kine")
    kine.post("/pacientes/nuevo", data=PACIENTE)
    pid = uno("Pacientes", "nombre_completo=eq.Paciente APP HU30")["id_paciente"]
    ej = servicio("GET", "Ejercicios?select=id&limit=1").json()[0]["id"]
    capsula = servicio("POST", "Capsulas", json={"fk_id_usuario": cuentas["kine"]["id"], "nombre": "Capsula APP HU30", "objetivo": "salud"}).json()[0]
    servicio("POST", "CapsulaEjercicios", json={"fk_id_capsula": capsula["id"], "fk_id_ejercicio": ej, "orden": 10, "series": 1, "cantidad": 5})
    hoy = formato.hoy()
    assert kine.post(f"/paciente/{pid}/programa", data={"fkIdCapsula": str(capsula["id"]), "fechaInicio": (hoy - timedelta(days=3)).isoformat(),
                                                       "fechaTermino": (hoy + timedelta(days=30)).isoformat(), "frecuenciaSemanal": "3"}).status_code == 302
    for dias, reps in ((3, 6), (2, 6), (1, 11)):                  # tres sesiones medidas: ya hay tendencia
        fin = (datetime.now(timezone.utc) - timedelta(days=dias, hours=1)).isoformat()
        servicio("POST", "Registros", json={"fk_id_paciente": pid, "fk_id_ejercicio": ej, "fk_id_capsula": capsula["id"], "medicion": "camara",
                                            "modo": "autoguiado", "repeticiones": reps, "finalizado_en": fin, "iniciado_en": fin})

    t = kine.get(f"/paciente/{pid}?pestana=evolucion").data.decode()
    assert "Mejoró respecto de las sesiones anteriores" in t and "Capsula APP HU30" in t
    assert "Adherencia al plan" in t and "Al día" in kine.get("/pacientes").data.decode()          # HU-24 bajo las politicas
    informe = kine.get(f"/paciente/{pid}/reporte.pdf")                                                # HU-26 bajo las politicas
    assert informe.status_code == 200 and informe.data.startswith(b"%PDF")

    assert kine.post(f"/paciente/{pid}/observaciones", data={"texto": "Más firme al pararse"}).status_code == 302
    assert "Más firme al pararse" in kine.get(f"/paciente/{pid}?pestana=evolucion").data.decode()
    assert uno("Observaciones", f"fk_id_paciente=eq.{pid}")["fecha"] == hoy.isoformat()

    r = kine.post(f"/paciente/{pid}/programa/ajustar")
    assert r.status_code == 302 and r.headers["Location"].endswith("/editar")
    filas = servicio("GET", f"AsignacionesCapsula?fk_id_paciente=eq.{pid}&order=fecha_inicio").json()
    assert len(filas) == 2 and filas[0]["fecha_termino"] == hoy.isoformat() and filas[1]["fecha_inicio"] == (hoy + timedelta(days=1)).isoformat()
    assert kine.get(r.headers["Location"]).status_code == 200                          # la copia se puede editar
    assert len(servicio("GET", f"Registros?fk_id_paciente=eq.{pid}&fk_id_capsula=eq.{capsula['id']}").json()) == 3

    otro = entrar("otro")
    assert otro.get(f"/paciente/{pid}?pestana=evolucion").status_code == 403
    assert otro.post(f"/paciente/{pid}/observaciones", data={"texto": "x"}).status_code == 403
    assert otro.get(f"/paciente/{pid}/reporte.pdf").status_code == 403
    assert entrar("admin").get(f"/paciente/{pid}/reporte.pdf").status_code == 403


def test_el_administrador_define_una_incompatibilidad_y_el_kinesiologo_recibe_el_aviso_sin_bloqueo(cuentas):
    admin, kine = entrar("admin"), entrar("kine")
    silla = uno("Limitaciones", "nombre=eq.Silla de ruedas")["id"]
    kine.post("/pacientes/nuevo", data={**PACIENTE, "fkIdLimitacion": str(silla)})
    pid = uno("Pacientes", "nombre_completo=eq.Paciente APP HU30")["id_paciente"]
    kine.post(f"/paciente/{pid}/rutinas", data=RUTINA)
    rid = uno("Rutinas", f"fk_id_paciente=eq.{pid}")["id"]
    ej = servicio("GET", "Ejercicios?select=id&limit=1").json()[0]["id"]
    try:
        assert admin.post(f"/editar_ejercicio/{ej}/incompatibilidades", data={f"lim_{silla}": "1", f"motivo_{silla}": "pide ponerse de pie"}).status_code == 302
        r = kine.post(f"/rutina/{rid}/ejercicios", data={"fkIdEjercicio": str(ej)}, follow_redirects=True)
        t = r.data.decode()
        assert "Atención" in t and "pide ponerse de pie" in t and "la decisión es tuya" in t
        assert len(servicio("GET", f"RutinaEjercicios?fk_id_rutina=eq.{rid}").json()) == 1       # se guardo igual
        assert kine.post(f"/editar_ejercicio/{ej}/incompatibilidades", data={f"lim_{silla}": "1"}).status_code == 403
    finally:
        servicio("DELETE", f"EjercicioIncompatibilidades?fk_id_ejercicio=eq.{ej}")
