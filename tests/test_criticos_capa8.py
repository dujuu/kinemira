"""Errores de usuario críticos hallados el 28/12/2026 («capa 8»): cada prueba reproduce uno y queda como regresión."""

import re
from datetime import date, timedelta

import pytest

from app.services import adherencia, asignaciones, progresion
from app.utils import formato
from tests.conftest import CLAVES, CODIGO_PACIENTE, dar_acceso_al_paciente, datos_de_pagina, login, texto
from tests.test_programa import con_capsulas  # noqa: F401
from tests.test_recorrido import mundo  # noqa: F401

FICHA = {"nombrePaciente": "María González", "fechaNacimiento": "1948-03-12", "genero": "femenino", "fkIdLimitacion": "1"}


def _token(respuesta):
    return re.search(r'name="csrf_token"\s+value="([^"]+)"', texto(respuesta)).group(1)


def _entrar(c, usuario):
    return c.post("/login", data={"nombreUsuario": usuario, "password": CLAVES[usuario], "csrf_token": _token(c.get("/login"))})


# ------------------------------------------------------------------ 1. cambiar de cuenta en otra pestaña
def test_un_formulario_abierto_no_se_guarda_a_nombre_de_la_cuenta_que_entro_despues(client_csrf, fake_db):
    c = client_csrf
    assert _entrar(c, "kinea").status_code == 302
    viejo = _token(c.get("/pacientes/nuevo"))                       # pestaña 1: kine A deja la ficha a medio llenar
    c.post("/logout", data={"csrf_token": viejo})                   # pestaña 2: sale A y entra B
    assert _entrar(c, "kineb").status_code == 302
    antes = len(fake_db.rows("Pacientes"))
    r = c.post("/pacientes/nuevo", data={**FICHA, "nombrePaciente": "Llenado por A", "csrf_token": viejo})
    assert r.status_code == 400 and len(fake_db.rows("Pacientes")) == antes
    assert "No se guardó nada" in texto(r) and "otra cuenta" in texto(r)
    assert c.get("/kinesiologo_main").status_code == 200             # B sigue dentro


def test_salir_y_volver_a_entrar_cambia_el_token_pero_deja_trabajar(client_csrf, fake_db):
    c = client_csrf
    _entrar(c, "kinea")
    c.post("/logout", data={"csrf_token": _token(c.get("/pacientes/nuevo"))})
    _entrar(c, "kinea")
    r = c.post("/pacientes/nuevo", data={**FICHA, "nombrePaciente": "Nueva", "csrf_token": _token(c.get("/pacientes/nuevo"))})
    assert r.status_code == 302


def test_al_salir_se_ve_el_aviso_de_que_se_cerro_la_sesion(app):
    c = app.test_client()
    login(c, "kinea", CLAVES["kinea"])
    assert "Cerraste sesión correctamente." in texto(c.post("/logout", follow_redirects=True))


def test_otra_persona_mayor_en_la_misma_tableta_no_hereda_el_token(client_csrf, fake_db):
    c = client_csrf
    dar_acceso_al_paciente(fake_db)
    dar_acceso_al_paciente(fake_db, id_paciente=2, codigo="KKKKKKKKKK", id_usuario=77)
    c.post("/ingreso", data={"codigo": CODIGO_PACIENTE, "csrf_token": _token(c.get("/ingreso"))})
    viejo = datos_de_pagina(c.get("/mi"))["global"]["csrf"]
    c.post("/ingreso/KKKKKKKKKK", data={"csrf_token": _token(c.get("/ingreso/KKKKKKKKKK"))})
    assert datos_de_pagina(c.get("/mi"))["global"]["csrf"]
    assert c.post("/mi/salir", data={"csrf_token": viejo}).status_code == 400


# ------------------------------------------------------------------ 3. ficha abierta en dos pestañas
def _editar(c, **cambios):
    valores = datos_de_pagina(c.get("/paciente/1/editar"))["props"]["val_paciente"]
    datos = {k: v for k, v in valores.items() if v not in ("", None, False)}
    if valores["autorizaVideo"]:
        datos["autorizaVideo"] = "y"
    return {**datos, **cambios}


def _maria(fake_db):
    return next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)


def test_una_pestana_vieja_no_reactiva_el_permiso_de_video(kine_a, fake_db):
    _maria(fake_db).update(autoriza_video=True, autoriza_video_en="2026-12-01T10:00:00+00:00")
    pestana_a, pestana_b = _editar(kine_a), _editar(kine_a, peso="70")
    del pestana_a["autorizaVideo"]
    assert kine_a.post("/paciente/1/editar", data={**pestana_a, "vision": "ausente"}).status_code == 302
    assert not _maria(fake_db)["autoriza_video"]
    r = kine_a.post("/paciente/1/editar", data=pestana_b)
    assert r.status_code == 409 and "cambió en otra pestaña" in texto(r)
    assert not _maria(fake_db)["autoriza_video"] and _maria(fake_db)["vision"] == "ausente" and _maria(fake_db).get("peso") != 70
    props = datos_de_pagina(r)["props"]                               # la pantalla queda con lo vigente, lista para repetir el cambio
    assert props["val_paciente"]["autorizaVideo"] is False and props["val_paciente"]["vision"] == "ausente"
    assert kine_a.post("/paciente/1/editar", data=_editar(kine_a, peso="70")).status_code == 302


def test_un_error_de_validacion_no_renueva_la_version_de_una_ficha_vieja(kine_a, fake_db):
    vieja = _editar(kine_a, peso="999999")
    assert kine_a.post("/paciente/1/editar", data=_editar(kine_a, peso="60")).status_code == 302
    r = kine_a.post("/paciente/1/editar", data=vieja)
    assert r.status_code == 400
    assert datos_de_pagina(r)["props"]["val_paciente"]["version"] == vieja["version"]


# ------------------------------------------------------------------ 6. ejercicios con cada pierna
def _serie(dias_atras, repeticiones, por_lado=True, objetivo=20):
    return {"fk_id_ejercicio": 3, "finalizado_en": f"2026-11-{20 - dias_atras:02d}T10:00:00-03:00", "medicion": "camara",
            "repeticiones": repeticiones, "repeticiones_objetivo": objetivo,
            "Ejercicios": {"nombre": "Fortalecimiento del frente de la rodilla", "tipo": "fortalecimiento",
                           "unidad_dosis": "repeticiones", "por_lado": por_lado}}


def test_cumplir_10_por_pierna_no_sugiere_subir_la_carga():
    assert progresion.sugerencias([_serie(1, 20), _serie(0, 20)]) == []          # 10 + 10: la camara cuenta ambas piernas juntas


def test_15_por_pierna_si_sugiere_subir_y_dice_que_es_por_lado():
    (s,) = progresion.sugerencias([_serie(1, 30, objetivo=30), _serie(0, 30, objetivo=30)])
    assert s["accion"] == "subir" and s["promedio"] == 15 and "15 repeticiones por serie de cada lado" in s["texto"]


def test_6_por_pierna_sugiere_bajar():
    (s,) = progresion.sugerencias([_serie(1, 12), _serie(0, 12)])
    assert s["accion"] == "bajar" and s["promedio"] == 6


def test_una_evaluacion_suelta_no_dice_cuantas_piernas_hizo_y_no_sugiere_nada():
    assert progresion.sugerencias([_serie(1, 30, objetivo=None), _serie(0, 30, objetivo=None)]) == []


# ------------------------------------------------------------------ 7. fechas imposibles en el plan
HOY = date(2026, 12, 28)


@pytest.mark.parametrize("inicio, termino, campo", [
    (date(1, 1, 1), date(2027, 1, 30), "inicio"), (date(26, 12, 28), date(2027, 1, 30), "inicio"),
    (HOY - timedelta(days=367), HOY, "inicio"), (HOY, date(9999, 12, 31), "término"), (HOY, HOY + timedelta(days=732), "término")])
def test_un_ano_mal_escrito_se_rechaza_y_dice_en_que_fecha(inicio, termino, campo):
    mensaje = asignaciones.error_de_fechas(inicio, termino, HOY)
    assert mensaje and f"fecha de {campo}" in mensaje and "año" in mensaje


def test_los_planes_normales_se_siguen_aceptando():
    for inicio, termino in ((HOY, HOY), (HOY - timedelta(days=365), HOY + timedelta(days=730)), (HOY + timedelta(days=30), HOY + timedelta(days=60))):
        assert asignaciones.error_de_fechas(inicio, termino, HOY) is None


def test_asignar_con_el_ano_0026_marca_la_fecha_de_inicio(kine_a, con_capsulas):
    hoy = formato.hoy()
    r = kine_a.post("/paciente/2/programa", data={"fkIdCapsula": "1", "fechaInicio": f"0026-{hoy:%m-%d}",
                                                  "fechaTermino": (hoy + timedelta(days=30)).isoformat(), "frecuenciaSemanal": "3"})
    assert r.status_code == 400 and "fechaInicio" in datos_de_pagina(r)["props"]["err_asignacion"]


def _con_plan(db, inicio=None, termino=None):
    hoy = formato.hoy()
    plan = {"id": 900, "fk_id_capsula": db.rows("Capsulas")[0]["id"], "fk_id_paciente": 1, "fecha_inicio": inicio or hoy.isoformat(),
            "fecha_termino": termino or (hoy + timedelta(days=30)).isoformat(), "frecuencia_semanal": 3, "creado_por": 2}
    db.rows("AsignacionesCapsula").append(plan)
    return plan


@pytest.mark.parametrize("inicio, termino", [("0001-01-01", "2027-01-30"), ("2026-12-01", "9999-12-31"), ("0001-01-01", "9999-12-31")])
def test_un_plan_ya_guardado_con_fechas_absurdas_no_atasca_la_ficha_ni_los_reportes(kine_a, con_capsulas, inicio, termino):
    plan = _con_plan(con_capsulas, inicio, termino)
    resumen = adherencia.calcular(plan, [], None, formato.hoy())
    assert 0 < len(resumen["semanas"]) <= adherencia.TOPE_SEMANAS + 1 and resumen["dias_sin_actividad"] <= 7 * (adherencia.TOPE_SEMANAS + 1)
    assert kine_a.get("/paciente/1?pestana=evolucion").status_code == 200
    pdf, excel = kine_a.get("/paciente/1/reporte.pdf"), kine_a.get("/paciente/1/datos.xlsx")
    assert pdf.status_code == 200 and pdf.data[:4] == b"%PDF" and excel.status_code == 200 and excel.data[:2] == b"PK"


# ------------------------------------------------------------------ 8. limitación sin contraindicaciones definidas
def test_avisa_si_nadie_definio_las_contraindicaciones_de_la_limitacion(kine_a, con_capsulas):
    limitacion = next(x for x in con_capsulas.rows("Limitaciones") if x["nombre"] != "Ninguna")
    _maria(con_capsulas)["fk_id_limitacion"] = limitacion["id"]
    _con_plan(con_capsulas)
    html = texto(kine_a.get("/paciente/1?pestana=programa"))
    assert "sin contraindicaciones revisadas" in html and limitacion["nombre"] in html
    con_capsulas.rows("EjercicioIncompatibilidades").append(
        {"fk_id_ejercicio": 999, "fk_id_limitacion": limitacion["id"], "motivo": None})
    assert "sin contraindicaciones revisadas" not in texto(kine_a.get("/paciente/1?pestana=programa"))


def test_quien_no_tiene_limitacion_no_recibe_ese_aviso(kine_a, con_capsulas):
    ninguna = next((x for x in con_capsulas.rows("Limitaciones") if x["nombre"] == "Ninguna"), None)
    if ninguna is None:
        ninguna = {"id": 99, "nombre": "Ninguna", "activo": True}
        con_capsulas.rows("Limitaciones").append(ninguna)
    _maria(con_capsulas)["fk_id_limitacion"] = ninguna["id"]
    _con_plan(con_capsulas)
    assert "sin contraindicaciones revisadas" not in texto(kine_a.get("/paciente/1?pestana=programa"))


# ------------------------------------------------------------------ 10. tableta compartida
def test_ingreso_pregunta_quien_es_antes_de_seguir_en_la_sesion_abierta(login_as):
    c = login_as("paciente")
    r = c.get("/ingreso")
    assert r.status_code == 200 and datos_de_pagina(r)["componente"] == "SeguirSesion"
    html = texto(r)
    assert "¿Eres María González?" in html and "Sí, seguir" in html and "Soy otra persona" in html
    assert c.get("/mi").status_code == 200                              # si es ella, sigue sin escribir nada
    salida = c.post("/mi/salir")                                        # «Soy otra persona»
    assert salida.status_code == 302 and salida.headers["Location"].endswith("/ingreso")
    assert datos_de_pagina(c.get("/ingreso"))["componente"] == "IngresoPaciente"


# ------------------------------------------------------------------ 4. la serie va al ejercicio que la persona veía
def test_si_la_capsula_cambio_no_se_entrega_token_para_otro_ejercicio(login_as, mundo):
    c = login_as("paciente")
    visto = datos_de_pagina(c.get("/mi/sesion"))["props"]["plan"]["pasos"][2]
    cuerpo = {"indice": 2, "serie": 1, "lado": 1, "id_item": visto["id_item"]}
    assert c.post("/mi/sesion/token", json=cuerpo).status_code == 200
    mundo.rows("CapsulaEjercicios").sort(key=lambda i: i["id"])
    quitado = next(i for i in mundo.rows("CapsulaEjercicios") if i["id"] == visto["id_item"])
    quitado["id"] = 98765                                          # la cápsula se volvió a guardar: en esa posición hay otro
    r = c.post("/mi/sesion/token", json=cuerpo)
    assert r.status_code == 409 and "cambió" in r.get_json()["mensaje"]


def test_el_servidor_dice_en_un_codigo_que_aun_no_pasa_el_tiempo(login_as, mundo):
    c = login_as("paciente")
    pasos = datos_de_pagina(c.get("/mi/sesion"))["props"]["plan"]["pasos"]
    tiempo = next(p for p in pasos if p["tipo"] == "tiempo")
    token = c.post("/mi/sesion/token", json={"indice": tiempo["indice"], "serie": 1}).get_json()["token"]
    r = c.post("/mi/sesion/paso", json={"token": token})
    assert r.status_code == 400 and r.get_json()["codigo"] == "muy_corto"


# ------------------------------------------------------------------ 11 y 13. anular lo que quedó en el paciente equivocado
def _observar(kine, db, texto_="Refiere dolor de hombro"):
    r = kine.post("/paciente/1/observaciones", data={"texto": texto_}, follow_redirects=True)
    return r, db.rows("Observaciones")[-1]


def _registro(db, id_=700, paciente=1, repeticiones=12):
    fila = {"id": id_, "fk_id_paciente": paciente, "fk_id_ejercicio": db.rows("Ejercicios")[0]["id"], "medicion": "camara",
            "finalizado_en": f"{formato.hoy().isoformat()}T12:00:00+00:00", "repeticiones": repeticiones, "modo": "presencial", "detalle": {}}
    db.rows("Registros").append(fila)
    return fila


def test_al_anotar_se_dice_en_la_ficha_de_quien_quedo_y_que_no_se_puede_modificar(kine_a, fake_db):
    r, _ = _observar(kine_a, fake_db)
    html = texto(r)
    assert "Observación guardada en la ficha de María González" in html and "no se puede modificar" in html


def test_una_observacion_se_anula_con_motivo_y_queda_tachada_no_borrada(kine_a, fake_db):
    _, fila = _observar(kine_a, fake_db)
    r = kine_a.post(f"/paciente/1/observaciones/{fila['id']}/anular", data={"motivo": "Era de otro paciente"}, follow_redirects=True)
    assert r.status_code == 200 and fila["texto"] == "Refiere dolor de hombro"
    assert fila["anulada_en"] and fila["anulada_por"] == 2 and fila["motivo_anulacion"] == "Era de otro paciente"
    (visible,) = datos_de_pagina(r)["props"]["seguimiento"]["observaciones"]
    assert visible["anulada"]["motivo"] == "Era de otro paciente" and visible["anulada"]["quien"]
    html = texto(r)
    assert "<s>Refiere dolor de hombro</s>" in html and "Anulada" in html and "Era de otro paciente" in html
    otra = kine_a.post(f"/paciente/1/observaciones/{fila['id']}/anular", data={"motivo": "Otro motivo"}, follow_redirects=True)
    assert "ya estaba anulada" in texto(otra) and fila["motivo_anulacion"] == "Era de otro paciente"


def test_anular_exige_motivo_y_ser_quien_atiende_al_paciente(kine_a, login_as, fake_db):
    _, fila = _observar(kine_a, fake_db)
    registro = _registro(fake_db)
    for ruta in (f"/paciente/1/observaciones/{fila['id']}/anular", f"/paciente/1/registros/{registro['id']}/anular"):
        assert "Escribe el motivo" in texto(kine_a.post(ruta, data={"motivo": "  "}, follow_redirects=True))
        ajena = ruta.replace("/paciente/1/", "/paciente/2/")
        assert kine_a.post(ajena, data={"motivo": "probando"}).status_code in (302, 403, 404)
    assert not fila.get("anulada_en") and not registro.get("anulada_en")
    for rol in ("kineb", "admin", "paciente"):
        c = login_as(rol)
        for ruta in (f"/paciente/1/observaciones/{fila['id']}/anular", f"/paciente/1/registros/{registro['id']}/anular"):
            assert c.post(ruta, data={"motivo": "no debería"}).status_code in (302, 401, 403, 404), rol
    assert not fila.get("anulada_en") and not registro.get("anulada_en")


def test_lo_anulado_no_sale_en_los_reportes_que_se_entregan(kine_a, fake_db):
    from app.repositories import get_repo
    _, fila = _observar(kine_a, fake_db)
    fila.update(anulada_en="2026-12-28T12:00:00+00:00", anulada_por=2, motivo_anulacion="x")
    with kine_a.application.test_request_context():
        assert get_repo().listar_observaciones_de(1, con_anuladas=False) == []
        assert len(get_repo().listar_observaciones_de(1)) == 1
    assert kine_a.get("/paciente/1/reporte.pdf").status_code == 200


def test_una_evaluacion_anulada_deja_de_contar_pero_se_ve_tachada_en_el_historial(kine_a, fake_db):
    from app.repositories import get_repo
    registro = _registro(fake_db)
    dia = formato.hoy().isoformat()
    lecturas = {
        "evolucion": lambda r: r.listar_registros_para_evolucion(1), "panel": lambda r: r.listar_registros_recientes_de([1], f"{dia}T00:00:00+00:00"),
        "dias": lambda r: r.listar_instantes_de_actividad(1, f"{dia}T00:00:00+00:00", f"{dia}T23:59:00+00:00"),
        "ultima": lambda r: r.ultima_actividad_de([1]), "previos": lambda r: r.listar_registros_previos(1, [registro["fk_id_ejercicio"]], f"{dia}T23:59:00+00:00"),
        "anterior": lambda r: r.get_registro_anterior(1, registro["fk_id_ejercicio"], "camara", f"{dia}T23:59:00+00:00")}
    with kine_a.application.test_request_context():
        assert all(leer(get_repo()) for leer in lecturas.values())
    r = kine_a.post(f"/paciente/1/registros/{registro['id']}/anular", data={"motivo": "Evalué a otra persona"}, follow_redirects=True)
    assert r.status_code == 200 and registro["anulada_en"] and registro["anulada_por"] == 2 and registro["repeticiones"] == 12
    with kine_a.application.test_request_context():
        assert {k: leer(get_repo()) for k, leer in lecturas.items() if leer(get_repo())} == {}
    (visible,) = datos_de_pagina(r)["props"]["historial"]["filas"]
    assert visible["anulada"]["motivo"] == "Evalué a otra persona"
    assert "Anulada" in texto(r) and "Evalué a otra persona" in texto(r)
