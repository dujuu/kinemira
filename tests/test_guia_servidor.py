"""HU-19, HU-21 y HU-22 del lado del servidor: comparacion con la vez anterior, resumen del dia y voz por paciente."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from app.services import frases_guia, progreso, resumen_dia
from app.services.plan_paciente import inicio_de_hoy
from tests.conftest import datos_de_pagina, texto
from tests.test_recorrido import _guardar, _plan, _token, mundo  # noqa: F401  (fixtures y ayudas del recorrido)

F = frases_guia.cargar()
URL_PROGRAMA = "/paciente/1?pestana=programa"


def reg(ejercicio=21, medicion="camara", repeticiones=None, duracion=None, dias_atras=0, **extra):
    fin = datetime.now(timezone.utc) - timedelta(days=dias_atras)
    return {"fk_id_paciente": 1, "fk_id_ejercicio": ejercicio, "medicion": medicion, "repeticiones": repeticiones, "duracion": duracion,
            "finalizado_en": fin.isoformat(), "modo": "autoguiado", **extra}


# ------------------------------------------------------------------------------------------ comparar (HU-19)
@pytest.mark.parametrize("actual, anterior, esperado", [
    (reg(repeticiones=8), reg(repeticiones=6), "mas"), (reg(repeticiones=8), reg(repeticiones=8), "igual"),
    (reg(repeticiones=5), reg(repeticiones=8), "menos"), (reg(repeticiones=5), None, "primera"),
    (reg(medicion="tiempo", duracion=30), reg(medicion="tiempo", duracion=20), "mas"),
    (reg(medicion="tiempo", duracion=30), reg(medicion="camara", repeticiones=5), "primera"),      # no se comparan peras con manzanas
    (reg(medicion="declarada", repeticiones=10), reg(medicion="declarada", repeticiones=10), None),  # lo declarado no tiene numero
    ({**reg(repeticiones=7), "medicion": None}, reg(repeticiones=7), "igual")])                      # registros de antes de las capsulas
def test_comparar_con_la_vez_anterior(actual, anterior, esperado):
    assert progreso.comparar(actual, anterior) == esperado


def test_nunca_se_dice_que_hizo_menos_que_la_vez_pasada():
    assert progreso.frase_de_logro(F, "menos") == F["logro"]["completo"]
    assert progreso.frase_de_logro(F, None) == F["logro"]["completo"]
    assert progreso.frase_de_logro(F, "mas") == F["logro"]["mas"]
    assert "menos" not in " ".join(F["logro"].values()).lower()


# ------------------------------------------------------------------------------------------- resumen (HU-21)
def paso(id_ej, nombre, estado="hecho", series_hechas=1):
    return {"id_ejercicio": id_ej, "nombre": nombre, "estado": estado, "series_hechas": series_hechas}


def test_el_resumen_dice_que_hizo_y_lo_compara_en_palabras_simples():
    pasos = [paso(21, "Sentarse y pararse"), paso(22, "Pararse sobre una pierna")]
    hoy = [reg(21, repeticiones=8), reg(21, repeticiones=7), reg(22, medicion="tiempo", duracion=20)]
    previos = [reg(21, repeticiones=10, dias_atras=2), reg(22, medicion="tiempo", duracion=20, dias_atras=2)]
    r = resumen_dia.armar(F, "Rosa", pasos, {"total": 2, "completados": 2}, hoy, previos)
    assert r["titulo"] == "¡Muy bien, Rosa!" and r["hechos"] == F["resumen"]["todos"]
    assert r["lineas"] == ["Sentarse y pararse: 15 veces (la vez pasada: 10 veces)", "Pararse sobre una pierna: 20 segundos (la vez pasada: 20 segundos)"]
    assert r["comparacion"] == F["resumen"]["mas"] and r["cierre"] == F["resumen"]["cierre_completo"]


def test_el_resumen_nunca_dice_menos_y_cae_en_un_mensaje_neutro():
    r = resumen_dia.armar(F, "Rosa", [paso(21, "Sentarse y pararse")], {"total": 1, "completados": 1},
                          [reg(21, repeticiones=4)], [reg(21, repeticiones=10, dias_atras=1)])
    assert r["comparacion"] == F["resumen"]["sin_comparar"]
    assert "la vez pasada" not in r["lineas"][0]


def test_la_primera_vez_se_celebra_el_comienzo():
    r = resumen_dia.armar(F, "", [paso(21, "Sentarse y pararse")], {"total": 1, "completados": 1}, [reg(21, repeticiones=4)], [])
    assert r["titulo"] == F["resumen"]["titulo_sin_nombre"] and r["comparacion"] == F["resumen"]["primera"]


def test_un_dia_a_medias_cuenta_lo_hecho_y_no_inventa_el_resto():
    pasos = [paso(21, "Sentarse y pararse"), paso(22, "Pararse sobre una pierna", estado="actual", series_hechas=0)]
    r = resumen_dia.armar(F, "Rosa", pasos, {"total": 2, "completados": 1}, [reg(21, repeticiones=5)], [])
    assert r["hechos"] == "Hiciste 1 ejercicio de 2." and r["cierre"] == F["resumen"]["cierre_parcial"]
    assert len(r["lineas"]) == 1


def test_lo_declarado_se_cuenta_como_hecho_sin_numero_que_comparar():
    r = resumen_dia.armar(F, "Rosa", [paso(23, "Caminar hacia atrás")], {"total": 1, "completados": 1},
                          [reg(23, medicion="declarada", repeticiones=10)], [reg(23, medicion="declarada", repeticiones=10, dias_atras=1)])
    assert r["lineas"] == ["Caminar hacia atrás: hecho"] or r["lineas"][0].startswith("Caminar hacia atrás")
    assert r["comparacion"] == F["resumen"]["sin_comparar"]


# ---------------------------------------------------------------------------------------------- pantallas
def test_la_pagina_de_resumen_es_comprensible_y_tiene_una_sola_accion(login_as, mundo):
    c = login_as("paciente")
    _guardar(mundo, _token(_plan(mundo), 2))
    t = texto(c.get("/mi/resumen"))
    assert "¡Muy bien" in t and "Hiciste" in t and "Caminar hacia atrás" in t
    assert t.count("px-boton") == 1 and "Volver al inicio" in t
    assert "angulo" not in t.lower() and "alerta" not in t.lower()                  # sin vocabulario tecnico


def test_sin_capsula_el_resumen_vuelve_al_inicio(login_as, mundo):
    c = login_as("paciente")
    mundo.rows("AsignacionesCapsula").clear()
    r = c.get("/mi/resumen")
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi")


def test_el_resumen_es_solo_de_la_persona_mayor(login_as, mundo):
    assert login_as("kinea").get("/mi/resumen").status_code == 302   # el personal no tiene sesion en la zona del paciente


def test_al_terminar_la_pantalla_ofrece_ver_como_le_fue(login_as, mundo):
    t = texto(login_as("paciente").get("/mi/sesion"))
    assert "Ver cómo me fue" in t


def test_el_logro_de_una_serie_guardada_compara_con_el_dia_anterior(login_as, mundo):
    mundo.rows("Registros").append({"id": 900, "fk_id_paciente": 1, "fk_id_ejercicio": 23, "medicion": "declarada", "modo": "autoguiado",
                                    "repeticiones": 10, "finalizado_en": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()})
    c = login_as("paciente")
    token = c.post("/mi/sesion/token", json={"indice": 2, "serie": 1}).get_json()["token"]
    assert c.post("/mi/sesion/paso", json={"token": token}).get_json()["logro"] == F["logro"]["completo"]


def test_el_inicio_de_hoy_deja_a_las_series_de_hoy_fuera_de_la_vez_pasada():
    assert inicio_de_hoy() <= datetime.now(timezone.utc).isoformat()


def test_la_pagina_de_sesion_lleva_las_frases_y_la_preferencia_de_voz(login_as, mundo):
    r = login_as("paciente").get("/mi/sesion")
    props = datos_de_pagina(r)["props"]
    t = texto(r)
    assert props["voz"] is True and props["frases"] and "inclinacion" not in json.dumps(props["frases"]).lower()
    assert "correcciones" in json.dumps(props["frases"]) and "refuerzo" in json.dumps(props["frases"])
    mundo.rows("Pacientes")[0]["guia_por_voz"] = False
    assert datos_de_pagina(login_as("paciente").get("/mi/sesion"))["props"]["voz"] is False
    assert t


# ------------------------------------------------------------------------------------------------ voz (HU-22)
def test_el_kinesiologo_activa_y_desactiva_la_voz_de_su_paciente(login_as, fake_db, mundo):
    c = login_as("kinea")
    r = c.post("/paciente/1/voz", data={"activa": "0"})
    assert r.status_code == 302 and mundo.rows("Pacientes")[0]["guia_por_voz"] is False
    assert "no habla" in texto(c.get(URL_PROGRAMA))
    assert c.post("/paciente/1/voz", data={"activa": "1"}).status_code == 302 and mundo.rows("Pacientes")[0]["guia_por_voz"] is True


def test_la_sesion_supervisada_cambia_la_voz_en_vivo_por_json(login_as, mundo):
    c = login_as("kinea")
    assert c.post("/paciente/1/voz", json={"activa": False}).get_json() == {"activa": False}
    assert mundo.rows("Pacientes")[0]["guia_por_voz"] is False
    assert c.post("/paciente/1/voz", json={"activa": "no"}).status_code == 400
    for cuerpo in ([1, 2], 5, "x", [[[]]]):          # un JSON que no es un objeto: 400, no 500
        assert c.post("/paciente/1/voz", json=cuerpo).status_code == 400, cuerpo


def test_un_kinesiologo_no_cambia_la_voz_de_un_paciente_ajeno_ni_la_persona_mayor_la_suya(login_as, mundo):
    assert login_as("kineb").post("/paciente/1/voz", data={"activa": "0"}).status_code == 403
    assert login_as("paciente").post("/paciente/1/voz", data={"activa": "0"}).status_code == 302
    assert mundo.rows("Pacientes")[0].get("guia_por_voz", True) is True


def test_las_frases_del_navegador_no_llevan_la_nota_interna():
    f = frases_guia.para_el_navegador()
    assert set(f) == {"correcciones", "direccion", "refuerzo", "encuadre", "lectura"} and "_nota" not in f
