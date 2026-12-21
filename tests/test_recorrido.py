"""HU-13 / HU-14 / HU-15: plan del recorrido, tokens por serie, registro de las series sin camara y pantallas de la persona mayor."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from app import app as flask_app
from app.services import evaluacion, recorrido, sesion_capsula
from app.utils import formato
from tests.conftest import KINE_A, PACIENTE_USUARIO, datos_de_pagina, texto

BASE = {"fk_id_usuario": 1, "equipamiento": "", "grupo_muscular": "", "link_video": "", "por_lado": False,
        "usa_tobillera": False, "cantidad_base": 10, "descanso_base_seg": 0, "tipo": "equilibrio", "descripcion": "Paso uno.\nPaso dos."}
SENTARSE = {**BASE, "id": 21, "nombre": "Sentarse y pararse", "unidad_dosis": "repeticiones", "tipo_evaluacion": "sit_to_stand"}
UNA_PIERNA = {**BASE, "id": 22, "nombre": "Pararse sobre una pierna", "unidad_dosis": "segundos", "por_lado": True, "tipo_evaluacion": None}
HACIA_ATRAS = {**BASE, "id": 23, "nombre": "Caminar hacia atrás", "unidad_dosis": "pasos", "tipo_evaluacion": None}
CATALOGO = {e["id"]: e for e in (SENTARSE, UNA_PIERNA, HACIA_ATRAS)}


def item(id_, ejercicio, series=1, cantidad=10, descanso=0, **extra):
    return {"id": id_, "fk_id_ejercicio": ejercicio, "series": series, "cantidad": cantidad, "descanso_seg": descanso,
            "nivel": None, "apoyo": None, "tobillera_kg": None, **extra}


# ------------------------------------------------------------------ reglas puras
@pytest.mark.parametrize("ejercicio, esperado", [
    (SENTARSE, "camara"), (UNA_PIERNA, "tiempo"), (HACIA_ATRAS, "declarado"),
    ({**SENTARSE, "unidad_dosis": "pasos"}, "declarado"),                      # con movimiento del motor pero no en repeticiones
    ({**UNA_PIERNA, "unidad_dosis": "minutos"}, "tiempo")])
def test_el_tipo_de_paso_sale_de_lo_que_el_motor_sabe_contar_y_de_la_unidad(ejercicio, esperado):
    assert recorrido.tipo_de_paso(ejercicio) == esperado


def test_armar_describe_cada_paso_en_lenguaje_corriente():
    pasos = recorrido.armar([item(1, 21, series=2, cantidad=5, descanso=30, nivel="B", apoyo="una_mano"),
                             item(2, 22, series=1, cantidad=10), item(3, 23, tobillera_kg=None), item(4, 999)], CATALOGO, {})
    assert [p["nombre"] for p in pasos] == ["Sentarse y pararse", "Pararse sobre una pierna", "Caminar hacia atrás"]   # el eliminado se omite
    a, b, c = pasos
    assert (a["tipo"], a["medicion"], a["objetivo_camara"], a["dosis_texto"], a["apoyo_texto"]) == \
        ("camara", "camara", 5, "5 veces · 2 series", "Con una mano")
    assert (b["tipo"], b["lados"], b["dosis_texto"], b["objetivo_camara"]) == ("tiempo", 2, "10 segundos de cada lado", None)
    assert (c["medicion"], c["dosis_texto"], c["instrucciones"]) == ("declarada", "10 pasos", ["Paso uno.", "Paso dos."])


def test_con_camara_el_objetivo_suma_ambos_lados():
    p = recorrido.armar([item(1, 21, cantidad=10)], {21: {**SENTARSE, "por_lado": True}}, {})[0]
    assert (p["lados"], p["objetivo_camara"], p["dosis_texto"]) == (2, 20, "10 veces de cada lado")


@pytest.mark.parametrize("valor, existe, esperado", [
    ("videos/squat2.mp4", True, "videos/squat2.mp4"), ("squat2.mp4", True, "videos/squat2.mp4"),
    ("/static/videos/a.mp4", True, "videos/a.mp4"), ("https://youtu.be/x", True, None),
    ("//otro.sitio/v.mp4", True, None), ("videos/../secreto.mp4", True, None), ("videos/no-existe.mp4", False, None),
    ("", True, None), (None, True, None)])
def test_solo_se_usan_videos_propios_que_existen(valor, existe, esperado):
    assert recorrido.video_de({"link_video": valor}, lambda ruta: existe) == esperado


def _reg(item_, serie, **extra):
    return {"modo": "autoguiado", "fk_id_item_capsula": item_, "serie": serie, "medicion": "declarada", "repeticiones": 10,
            "repeticiones_objetivo": 10, **extra}


def test_el_progreso_cuenta_series_completas_y_una_serie_cortada_no_cuenta():
    pasos = recorrido.armar([item(1, 21, series=2, cantidad=5), item(2, 22), item(3, 23)], CATALOGO, {})
    registros = [_reg(1, 1, medicion="camara", repeticiones=5, repeticiones_objetivo=5),
                 _reg(1, 2, medicion="camara", repeticiones=3, repeticiones_objetivo=5),          # cortada: no cuenta
                 _reg(2, 1, medicion="tiempo", repeticiones=None, repeticiones_objetivo=None),
                 {**_reg(3, 1), "modo": "rutina"}]                                                  # otra cosa: no cuenta
    con, resumen = recorrido.con_progreso(pasos, registros)
    assert [p["estado"] for p in con] == ["actual", "hecho", "pendiente"]
    assert (con[0]["series_hechas"], resumen["actual_numero"], resumen["completados"], resumen["terminada"]) == (1, 1, 1, False)


def test_todo_hecho_marca_la_capsula_terminada_y_sin_pasos_no_hay_progreso():
    pasos = recorrido.armar([item(1, 23)], CATALOGO, {})
    _, resumen = recorrido.con_progreso(pasos, [_reg(1, 1)])
    assert resumen["terminada"] and resumen["actual"] is None
    assert recorrido.con_progreso([], [])[1]["terminada"] is False


def test_el_plan_para_el_cliente_trae_solo_lo_necesario_y_empieza_por_el_que_falta():
    pasos = recorrido.armar([item(1, 23), item(2, 22)], CATALOGO, {})
    con, resumen = recorrido.con_progreso(pasos, [_reg(1, 1)])
    plan = recorrido.para_el_cliente(con, resumen, lambda r: "/static/" + r)
    assert plan["paso_inicial"] == 1 and plan["max_extensiones"] == 3 and plan["extension_descanso_seg"] == 30
    assert "descripcion" not in json.dumps(plan) and "id_ejercicio" not in plan["pasos"][0]


# ----------------------------------------------------------- tokens y registro (servicio)
@pytest.fixture
def mundo(fake_db):
    """Paciente 1 con una capsula vigente de tres ejercicios (camara, tiempo y declarado)."""
    fake_db.rows("Ejercicios").extend(dict(e) for e in CATALOGO.values())
    fake_db.rows("Capsulas").append({"id": 20, "fk_id_usuario": KINE_A, "nombre": "Equilibrio base", "objetivo": "equilibrio",
                                     "notas": None, "modificado_en": "2026-10-01T10:00:00+00:00"})
    fake_db.rows("CapsulaEjercicios").extend([
        {**item(31, 21, series=2, cantidad=5, descanso=20), "fk_id_capsula": 20, "orden": 10},
        {**item(32, 22, series=1, cantidad=10), "fk_id_capsula": 20, "orden": 20},
        {**item(33, 23, series=1, cantidad=10), "fk_id_capsula": 20, "orden": 30}])
    hoy = formato.hoy()
    fake_db.rows("AsignacionesCapsula").append({"id": 5, "fk_id_capsula": 20, "fk_id_paciente": 1, "frecuencia_semanal": 3,
                                                "fecha_inicio": (hoy - timedelta(days=1)).isoformat(),
                                                "fecha_termino": (hoy + timedelta(days=30)).isoformat()})
    return fake_db


def _plan(fake):
    from app.repositories import get_repo
    from app.services import plan_paciente
    return plan_paciente.plan_de_hoy(get_repo(), 1, formato.hoy())


def test_el_plan_de_hoy_sale_de_la_capsula_vigente(app, mundo):
    plan = _plan(mundo)
    assert [p["nombre"] for p in plan["pasos"]] == ["Sentarse y pararse", "Pararse sobre una pierna", "Caminar hacia atrás"]
    assert plan["resumen"]["actual_numero"] == 1 and plan["capsula"]["id"] == 20


def test_sin_capsula_vigente_no_hay_plan(app, mundo):
    mundo.rows("AsignacionesCapsula").clear()
    assert _plan(mundo) is None


def test_el_token_ata_paciente_capsula_ejercicio_serie_y_modo(app, mundo):
    plan = _plan(mundo)
    token = sesion_capsula.emitir_token(flask_app.secret_key, plan, plan["pasos"][0], 2, 1, usuario=PACIENTE_USUARIO, modo="autoguiado")
    datos = evaluacion.verificar(flask_app.secret_key, token, PACIENTE_USUARIO)
    assert (datos["paciente"], datos["capsula"], datos["item_capsula"], datos["asignacion"], datos["serie"], datos["modo"]) == \
        (1, 20, 31, 5, 2, "autoguiado")
    assert (datos["ejercicio"], datos["tipo"], datos["objetivo"], datos["medicion"]) == (21, "sit_to_stand", 5, "camara")
    assert "sesion" not in datos                                                    # con camara el uuid lo pone el canal de tiempo real
    assert evaluacion.verificar(flask_app.secret_key, token, KINE_A) is None       # solo sirve para quien lo pidio


def _token(plan, indice, serie=1, modo="autoguiado", usuario=PACIENTE_USUARIO, lado=1):
    return sesion_capsula.emitir_token(flask_app.secret_key, plan, plan["pasos"][indice], serie, lado, usuario=usuario, modo=modo)


def _guardar(mundo, token, usuario=PACIENTE_USUARIO, ahora=None):
    from app.repositories import get_repo
    return sesion_capsula.registrar_sin_camara(get_repo(), flask_app.secret_key, token, usuario, ahora=ahora)


def test_una_serie_declarada_se_guarda_con_lo_que_se_pedia_y_se_marca_como_declarada(app, mundo):
    fila, creado = _guardar(mundo, _token(_plan(mundo), 2))
    assert creado and (fila["medicion"], fila["modo"], fila["repeticiones"], fila["repeticiones_objetivo"], fila["serie"]) == \
        ("declarada", "autoguiado", 10, 10, 1)
    assert (fila["fk_id_paciente"], fila["fk_id_capsula"], fila["fk_id_item_capsula"], fila["fk_id_asignacion"]) == (1, 20, 33, 5)


def _con_claves_foraneas(monkeypatch, mundo):
    """El fake no comprueba claves foraneas: hace que insertar en Registros falle como Postgres si la asignacion, la capsula o el
    ejercicio de la capsula ya no existen (23503)."""
    from tests import conftest
    original = conftest._Consulta.execute

    def execute(self):
        if self.tabla == "Registros" and self.op == "insert":
            for tabla, columna in (("AsignacionesCapsula", "fk_id_asignacion"), ("Capsulas", "fk_id_capsula"),
                                   ("CapsulaEjercicios", "fk_id_item_capsula")):
                valor = self.payload.get(columna)
                if valor is not None and all(f["id"] != valor for f in mundo.rows(tabla)):
                    raise Exception(f'23503 insert or update on table "Registros" violates foreign key constraint ({columna})')
        return original(self)
    monkeypatch.setattr(conftest._Consulta, "execute", execute)


def test_si_el_kine_quita_la_asignacion_a_mitad_de_la_serie_el_resultado_no_se_pierde(app, mundo, monkeypatch):
    """Quitar con el paciente dentro: el token ya emitido apunta a una asignacion borrada; antes fallaba con 500 y el trabajo se perdia."""
    token = _token(_plan(mundo), 2)
    _con_claves_foraneas(monkeypatch, mundo)
    mundo.rows("AsignacionesCapsula").clear()
    fila, creado = _guardar(mundo, token)
    assert creado and fila["fk_id_asignacion"] is None and fila["fk_id_paciente"] == 1 and fila["fk_id_capsula"] == 20


def test_si_el_kine_cambia_el_ejercicio_de_la_capsula_a_mitad_de_la_serie_el_resultado_se_guarda(app, mundo, monkeypatch):
    token = _token(_plan(mundo), 2)
    _con_claves_foraneas(monkeypatch, mundo)
    mundo.db["CapsulaEjercicios"] = [i for i in mundo.rows("CapsulaEjercicios") if i["id"] != 33]
    fila, creado = _guardar(mundo, token)
    assert creado and fila["fk_id_item_capsula"] is None and fila["fk_id_asignacion"] == 5


def test_guardar_dos_veces_el_mismo_token_no_duplica(app, mundo):
    token = _token(_plan(mundo), 2)
    _guardar(mundo, token)
    _, creado = _guardar(mundo, token)
    assert not creado and len(mundo.rows("Registros")) == 1


def test_una_cuenta_regresiva_no_se_acepta_si_paso_menos_del_80_por_ciento_del_tiempo(app, mundo):
    token = _token(_plan(mundo), 1)                                                # 10 segundos, por lado
    ahora = datetime.now(timezone.utc)
    fila, motivo = _guardar(mundo, token, ahora=ahora + timedelta(seconds=3))
    assert fila is None and motivo == "muy_corto" and mundo.rows("Registros") == []
    fila, creado = _guardar(mundo, token, ahora=ahora + timedelta(seconds=9))
    assert creado and (fila["medicion"], fila["duracion"], fila["repeticiones"]) == ("tiempo", 10.0, None)


def test_un_token_de_camara_no_sirve_para_guardar_sin_camara(app, mundo):
    assert _guardar(mundo, _token(_plan(mundo), 0)) == (None, "tipo")


def test_un_token_ajeno_o_manipulado_se_rechaza(app, mundo):
    token = _token(_plan(mundo), 2)
    assert _guardar(mundo, token, usuario=KINE_A) == (None, "token")
    assert _guardar(mundo, token[:-3] + "xyz") == (None, "token")
    assert _guardar(mundo, None) == (None, "token")


# ----------------------------------------------------------------------- pantallas
def test_el_inicio_muestra_la_secuencia_y_en_cual_va(login_as, mundo):
    t = texto(login_as("paciente").get("/mi"))
    assert "Ejercicio 1 de 3" in t and "Tu cápsula: Equilibrio base" in t
    assert t.count("<li class=\"px-paso") == 3 and 'aria-current="step"' in t
    assert "5 veces · 2 series" in t and "Empezar" in t and "Salir" in t


def test_el_inicio_avanza_con_lo_que_ya_hizo_hoy(login_as, mundo):
    c = login_as("paciente")
    _guardar(mundo, _token(_plan(mundo), 2))
    mundo.rows("CapsulaEjercicios")[0]["series"] = 1                                # (sin cambiar el plan de otros)
    t = texto(c.get("/mi"))
    assert "Seguir" in t and "ya lo hiciste" in t


def test_el_inicio_dice_con_claridad_si_no_hay_capsula(login_as, mundo):
    c = login_as("paciente")
    mundo.rows("AsignacionesCapsula").clear()
    t = texto(c.get("/mi"))
    assert "Hoy no tienes ejercicios" in t and "Pídele una a tu kinesiólogo" in t and "Empezar" not in t


def test_cuando_termino_todo_lo_celebra_y_solo_ofrece_salir(login_as, mundo):
    c = login_as("paciente")
    plan = _plan(mundo)
    for i in (0, 1, 2):
        mundo.rows("Registros").append({"id": 100 + i, "fk_id_paciente": 1, "fk_id_capsula": 20, "fk_id_item_capsula": 31 + i,
                                        "serie": 1, "modo": "autoguiado", "medicion": "declarada", "repeticiones": 1,
                                        "repeticiones_objetivo": 1, "finalizado_en": datetime.now(timezone.utc).isoformat()})
    mundo.rows("Registros")[0]["serie"] = 1
    mundo.rows("Registros").append({**mundo.rows("Registros")[0], "id": 200, "serie": 2})
    t = texto(c.get("/mi"))
    assert plan and "terminaste por hoy" in t and "Empezar" not in t and "Seguir" not in t


def test_la_sesion_entrega_el_plan_al_navegador_y_empieza_por_el_que_falta(login_as, mundo):
    t = c = login_as("paciente").get("/mi/sesion")
    assert c.status_code == 200
    plan = datos_de_pagina(c)["props"]["plan"]
    assert [p["nombre"] for p in plan["pasos"]] == ["Sentarse y pararse", "Pararse sobre una pierna", "Caminar hacia atrás"]
    assert plan["paso_inicial"] == 0 and plan["max_extensiones"] == 3 and t


def test_sin_capsula_la_sesion_vuelve_al_inicio(login_as, mundo):
    c = login_as("paciente")
    mundo.rows("AsignacionesCapsula").clear()
    r = c.get("/mi/sesion")
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi")


def test_el_endpoint_de_token_decide_el_ejercicio_a_partir_del_plan_y_no_del_navegador(login_as, mundo):
    c = login_as("paciente")
    r = c.post("/mi/sesion/token", json={"indice": 2, "serie": 1, "lado": 1, "ejercicio": 21, "paciente": 3})
    assert r.status_code == 200
    datos = evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], PACIENTE_USUARIO)
    assert (datos["ejercicio"], datos["paciente"], datos["medicion"], datos["modo"]) == (23, 1, "declarada", "autoguiado")


@pytest.mark.parametrize("cuerpo", [{"indice": 9, "serie": 1}, {"indice": -1, "serie": 1}, {"indice": 0, "serie": 3},
                                    {"indice": 0, "serie": 0}, {"indice": "0", "serie": 1}, {"indice": 1, "serie": 1, "lado": 3}, {}])
def test_el_token_rechaza_pasos_series_o_lados_que_no_existen(login_as, mundo, cuerpo):
    assert login_as("paciente").post("/mi/sesion/token", json=cuerpo).status_code == 400


def test_sin_camara_convierte_el_paso_de_camara_en_declarado_con_el_total(login_as, mundo):
    c = login_as("paciente")
    r = c.post("/mi/sesion/token", json={"indice": 0, "serie": 1, "sin_camara": True})
    datos = evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], PACIENTE_USUARIO)
    assert (datos["medicion"], datos["objetivo"]) == ("declarada", 5) and datos["sesion"]
    assert c.post("/mi/sesion/paso", json={"token": r.get_json()["token"]}).status_code == 200
    assert mundo.rows("Registros")[0]["medicion"] == "declarada"


def test_el_flujo_completo_de_un_paso_declarado_por_http(login_as, mundo):
    c = login_as("paciente")
    token = c.post("/mi/sesion/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    assert c.post("/mi/sesion/paso", json={"token": token, "repeticiones": 9999}).get_json() == {"guardado": True, "nuevo": True, "logro": "Completaste el ejercicio. ¡Buen trabajo!"}
    assert c.post("/mi/sesion/paso", json={"token": token}).get_json() == {"guardado": True, "nuevo": False, "logro": "Completaste el ejercicio. ¡Buen trabajo!"}
    (fila,) = mundo.rows("Registros")
    assert fila["repeticiones"] == 10                                              # el valor del navegador no cuenta


def test_el_paso_rechaza_un_token_de_camara_uno_ajeno_y_basura_con_mensajes_simples(login_as, mundo):
    c = login_as("paciente")
    cam = c.post("/mi/sesion/token", json={"indice": 0, "serie": 1}).get_json()["token"]
    r = c.post("/mi/sesion/paso", json={"token": cam})
    assert r.status_code == 400 and "cámara" in r.get_json()["mensaje"]
    r = c.post("/mi/sesion/paso", json={"token": "basura"})
    assert r.status_code == 400 and "Vuelve a empezar" in r.get_json()["mensaje"]
    assert c.post("/mi/sesion/paso", data="no es json", content_type="text/plain").status_code == 400


def test_la_persona_mayor_no_puede_pedir_tokens_de_otra_cuenta_ni_otros_roles_usar_sus_rutas(login_as, mundo):
    assert login_as("kinea").post("/mi/sesion/token", json={"indice": 0, "serie": 1}).status_code == 401   # sin sesion en la zona del paciente: 401 con JSON (antes 302 a una pagina HTML que la pantalla del ejercicio no entiende)
    assert login_as("kinea").post("/mi/sesion/paso", json={"token": "x"}).status_code == 401


def test_el_token_pide_csrf_y_sin_el_responde_400(app_csrf, client_csrf, fake_db):
    assert client_csrf.post("/mi/sesion/token", json={"indice": 0}).status_code == 400


def test_las_series_guardadas_quedan_auditadas_con_el_paciente(login_as, mundo):
    c = login_as("paciente")
    token = c.post("/mi/sesion/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    c.post("/mi/sesion/paso", json={"token": token})
    acciones = {e["accion"]: e for e in mundo.rows("Auditoria")}
    assert acciones["mi.paso"]["paciente_id"] == 1 and acciones["mi.token"]["rol"] == "Paciente"
    assert token not in repr(mundo.rows("Auditoria"))                  # el token nunca se registra


# ------------------------------------------------------------ HU-17: sesion supervisada
def test_la_sesion_supervisada_conduce_la_misma_capsula_con_controles_y_datos_del_profesional(login_as, mundo):
    r = login_as("kinea").get("/paciente/1/supervisada")
    assert r.status_code == 200
    plan = datos_de_pagina(r)["props"]["plan"]
    assert plan["permite_saltar"] is True and [p["nombre"] for p in plan["pasos"]][0] == "Sentarse y pararse"
    t = texto(r)
    for control in ("Comenzar el ejercicio", "Saltar este ejercicio", "Detener la sesión", "Detalle técnico", "Ángulo principal", "Alertas"):
        assert control in t


def test_la_sesion_de_la_persona_mayor_no_permite_saltar_ejercicios(login_as, mundo):
    assert datos_de_pagina(login_as("paciente").get("/mi/sesion"))["props"]["plan"]["permite_saltar"] is False


def test_la_sesion_supervisada_guarda_marcada_como_supervisado_y_con_el_profesional_como_quien_la_pidio(login_as, mundo):
    kine = login_as("kinea")
    r = kine.post("/paciente/1/supervisada/token", json={"indice": 2, "serie": 1})
    datos = evaluacion.verificar(flask_app.secret_key, r.get_json()["token"], KINE_A)
    assert (datos["modo"], datos["paciente"], str(datos["usuario"])) == ("supervisado", 1, str(KINE_A))
    assert kine.post("/paciente/1/supervisada/paso", json={"token": r.get_json()["token"]}).status_code == 200
    (fila,) = mundo.rows("Registros")
    assert (fila["modo"], fila["fk_id_paciente"], fila["medicion"]) == ("supervisado", 1, "declarada")


def test_un_registro_supervisado_cuenta_en_el_progreso_de_la_persona(login_as, mundo):
    kine = login_as("kinea")
    token = kine.post("/paciente/1/supervisada/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    kine.post("/paciente/1/supervisada/paso", json={"token": token})
    assert "ya lo hiciste" in texto(login_as("paciente").get("/mi"))


def test_un_token_supervisado_no_sirve_en_la_ruta_autoguiada_y_viceversa(login_as, mundo):
    kine, persona = login_as("kinea"), login_as("paciente")
    t_sup = kine.post("/paciente/1/supervisada/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    t_auto = persona.post("/mi/sesion/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    assert persona.post("/mi/sesion/paso", json={"token": t_sup}).status_code == 400            # ni es suyo ni es su modo
    assert kine.post("/paciente/1/supervisada/paso", json={"token": t_auto}).status_code == 400


def test_la_supervisada_exige_ser_el_kinesiologo_del_paciente(login_as, mundo):
    assert login_as("kineb").get("/paciente/1/supervisada").status_code == 403
    assert login_as("kineb").post("/paciente/1/supervisada/token", json={"indice": 0, "serie": 1}).status_code == 403
    assert login_as("paciente").get("/paciente/1/supervisada").status_code == 302
    assert login_as("admin").get("/paciente/1/supervisada").status_code == 403


def test_sin_capsula_vigente_la_supervisada_vuelve_al_programa_con_un_aviso(login_as, mundo):
    mundo.rows("AsignacionesCapsula").clear()
    r = login_as("kinea").get("/paciente/1/supervisada", follow_redirects=True)
    assert "no tiene una cápsula vigente" in texto(r)


def test_el_programa_ofrece_abrir_la_sesion_supervisada(login_as, mundo):
    assert "/paciente/1/supervisada" in login_as("kinea").get("/paciente/1?pestana=programa").get_data(as_text=True)


def test_si_quitan_la_capsula_a_mitad_de_una_serie_lo_que_hizo_se_guarda_y_el_inicio_lo_explica(login_as, mundo):
    c = login_as("paciente")
    token = c.post("/mi/sesion/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    mundo.rows("AsignacionesCapsula").clear()                       # el kinesiologo quito la capsula mientras hacia el ejercicio
    r = c.post("/mi/sesion/paso", json={"token": token})
    assert r.status_code < 500 and r.get_json().get("guardado") is True       # su trabajo no se pierde (la base real suelta el vinculo roto)
    assert c.get("/mi").status_code == 200                           # y el inicio le dice que hoy no tiene ejercicios


def test_si_cambian_el_ejercicio_del_plan_a_mitad_de_una_serie_tambien_se_guarda(login_as, mundo):
    c = login_as("paciente")
    token = c.post("/mi/sesion/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    mundo.rows("CapsulaEjercicios")[:] = [i for i in mundo.rows("CapsulaEjercicios") if i["id"] != 33]
    r = c.post("/mi/sesion/paso", json={"token": token})
    assert r.status_code < 500 and r.get_json().get("guardado") is True
