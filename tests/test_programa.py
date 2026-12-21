"""HU-09: asignar una capsula a un paciente con vigencia y frecuencia (reglas puras y pantalla)."""

from datetime import date, timedelta

import pytest

from app.services import asignaciones as reglas
from app.utils import formato
from tests.conftest import KINE_A, KINE_B, texto


def asig(inicio, termino, id_=1):
    return {"id": id_, "fecha_inicio": inicio, "fecha_termino": termino}


# ----------------------------------------------------------------- reglas puras
def test_el_estado_de_una_asignacion_incluye_el_primer_y_el_ultimo_dia():
    a = asig("2026-11-01", "2026-11-30")
    assert reglas.estado(a, date(2026, 10, 31)) == "futura"
    assert reglas.estado(a, date(2026, 11, 1)) == "vigente" and reglas.estado(a, date(2026, 11, 30)) == "vigente"
    assert reglas.estado(a, date(2026, 12, 1)) == "finalizada"


def test_solo_la_asignacion_en_curso_es_la_vigente():
    todas = [asig("2026-09-01", "2026-09-30", 1), asig("2026-10-01", "2026-12-31", 2), asig("2027-01-01", "2027-02-01", 3)]
    assert reglas.vigente(todas, date(2026, 10, 22))["id"] == 2
    assert reglas.vigente(todas, date(2026, 12, 31))["id"] == 2
    assert reglas.vigente(todas, date(2026, 8, 1)) is None


@pytest.mark.parametrize("inicio, termino, hay_choque", [
    ("2026-10-01", "2026-10-31", True),     # dentro
    ("2026-09-01", "2026-10-01", True),     # comparte solo el primer dia
    ("2026-10-31", "2026-11-30", True),     # comparte solo el ultimo dia
    ("2026-09-01", "2026-12-31", True),     # envuelve
    ("2026-09-01", "2026-09-30", False),    # justo antes
    ("2026-11-01", "2026-11-30", False),    # justo despues (contiguas: permitido)
])
def test_solapamiento_de_rangos_inclusivos(inicio, termino, hay_choque):
    existentes = [asig("2026-10-01", "2026-10-31")]
    assert bool(reglas.solapada_con(formato.a_fecha(inicio), formato.a_fecha(termino), existentes)) is hay_choque


def test_fechas_con_mensajes_claros():
    hoy = date(2026, 10, 22)
    assert reglas.error_de_fechas(None, hoy, hoy)
    assert "anterior" in reglas.error_de_fechas(date(2026, 11, 2), date(2026, 11, 1), hoy)
    assert "ya pasó" in reglas.error_de_fechas(date(2026, 9, 1), date(2026, 10, 1), hoy)
    assert reglas.error_de_fechas(hoy, hoy, hoy) is None


def test_se_reconoce_el_error_de_exclusion_de_la_base():
    assert reglas.es_solapamiento(Exception('{"code":"23P01","message":"conflicting key value violates exclusion"}'))
    assert not reglas.es_solapamiento(Exception("timeout"))


# -------------------------------------------------------------------- pantalla
HOY = formato.hoy()


def dia(n):
    return (HOY + timedelta(days=n)).isoformat()


@pytest.fixture
def con_capsulas(fake_db):
    fake_db.rows("Capsulas").extend([
        {"id": 2, "fk_id_usuario": KINE_A, "nombre": "Equilibrio base", "objetivo": "equilibrio", "notas": None,
         "modificado_en": "2026-10-02T10:00:00+00:00"},
        {"id": 3, "fk_id_usuario": KINE_B, "nombre": "De otro kine", "objetivo": "salud", "notas": None,
         "modificado_en": "2026-10-03T10:00:00+00:00"},
    ])
    return fake_db


def asignar(kine, **cambios):
    datos = {"fkIdCapsula": "2", "fechaInicio": dia(0), "fechaTermino": dia(60), "frecuenciaSemanal": "3", **cambios}
    return kine.post("/paciente/1/programa", data=datos)


def guardar(fake_db, capsula, inicio, termino, id_=None, paciente=1):
    fake_db.rows("AsignacionesCapsula").append({
        "id": id_ or len(fake_db.rows("AsignacionesCapsula")) + 1, "fk_id_capsula": capsula, "fk_id_paciente": paciente,
        "fecha_inicio": inicio, "fecha_termino": termino, "frecuencia_semanal": 3})


def test_la_ficha_ofrece_el_programa_y_las_capsulas_propias(kine_a, con_capsulas):
    t = texto(kine_a.get("/paciente/1?pestana=programa"))
    assert "no tiene una cápsula vigente" in t and "Equilibrio base" in t and "De otro kine" not in t
    assert 'value="3"' in t                                    # frecuencia por defecto del manual (3 por semana)


def test_asignar_guarda_vigencia_frecuencia_y_quien_la_hizo(kine_a, con_capsulas):
    r = asignar(kine_a, frecuenciaSemanal="4")
    assert r.status_code == 302 and r.headers["Location"].endswith("/paciente/1?pestana=programa")
    (a,) = con_capsulas.rows("AsignacionesCapsula")
    assert (a["fk_id_capsula"], a["fk_id_paciente"], a["fecha_inicio"], a["fecha_termino"], a["frecuencia_semanal"],
            a["creado_por"]) == (2, 1, dia(0), dia(60), 4, KINE_A)
    t = texto(kine_a.get("/paciente/1?pestana=programa"))
    assert "Cápsula vigente" in t and "<strong>Equilibrio base</strong>" in t and "4 veces por semana" in t


def test_no_se_puede_asignar_la_capsula_de_otro_kinesiologo(kine_a, con_capsulas):
    r = asignar(kine_a, fkIdCapsula="3")
    assert r.status_code == 400 and "Selecciona una de tus cápsulas." in texto(r)
    assert con_capsulas.rows("AsignacionesCapsula") == []


def test_dos_capsulas_vigentes_con_fechas_solapadas_se_rechazan_con_un_mensaje_claro(kine_a, con_capsulas):
    guardar(con_capsulas, 2, dia(-10), dia(20))
    r = asignar(kine_a, fechaInicio=dia(20), fechaTermino=dia(50))          # comparte un dia
    t = texto(r)
    assert r.status_code == 400 and "Las fechas no pueden solaparse" in t and "Equilibrio base" in t
    assert len(con_capsulas.rows("AsignacionesCapsula")) == 1
    assert asignar(kine_a, fechaInicio=dia(21), fechaTermino=dia(50)).status_code == 302   # contiguas: permitido


def test_si_la_base_detecta_el_solapamiento_primero_tambien_se_avisa(kine_a, con_capsulas, monkeypatch):
    from app.repositories import Repositorio

    def choque(self, datos):
        raise Exception('{"code": "23P01", "message": "asignaciones_sin_solapamiento"}')
    monkeypatch.setattr(Repositorio, "crear_asignacion", choque)
    r = asignar(kine_a)
    assert r.status_code == 400 and "se solapan" in texto(r)


@pytest.mark.parametrize("cambios, mensaje", [
    ({"fechaTermino": dia(-1)}, "no puede ser anterior"), ({"fechaInicio": dia(-30), "fechaTermino": dia(-5)}, "ya pasó"),
    ({"fechaInicio": "2026-13-45"}, None), ({"fechaTermino": ""}, "Ingresa la fecha de término."),
    ({"frecuenciaSemanal": "0"}, "entre 1 y 7"), ({"frecuenciaSemanal": "8"}, "entre 1 y 7"),
    ({"frecuenciaSemanal": "tres"}, "entre 1 y 7"), ({"fkIdCapsula": ""}, "Selecciona una cápsula.")])
def test_las_asignaciones_invalidas_no_guardan_nada(kine_a, con_capsulas, cambios, mensaje):
    r = asignar(kine_a, **cambios)
    assert r.status_code == 400 and con_capsulas.rows("AsignacionesCapsula") == []
    if mensaje:
        assert mensaje in texto(r)


def test_el_paciente_de_otro_kinesiologo_da_403(kine_a, con_capsulas):
    assert kine_a.post("/paciente/3/programa", data={"fkIdCapsula": "2"}).status_code == 403


def test_quitar_una_capsula_en_curso_la_saca_de_inmediato_y_queda_en_el_historial(kine_a, con_capsulas):
    """BUG 5: antes «Terminar hoy» dejaba la capsula activa hasta la noche y nada la quitaba en el acto."""
    from app.repositories import get_repo
    guardar(con_capsulas, 2, dia(-5), dia(30))
    r = kine_a.post("/paciente/1/programa/1/finalizar")
    assert r.status_code == 302 and con_capsulas.rows("AsignacionesCapsula")[0]["fecha_termino"] == dia(-1)
    assert get_repo().get_asignacion_vigente(1, dia(0)) is None            # el paciente ya no la ve
    t = texto(kine_a.get("/paciente/1?pestana=programa"))
    assert "Finalizada" in t and "no tiene una cápsula vigente" in t


def test_quitar_una_capsula_que_empieza_hoy_la_borra_sin_perder_los_resultados(kine_a, con_capsulas):
    guardar(con_capsulas, 2, dia(0), dia(30))
    con_capsulas.rows("Registros").append({"id": 1, "fk_id_paciente": 1, "fk_id_capsula": 2, "fk_id_asignacion": 1})
    assert kine_a.post("/paciente/1/programa/1/quitar").status_code == 302
    assert con_capsulas.rows("AsignacionesCapsula") == []
    assert len(con_capsulas.rows("Registros")) == 1


def test_quitar_dos_veces_o_reasignar_despues_funciona(kine_a, con_capsulas):
    guardar(con_capsulas, 2, dia(-5), dia(30))
    kine_a.post("/paciente/1/programa/1/quitar")
    t = texto(kine_a.post("/paciente/1/programa/1/quitar", follow_redirects=True))      # segundo clic: ya termino
    assert "ya terminó" in t and con_capsulas.rows("AsignacionesCapsula")[0]["fecha_termino"] == dia(-1)
    assert asignar(kine_a, fechaInicio=dia(0), fechaTermino=dia(20)).status_code == 302   # reasignar la misma
    kine_a.post("/paciente/1/programa/2/quitar")                                           # la nueva empieza hoy: se borra
    t = texto(kine_a.post("/paciente/1/programa/2/quitar", follow_redirects=True))        # doble clic sobre una borrada
    assert "ya no existe" in t


def test_solo_el_historial_ya_terminado_no_se_quita(kine_a, con_capsulas):
    guardar(con_capsulas, 2, dia(10), dia(30), id_=1)           # futura
    guardar(con_capsulas, 2, dia(-60), dia(-40), id_=2)         # finalizada
    assert "ya terminó" in texto(kine_a.post("/paciente/1/programa/2/quitar", follow_redirects=True))
    assert kine_a.post("/paciente/1/programa/1/quitar").status_code == 302
    assert [a["id"] for a in con_capsulas.rows("AsignacionesCapsula")] == [2]


def test_una_asignacion_de_otro_paciente_no_se_toca_por_la_url(kine_a, con_capsulas):
    guardar(con_capsulas, 2, dia(-5), dia(30), id_=1, paciente=2)
    assert kine_a.post("/paciente/1/programa/1/finalizar").status_code == 404
    assert con_capsulas.rows("AsignacionesCapsula")[0]["fecha_termino"] == dia(30)


def test_la_consulta_de_capsula_vigente_del_repositorio(app, con_capsulas):
    from app.repositories import get_repo
    guardar(con_capsulas, 2, dia(-60), dia(-40), id_=1)
    guardar(con_capsulas, 2, dia(-5), dia(30), id_=2)
    guardar(con_capsulas, 2, dia(-5), dia(30), id_=3, paciente=2)
    vigente = get_repo().get_asignacion_vigente(1, dia(0))
    assert vigente["id"] == 2 and vigente["Capsulas"]["nombre"] == "Equilibrio base"
    assert get_repo().get_asignacion_vigente(1, dia(40)) is None


def test_las_acciones_del_programa_quedan_auditadas_con_el_paciente(kine_a, con_capsulas):
    asignar(kine_a)
    evento = [e for e in con_capsulas.rows("Auditoria") if e["accion"] == "programa.asignar"][-1]
    assert evento["paciente_id"] == 1 and evento["metodo"] == "POST"
