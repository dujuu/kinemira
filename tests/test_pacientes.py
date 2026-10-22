"""Pacientes, sesiones y rutinas: autorizacion por propiedad, validacion y CRUD."""

from datetime import date, timedelta

import pytest

from tests.conftest import KINE_A, KINE_B, texto

# Ids del fake (ver conftest): pacientes 1,2 -> A; 3 -> B. Sesiones 1 -> p1, 2 -> p3.
# Rutinas 1 -> p1, 2 -> p3, 3 -> p2.

PACIENTE_OK = {"nombrePaciente": "Nueva Persona", "fechaNacimiento": "1950-02-02", "genero": "femenino",
               "fkIdLimitacion": "1", "peso": "61,5", "estatura": "1,60"}


def flashes(client):
    with client.session_transaction() as s:
        return [m for _, m in s.get("_flashes", [])]


def ids(fake_db, tabla, pk="id"):
    return [f[pk] for f in fake_db.rows(tabla)]


# --------------------------------------------------------------- autorizacion
def test_listado_solo_pacientes_propios(kine_a, kine_b):
    t = texto(kine_a.get("/pacientes"))
    assert "María González" in t and "José Pérez" in t and "Pedro Ajeno" not in t
    t = texto(kine_b.get("/pacientes"))
    assert "Pedro Ajeno" in t and "María" not in t and "José" not in t


def test_busqueda_vacia_no_rompe(kine_a):
    assert kine_a.get("/pacientes?q=zzzz").status_code == 200
    assert kine_a.get("/pacientes?q=%25%2C()").status_code == 200


def test_admin_403_en_pacientes_y_fichas(admin):
    for ruta in ("/pacientes", "/pacientes/nuevo", "/paciente/1", "/kinesiologo_main", "/sesion/1/editar",
                 "/seleccionar_ejercicio/1"):
        assert admin.get(ruta).status_code == 403, ruta


def test_anonimo_redirige(client):
    for ruta in ("/pacientes", "/paciente/1", "/pacientes/nuevo", "/video_template"):
        r = client.get(ruta)
        assert r.status_code == 302 and "/login" in r.headers["Location"], ruta


@pytest.mark.parametrize("ruta", [
    "/paciente/3", "/paciente/3?pestana=sesiones", "/paciente/3?pestana=rutinas", "/paciente/3/editar",
    "/sesion/2/editar", "/seleccionar_ejercicio/2", "/listar_pacientes/3", "/info_paciente/3",
    "/editar_paciente/3", "/eliminar_paciente/3", "/listar_sesiones/3", "/editar_sesion/2",
    "/eliminar_sesion/2/3", "/crear_rutina/3", "/eliminar_rutina/2/3",
])
def test_kine_a_recibe_403_en_recursos_de_b_por_get(kine_a, ruta):
    assert kine_a.get(ruta).status_code == 403


def test_kine_a_no_puede_escribir_en_recursos_de_b(kine_a, fake_db):
    antes = {t: [dict(f) for f in fake_db.rows(t)] for t in ("Pacientes", "Sesiones", "Rutinas")}
    valida_sesion = {"fecha": "2026-10-01", "objetivo": "x", "evaluacion": "No logrado"}
    valida_rutina = {"tituloRutina": "R", "objetivoRutina": "salud", "tiempoRutina": "30"}
    assert kine_a.post("/paciente/3/editar", data={**PACIENTE_OK}).status_code == 403
    assert kine_a.post("/paciente/3/eliminar").status_code == 403
    assert kine_a.post("/paciente/3/sesiones", data=valida_sesion).status_code == 403
    assert kine_a.post("/paciente/3/rutinas", data=valida_rutina).status_code == 403
    assert kine_a.post("/sesion/2/editar", data=valida_sesion).status_code == 403
    assert kine_a.post("/sesion/2/eliminar").status_code == 403
    assert kine_a.post("/rutina/2/eliminar").status_code == 403
    for t, filas in antes.items():
        assert fake_db.rows(t) == filas, t


def test_listar_pacientes_propio_redirige_y_ajeno_403(kine_a):
    r = kine_a.get(f"/listar_pacientes/{KINE_A}")
    assert r.status_code == 302 and r.headers["Location"].endswith("/pacientes")
    assert kine_a.get(f"/listar_pacientes/{KINE_B}").status_code == 403


def test_recursos_inexistentes_404(kine_a):
    for ruta in ("/paciente/99", "/paciente/99/editar", "/sesion/99/editar", "/seleccionar_ejercicio/99",
                 "/info_paciente/99", "/no-existe"):
        assert kine_a.get(ruta).status_code == 404, ruta
    assert kine_a.post("/rutina/99/eliminar").status_code == 404
    assert kine_a.post("/paciente/99/eliminar").status_code == 404


def test_pagina_403_y_404_tienen_copy_amigable(kine_a):
    assert "No tienes permiso" in texto(kine_a.get("/paciente/3"))
    t = texto(kine_a.get("/paciente/99"))
    assert "No encontramos esta página" in t and "Traceback" not in t


# ---------------------------------------------- rutas legadas por GET sin efecto
def test_rutas_legadas_get_no_eliminan(kine_a, fake_db):
    antes = {t: len(fake_db.rows(t)) for t in ("Pacientes", "Sesiones", "Rutinas")}
    for ruta in ("/eliminar_paciente/2", "/eliminar_sesion/1/1", "/eliminar_rutina/1/1"):
        r = kine_a.get(ruta)
        assert r.status_code in (302, 405), ruta
    assert {t: len(fake_db.rows(t)) for t in antes} == antes


def test_rutas_de_eliminacion_solo_post(kine_a, fake_db):
    for ruta in ("/paciente/1/eliminar", "/sesion/1/eliminar", "/rutina/1/eliminar"):
        assert kine_a.get(ruta).status_code == 405, ruta
    assert len(fake_db.rows("Pacientes")) == 3 and len(fake_db.rows("Sesiones")) == 2


def test_rutas_legadas_redirigen_a_la_ficha(kine_a):
    esperado = {
        "/info_paciente/1": "/paciente/1",
        "/listar_sesiones/1": "/paciente/1?pestana=sesiones",
        "/crear_rutina/1": "/paciente/1?pestana=rutinas",
        "/editar_paciente/1": "/paciente/1/editar",
        "/editar_sesion/1": "/sesion/1/editar",
        "/eliminar_paciente/1": "/paciente/1",
    }
    for ruta, destino in esperado.items():
        r = kine_a.get(ruta)
        assert r.status_code == 302 and r.headers["Location"].endswith(destino), ruta


# ----------------------------------------------------------------------- alta
@pytest.mark.parametrize("cambios,mensaje", [
    ({"peso": "5"}, "entre 20 y 300 kg"),
    ({"peso": "301"}, "entre 20 y 300 kg"),
    ({"peso": "abc"}, "entre 20 y 300 kg"),
    ({"estatura": "3"}, "entre 1,00 y 2,20 m"),
    ({"estatura": "0,99"}, "entre 1,00 y 2,20 m"),
    ({"fechaNacimiento": (date.today() + timedelta(days=1)).isoformat()}, "no puede ser futura"),
    ({"fechaNacimiento": "1850-01-01"}, "fecha de nacimiento válida"),
    ({"fechaNacimiento": "14/03/1948"}, "fecha de nacimiento válida"),
    ({"fechaNacimiento": ""}, "Ingresa la fecha de nacimiento."),
    ({"genero": "otro"}, "Selecciona el género."),
    ({"genero": ""}, "Selecciona el género."),
    ({"nombrePaciente": ""}, "Ingresa el nombre del paciente."),
    ({"nombrePaciente": "n" * 101}, "no puede superar"),
])
def test_alta_invalida_400_y_no_guarda(kine_a, fake_db, cambios, mensaje):
    r = kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, **cambios})
    assert r.status_code == 400
    assert mensaje in texto(r)
    assert len(fake_db.rows("Pacientes")) == 3


def test_alta_invalida_conserva_valores_y_flash(kine_a):
    r = kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, "peso": "5"})
    # El flash se muestra en la propia respuesta 400 (no queda pendiente en la sesion).
    assert 'value="5"' in texto(r) and "Nueva Persona" in texto(r)
    assert "Revisa los campos marcados." in texto(r)


def test_alta_valida_redirige_a_ficha_y_crea_fila(kine_a, fake_db):
    r = kine_a.post("/pacientes/nuevo", data=PACIENTE_OK)
    nuevo = fake_db.rows("Pacientes")[-1]
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/paciente/{nuevo['id_paciente']}")
    assert nuevo["nombre_completo"] == "Nueva Persona" and nuevo["peso"] == 61.5 and nuevo["estatura"] == 1.6
    assert "Paciente registrado: Nueva Persona." in flashes(kine_a)
    assert kine_a.get(r.headers["Location"]).status_code == 200


def test_alta_el_duenio_es_el_usuario_aunque_el_form_envie_otro(kine_a, fake_db):
    kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, "fkIdKinesiologo": str(KINE_B)})
    assert fake_db.rows("Pacientes")[-1]["fk_id_kinesiologo"] == KINE_A
    assert "Nueva Persona" in texto(kine_a.get("/pacientes"))


def test_alta_con_peso_y_estatura_opcionales(kine_a, fake_db):
    kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, "peso": "", "estatura": ""})
    n = fake_db.rows("Pacientes")[-1]
    assert n["peso"] is None and n["estatura"] is None


def test_alta_get_200(kine_a):
    assert kine_a.get("/pacientes/nuevo").status_code == 200


# --------------------------------------------------------------------- edicion
def test_editar_no_cambia_el_duenio(kine_a, fake_db):
    r = kine_a.post("/paciente/1/editar", data={
        "nombrePaciente": "María G.", "fechaNacimiento": "1948-03-14", "genero": "femenino",
        "fkIdLimitacion": "7", "peso": "63", "estatura": "1,55", "fkIdKinesiologo": str(KINE_B)})
    p = fake_db.rows("Pacientes")[0]
    assert r.status_code == 302 and r.headers["Location"].endswith("/paciente/1")
    assert p["fk_id_kinesiologo"] == KINE_A and p["nombre_completo"] == "María G." and p["peso"] == 63
    # Sigue siendo accesible para A y no para B.
    assert kine_a.get("/paciente/1").status_code == 200


def test_editar_invalido_400_no_modifica(kine_a, fake_db):
    r = kine_a.post("/paciente/1/editar", data={
        "nombrePaciente": "X", "fechaNacimiento": "2999-01-01", "genero": "otro", "peso": "400", "estatura": "0,5"})
    assert r.status_code == 400 and fake_db.rows("Pacientes")[0]["nombre_completo"] == "María González"


def test_editar_get_precarga_sin_campo_de_duenio(kine_a):
    r = kine_a.get("/paciente/1/editar")
    t = texto(r)
    assert r.status_code == 200 and "fkIdKinesiologo" not in t and 'value="62,5"' in t


# ----------------------------------------------------------------------- ficha
@pytest.mark.parametrize("q", ["", "?pestana=datos", "?pestana=sesiones", "?pestana=rutinas", "?pestana=basura",
                               "?pestana=", "?pestana=../../etc"])
def test_ficha_con_pestanas(kine_a, q):
    assert kine_a.get("/paciente/1" + q).status_code == 200


def test_pestana_invalida_cae_a_datos(kine_a):
    base = texto(kine_a.get("/paciente/1"))
    assert texto(kine_a.get("/paciente/1?pestana=basura")) == base


def test_ficha_datos_formateados(kine_a):
    t = texto(kine_a.get("/paciente/1"))
    assert "62,5 kg" in t and "1,55 m" in t and "Femenino" in t and "María González" in t


def test_ficha_sesiones_y_empty_state(kine_a):
    t = texto(kine_a.get("/paciente/1?pestana=sesiones"))
    assert "Equilibrio" in t and "No logrado" in t and "Ajena" not in t
    assert "Aún no hay sesiones registradas" in texto(kine_a.get("/paciente/2?pestana=sesiones"))


def test_rutinas_de_la_ficha_solo_del_paciente(kine_a):
    t1 = texto(kine_a.get("/paciente/1?pestana=rutinas"))
    assert "RutinaDeMaria" in t1 and "RutinaAjenaXYZ" not in t1 and "RutinaDeJose" not in t1
    t2 = texto(kine_a.get("/paciente/2?pestana=rutinas"))
    assert "RutinaDeJose" in t2 and "RutinaDeMaria" not in t2 and "RutinaAjenaXYZ" not in t2


# --------------------------------------------------------------------- sesiones
SESION_OK = {"fecha": "2026-10-01", "objetivo": "Marcha", "evaluacion": "Cumple las expectativas", "comentarios": "ok"}


def test_sesion_valida_se_crea_en_el_paciente_de_la_url(kine_a, fake_db):
    r = kine_a.post("/paciente/1/sesiones", data={**SESION_OK, "fk_id_paciente": "3"})
    s = fake_db.rows("Sesiones")[-1]
    assert r.status_code == 302 and r.headers["Location"].endswith("/paciente/1?pestana=sesiones")
    assert s["fk_id_paciente"] == 1 and s["objetivo"] == "Marcha"
    assert "Sesión registrada." in flashes(kine_a)


@pytest.mark.parametrize("cambios,mensaje", [
    ({"fecha": ""}, "Ingresa la fecha de la sesión."),
    ({"fecha": "ayer"}, "Ingresa una fecha válida."),
    ({"objetivo": ""}, "Ingresa el objetivo de la sesión."),
    ({"evaluacion": ""}, "Selecciona una evaluación."),
    ({"evaluacion": "Excelente"}, "Selecciona una evaluación."),
    ({"comentarios": "c" * 1001}, "no pueden superar"),
])
def test_sesion_invalida_400_y_no_guarda(kine_a, fake_db, cambios, mensaje):
    r = kine_a.post("/paciente/1/sesiones", data={**SESION_OK, **cambios})
    assert r.status_code == 400 and mensaje in texto(r) and len(fake_db.rows("Sesiones")) == 2


def test_sesion_editar_no_cambia_de_paciente(kine_a, fake_db):
    assert kine_a.get("/sesion/1/editar").status_code == 200
    r = kine_a.post("/sesion/1/editar", data={**SESION_OK, "objetivo": "Marcha 2", "idPaciente": "3"})
    s = fake_db.rows("Sesiones")[0]
    assert r.status_code == 302 and s["objetivo"] == "Marcha 2" and s["fk_id_paciente"] == 1
    assert kine_a.post("/sesion/1/editar", data={"fecha": "x"}).status_code == 400


def test_sesion_eliminar(kine_a, fake_db):
    r = kine_a.post("/sesion/1/eliminar")
    assert r.status_code == 302 and 1 not in ids(fake_db, "Sesiones") and 2 in ids(fake_db, "Sesiones")
    assert "Sesión eliminada." in flashes(kine_a)


# ---------------------------------------------------------------------- rutinas
RUTINA_OK = {"tituloRutina": "Nueva", "objetivoRutina": "fuerza", "tiempoRutina": "45", "notasRutina": "n"}


def test_rutina_valida_se_crea_en_el_paciente_de_la_url(kine_a, fake_db):
    r = kine_a.post("/paciente/1/rutinas", data={**RUTINA_OK, "fk_id_paciente": "3"})
    ru = fake_db.rows("Rutinas")[-1]
    assert r.status_code == 302 and r.headers["Location"].endswith("/paciente/1?pestana=rutinas")
    assert ru["fk_id_paciente"] == 1 and ru["duracion"] == 45 and ru["titulo"] == "Nueva"
    assert "Rutina creada." in flashes(kine_a)


@pytest.mark.parametrize("cambios,mensaje", [
    ({"tituloRutina": ""}, "Ingresa el título de la rutina."),
    ({"objetivoRutina": "x"}, "Selecciona un objetivo."),
    ({"tiempoRutina": "4"}, "entre 5 y 300"),
    ({"tiempoRutina": "301"}, "entre 5 y 300"),
    ({"tiempoRutina": "abc"}, "entre 5 y 300"),
    ({"tiempoRutina": ""}, "Ingresa la duración en minutos."),
    ({"notasRutina": "n" * 501}, "no pueden superar"),
])
def test_rutina_invalida_400_y_no_guarda(kine_a, fake_db, cambios, mensaje):
    r = kine_a.post("/paciente/1/rutinas", data={**RUTINA_OK, **cambios})
    assert r.status_code == 400 and mensaje in texto(r) and len(fake_db.rows("Rutinas")) == 3


@pytest.mark.parametrize("duracion", ["5", "300"])
def test_rutina_duracion_en_los_limites(kine_a, fake_db, duracion):
    r = kine_a.post("/paciente/1/rutinas", data={**RUTINA_OK, "tiempoRutina": duracion})
    assert r.status_code == 302


def test_rutina_eliminar(kine_a, fake_db):
    r = kine_a.post("/rutina/1/eliminar")
    assert r.status_code == 302 and 1 not in ids(fake_db, "Rutinas") and len(fake_db.rows("Rutinas")) == 2
    assert "Rutina eliminada." in flashes(kine_a)


def test_seleccionar_ejercicio_propio(kine_a):
    r = kine_a.get("/seleccionar_ejercicio/1")
    assert r.status_code == 200 and "Sentadilla" in texto(r)


# ------------------------------------------------------------------- eliminacion
def test_eliminar_paciente_es_borrado_logico_y_conserva_el_historial(kine_a, fake_db):
    r = kine_a.post("/paciente/1/eliminar")
    assert r.status_code == 302 and r.headers["Location"].endswith("/pacientes")
    paciente = next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)
    assert paciente["activo"] is False and paciente["inactivado_por"] == KINE_A and paciente["inactivado_en"]
    # La ficha sigue en la base con su historial; los demas pacientes no cambian.
    assert any(f["fk_id_paciente"] == 1 for f in fake_db.rows("Sesiones"))
    assert any(f["fk_id_paciente"] == 1 for f in fake_db.rows("Rutinas"))
    assert [p["activo"] for p in fake_db.rows("Pacientes") if p["id_paciente"] != 1] == [True, True]
    assert "Paciente eliminado: María González. Su historial clínico se conserva." in flashes(kine_a)


def test_paciente_dado_de_baja_no_aparece_en_la_lista(kine_a):
    kine_a.post("/paciente/1/eliminar")
    kine_a.get("/pacientes")                      # consume el aviso, que nombra al paciente
    assert "María González" not in texto(kine_a.get("/pacientes"))


def test_alta_de_paciente_guarda_quien_lo_creo(kine_a, fake_db):
    kine_a.post("/pacientes/nuevo", data=PACIENTE_OK)
    assert fake_db.rows("Pacientes")[-1]["creado_por"] == KINE_A


def test_ficha_eliminada_da_404(kine_a):
    kine_a.post("/paciente/1/eliminar")
    assert kine_a.get("/paciente/1").status_code == 404


# ------------------------------------------------------------------------ varios
def test_video_template_kine_200(kine_a):
    assert kine_a.get("/video_template").status_code == 200


def test_kinesiologo_main_200(kine_a):
    assert kine_a.get("/kinesiologo_main").status_code == 200


# ------------------------------------------------- HU-06: limitacion fisica del catalogo
def test_el_formulario_ofrece_el_catalogo_vigente_y_no_las_inactivas(kine_a):
    t = texto(kine_a.get("/pacientes/nuevo"))
    assert "Ninguna" in t and "Silla de ruedas" in t and "Antigua" not in t


def test_alta_guarda_la_limitacion_elegida_y_no_un_valor_fijo(kine_a, fake_db):
    r = kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, "fkIdLimitacion": "7"})
    assert r.status_code == 302 and fake_db.rows("Pacientes")[-1]["fk_id_limitacion"] == 7


@pytest.mark.parametrize("valor", ["", "999", "8", "abc"])   # vacia, inexistente, inactiva, basura
def test_alta_rechaza_una_limitacion_que_no_es_del_catalogo(kine_a, fake_db, valor):
    antes = len(fake_db.rows("Pacientes"))
    r = kine_a.post("/pacientes/nuevo", data={**PACIENTE_OK, "fkIdLimitacion": valor})
    assert r.status_code == 400 and len(fake_db.rows("Pacientes")) == antes
    assert "limitación" in texto(r).lower()


def test_la_edicion_cambia_la_limitacion_y_redirige_a_la_ficha(kine_a, fake_db):
    r = kine_a.post("/paciente/2/editar", data={**PACIENTE_OK, "nombrePaciente": "José P.", "fkIdLimitacion": "7"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/paciente/2")   # antes terminaba en pantalla de error
    assert fake_db.rows("Pacientes")[1]["fk_id_limitacion"] == 7
    assert kine_a.get("/paciente/2").status_code == 200


def test_editar_precarga_la_limitacion_actual_y_la_ficha_la_muestra(kine_a):
    assert '<option value="7" selected>' in texto(kine_a.get("/paciente/1/editar"))
    assert "Silla de ruedas" in texto(kine_a.get("/paciente/1"))


# ------------------------------------------------------ HU-02: editar una rutina existente
RUTINA_EDITADA = {"tituloRutina": "Rutina ajustada", "objetivoRutina": "fuerza", "tiempoRutina": "45", "notasRutina": "Más suave"}


def test_la_pantalla_de_edicion_precarga_los_datos_de_la_rutina(kine_a):
    r = kine_a.get("/rutina/1/editar")
    t = texto(r)
    assert r.status_code == 200 and 'value="RutinaDeMaria"' in t and '<option value="salud" selected>' in t


def test_editar_guarda_los_cambios_y_vuelve_a_las_rutinas(kine_a, fake_db):
    r = kine_a.post("/rutina/1/editar", data=RUTINA_EDITADA)
    assert r.status_code == 302 and r.headers["Location"].endswith("/paciente/1?pestana=rutinas")
    rutina = fake_db.rows("Rutinas")[0]
    assert (rutina["titulo"], rutina["objetivo"], rutina["duracion"]) == ("Rutina ajustada", "fuerza", 45)
    assert rutina["fk_id_paciente"] == 1                       # no cambia de paciente
    assert "Rutina actualizada." in flashes(kine_a)


def test_editar_con_datos_invalidos_no_modifica_nada(kine_a, fake_db):
    r = kine_a.post("/rutina/1/editar", data={**RUTINA_EDITADA, "tituloRutina": " ", "tiempoRutina": "2"})
    assert r.status_code == 400 and fake_db.rows("Rutinas")[0]["titulo"] == "RutinaDeMaria"
    assert "Ingresa el título de la rutina." in texto(r)


def test_editar_una_rutina_ajena_da_403_y_una_inexistente_404(kine_a, fake_db):
    assert kine_a.post("/rutina/2/editar", data=RUTINA_EDITADA).status_code == 403
    assert kine_a.get("/rutina/2/editar").status_code == 403
    assert kine_a.get("/rutina/99/editar").status_code == 404
    assert fake_db.rows("Rutinas")[1]["titulo"] == "RutinaAjenaXYZ"


def test_editar_una_rutina_en_uso_no_toca_sus_ejercicios_ni_los_resultados_registrados(kine_a, fake_db):
    fake_db.rows("Registros").append({"id": 1, "fk_id_paciente": 1, "fk_id_rutina": 1, "fk_id_ejercicio": 9,
                                      "repeticiones": 8, "motivo_fin": "finalizada"})
    antes = ([dict(i) for i in fake_db.rows("RutinaEjercicios")], [dict(r) for r in fake_db.rows("Registros")])
    kine_a.post("/rutina/1/editar", data=RUTINA_EDITADA)
    assert ([dict(i) for i in fake_db.rows("RutinaEjercicios")], [dict(r) for r in fake_db.rows("Registros")]) == antes


def test_la_edicion_queda_auditada_con_el_paciente(kine_a, fake_db):
    kine_a.post("/rutina/1/editar", data=RUTINA_EDITADA)
    evento = [e for e in fake_db.rows("Auditoria") if e["accion"] == "rutinas.editar"][-1]
    assert evento["paciente_id"] == 1 and evento["metodo"] == "POST"


def test_la_ficha_ofrece_editar_cada_rutina(kine_a):
    assert "/rutina/1/editar" in kine_a.get("/paciente/1?pestana=rutinas").get_data(as_text=True)
