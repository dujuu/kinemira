"""HU-24: adherencia (sesiones esperadas contra hechas) y aviso de abandono. Reglas puras y pantallas del kinesiologo."""

from datetime import date, datetime, time, timedelta

import pytest

from app.services import adherencia
from app.utils import formato
from tests.conftest import texto
from tests.test_programa import con_capsulas, dia, guardar  # noqa: F401  (fixture y ayudas del programa)

LUNES = date(2026, 10, 5)          # un lunes


def plan(inicio, termino, frecuencia=3):
    return {"id": 1, "fk_id_paciente": 1, "fecha_inicio": inicio.isoformat(), "fecha_termino": termino.isoformat(),
            "frecuencia_semanal": frecuencia}


def calcular(inicio, termino, dias, hoy, frecuencia=3, ultima=None, umbral=7):
    return adherencia.calcular(plan(inicio, termino, frecuencia), dias, ultima if ultima is not None else (max(dias) if dias else None),
                               hoy, umbral)


# ------------------------------------------------------------------------------------------- esperadas contra hechas
def test_sin_capsula_vigente_no_hay_nada_que_medir():
    assert adherencia.calcular(None, [], None, LUNES) is None


def test_una_semana_cerrada_compara_lo_esperado_con_lo_hecho():
    r = calcular(LUNES, LUNES + timedelta(days=13), [LUNES, LUNES + timedelta(days=2)], hoy=LUNES + timedelta(days=8))
    primera = r["semanas"][0]
    assert (primera["esperadas"], primera["hechas"], primera["estado"]) == (3, 2, "cerrada")
    assert r["porcentaje"] == 67 and (r["esperadas"], r["hechas"]) == (3, 2)


def test_la_semana_en_curso_se_muestra_pero_no_cuenta_en_el_porcentaje():
    r = calcular(LUNES, LUNES + timedelta(days=13), [], hoy=LUNES + timedelta(days=9))
    assert [s["estado"] for s in r["semanas"]] == ["cerrada", "en_curso"]
    assert r["porcentaje"] == 0 and r["esperadas"] == 3          # solo la primera semana


def test_mientras_no_hay_una_semana_completa_no_hay_porcentaje():
    r = calcular(LUNES, LUNES + timedelta(days=13), [LUNES], hoy=LUNES + timedelta(days=2))
    assert r["porcentaje"] is None and r["semanas"][0]["estado"] == "en_curso"


def test_hacer_mas_de_lo_asignado_no_pasa_del_cien_por_ciento():
    seis = [LUNES + timedelta(days=i) for i in range(6)]
    r = calcular(LUNES, LUNES + timedelta(days=6), seis, hoy=LUNES + timedelta(days=7))
    assert r["porcentaje"] == 100 and r["semanas"][0]["hechas"] == 6


def test_varias_series_el_mismo_dia_son_una_sola_sesion():
    r = calcular(LUNES, LUNES + timedelta(days=6), [LUNES, LUNES, LUNES], hoy=LUNES + timedelta(days=7))
    assert r["semanas"][0]["hechas"] == 1


def test_una_semana_a_medias_espera_una_parte_proporcional():
    miercoles = LUNES + timedelta(days=2)                         # la capsula empieza el miercoles: quedan 5 dias de esa semana
    r = calcular(miercoles, miercoles + timedelta(days=11), [], hoy=LUNES + timedelta(days=30), frecuencia=3)
    assert [s["esperadas"] for s in r["semanas"]] == [3, 3]       # ceil(3 * 5 / 7) = 3; la ultima tambien queda a medias
    corto = calcular(LUNES + timedelta(days=5), LUNES + timedelta(days=6), [], hoy=LUNES + timedelta(days=30), frecuencia=3)
    assert corto["semanas"][0]["esperadas"] == 1                  # sabado y domingo: ceil(3 * 2 / 7)


def test_los_dias_fuera_de_la_vigencia_no_cuentan():
    r = calcular(LUNES, LUNES + timedelta(days=6), [LUNES - timedelta(days=1), LUNES + timedelta(days=7)],
                 hoy=LUNES + timedelta(days=8), ultima=LUNES + timedelta(days=7))
    assert r["hechas"] == 0


# ------------------------------------------------------------------------------------------- abandono
@pytest.mark.parametrize("dias_sin, alerta", [(0, False), (6, False), (7, True), (30, True)])
def test_se_avisa_desde_el_umbral_de_dias_sin_actividad(dias_sin, alerta):
    hoy = LUNES + timedelta(days=50)
    r = calcular(LUNES, LUNES + timedelta(days=80), [], hoy, ultima=hoy - timedelta(days=dias_sin))
    assert r["dias_sin_actividad"] == dias_sin and r["alerta"] is alerta


def test_el_umbral_lo_pone_el_cliente_no_esta_fijo():
    hoy = LUNES + timedelta(days=20)
    assert calcular(LUNES, LUNES + timedelta(days=40), [], hoy, ultima=hoy - timedelta(days=4), umbral=3)["alerta"] is True
    assert calcular(LUNES, LUNES + timedelta(days=40), [], hoy, ultima=hoy - timedelta(days=4), umbral=10)["alerta"] is False


def test_quien_nunca_entreno_se_mide_desde_que_empezo_su_plan():
    hoy = LUNES + timedelta(days=10)
    r = adherencia.calcular(plan(LUNES, LUNES + timedelta(days=40)), [], None, hoy, 7)
    assert r["dias_sin_actividad"] == 10 and r["alerta"] and r["estado"] == "abandono"
    nuevo = adherencia.calcular(plan(hoy - timedelta(days=2), hoy + timedelta(days=30)), [], None, hoy, 7)
    assert not nuevo["alerta"] and nuevo["estado"] == "aun_sin_actividad"


def test_la_actividad_de_antes_de_un_plan_nuevo_no_lo_marca_de_entrada():
    hoy = LUNES + timedelta(days=30)
    r = adherencia.calcular(plan(hoy - timedelta(days=1), hoy + timedelta(days=20)), [], hoy - timedelta(days=25), hoy, 7)
    assert r["dias_sin_actividad"] == 1 and not r["alerta"]


def test_un_plan_que_aun_no_empieza_no_se_marca():
    hoy = LUNES
    r = adherencia.calcular(plan(hoy + timedelta(days=3), hoy + timedelta(days=20)), [], None, hoy, 7)
    assert r["estado"] == "aun_no_empieza" and not r["alerta"] and r["semanas"] == []


def test_para_la_lista_distingue_los_cinco_estados():
    hoy = LUNES + timedelta(days=20)
    vigentes = {1: plan(LUNES, LUNES + timedelta(days=40)), 2: plan(LUNES, LUNES + timedelta(days=40)),
                3: plan(hoy - timedelta(days=1), hoy + timedelta(days=9)), 4: plan(hoy + timedelta(days=2), hoy + timedelta(days=9)),
                5: None}
    estados = adherencia.para_lista(vigentes, {1: hoy - timedelta(days=2), 2: hoy - timedelta(days=12)}, hoy, 7)
    assert {i: e["estado"] for i, e in estados.items()} == {1: "al_dia", 2: "abandono", 3: "aun_sin_actividad",
                                                            4: "aun_no_empieza", 5: "sin_plan"}
    assert estados[2]["dias_sin_actividad"] == 12


# ------------------------------------------------------------------------------------------- pantallas
def serie_hecha(fake_db, dias_atras):
    # Al mediodia de ese dia (hora de Chile): «ahora - N dias - 1 h» cae en el dia anterior si la prueba corre pasada la medianoche.
    fin = datetime.combine(formato.hoy() - timedelta(days=dias_atras), time(12, 0), tzinfo=formato.ZONA)
    fake_db.rows("Registros").append({
        "id": 900 + len(fake_db.rows("Registros")), "fk_id_paciente": 1, "fk_id_ejercicio": 9, "medicion": "camara",
        "repeticiones": 8, "finalizado_en": fin.isoformat(), "iniciado_en": fin.isoformat(), "detalle": {}})


def asignar(fake_db, desde_dias_atras, hasta_dias_adelante=30, frecuencia=3):
    hoy = formato.hoy()
    fake_db.rows("AsignacionesCapsula").append({
        "id": 70, "fk_id_capsula": 1, "fk_id_paciente": 1, "fecha_inicio": (hoy - timedelta(days=desde_dias_atras)).isoformat(),
        "fecha_termino": (hoy + timedelta(days=hasta_dias_adelante)).isoformat(), "frecuencia_semanal": frecuencia,
        "Capsulas": {"nombre": "Cápsula de prueba", "objetivo": "equilibrio"}})


def test_la_lista_marca_al_paciente_sin_actividad_reciente(kine_a, fake_db):
    asignar(fake_db, 20)
    serie_hecha(fake_db, 12)
    t = texto(kine_a.get("/pacientes"))
    assert "Adherencia" in t and "Sin actividad hace 12 días" in t and "fa-triangle-exclamation" in t


def test_la_lista_no_marca_a_quien_entreno_hace_poco(kine_a, fake_db):
    asignar(fake_db, 20)
    serie_hecha(fake_db, 2)
    t = texto(kine_a.get("/pacientes"))
    assert "Al día" in t and "Sin actividad hace" not in t


def test_la_lista_dice_cuando_no_hay_capsula_vigente(kine_a, fake_db):
    assert "Sin cápsula vigente" in texto(kine_a.get("/pacientes"))


def test_si_falla_el_calculo_la_lista_se_ve_igual(kine_a, monkeypatch):
    monkeypatch.setattr(adherencia, "de_pacientes", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = kine_a.get("/pacientes")
    assert r.status_code == 200 and "Lista de pacientes" in texto(r)


def test_la_ficha_muestra_esperadas_y_hechas_por_semana(kine_a, fake_db):
    asignar(fake_db, 21)
    for atras in (16, 15, 9, 1):
        serie_hecha(fake_db, atras)
    t = texto(kine_a.get("/paciente/1?pestana=evolucion"))
    assert "Adherencia al plan" in t and "Esperadas" in t and "Hechas" in t and "veces por semana" in t
    assert "Semana en curso" in t and "sesiones esperadas en las semanas cerradas" in t


def test_la_ficha_avisa_del_abandono_con_texto_y_no_solo_con_color(kine_a, fake_db):
    asignar(fake_db, 21)
    serie_hecha(fake_db, 10)
    t = texto(kine_a.get("/paciente/1?pestana=evolucion"))
    assert "Sin actividad reciente" in t and "lleva 10 días sin hacer ejercicios" in t and 'role="status"' in t


def test_la_ficha_sin_capsula_vigente_no_inventa_adherencia(kine_a):
    assert "Adherencia al plan" not in texto(kine_a.get("/paciente/1?pestana=evolucion"))
