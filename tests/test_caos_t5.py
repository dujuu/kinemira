"""Caos del seguimiento: rutas que un usuario perdido toca (pruebas T5)."""
import pytest

from tests.conftest import datos_de_pagina

RAROS = ["", " ", "-1", "0", "abc", "99999999999999999999", "<script>alert(1)</script>", "' OR 1=1 --", "😀", "%00", "../../etc/passwd", "2026-02-30", "9999-99-99"]


@pytest.mark.parametrize("v", RAROS)
def test_auditoria_filtros_raros(admin, v):
    for k in ("pagina", "usuario", "paciente", "resultado", "desde", "hasta"):
        r = admin.get("/auditoria", query_string={k: v})
        assert r.status_code == 200, (k, v, r.status_code)


@pytest.mark.parametrize("ruta", ["/panel", "/kinesiologo_main", "/panel/datos.xlsx", "/paciente/1/datos.xlsx", "/paciente/1/reporte.pdf",
                                  "/paciente/1?pestana=evolucion", "/paciente/1?pestana=%F0%9F%98%80", "/paciente/1?pagina=-5",
                                  "/paciente/1?pestana=sesiones&pagina=0", "/paciente/1?pestana=sesiones&pagina=999999999999999999999",
                                  "/paciente/1?pestana=sesiones&pagina=abc", "/paciente/1?pestana=sesiones&desde=2026-02-30&hasta=zzz"])
def test_kine_rutas_no_500(kine_a, ruta):
    r = kine_a.get(ruta)
    assert r.status_code < 500, (ruta, r.status_code)


@pytest.mark.parametrize("ruta", ["/paciente/999/datos.xlsx", "/paciente/999/reporte.pdf", "/paciente/3/datos.xlsx", "/paciente/3/reporte.pdf",
                                  "/paciente/0/reporte.pdf", "/grabaciones/0", "/grabaciones/-1", "/grabaciones/99999999999999999999999",
                                  "/grabaciones/1/archivo", "/grabaciones/abc", "/listar_pacientes/999", "/info_paciente/999",
                                  "/editar_sesion/999", "/eliminar_sesion/999/1", "/eliminar_rutina/999/1", "/crear_rutina/999"])
def test_ajenos_o_inexistentes_no_500(kine_a, ruta):
    assert kine_a.get(ruta).status_code in (302, 403, 404)


@pytest.mark.parametrize("texto_obs", ["", "   ", "x" * 100000, "<script>alert(1)</script>", "😀'\"; DROP TABLE", "\x00nul"])
def test_observaciones_raras(kine_a, texto_obs):
    r = kine_a.post("/paciente/1/observaciones", data={"texto": texto_obs})
    assert r.status_code in (302, 400), r.status_code
    r = kine_a.get("/paciente/1?pestana=evolucion")
    assert r.status_code == 200


def test_observacion_en_paciente_ajeno_y_ajustar_sin_plan(kine_a, kine_b):
    assert kine_a.post("/paciente/3/observaciones", data={"texto": "hola"}).status_code in (403, 404)
    assert kine_a.post("/paciente/999/observaciones", data={"texto": "hola"}).status_code in (403, 404)
    assert kine_a.post("/paciente/999/programa/ajustar").status_code in (403, 404)
    r = kine_a.post("/paciente/1/programa/ajustar")
    assert r.status_code == 302
    # doble clic
    assert kine_a.post("/paciente/1/programa/ajustar").status_code == 302


def test_paciente_no_entra_a_rutas_de_seguimiento(login_as):
    p = login_as("paciente")
    for ruta in ("/panel", "/panel/datos.xlsx", "/paciente/1/reporte.pdf", "/grabaciones/1", "/auditoria", "/kinesiologo_main"):
        assert p.get(ruta).status_code in (302, 403, 404), ruta


def test_anonimo_a_todo(client):
    for ruta in ("/panel", "/panel/datos.xlsx", "/paciente/1/reporte.pdf", "/grabaciones/1", "/grabaciones/1/archivo", "/auditoria",
                 "/kinesiologo_main", "/listar_usuarios", "/info_paciente/1"):
        r = client.get(ruta)
        assert r.status_code in (302, 401), (ruta, r.status_code)


def test_legacy_redirige(kine_a):
    for ruta in ("/listar_pacientes/2", "/info_paciente/1", "/editar_paciente/1", "/eliminar_paciente/1", "/listar_sesiones/1", "/crear_rutina/1"):
        r = kine_a.get(ruta)
        assert r.status_code == 302, (ruta, r.status_code)
        assert kine_a.get(r.headers["Location"]).status_code < 400, ruta
    assert kine_a.get("/listar_pacientes/3").status_code == 403
    # metodos raros
    assert kine_a.post("/info_paciente/1").status_code in (405, 302)


def test_panel_sin_pacientes(admin, login_as, fake_db):
    fake_db.rows("Pacientes").clear()
    c = login_as("kinea")
    r = c.get("/panel")
    assert r.status_code == 200 and datos_de_pagina(r)["props"]["filas"] == []
    assert c.get("/panel/datos.xlsx").status_code == 200


def _renombrar(fake_db, nombre, id=1):
    for p in fake_db.rows("Pacientes"):
        if p["id_paciente"] == id:
            p["nombre_completo"] = nombre


NOMBRES = ['María "la 😀" <b>O\'Higgins</b>', "=SUM(A1:A9)", "x" * 3000, "a\nb\tc\x00d", "Ñandú ✓ 漢字 \u202e"]


@pytest.mark.parametrize("nombre", NOMBRES)
def test_descargas_con_nombres_raros(kine_a, fake_db, nombre):
    from tests.test_panel_rutas import serie
    serie(fake_db, 1)
    _renombrar(fake_db, nombre)
    for ruta in ("/panel", "/panel/datos.xlsx", "/paciente/1/datos.xlsx", "/paciente/1/reporte.pdf", "/paciente/1?pestana=evolucion"):
        r = kine_a.get(ruta)
        assert r.status_code == 200, (ruta, r.status_code)
        if ruta.endswith((".xlsx", ".pdf")):
            assert 'filename="' in r.headers["Content-Disposition"] and "\n" not in r.headers["Content-Disposition"]


def test_paciente_de_baja(kine_a, fake_db):
    fake_db.rows("Pacientes")[0]["activo"] = False
    for ruta in ("/paciente/1", "/paciente/1/datos.xlsx", "/paciente/1/reporte.pdf", "/paciente/1?pestana=evolucion", "/panel"):
        assert kine_a.get(ruta).status_code < 500, ruta
    assert kine_a.post("/paciente/1/observaciones", data={"texto": "x"}).status_code < 500
    assert kine_a.post("/paciente/1/programa/ajustar").status_code < 500
    assert kine_a.post("/paciente/1/eliminar").status_code < 500       # dos veces


def test_series_de_un_solo_punto_y_valores_raros(kine_a, fake_db):
    from tests.test_panel_rutas import serie
    serie(fake_db, 0, repeticiones=0)
    serie(fake_db, 1, repeticiones=None)
    serie(fake_db, 2, repeticiones=-5, bruscos=None)
    fake_db.rows("Registros").append({"id": 9999, "fk_id_paciente": 1, "fk_id_ejercicio": 9, "medicion": "camara", "repeticiones": 3,
                                      "finalizado_en": None, "iniciado_en": None, "detalle": None, "modo": None})
    fake_db.rows("Registros").append({"id": 9998, "fk_id_paciente": 1, "fk_id_ejercicio": 9, "medicion": "camara", "repeticiones": 3,
                                      "finalizado_en": "basura", "iniciado_en": "basura", "detalle": "x", "modo": "raro"})
    for ruta in ("/panel", "/panel/datos.xlsx", "/paciente/1/datos.xlsx", "/paciente/1/reporte.pdf", "/paciente/1?pestana=evolucion",
                 "/paciente/1?pestana=sesiones"):
        assert kine_a.get(ruta).status_code == 200, ruta
