"""Perfil sensorial en el servidor: lo que guarda el formulario, lo que ve el kinesiologo y lo que recibe la pantalla de la persona."""

import pytest

from tests.conftest import datos_de_pagina, texto
from tests.test_adherencia import asignar
from tests.test_recorrido import mundo  # noqa: F401  (la persona con su capsula de hoy)

NUEVO = {"nombrePaciente": "Rosa Soto", "fechaNacimiento": "1950-02-02", "genero": "femenino", "fkIdLimitacion": "1", "peso": "60", "estatura": "1,55"}
FICHA, PROGRAMA = "/paciente/1", "/paciente/1?pestana=programa"


def props_de_sesion(login_as):
    return datos_de_pagina(login_as("paciente").get("/mi/sesion"))["props"]


# ------------------------------------------------------------------------------------------------ el formulario
def test_el_alta_guarda_la_vision_y_la_audicion(kine_a, fake_db):
    r = kine_a.post("/pacientes/nuevo", data={**NUEVO, "vision": "ausente", "audicion": "reducida"})
    assert r.status_code == 302
    nuevo = fake_db.rows("Pacientes")[-1]
    assert (nuevo["nombre_completo"], nuevo["vision"], nuevo["audicion"]) == ("Rosa Soto", "ausente", "reducida")


def test_un_formulario_sin_los_campos_nuevos_vale_como_sin_dificultad(kine_a, fake_db):
    assert kine_a.post("/pacientes/nuevo", data=NUEVO).status_code == 302
    nuevo = fake_db.rows("Pacientes")[-1]
    assert nuevo["vision"] == "normal" and nuevo["audicion"] == "normal"


@pytest.mark.parametrize("campo", ["vision", "audicion"])
def test_un_valor_que_no_es_un_nivel_se_rechaza_con_un_mensaje_claro(kine_a, fake_db, campo):
    antes = len(fake_db.rows("Pacientes"))
    r = kine_a.post("/pacientes/nuevo", data={**NUEVO, campo: "ciego"})
    assert r.status_code == 400 and len(fake_db.rows("Pacientes")) == antes
    assert "Selecciona cuánto" in texto(r)


def test_se_puede_editar_el_perfil_de_un_paciente_y_solo_el_kinesiologo_a_cargo(kine_a, login_as, fake_db):
    datos = {**NUEVO, "nombrePaciente": "María González", "fechaNacimiento": "1948-03-14", "fkIdLimitacion": "7", "vision": "reducida", "audicion": "ausente"}
    assert kine_a.post("/paciente/1/editar", data=datos).status_code == 302
    p = fake_db.rows("Pacientes")[0]
    assert (p["vision"], p["audicion"]) == ("reducida", "ausente")
    assert login_as("kineb").post("/paciente/1/editar", data={**datos, "vision": "normal"}).status_code == 403
    assert fake_db.rows("Pacientes")[0]["vision"] == "reducida"


def test_el_formulario_ofrece_las_tres_opciones_de_cada_sentido(kine_a):
    t = texto(kine_a.get("/pacientes/nuevo"))
    for etiqueta in ("Ve con normalidad", "Baja visión", "No ve", "Oye con normalidad", "Oye con dificultad", "No oye"):
        assert etiqueta in t, etiqueta
    props = datos_de_pagina(kine_a.get("/pacientes/nuevo"))["props"]
    assert props["valores"]["vision"] == "normal" and props["valores"]["audicion"] == "normal"


def test_la_ficha_muestra_la_vision_y_la_audicion_y_el_formulario_de_edicion_las_trae_marcadas(kine_a, fake_db):
    fake_db.rows("Pacientes")[0].update(vision="ausente", audicion="reducida")
    t = texto(kine_a.get(FICHA))
    assert "Visión" in t and "No ve" in t and "Audición" in t and "Oye con dificultad" in t
    props = datos_de_pagina(kine_a.get("/paciente/1/editar"))["props"]
    assert props["val_paciente"]["vision"] == "ausente" and props["val_paciente"]["audicion"] == "reducida"


def test_una_ficha_antigua_sin_los_campos_se_muestra_como_sin_dificultad(kine_a, fake_db):
    fake_db.rows("Pacientes")[0].pop("vision", None)
    t = texto(kine_a.get(FICHA))
    assert "Ve con normalidad" in t and "Oye con normalidad" in t


# ------------------------------------------------------------------------------------------------ avisos al kinesiologo
def test_en_el_programa_se_avisa_a_quien_no_ve_y_tiene_equilibrio_en_su_plan(kine_a, fake_db):
    fake_db.rows("Ejercicios")[0]["tipo"] = "equilibrio"
    fake_db.rows("Pacientes")[0]["vision"] = "ausente"
    asignar(fake_db, 1)
    t = texto(kine_a.get(PROGRAMA))
    assert "No ve y su plan incluye ejercicios de equilibrio" in t and "no lo impide" in t


def test_sin_limitaciones_sensoriales_el_programa_no_trae_avisos_de_este_tipo(kine_a, fake_db):
    asignar(fake_db, 1)
    assert datos_de_pagina(kine_a.get(PROGRAMA))["props"]["programa"]["avisos_sensoriales"] == []


def test_quien_no_ve_ni_oye_recibe_el_aviso_de_sesion_acompanada(kine_a, fake_db):
    fake_db.rows("Pacientes")[0].update(vision="ausente", audicion="ausente")
    assert "No ve ni oye" in texto(kine_a.get(PROGRAMA))


# ------------------------------------------------------------------------------------------------ la pantalla de la persona
def test_con_los_dos_sentidos_normales_la_pantalla_recibe_exactamente_lo_de_siempre(login_as, mundo):
    p = props_de_sesion(login_as)
    a = p["ayudas"]
    assert p["voz"] is True and a["voz"] is True and a["vision"] == "normal" and a["audicion"] == "normal"
    assert not any(a[k] for k in ("leer_instrucciones", "guia_encuadre", "manejo_sin_pantalla", "avisos_visuales", "texto_grande", "acompanante"))


def test_quien_no_ve_recibe_lectura_encuadre_y_manejo_sin_pantalla(login_as, mundo):
    mundo.rows("Pacientes")[0]["vision"] = "ausente"
    a = props_de_sesion(login_as)["ayudas"]
    assert a["leer_instrucciones"] and a["guia_encuadre"] and a["manejo_sin_pantalla"] and not a["texto_grande"]


def test_quien_ve_poco_recibe_letra_grande(login_as, mundo):
    mundo.rows("Pacientes")[0]["vision"] = "reducida"
    t = texto(login_as("paciente").get("/mi/sesion"))
    a = datos_de_pagina(login_as("paciente").get("/mi/sesion"))["props"]["ayudas"]
    assert a["texto_grande"] and not a["leer_instrucciones"] and 'data-texto-grande="1"' in t


def test_quien_no_oye_no_usa_la_voz_y_ve_los_avisos_grandes(login_as, mundo):
    mundo.rows("Pacientes")[0]["audicion"] = "ausente"
    r = login_as("paciente").get("/mi/sesion")
    p = datos_de_pagina(r)["props"]
    assert p["voz"] is False and p["ayudas"]["avisos_visuales"] and 'data-ayuda-visual="1"' in texto(r)


def test_la_voz_que_el_kinesiologo_apago_se_respeta_aunque_la_persona_no_vea(login_as, mundo):
    mundo.rows("Pacientes")[0].update(vision="ausente", guia_por_voz=False)
    p = props_de_sesion(login_as)
    assert p["voz"] is False and not p["ayudas"]["leer_instrucciones"] and not p["ayudas"]["guia_encuadre"]


def test_quien_no_ve_ni_oye_ve_el_aviso_de_que_la_sesion_se_hace_acompanada(login_as, mundo):
    mundo.rows("Pacientes")[0].update(vision="ausente", audicion="ausente")
    c = login_as("paciente")
    assert "se hace con alguien que acompañe" in texto(c.get("/mi/sesion"))
    assert datos_de_pagina(c.get("/mi"))["props"]["acompanante"] is True


def test_sin_limitaciones_sensoriales_no_hay_aviso_de_acompanante_ni_marcas_de_ayuda(login_as, mundo):
    c = login_as("paciente")
    t = texto(c.get("/mi/sesion"))
    assert "acompañe" not in t and "data-ayuda-visual" not in t and "data-texto-grande" not in t
    assert datos_de_pagina(c.get("/mi"))["props"]["acompanante"] is False


def test_las_ayudas_son_de_cada_persona_y_nadie_ve_las_de_otra(login_as, mundo):
    mundo.rows("Pacientes")[1]["vision"] = "ausente"                      # otra persona del mismo kinesiologo
    assert props_de_sesion(login_as)["ayudas"]["vision"] == "normal"
