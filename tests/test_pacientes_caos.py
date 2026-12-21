"""Pacientes y enlaces de acceso probados «como un usuario perdido» (T2): varios pacientes a la vez, enlaces que se
regeneran o revocan con la persona dentro, bajas con la sesion abierta, ids ajenos y datos raros."""

import re

import pytest

from tests.conftest import CLAVES, KINE_A, texto

BASE = {"fechaNacimiento": "1950-02-02", "genero": "femenino", "fkIdLimitacion": "1", "peso": "61,5", "estatura": "1,60"}


def _crear(kine, nombre, **extra):
    r = kine.post("/pacientes/nuevo", data={**BASE, "nombrePaciente": nombre, **extra})
    assert r.status_code == 302, (nombre, r.status_code)
    return int(re.search(r"/paciente/(\d+)", r.headers["Location"]).group(1))


def _codigo(kine, id_paciente):
    """Genera el acceso desde la ficha y devuelve el codigo canonico que ve el kinesiologo en pantalla."""
    r = kine.post(f"/paciente/{id_paciente}/acceso")
    assert r.status_code == 200, r.status_code
    m = re.search(r"/ingreso/([A-Z0-9]{10})", texto(r))
    assert m, "la respuesta no trae el enlace"
    return m.group(1)


def _paciente_dentro(app, codigo):
    c = app.test_client()
    assert c.get(f"/ingreso/{codigo}").status_code == 200
    r = c.post(f"/ingreso/{codigo}")
    assert r.status_code == 302 and r.headers["Location"].endswith("/mi"), r.status_code
    return c


def _activos(fake_db, id_paciente):
    return [a for a in fake_db.rows("AccesosPaciente") if a["fk_id_paciente"] == id_paciente and not a["revocado_en"]]


# ----------------------------------------------------------------------------- N pacientes a la vez
def test_muchos_pacientes_simultaneos_cada_uno_con_su_sesion_sin_cruce(app, fake_db, kine_a):
    nombres = [f"[T2] Paciente Numero{chr(65 + i)}" for i in range(8)]
    ids = [_crear(kine_a, n) for n in nombres]
    codigos = [_codigo(kine_a, i) for i in ids]
    assert len(set(codigos)) == 8
    navegadores = [_paciente_dentro(app, c) for c in codigos]            # los 8 estan dentro a la vez
    for nombre, nav in zip(nombres, navegadores):
        t = texto(nav.get("/mi"))
        assert "Hola, [T2]" in t
    # El kinesiologo sigue dentro y los ve a todos.
    lista = texto(kine_a.get("/pacientes"))
    assert all(n in lista for n in nombres)
    # Sin cruce: un paciente no alcanza rutas del personal ni la ficha de otro.
    for nav, i in zip(navegadores, ids):
        assert nav.get(f"/paciente/{i}").status_code in (302, 401, 403)
    # Revocar o regenerar a uno no toca a los demas.
    kine_a.post(f"/paciente/{ids[0]}/acceso/revocar")
    _codigo(kine_a, ids[1])
    assert navegadores[0].get("/mi").status_code != 200
    assert navegadores[1].get("/mi").status_code != 200
    for nav in navegadores[2:]:
        assert nav.get("/mi").status_code == 200


# ----------------------------------------------------------------------------- regenerar / revocar con la persona dentro
def test_regenerar_el_enlace_cierra_la_sesion_del_codigo_anterior(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Regenera")
    viejo = _codigo(kine_a, i)
    dentro = _paciente_dentro(app, viejo)
    assert dentro.get("/mi").status_code == 200
    nuevo = _codigo(kine_a, i)
    assert nuevo != viejo and len(_activos(fake_db, i)) == 1
    r = dentro.get("/mi")
    assert r.status_code == 302 and "/ingreso" in r.headers["Location"] or "/login" in r.headers["Location"]
    assert _paciente_dentro(app, nuevo).get("/mi").status_code == 200       # y con el codigo nuevo entra


def test_revocar_el_acceso_cierra_la_sesion_abierta(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Revoca")
    dentro = _paciente_dentro(app, _codigo(kine_a, i))
    assert dentro.get("/mi").status_code == 200
    assert kine_a.post(f"/paciente/{i}/acceso/revocar").status_code == 302
    assert kine_a.post(f"/paciente/{i}/acceso/revocar").status_code == 302       # dos veces seguidas: sin error
    assert dentro.get("/mi").status_code == 302
    assert _activos(fake_db, i) == []


def test_acceso_caducado_cierra_la_sesion_abierta(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Caduca")
    dentro = _paciente_dentro(app, _codigo(kine_a, i))
    fake_db.rows("AccesosPaciente")[-1]["expira_en"] = "2020-01-01T00:00:00+00:00"
    assert dentro.get("/mi").status_code == 302


def test_generar_dos_veces_seguidas_deja_un_solo_codigo_activo(fake_db, kine_a):
    i = _crear(kine_a, "[T2] Doble")
    a, b = _codigo(kine_a, i), _codigo(kine_a, i)
    assert a != b and len(_activos(fake_db, i)) == 1
    assert len([u for u in fake_db.rows("Usuarios") if u.get("fk_id_paciente") == i]) == 1


def test_enlace_inventado_largo_o_con_caracteres_raros_no_da_500(app):
    c = app.test_client()
    for codigo in ("ZZZZZZZZZZ", "x" * 3000, "%E2%9C%93%F0%9F%98%80", "<script>alert(1)<%2Fscript>", "..%2f..%2fetc", "ABCDE-FGHJK"):
        for metodo in (c.get, c.post):
            r = metodo(f"/ingreso/{codigo}")
            assert r.status_code in (401, 404, 414), (codigo[:20], r.status_code)


def test_dos_personas_con_el_mismo_enlace_entran_las_dos(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Compartido")
    codigo = _codigo(kine_a, i)
    a, b = _paciente_dentro(app, codigo), _paciente_dentro(app, codigo)
    assert a.get("/mi").status_code == 200 and b.get("/mi").status_code == 200


# ----------------------------------------------------------------------------- baja del paciente
def test_dar_de_baja_cierra_la_sesion_y_deja_el_acceso_sin_efecto(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Baja")
    codigo = _codigo(kine_a, i)
    dentro = _paciente_dentro(app, codigo)
    assert kine_a.post(f"/paciente/{i}/eliminar").status_code == 302
    assert kine_a.post(f"/paciente/{i}/eliminar").status_code == 404           # dos veces: ya no existe
    assert dentro.get("/mi").status_code == 302
    assert app.test_client().post(f"/ingreso/{codigo}").status_code == 401
    assert _activos(fake_db, i) == []                                           # no queda un codigo vivo de una ficha dada de baja
    assert kine_a.post(f"/paciente/{i}/acceso").status_code == 404
    assert kine_a.get(f"/paciente/{i}").status_code == 404
    assert "[T2] Baja" not in texto(kine_a.get("/pacientes"))


# ----------------------------------------------------------------------------- ids y roles
def test_ids_ajenos_inexistentes_o_absurdos(kine_a, kine_b, fake_db):
    for ruta in ("/paciente/3", "/paciente/3/editar"):
        assert kine_a.get(ruta).status_code == 403
    for metodo in ("acceso", "acceso/revocar", "eliminar"):
        assert kine_a.post(f"/paciente/3/{metodo}").status_code == 403
    assert len(fake_db.rows("AccesosPaciente")) == 0 and fake_db.rows("Pacientes")[2]["activo"] is True
    for i in (0, 9999, -1, 99999999999999999999):
        assert kine_a.get(f"/paciente/{i}").status_code == 404
        assert kine_a.post(f"/paciente/{i}/acceso").status_code in (404, 405)
    assert kine_a.get("/paciente/abc").status_code == 404


def test_el_paciente_no_toca_rutas_del_personal(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Rol")
    dentro = _paciente_dentro(app, _codigo(kine_a, i))
    for ruta in ("/pacientes", f"/paciente/{i}", "/pacientes/nuevo", "/kinesiologo_main"):
        assert dentro.get(ruta).status_code in (302, 401, 403), ruta
    for ruta in (f"/paciente/{i}/acceso", f"/paciente/{i}/acceso/revocar", f"/paciente/{i}/eliminar"):
        assert dentro.post(ruta).status_code in (302, 401, 403), ruta
    assert len(_activos(fake_db, i)) == 1


# ----------------------------------------------------------------------------- datos raros
@pytest.mark.parametrize("extra, esperado", [
    ({"nombrePaciente": ""}, 400), ({"nombrePaciente": "     "}, 400), ({"nombrePaciente": "n" * 5000}, 400),
    ({"peso": "-5"}, 400), ({"peso": "0"}, 400), ({"estatura": "0"}, 400), ({"peso": "abc"}, 400), ({"peso": "1e999"}, 400),
    ({"fechaNacimiento": "2999-01-01"}, 400), ({"fechaNacimiento": "1950-02-30"}, 400), ({"fechaNacimiento": "0000-00-00"}, 400),
    ({"fkIdLimitacion": "99"}, 400), ({"fkIdLimitacion": "8"}, 400), ({"fkIdLimitacion": "1' OR '1'='1"}, 400),
    ({"nombrePaciente": "<script>alert(1)</script> 😀 \"O'Brien\""}, 302),
    ({"nombrePaciente": "[T2] Ñandú \u200b\u202e raro"}, 302),
])
def test_formulario_de_paciente_con_datos_raros(kine_a, fake_db, extra, esperado):
    antes = len(fake_db.rows("Pacientes"))
    r = kine_a.post("/pacientes/nuevo", data={**BASE, "nombrePaciente": "[T2] X", **extra})
    assert r.status_code == esperado, (extra, r.status_code)
    assert len(fake_db.rows("Pacientes")) == antes + (1 if esperado == 302 else 0)
    if esperado == 302:
        assert "<script>alert" not in texto(kine_a.get("/pacientes"))


def test_paciente_duplicado_se_permite_pero_cada_uno_es_independiente(kine_a, fake_db):
    a, b = _crear(kine_a, "[T2] Gemelo"), _crear(kine_a, "[T2] Gemelo")
    assert a != b
    assert texto(kine_a.get("/pacientes")).count("[T2] Gemelo") >= 2


def test_el_cliente_no_puede_cambiar_el_duenio_al_crear_ni_al_editar(kine_a, kine_b, fake_db):
    i = _crear(kine_a, "[T2] Duenio", fkIdKinesiologo="3", fk_id_kinesiologo="3", creado_por="3", activo="false")
    fila = next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == i)
    assert fila["fk_id_kinesiologo"] == KINE_A and fila.get("activo", True) is True
    r = kine_a.post(f"/paciente/{i}/editar", data={**BASE, "nombrePaciente": "[T2] Duenio", "fk_id_kinesiologo": "3"})
    assert r.status_code == 302 and fila["fk_id_kinesiologo"] == KINE_A


def test_casilla_de_video_solo_autoriza_con_valor_explicito(kine_a, fake_db):
    i = _crear(kine_a, "[T2] Video", autorizaVideo="y")
    fila = next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == i)
    assert fila["autoriza_video"] is True and fila["autoriza_video_en"]
    kine_a.post(f"/paciente/{i}/editar", data={**BASE, "nombrePaciente": "[T2] Video"})      # sin casilla = retira
    assert fila["autoriza_video"] is False
    kine_a.post(f"/paciente/{i}/editar", data={**BASE, "nombrePaciente": "[T2] Video", "autorizaVideo": "quizas"})
    assert fila["autoriza_video"] is False


def test_el_kinesiologo_sigue_dentro_cuando_un_paciente_entra_en_su_navegador(app, fake_db, kine_a):
    i = _crear(kine_a, "[T2] Mismo navegador")
    codigo = _codigo(kine_a, i)
    assert kine_a.post(f"/ingreso/{codigo}").status_code == 302
    assert kine_a.get("/mi").status_code == 200
    assert kine_a.get("/pacientes").status_code == 200
    kine_a.post(f"/paciente/{i}/acceso/revocar")
    assert kine_a.get("/mi").status_code == 302                    # la cuenta del paciente cae, la del kinesiologo no
    assert kine_a.get("/pacientes").status_code == 200


def test_clave_usada_en_login_no_es_la_del_paciente():
    assert "kinea" in CLAVES


@pytest.mark.parametrize("ruta", ["/paciente/99999999999999999999", "/paciente/9223372036854775808", "/sesion/99999999999999999999/editar"])
def test_un_id_mas_grande_que_el_de_la_base_ni_llega_a_la_vista(app, kine_a, ruta):
    """La base falsa no se queja de un id enorme (Postgres si: 500). El enrutador ya debe rechazarlo."""
    from werkzeug.exceptions import NotFound
    with pytest.raises(NotFound):
        app.url_map.bind("localhost").match(ruta, method="GET")
    assert kine_a.get(ruta).status_code == 404
    app.url_map.bind("localhost").match("/paciente/9223372036854775807", method="GET")      # el mayor valido sigue siendo una ruta


# ----------------------------------------------------------------------------- pagina del enlace abierta hace mucho
def _con_token_caducado(app_csrf, client_csrf, fake_db, ruta):
    """Abre ``ruta`` (trae su token CSRF) y deja pasar el tiempo hasta que el token caduca."""
    import time

    from tests.conftest import dar_acceso_al_paciente
    from tests.test_csrf import token_de
    dar_acceso_al_paciente(fake_db)
    app_csrf.config["WTF_CSRF_TIME_LIMIT"] = 1
    token = token_de(client_csrf, ruta)
    time.sleep(2.1)
    return token


def test_enlace_abierto_hace_horas_vuelve_a_mostrar_el_saludo_en_vez_de_un_error(app_csrf, client_csrf, fake_db):
    from tests.conftest import CODIGO_PACIENTE
    ruta = f"/ingreso/{CODIGO_PACIENTE}"
    token = _con_token_caducado(app_csrf, client_csrf, fake_db, ruta)
    r = client_csrf.post(ruta, data={"csrf_token": token})
    assert r.status_code == 302 and r.headers["Location"].endswith(ruta)         # vuelve al saludo, con token nuevo
    from tests.test_csrf import token_de
    nuevo = token_de(client_csrf, ruta)
    assert client_csrf.post(ruta, data={"csrf_token": nuevo}).headers["Location"].endswith("/mi")


def test_la_pagina_de_error_de_la_persona_mayor_no_la_manda_al_login_del_personal(app_csrf, client_csrf, fake_db):
    token = _con_token_caducado(app_csrf, client_csrf, fake_db, "/ingreso")
    r = client_csrf.post("/ingreso", data={"codigo": "ABCDEFGHJK", "csrf_token": token})
    assert r.status_code == 400
    assert 'href="/login"' not in texto(r) and "/ingreso" in texto(r)
