# ruff: noqa: F811
"""Pruebas «de usuario caotico» de capsulas y programa del paciente: ninguna entrada rara debe dar 500 ni dejar datos a medias."""

from datetime import timedelta

import pytest

from app.utils import formato
from tests.conftest import KINE_A, KINE_B, texto
from tests.test_capsulas import SENTARSE, UNA_PIERNA, biblioteca, capsula, cuerpo, fila  # noqa: F401  (fixtures y ayudas)

HOY = formato.hoy()


def dia(n):
    return (HOY + timedelta(days=n)).isoformat()


# ------------------------------------------------------------------- compositor de capsulas
@pytest.mark.parametrize("campo, valor", [
    ("series", "0"), ("series", "-3"), ("series", "11"), ("series", "99999999999999999999"), ("series", "1.5"), ("series", "uno"),
    ("series", ""), ("series", "   "), ("series", "１２"), ("cantidad", "0"), ("cantidad", "-1"), ("cantidad", "1000"),
    ("cantidad", "9" * 400), ("descanso", "-5"), ("descanso", "601"), ("descanso", "1e3"), ("tobillera", "-1"), ("tobillera", "21"),
    ("tobillera", "abc"), ("tobillera", "9" * 400), ("tobillera", "nan"), ("tobillera", "inf"), ("series", "-" + "9" * 400), ("nivel", "Z"), ("apoyo", "<script>"), ("nivel", "A' OR '1'='1")])
def test_una_dosis_absurda_se_rechaza_con_mensaje_y_sin_guardar(kine_a, biblioteca, campo, valor):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 21, **{campo: valor})))
    assert r.status_code == 400, (campo, valor, r.status_code)
    assert biblioteca.rows("Capsulas") == [] and biblioteca.rows("CapsulaEjercicios") == []


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 101, "\u200b", "<script>alert(1)</script>", "😀" * 100, "'; drop table \"Capsulas\"; --", "\x00"])
def test_nombres_raros_o_se_rechazan_o_se_guardan_sin_ejecutarse(kine_a, biblioteca, nombre):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 21), nombre=nombre))
    assert r.status_code in (302, 400), (nombre, r.status_code)
    html = r.get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    if r.status_code == 302:
        listado = kine_a.get("/capsulas").get_data(as_text=True)
        assert listado and "<script>alert(1)</script>" not in listado


def test_una_capsula_vacia_o_con_demasiados_ejercicios_no_se_guarda(kine_a, biblioteca):
    assert kine_a.post("/capsulas/nueva", data=cuerpo()).status_code == 400
    r = kine_a.post("/capsulas/nueva", data=cuerpo(*[fila(i, 21) for i in range(31)]))
    assert r.status_code == 400 and "hasta 30 ejercicios" in texto(r)       # antes se guardaban 30 y se descartaba la 31.ª sin avisar
    assert biblioteca.rows("CapsulaEjercicios") == [] and kine_a.post("/capsulas/nueva", data=cuerpo(*[fila(i, 21) for i in range(30)])).status_code == 302


@pytest.mark.parametrize("ejercicio", ["99999", "0", "-1", "abc", "", "1e3"])
def test_un_ejercicio_inexistente_o_ilegible_no_rompe(kine_a, biblioteca, ejercicio):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, ejercicio)))
    assert r.status_code == 400 and biblioteca.rows("Capsulas") == []


@pytest.mark.parametrize("accion", ["agregar", "quitar:99", "quitar:-1", "quitar:x", "subir:0", "bajar:50", "borrar_todo", "guardar'", "quitar:"])
def test_acciones_del_compositor_con_posiciones_imposibles(kine_a, biblioteca, accion):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 21), accion=accion, nuevoEjercicio="zzz"))
    assert r.status_code in (200, 400), (accion, r.status_code)


@pytest.mark.parametrize("url", ["/capsulas/0/editar", "/capsulas/999999/editar", "/capsulas/99999999999999999999/editar", "/capsulas/-1/editar", "/capsulas/abc/editar"])
def test_editar_una_capsula_que_no_existe_da_404_no_500(kine_a, biblioteca, url):
    assert kine_a.get(url).status_code == 404 and kine_a.post(url, data=cuerpo(fila(0, 21))).status_code == 404


def test_editar_o_borrar_la_capsula_ajena_da_403_y_no_toca_nada(kine_a, biblioteca):
    ajena = capsula(biblioteca, usuario=KINE_B, nombre="Ajena")
    for url in (f"/capsulas/{ajena}/editar", f"/capsulas/{ajena}/eliminar", f"/capsulas/{ajena}/duplicar"):
        assert kine_a.post(url, data=cuerpo(fila(0, 21))).status_code == 403
    assert biblioteca.rows("Capsulas")[0]["nombre"] == "Ajena" and "archivada_en" not in biblioteca.rows("Capsulas")[0]


def test_pulsar_guardar_dos_veces_seguidas_no_rompe(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    for _ in range(3):
        assert kine_a.post(f"/capsulas/{id_}/editar", data=cuerpo(fila(0, 21), nombre="Misma")).status_code == 302
    assert len(biblioteca.rows("CapsulaEjercicios")) == 1


def test_el_paciente_o_el_anonimo_no_entran_a_las_capsulas(client, login_as, biblioteca):
    assert client.get("/capsulas").status_code == 302
    paciente = login_as("paciente")
    assert paciente.get("/capsulas").status_code in (302, 403)
    assert paciente.post("/capsulas/nueva", data=cuerpo(fila(0, 21))).status_code in (302, 403) and biblioteca.rows("Capsulas") == []


# ------------------------------------------------------------------- asignaciones
def _asignar(c, paciente=1, **cambios):
    datos = {"fkIdCapsula": "1", "fechaInicio": dia(0), "fechaTermino": dia(30), "frecuenciaSemanal": "3", **cambios}
    return c.post(f"/paciente/{paciente}/programa", data=datos)


@pytest.fixture
def con_capsula(biblioteca):
    capsula(biblioteca)
    return biblioteca


@pytest.mark.parametrize("cambios", [
    {"fechaInicio": "0001-01-01", "fechaTermino": "9999-12-31"}, {"fechaInicio": "2026-02-30"}, {"fechaInicio": "ayer"},
    {"fechaInicio": "'; --"}, {"fechaTermino": "9999-12-31"}, {"fechaTermino": "10000-01-01"}, {"fechaInicio": dia(0), "fechaTermino": dia(-1)},
    {"frecuenciaSemanal": "-1"}, {"frecuenciaSemanal": "99999999999999999999"}, {"frecuenciaSemanal": "2.5"}, {"fkIdCapsula": "abc"},
    {"fkIdCapsula": "99999999999999999999"}, {"fkIdCapsula": "-1"}, {"fkIdCapsula": "0"}, {"fkIdCapsula": "1 OR 1=1"}, {"fkIdCapsula": "<b>"}])
def test_asignar_con_datos_imposibles_no_da_500(kine_a, con_capsula, cambios):
    r = _asignar(kine_a, **cambios)
    assert r.status_code in (302, 400), (cambios, r.status_code)
    if r.status_code == 400:
        assert con_capsula.rows("AsignacionesCapsula") == []


def test_asignar_a_un_paciente_que_no_existe_ya_eliminado_o_ajeno(kine_a, con_capsula):
    for paciente in (0, 999999, 99999999999999999999):
        assert _asignar(kine_a, paciente=paciente).status_code in (403, 404)
    assert _asignar(kine_a, paciente=3).status_code == 403          # de otro kinesiologo
    assert con_capsula.rows("AsignacionesCapsula") == []


def test_asignar_a_un_paciente_dado_de_baja_no_se_deja(kine_a, con_capsula):
    for p in con_capsula.rows("Pacientes"):
        if p["id_paciente"] == 1:
            p["activo"] = False
    assert _asignar(kine_a).status_code in (403, 404)
    assert con_capsula.rows("AsignacionesCapsula") == []


def test_asignar_lo_mismo_dos_veces_seguidas_solo_deja_una(kine_a, con_capsula):
    assert _asignar(kine_a).status_code == 302
    assert _asignar(kine_a).status_code == 400
    assert len(con_capsula.rows("AsignacionesCapsula")) == 1


def test_asignar_el_mismo_dia_de_termino_del_anterior_se_avisa(kine_a, con_capsula):
    _asignar(kine_a, fechaInicio=dia(0), fechaTermino=dia(10))
    assert "no pueden solaparse" in texto(_asignar(kine_a, fechaInicio=dia(10), fechaTermino=dia(20)))


def test_el_paciente_no_puede_asignarse_cosas(login_as, con_capsula):
    paciente = login_as("paciente")
    assert _asignar(paciente).status_code in (302, 401, 403)
    assert con_capsula.rows("AsignacionesCapsula") == []


def test_ajustar_el_plan_sin_capsula_vigente_o_dos_veces(kine_a, con_capsula):
    r = kine_a.post("/paciente/1/programa/ajustar", data={"nombre": "x"}, follow_redirects=True)
    assert r.status_code == 200 and "no tiene una cápsula vigente" in texto(r)
    _asignar(kine_a, fechaInicio=dia(-3))
    for _ in range(2):
        assert kine_a.post("/paciente/1/programa/ajustar", data={"nombre": "Ajuste"}).status_code in (302, 400)
    assert len(con_capsula.rows("Capsulas")) <= 3


# ------------------------------------------------------------------- rutinas del paciente
@pytest.mark.parametrize("url, datos", [
    ("/rutina/0/editar", {}), ("/rutina/999999/editar", {}), ("/rutina/99999999999999999999/editar", {}), ("/rutina/999999/eliminar", {}),
    ("/rutina/999999/ejercicios", {"fkIdEjercicio": "9"}), ("/rutina/1/ejercicios/999999/quitar", {}), ("/rutina/1/ejercicios/999999/mover", {"direccion": "arriba"}),
    ("/rutina/1/ejercicios/999999/evaluar", {}), ("/seleccionar_ejercicio/999999", {})])
def test_rutinas_inexistentes_dan_404_no_500(kine_a, url, datos):
    r = kine_a.post(url, data=datos) if "evaluar" not in url and "seleccionar" not in url else kine_a.get(url)
    assert r.status_code == 404, (url, r.status_code)


@pytest.mark.parametrize("datos", [{}, {"fkIdEjercicio": ""}, {"fkIdEjercicio": "abc"}, {"fkIdEjercicio": "-1"}, {"fkIdEjercicio": "0"},
                                   {"fkIdEjercicio": "99999999999999999999"}, {"fkIdEjercicio": "999999"}, {"fkIdEjercicio": "<script>"}])
def test_agregar_a_la_rutina_un_ejercicio_imposible_no_rompe(kine_a, datos):
    r = kine_a.post("/rutina/1/ejercicios", data=datos)
    assert r.status_code == 302


@pytest.mark.parametrize("direccion", ["", "izquierda", "ARRIBA", "arriba'", "1"])
def test_mover_con_una_direccion_invalida_da_400(kine_a, direccion):
    assert kine_a.post("/rutina/1/ejercicios/1/mover", data={"direccion": direccion}).status_code == 400


def test_quitar_dos_veces_el_mismo_ejercicio_de_la_rutina_no_da_500(kine_a):
    assert kine_a.post("/rutina/1/ejercicios/1/quitar").status_code == 302
    assert kine_a.post("/rutina/1/ejercicios/1/quitar").status_code == 404


def test_eliminar_dos_veces_la_misma_rutina_no_da_500(kine_a, fake_db):
    assert kine_a.post("/rutina/1/eliminar").status_code == 302
    assert kine_a.post("/rutina/1/eliminar").status_code == 404
    assert fake_db.rows("RutinaEjercicios") == [] or all(i["fk_id_rutina"] != 1 for i in fake_db.rows("RutinaEjercicios"))


@pytest.mark.parametrize("titulo", ["", "   ", "x" * 5000, "<img src=x onerror=alert(1)>", "😀", "\x00"])
def test_crear_rutina_con_titulos_raros(kine_a, titulo):
    r = kine_a.post("/paciente/1/rutinas", data={"titulo": titulo, "objetivo": "", "notas": ""})
    assert r.status_code in (302, 400), (titulo, r.status_code)
    assert "<img src=x onerror=alert(1)>" not in r.get_data(as_text=True)
