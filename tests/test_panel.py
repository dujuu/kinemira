"""Panel de rendimiento (por persona y del kinesiologo) y sugerencias de progresion: reglas puras, sin Flask ni base."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.services import panel, panel_kine, progresion

HOY = date(2026, 11, 11)         # miercoles; la semana en curso empieza el lunes 9
ZONA = timezone(timedelta(hours=-3))


def reg(dias_atras=0, repeticiones=10, alertas=0, ejercicio=21, nombre="Sentarse y pararse", tipo="fortalecimiento",
        unidad="repeticiones", medicion="camara", duracion=None, objetivo=None, motivo=None, paciente=1, modo="autoguiado"):
    """Una serie guardada ``dias_atras`` dias antes de HOY (a las 10:00 hora de Chile). Por defecto la hizo la persona sola (en casa):
    así lo que no habla del lugar no dispara el aviso de «solo entrena cuando viene al centro»."""
    fin = datetime.combine(HOY - timedelta(days=dias_atras), datetime.min.time(), tzinfo=ZONA) + timedelta(hours=10)
    return {"fk_id_paciente": paciente, "fk_id_ejercicio": ejercicio, "finalizado_en": fin.isoformat(), "medicion": medicion,
            "repeticiones": repeticiones, "duracion": duracion, "movimientos_bruscos": alertas, "repeticiones_incompletas": 0,
            "alertas_asimetria": 0, "detalle": {}, "repeticiones_objetivo": objetivo, "motivo_fin": motivo, "modo": modo,
            "Ejercicios": {"nombre": nombre, "tipo": tipo, "unidad_dosis": unidad}}


# ------------------------------------------------------------------------------------------------ por semana
def test_el_panel_siempre_muestra_ocho_semanas_de_lunes_a_domingo_y_la_ultima_esta_en_curso():
    semanas = panel.por_semana([], HOY)
    assert len(semanas) == panel.SEMANAS == 8
    assert all(s["desde"].weekday() == 0 and (s["hasta"] - s["desde"]).days == 6 for s in semanas)
    assert semanas[-1]["desde"] == date(2026, 11, 9) and [s["en_curso"] for s in semanas].count(True) == 1 and semanas[-1]["en_curso"]


def test_las_semanas_sin_actividad_aparecen_en_cero_porque_un_hueco_es_informacion():
    semanas = panel.por_semana([reg(dias_atras=21)], HOY)
    assert [s["series"] for s in semanas].count(0) == 7 and sum(s["series"] for s in semanas) == 1


def test_una_semana_suma_series_dias_ejercicios_y_repeticiones():
    # lunes 2 y martes 3 de la semana anterior: dos dias, dos ejercicios, tres series
    semanas = panel.por_semana([reg(dias_atras=9, repeticiones=8), reg(dias_atras=9, repeticiones=7),
                                reg(dias_atras=8, repeticiones=5, ejercicio=22, nombre="Otro")], HOY)
    s = semanas[-2]
    assert (s["sesiones"], s["series"], s["ejercicios"], s["repeticiones"]) == (2, 3, 2, 20) and not s["en_curso"]


def test_lo_que_la_camara_mide_en_tiempo_va_a_segundos_y_no_a_repeticiones():
    s = panel.por_semana([reg(repeticiones=30, unidad="segundos", tipo="equilibrio"),
                          reg(repeticiones=2, unidad="minutos", tipo="caminata"),
                          reg(medicion="tiempo", repeticiones=None, duracion=45.4), reg(repeticiones=9)], HOY)[-1]
    assert (s["repeticiones"], s["segundos"]) == (9, 30 + 120 + 45)


def test_lo_declarado_cuenta_como_hecho_pero_no_suma_a_nada():
    s = panel.por_semana([reg(medicion="declarada", repeticiones=None)], HOY)[-1]
    assert (s["series"], s["declaradas"], s["repeticiones"], s["segundos"], s["calidad"]) == (1, 1, 0, 0, None)


def test_la_calidad_ignora_las_alertas_de_los_ejercicios_de_tiempo():
    s = panel.por_semana([reg(repeticiones=10, alertas=2), reg(repeticiones=60, alertas=50, unidad="segundos", tipo="equilibrio")], HOY)[-1]
    assert s["calidad"] == 0.8


def test_lo_anterior_a_la_ventana_y_lo_futuro_no_entran_en_las_semanas_pero_si_en_los_totales():
    registros = [reg(dias_atras=200, repeticiones=5), reg(dias_atras=-3, repeticiones=7), reg(dias_atras=0, repeticiones=9)]
    assert sum(s["repeticiones"] for s in panel.por_semana(registros, HOY)) == 9
    assert panel.totales(registros)["series"] == 3


def test_una_serie_sin_fecha_no_rompe_nada():
    r = reg()
    r["finalizado_en"] = r["iniciado_en"] = None
    assert panel.totales([r])["series"] == 0 and sum(s["series"] for s in panel.por_semana([r], HOY)) == 0


# ------------------------------------------------------------------------------------------------ totales
def test_los_totales_dicen_cuando_empezo_y_cuando_fue_la_ultima_vez():
    t = panel.totales([reg(dias_atras=30, repeticiones=6), reg(dias_atras=2, repeticiones=9, alertas=1), reg(dias_atras=2, repeticiones=9)])
    assert (t["sesiones"], t["series"], t["repeticiones"], t["primera"], t["ultima"]) == (2, 3, 24, HOY - timedelta(days=30), HOY - timedelta(days=2))
    assert t["calidad"] == pytest.approx(0.96, abs=0.01)
    assert panel.totales([])["primera"] is None and panel.totales([])["calidad"] is None


# ------------------------------------------------------------------------------------------------ resumen y tendencia
def _por_semana(*repeticiones_por_semana, alertas=0):
    """Registros de una serie por semana CERRADA (la mas antigua primero), terminando en la semana anterior a la en curso."""
    n = len(repeticiones_por_semana)
    return [reg(dias_atras=9 + 7 * (n - 1 - i), repeticiones=r, alertas=alertas) for i, r in enumerate(repeticiones_por_semana)]


def test_con_menos_de_tres_semanas_cerradas_no_se_sugiere_tendencia():
    r = panel.resumen(_por_semana(10, 20), HOY)
    assert r["sin_tendencia"] and r["tendencia_volumen"] is None and r["texto_volumen"] is None and r["semanas_comparadas"] == 2


@pytest.mark.parametrize("semanas, esperado", [((10, 10, 20), "mejora"), ((20, 20, 8), "baja"), ((10, 10, 10), "estable")])
def test_desde_tres_semanas_dice_si_el_volumen_mejoro_bajo_o_se_mantuvo(semanas, esperado):
    r = panel.resumen(_por_semana(*semanas), HOY)
    assert r["tendencia_volumen"] == esperado and not r["sin_tendencia"] and r["texto_volumen"]


def test_la_semana_en_curso_no_entra_en_la_tendencia():
    # tres semanas parejas y hoy solo una serie chica: no es una «baja», la semana no termino
    r = panel.resumen(_por_semana(20, 20, 20) + [reg(dias_atras=0, repeticiones=1)], HOY)
    assert r["tendencia_volumen"] == "estable"


def test_las_semanas_vacias_antes_de_empezar_no_cuentan_pero_las_de_despues_si():
    r = panel.resumen(_por_semana(10, 10, 10), HOY)
    assert r["semanas_comparadas"] == 3                                  # las cuatro semanas anteriores estan vacias y no cuentan
    dejo_de_venir = panel.resumen([reg(dias_atras=30, repeticiones=10), reg(dias_atras=23, repeticiones=10)], HOY)
    assert dejo_de_venir["semanas_comparadas"] == 4 and dejo_de_venir["tendencia_volumen"] == "baja"   # las dos ultimas, vacias


def test_la_calidad_que_empeora_se_detecta_sola():
    mala = [reg(dias_atras=23, repeticiones=10), reg(dias_atras=16, repeticiones=10), reg(dias_atras=9, repeticiones=10, alertas=6)]
    assert panel.resumen(mala, HOY)["tendencia_calidad"] == "baja"


def test_los_graficos_traen_una_barra_por_semana_y_puntos_solo_donde_hay_calidad():
    r = panel.resumen(_por_semana(10, 5, 0, 8), HOY)
    assert len(r["grafico_repeticiones"]["barras"]) == 8
    alto = [b["alto"] for b in r["grafico_repeticiones"]["barras"]]
    assert max(alto) == alto[-5] and 0 in alto                            # la barra de 10 es la mas alta; las semanas vacias miden cero
    assert len(r["grafico_calidad"]["puntos"]) == 3


def test_sin_datos_no_hay_graficos_de_calidad_ni_tendencias():
    r = panel.resumen([], HOY)
    assert r["grafico_calidad"] is None and r["tendencia_calidad"] is None and r["totales"]["series"] == 0
    assert all(b["alto"] == 0 for b in r["grafico_repeticiones"]["barras"])


# ------------------------------------------------------------------------------------------------ progresion (protocolo SENAMA)
def dias(*promedios, **extra):
    """Una serie por dia, del dia mas antiguo al mas reciente, terminando hoy."""
    n = len(promedios)
    return [reg(dias_atras=n - 1 - i, repeticiones=p, **extra) for i, p in enumerate(promedios)]


def test_con_15_repeticiones_dos_sesiones_seguidas_se_sugiere_subir_la_exigencia():
    (s,) = progresion.sugerencias(dias(15, 16))
    assert s["accion"] == "subir" and s["promedio"] == 15.5 and s["nombre"] == "Sentarse y pararse"
    assert "15,5 repeticiones" in s["texto"] and "15." not in s["texto"] and "protocolo" in s["texto"]       # coma decimal, como se escribe en Chile
    assert "16 repeticiones" in progresion.sugerencias(dias(16, 16))[0]["texto"]                           # sin «.0» de sobra


def test_sin_llegar_a_8_repeticiones_dos_sesiones_seguidas_se_sugiere_bajar():
    (s,) = progresion.sugerencias(dias(6, 7))
    assert s["accion"] == "bajar"


def test_entre_8_y_14_no_se_sugiere_nada():
    assert progresion.sugerencias(dias(8, 14)) == [] and progresion.sugerencias(dias(11, 12)) == []


def test_un_solo_dia_bueno_no_cambia_un_plan():
    assert progresion.sugerencias(dias(10, 20)) == [] and progresion.sugerencias(dias(20)) == []
    assert progresion.sugerencias(dias(3, 20, 20))[0]["accion"] == "subir"      # los dias anteriores no pesan: se miran los ultimos dos


def test_el_promedio_es_por_serie_no_por_dia():
    # tres series de 16 el mismo dia son 48 repeticiones, pero 16 por serie
    registros = [reg(dias_atras=1, repeticiones=16) for _ in range(3)] + [reg(dias_atras=0, repeticiones=16) for _ in range(3)]
    assert progresion.sugerencias(registros)[0]["promedio"] == 16


def test_con_muchas_alertas_no_se_sugiere_subir_sino_revisar_la_tecnica():
    (s,) = progresion.sugerencias(dias(16, 16, alertas=10))
    assert s["accion"] == "tecnica" and "técnica" in s["titulo"].lower()


def test_lo_que_la_capsula_pedia_manda_sobre_el_umbral_del_protocolo():
    assert progresion.sugerencias(dias(5, 5, objetivo=5)) == []                  # pidieron 5 y hizo 5: no esta «flojo»
    assert progresion.sugerencias(dias(5, 5, objetivo=10))[0]["accion"] == "bajar"
    assert progresion.sugerencias(dias(15, 15, objetivo=20)) == []               # pidieron 20 y no llega: no hay que subir


def test_solo_se_sugiere_en_ejercicios_de_fuerza_medidos_con_camara_en_repeticiones():
    for extra in ({"tipo": "equilibrio"}, {"tipo": "flexibilidad"}, {"tipo": "caminata"}, {"unidad": "segundos"}, {"unidad": "pasos"},
                  {"medicion": "tiempo"}, {"medicion": "declarada"}):
        assert progresion.sugerencias(dias(20, 20, **extra)) == [], extra


def test_una_serie_cortada_por_desconexion_no_es_un_resultado():
    registros = dias(16, 16) + [reg(dias_atras=0, repeticiones=1, motivo="desconexion")]
    assert progresion.sugerencias(registros)[0]["accion"] == "subir"


def test_cada_ejercicio_se_juzga_por_separado_y_se_ordena_bajar_primero():
    registros = dias(16, 16) + dias(5, 5, ejercicio=22, nombre="Zancada")
    assert [(s["nombre"], s["accion"]) for s in progresion.sugerencias(registros)] == [("Zancada", "bajar"), ("Sentarse y pararse", "subir")]


def test_la_nota_deja_claro_que_es_una_sugerencia_y_que_valores_son_provisionales():
    assert "decide el kinesiólogo" in progresion.NOTA and "provisionales" in progresion.NOTA


# ------------------------------------------------------------------------------------------------ panel del kinesiologo
def paciente(id_, nombre):
    return {"id_paciente": id_, "nombre_completo": nombre, "fecha_nacimiento": "1950-05-05"}


def estado(nombre, dias_sin=0):
    return {"estado": nombre, "dias_sin_actividad": dias_sin}


def test_quien_abandono_o_empeora_va_primero_y_cada_fila_dice_por_que():
    pacientes = [paciente(1, "Ana"), paciente(2, "Beto"), paciente(3, "Carla"), paciente(4, "Dora"), paciente(5, "Eva")]
    registros = {
        1: _por_semana(10, 10, 10),                                                    # al dia
        2: [reg(dias_atras=40, paciente=2)],                                           # dejo de venir
        3: [reg(dias_atras=23, repeticiones=10), reg(dias_atras=16, repeticiones=10), reg(dias_atras=9, repeticiones=10, alertas=6)],
        4: dias(16, 16),                                                               # sugerencia de subir
    }
    estados = {1: estado("al_dia"), 2: estado("abandono", 40), 3: estado("al_dia"), 4: estado("al_dia"), 5: estado("aun_sin_actividad")}
    f = panel_kine.filas(pacientes, registros, estados, HOY)
    assert [(x["nombre"], x["nivel"]) for x in f] == [("Beto", "atencion"), ("Carla", "atencion"), ("Dora", "revisar"),
                                                      ("Ana", "al_dia"), ("Eva", "sin_datos")]
    assert f[0]["motivos"] == ["Sin actividad hace 40 días"] and f[1]["motivos"] == ["La calidad del movimiento viene bajando"]
    assert f[2]["motivos"] == ["1 ejercicio de fuerza por ajustar"] and f[3]["motivos"] == [] and f[4]["series_ventana"] == 0


def test_hacer_menos_ejercicio_que_antes_es_motivo_de_revisar_no_de_atencion():
    f = panel_kine.filas([paciente(1, "Ana")], {1: _por_semana(20, 20, 4)}, {1: estado("al_dia")}, HOY)
    assert f[0]["nivel"] == "revisar" and f[0]["motivos"] == ["Hace menos ejercicio que antes"]


def test_una_fila_trae_lo_que_el_excel_y_la_pantalla_necesitan():
    (f,) = panel_kine.filas([paciente(1, "Ana")], {1: _por_semana(10, 10, 10) + [reg(dias_atras=0)]}, {1: estado("al_dia")}, HOY)
    assert f["sesiones_semana"] == 1 and f["series_ventana"] == 4 and f["ultima_actividad"] == HOY and len(f["semanas"]) == 8
    assert len(f["mini"]["barras"]) == 8 and f["edad"].startswith("76") and f["calidad_reciente"] == 1.0


def test_agrupar_por_paciente_conserva_el_orden_y_el_resumen_cuenta_por_nivel():
    por = panel_kine.agrupar_por_paciente([reg(paciente=1, dias_atras=2), reg(paciente=2), reg(paciente=1, dias_atras=1)])
    assert sorted(por) == [1, 2] and len(por[1]) == 2 and por[1][0]["finalizado_en"] < por[1][1]["finalizado_en"]
    f = panel_kine.filas([paciente(1, "Ana"), paciente(2, "Beto")], {2: [reg(dias_atras=40, paciente=2)]},
                         {1: estado("aun_sin_actividad"), 2: estado("abandono", 40)}, HOY)
    assert panel_kine.resumen_del_grupo(f) == {"pacientes": 2, "atencion": 1, "revisar": 0, "al_dia": 0, "sin_datos": 1, "sugerencias": 0}


def test_sin_pacientes_el_panel_esta_vacio_y_no_falla():
    assert panel_kine.filas([], {}, {}, HOY) == []
    assert panel_kine.resumen_del_grupo([])["pacientes"] == 0
