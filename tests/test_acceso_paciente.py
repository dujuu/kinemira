"""HU-12: acceso de la persona mayor (rol «Paciente») con su codigo personal."""

from datetime import datetime, timedelta, timezone

import pytest

from app import app as flask_app
from app.services import acceso_paciente as acceso
from tests.conftest import (CODIGO_PACIENTE, PACIENTE_USUARIO, dar_acceso_al_paciente, login,
                            texto)

SECRETO = "clave-de-prueba-no-usar-en-produccion-0123456789"


# ------------------------------------------------------------------ servicio puro
def test_el_codigo_tiene_10_caracteres_de_un_alfabeto_sin_letras_ambiguas():
    assert len(acceso.ALFABETO) == 31 and not set("ILO01") & set(acceso.ALFABETO)
    codigos = {acceso.generar_codigo() for _ in range(2000)}
    assert len(codigos) == 2000                                   # azar: no se repite
    assert all(len(c) == 10 and set(c) <= set(acceso.ALFABETO) for c in codigos)


def test_con_guion_separa_en_dos_grupos():
    assert acceso.con_guion("ABCDEFGHJK") == "ABCDE-FGHJK"


@pytest.mark.parametrize("escrito, esperado", [
    ("ABCDEFGHJK", "ABCDEFGHJK"), ("abcde-fghjk", "ABCDEFGHJK"), (" abcde fghjk ", "ABCDEFGHJK"),
    ("ABCDE-FGHJ", None), ("ABCDE-FGHJKM", None), ("ABCDE-FGHJ0", None), ("ABCDE-FGHIJ", None), ("", None), (None, None)])
def test_normalizar_acepta_mayusculas_minusculas_y_separadores_y_rechaza_el_resto(escrito, esperado):
    assert acceso.normalizar(escrito) == esperado


def test_la_huella_depende_del_codigo_y_del_secreto_y_no_revela_el_codigo():
    h = acceso.huella("ABCDEFGHJK", "secreto-1")
    assert len(h) == 64 and h == acceso.huella("ABCDEFGHJK", "secreto-1")
    assert h != acceso.huella("ABCDEFGHJM", "secreto-1") and h != acceso.huella("ABCDEFGHJK", "secreto-2")
    assert "ABCDEFGHJK" not in h


def test_estado_del_acceso():
    ahora = datetime.now(timezone.utc)
    activo = {"expira_en": (ahora + timedelta(days=1)).isoformat(), "revocado_en": None}
    assert acceso.estado(None, ahora) == "sin_acceso" and acceso.estado(activo, ahora) == "activo"
    assert acceso.estado({**activo, "expira_en": (ahora - timedelta(seconds=1)).isoformat()}, ahora) == "caducado"
    assert acceso.estado({**activo, "revocado_en": ahora.isoformat()}, ahora) == "revocado"
    assert acceso.VIGENCIA == timedelta(days=180)


# ----------------------------------------------------------------- ingreso con codigo
@pytest.fixture
def con_acceso(fake_db):
    dar_acceso_al_paciente(fake_db)
    return fake_db


@pytest.mark.parametrize("escrito", [CODIGO_PACIENTE, "abcde-fghjk", " ABCDE FGHJK "])
def test_el_codigo_correcto_inicia_sesion_y_lleva_a_su_pantalla(client, con_acceso, escrito):
    r = client.post("/ingreso", data={"codigo": escrito})
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi")
    t = texto(client.get("/mi"))
    assert "Hola, María" in t


def test_ingresar_registra_el_ultimo_uso(client, con_acceso):
    assert con_acceso.rows("AccesosPaciente")[0]["ultimo_uso"] is None
    client.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    assert con_acceso.rows("AccesosPaciente")[0]["ultimo_uso"]


def _caducado(fake):
    fake.rows("AccesosPaciente")[0]["expira_en"] = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()


def _revocado(fake):
    fake.rows("AccesosPaciente")[0]["revocado_en"] = datetime.now(timezone.utc).isoformat()


def _ficha_de_baja(fake):
    fake.rows("Pacientes")[0]["activo"] = False


def _cuenta_inactiva(fake):
    next(u for u in fake.rows("Usuarios") if u["id"] == PACIENTE_USUARIO)["activo"] = False


@pytest.mark.parametrize("motivo", [None, _caducado, _revocado, _ficha_de_baja, _cuenta_inactiva])
def test_todos_los_motivos_de_rechazo_dan_el_mismo_mensaje_sin_revelar_cual_fue(client, con_acceso, motivo):
    escrito = "ZZZZZ-ZZZZZ" if motivo is None else CODIGO_PACIENTE      # None: un codigo que no existe
    if motivo:
        motivo(con_acceso)
    r = client.post("/ingreso", data={"codigo": escrito})
    t = texto(r)
    assert r.status_code == 401 and "No reconocemos ese código" in t
    assert client.get("/mi").status_code in (302, 401)                   # no quedo ninguna sesion


@pytest.mark.parametrize("escrito", ["", "ABC", "ABCDE-FGHJ0", "<script>", "A" * 500])
def test_un_codigo_mal_escrito_no_falla_con_error_del_servidor(client, con_acceso, escrito):
    r = client.post("/ingreso", data={"codigo": escrito})
    assert r.status_code == 401 and "No reconocemos ese código" in texto(r)


def test_las_respuestas_de_ingreso_no_se_guardan_en_cache(client, con_acceso):
    assert "no-store" in client.post("/ingreso", data={"codigo": "ZZZZZ-ZZZZZ"}).headers["Cache-Control"]
    assert "no-store" in client.get(f"/ingreso/{CODIGO_PACIENTE}").headers["Cache-Control"]


def test_el_limite_de_intentos_bloquea_la_fuerza_bruta(con_limite, client, con_acceso):
    estados = [client.post("/ingreso", data={"codigo": "ZZZZZ-ZZZZZ"}).status_code for _ in range(12)]
    assert 429 in estados and estados[0] == 401
    ultimo = [e for e in con_acceso.rows("Auditoria") if e["accion"] == "ingreso.formulario"][-1]
    assert ultimo["resultado"] == "bloqueado"


# ----------------------------------------------------------------------- enlace
def test_abrir_el_enlace_saluda_pero_no_inicia_sesion_hasta_pulsar_el_boton(client, con_acceso):
    r = client.get(f"/ingreso/{CODIGO_PACIENTE}")
    t = texto(r)
    assert r.status_code == 200 and "Hola, María" in t and t.count("<button") == 1       # un solo boton
    assert client.get("/mi").status_code in (302, 401)                                  # abrirlo no entra
    r = client.post(f"/ingreso/{CODIGO_PACIENTE}")
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi")
    assert client.get("/mi").status_code == 200


def test_un_enlace_invalido_muestra_el_formulario_con_el_mismo_mensaje(client, con_acceso):
    r = client.get("/ingreso/ZZZZZZZZZZ")
    assert r.status_code == 401 and "No reconocemos ese código" in texto(r)


# ------------------------------------------------------- seguridad de la cuenta
def test_la_cuenta_de_la_persona_mayor_no_entra_por_usuario_y_contrasena(client, con_acceso):
    r = login(client, "paciente-1", "no-se-usa")
    assert r.status_code == 200 and "Usuario o contraseña incorrectos." in texto(r)


def test_en_la_base_solo_queda_la_huella_nunca_el_codigo(client, kine_a, fake_db):
    r = kine_a.post("/paciente/1/acceso")
    codigo = acceso.normalizar(r.get_data(as_text=True).split("data-secret>")[1].split("<")[0])
    assert codigo
    volcado = repr(fake_db.rows("AccesosPaciente")) + repr(fake_db.rows("Usuarios")) + repr(fake_db.rows("Auditoria"))
    assert codigo not in volcado and acceso.con_guion(codigo) not in volcado
    assert fake_db.rows("AccesosPaciente")[0]["huella"] == acceso.huella(codigo, flask_app.secret_key)


def test_un_cambio_de_ip_o_navegador_no_cierra_la_sesion_de_la_persona_mayor_pero_si_la_clinica(app, login_as):
    paciente, kine = login_as("paciente"), login_as("kinea")
    nuevo_navegador = {"User-Agent": "OtroNavegador/2.0"}
    assert paciente.get("/mi", headers=nuevo_navegador).status_code == 200
    assert kine.get("/pacientes", headers=nuevo_navegador).status_code in (302, 401)   # el modo estricto sigue para clinicos


def test_dar_de_baja_la_ficha_cierra_tambien_la_sesion_de_la_persona_mayor(login_as, kine_a, fake_db):
    paciente = login_as("paciente")
    assert paciente.get("/mi").status_code == 200
    kine_a.post("/paciente/1/eliminar")
    assert paciente.get("/mi").status_code in (302, 401)


def test_salir_cierra_la_sesion(login_as):
    c = login_as("paciente")
    r = c.post("/mi/salir")
    assert r.status_code == 302 and c.get("/mi").status_code in (302, 401)


def test_el_ingreso_queda_auditado_con_el_paciente(client, con_acceso):
    client.post("/ingreso", data={"codigo": "ZZZZZ-ZZZZZ"})
    client.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
    eventos = [e for e in con_acceso.rows("Auditoria") if e["accion"] == "ingreso.formulario"]
    assert [e["resultado"] for e in eventos] == ["denegado", "ok"]
    assert eventos[1]["paciente_id"] == 1 and eventos[1]["rol"] == "Paciente"
    assert "ABCDEFGHJK" not in repr(eventos) and "ZZZZZ" not in repr(eventos)       # el codigo nunca se registra


# ------------------------------------------------ alcance: solo sus propios datos
PERMITIDOS = ("mi.", "ingreso.", "auth.login", "auth.logout", "errores.", "static")


def _todas_las_rutas(metodo):
    from tests.test_rutas import reglas
    return [r for r in reglas(metodo) if not r.endpoint.startswith(PERMITIDOS) and r.endpoint != "static"]


@pytest.mark.parametrize("metodo", ["GET", "POST"])
def test_la_persona_mayor_no_alcanza_ninguna_ruta_que_no_sea_suya(app, login_as, metodo):
    """Barrido de TODAS las rutas del sistema con la sesion de una persona mayor: ninguna responde con exito."""
    from flask import url_for
    from tests.test_rutas import ejemplo
    c = login_as("paciente")
    alcanzadas = []
    for regla in _todas_las_rutas(metodo):
        with app.test_request_context():
            url = url_for(regla.endpoint, **ejemplo(regla))
        r = c.open(url, method=metodo, data={} if metodo == "POST" else None)
        if r.status_code < 300:
            alcanzadas.append((regla.endpoint, url, r.status_code))
        elif r.status_code in (301, 302, 303, 307):
            # Una redireccion solo es aceptable hacia el ingreso o su propio inicio, nunca hacia datos de otros.
            assert r.headers["Location"].split("?")[0].endswith(("/ingreso", "/login", "/mi")), (url, r.headers["Location"])
    assert not alcanzadas, alcanzadas


def test_las_pantallas_de_la_persona_mayor_no_llevan_ningun_id_de_paciente_en_la_direccion(app):
    from tests.test_rutas import reglas
    suyas = [r for r in reglas() if r.endpoint.startswith("mi.")]
    assert suyas and not [r for r in suyas if any("paciente" in a for a in r.arguments)]


def test_un_kinesiologo_ajeno_no_puede_generar_el_acceso_de_otro_paciente(login_as):
    assert login_as("kineb").post("/paciente/1/acceso").status_code == 403


def test_la_persona_mayor_no_puede_generar_ni_revocar_accesos(login_as, fake_db):
    c = login_as("paciente")
    antes = [dict(a) for a in fake_db.rows("AccesosPaciente")]
    assert c.post("/paciente/1/acceso").status_code == 302 and c.post("/paciente/1/acceso/revocar").status_code == 302   # sin sesion en la zona del personal: al login
    assert [dict(a) for a in fake_db.rows("AccesosPaciente")] == antes          # ni se generó uno nuevo ni se revocó el suyo


# --------------------------------------------------- el kinesiologo genera el acceso
def test_generar_el_acceso_crea_la_cuenta_y_muestra_el_codigo_y_el_enlace_una_sola_vez(kine_a, fake_db):
    r = kine_a.post("/paciente/1/acceso")
    t = texto(r)
    assert r.status_code == 200 and "no-store" in r.headers["Cache-Control"]
    assert "única vez que podrás verlo" in t and "/ingreso/" in t and "Vale 180 días" in t
    cuenta = [u for u in fake_db.rows("Usuarios") if u.get("fk_id_paciente") == 1]
    assert len(cuenta) == 1 and cuenta[0]["rol"] == "Paciente" and cuenta[0]["username"] == "paciente-1"
    (a,) = fake_db.rows("AccesosPaciente")
    assert a["fk_id_paciente"] == 1 and a["creado_por"] == 2 and a["revocado_en"] is None
    vigencia = datetime.fromisoformat(a["expira_en"]) - datetime.now(timezone.utc)
    assert timedelta(days=179) < vigencia <= timedelta(days=180)
    assert "ABCDE" not in texto(kine_a.get("/paciente/1?pestana=programa"))           # recargar no lo vuelve a mostrar


def test_el_codigo_generado_sirve_para_entrar(kine_a, client, fake_db):
    codigo = kine_a.post("/paciente/1/acceso").get_data(as_text=True).split("data-secret>")[1].split("<")[0]
    r = client.post("/ingreso", data={"codigo": codigo})
    assert r.status_code == 302 and client.get("/mi").status_code == 200


def test_generar_otro_codigo_deja_sin_efecto_el_anterior_y_no_duplica_la_cuenta(kine_a, client, fake_db):
    primero = kine_a.post("/paciente/1/acceso").get_data(as_text=True).split("data-secret>")[1].split("<")[0]
    segundo = kine_a.post("/paciente/1/acceso").get_data(as_text=True).split("data-secret>")[1].split("<")[0]
    assert primero != segundo and len([u for u in fake_db.rows("Usuarios") if u.get("fk_id_paciente") == 1]) == 1
    assert [a["revocado_en"] is not None for a in fake_db.rows("AccesosPaciente")] == [True, False]
    assert client.post("/ingreso", data={"codigo": primero}).status_code == 401
    assert client.post("/ingreso", data={"codigo": segundo}).status_code == 302


def test_revocar_el_acceso_lo_deja_sin_efecto(kine_a, client, fake_db):
    codigo = kine_a.post("/paciente/1/acceso").get_data(as_text=True).split("data-secret>")[1].split("<")[0]
    r = kine_a.post("/paciente/1/acceso/revocar")
    assert r.status_code == 302 and client.post("/ingreso", data={"codigo": codigo}).status_code == 401
    assert "se dejó sin efecto" in texto(kine_a.get("/paciente/1?pestana=programa"))


def test_la_ficha_cuenta_si_la_persona_ya_entro(kine_a, client, fake_db):
    assert "aún no tiene acceso" in texto(kine_a.get("/paciente/1?pestana=programa"))
    codigo = kine_a.post("/paciente/1/acceso").get_data(as_text=True).split("data-secret>")[1].split("<")[0]
    assert "Aún no ha entrado" in texto(kine_a.get("/paciente/1?pestana=programa"))
    client.post("/ingreso", data={"codigo": codigo})
    assert "Último ingreso" in texto(kine_a.get("/paciente/1?pestana=programa"))


def test_el_administrador_no_ve_ni_gestiona_las_cuentas_de_las_personas_mayores(login_as, fake_db):
    dar_acceso_al_paciente(fake_db)
    admin = login_as("admin")
    assert "paciente-1" not in texto(admin.get("/usuarios")) and "María González" not in texto(admin.get("/usuarios"))
    for ruta in (f"/usuarios/{PACIENTE_USUARIO}/editar", f"/usuarios/{PACIENTE_USUARIO}/desactivar"):
        r = admin.post(ruta, data={}) if "desactivar" in ruta else admin.get(ruta)
        assert r.status_code in (302, 404), ruta
    assert next(u for u in fake_db.rows("Usuarios") if u["id"] == PACIENTE_USUARIO)["activo"] is True


def test_otro_kinesiologo_no_ve_el_estado_del_acceso_de_un_paciente_ajeno(login_as, fake_db):
    assert login_as("kineb").get("/paciente/1?pestana=programa").status_code == 403


def test_el_enlace_de_acceso_usa_la_direccion_publica_configurada_y_no_la_cabecera_host(kine_a, monkeypatch):
    from app import settings
    monkeypatch.setattr(settings.get_settings(), "url_publica", "https://kinemira.example.cl/")
    t = kine_a.post("/paciente/1/acceso").get_data(as_text=True)
    assert "https://kinemira.example.cl/ingreso/" in t and "localhost" not in t
    monkeypatch.setattr(settings.get_settings(), "url_publica", "")                  # sin configurar: la de la peticion (desarrollo)
    assert "http://localhost/ingreso/" in kine_a.post("/paciente/1/acceso").get_data(as_text=True)
