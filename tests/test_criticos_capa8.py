"""Errores de usuario críticos hallados el 28/12/2026 («capa 8»): cada prueba reproduce uno y queda como regresión."""

import re

from tests.conftest import CLAVES, CODIGO_PACIENTE, dar_acceso_al_paciente, datos_de_pagina, login, texto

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
