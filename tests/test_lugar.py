"""Dónde hace sus ejercicios la persona (en casa o presencial): la regla, los conteos y el aviso de «solo entrena cuando viene al centro»."""

import pytest

from app.services import lugar, panel, panel_kine
from tests.test_panel import HOY, estado, paciente, reg


# ------------------------------------------------------------------------------------------------ la regla
@pytest.mark.parametrize("modo, esperado", [
    ("autoguiado", "casa"),            # la persona la hizo sola, desde su pantalla
    ("supervisado", "presencial"),     # el kinesiologo la acompañó
    ("rutina", "presencial"),          # el kinesiologo evaluó un ejercicio con la camara
    ("presencial", "presencial"),      # el kinesiologo midió al paciente en la pantalla de tiempo real
    (None, "presencial"),              # lo anterior a las capsulas no traia modo y siempre lo hacia el kinesiologo
    ("otro", "presencial"),            # un valor desconocido nunca se cuenta como «en casa»: la duda no infla lo que hizo sola
])
def test_el_lugar_se_deduce_del_modo(modo, esperado):
    assert lugar.de_registro({"modo": modo}) == esperado


def test_un_registro_vacio_o_ausente_no_rompe_y_cuenta_como_presencial():
    assert lugar.de_registro({}) == "presencial" and lugar.de_registro(None) == "presencial"
    assert lugar.TEXTO == {"casa": "En casa", "presencial": "Presencial"}


# ------------------------------------------------------------------------------------------------ conteo por semana
def test_cada_semana_cuenta_sus_dias_en_casa_y_presenciales_por_separado():
    # semana anterior (lun 2 al dom 8): lunes y martes en casa, jueves con el kinesiologo
    semanas = panel.por_semana([reg(dias_atras=9, modo="autoguiado"), reg(dias_atras=8, modo="autoguiado"),
                                reg(dias_atras=6, modo="supervisado")], HOY)
    s = semanas[-2]
    assert (s["sesiones"], s["dias_casa"], s["dias_presencial"]) == (3, 2, 1)


def test_varias_series_el_mismo_dia_y_en_el_mismo_lugar_son_un_solo_dia():
    s = panel.por_semana([reg(dias_atras=1, modo="autoguiado") for _ in range(4)], HOY)[-1]
    assert (s["sesiones"], s["series"], s["dias_casa"], s["dias_presencial"]) == (1, 4, 1, 0)


def test_un_dia_con_series_de_las_dos_formas_cuenta_en_cada_una_y_una_vez_en_el_total():
    s = panel.por_semana([reg(dias_atras=1, modo="autoguiado"), reg(dias_atras=1, modo="supervisado")], HOY)[-1]
    assert (s["sesiones"], s["dias_casa"], s["dias_presencial"]) == (1, 1, 1)


def test_los_totales_tambien_separan_el_lugar():
    t = panel.totales([reg(dias_atras=30, modo="supervisado"), reg(dias_atras=20, modo="autoguiado"), reg(dias_atras=10, modo="autoguiado")])
    assert (t["sesiones"], t["dias_casa"], t["dias_presencial"]) == (3, 2, 1)
    assert panel.totales([])["dias_casa"] == 0 and panel.totales([])["dias_presencial"] == 0


# ------------------------------------------------------------------------------------------------ gráfico apilado
def test_el_grafico_apila_casa_abajo_y_presencial_arriba_con_la_misma_base_cero():
    semanas = panel.por_semana([reg(dias_atras=9, modo="autoguiado"), reg(dias_atras=8, modo="autoguiado"), reg(dias_atras=6, modo="supervisado")], HOY)
    g = panel.barras_apiladas(semanas)
    assert len(g["barras"]) == 8
    b = g["barras"][-2]                                              # 2 dias en casa + 1 presencial = altura 3 (la mas alta)
    assert b["casa"]["valor"] == 2 and b["presencial"]["valor"] == 1
    assert b["casa"]["alto"] == pytest.approx(2 * b["presencial"]["alto"], abs=0.2)
    assert b["presencial"]["y"] + b["presencial"]["alto"] == pytest.approx(b["casa"]["y"], abs=0.2)           # el segmento de arriba apoya en el de abajo
    assert b["casa"]["y"] + b["casa"]["alto"] == pytest.approx(g["alto"] - 14, abs=0.2)                       # y el de abajo, en la base


def test_sin_actividad_el_grafico_apilado_existe_con_alturas_cero_y_sin_semanas_no_hay_grafico():
    g = panel.barras_apiladas(panel.por_semana([], HOY))
    assert all(b["casa"]["alto"] == 0 and b["presencial"]["alto"] == 0 for b in g["barras"])
    assert panel.barras_apiladas([]) is None


# ------------------------------------------------------------------------------------------------ «solo entrena cuando viene»
def test_dos_o_mas_dias_presenciales_y_ninguno_en_casa_en_cuatro_semanas_se_senala():
    r = panel.resumen([reg(dias_atras=20, modo="supervisado"), reg(dias_atras=6, modo="supervisado")], HOY)
    assert r["lugares"] == {"semanas": 4, "casa": 0, "presencial": 2, "solo_presencial": True}


def test_un_solo_dia_presencial_no_es_un_patron():
    assert panel.resumen([reg(dias_atras=3, modo="supervisado")], HOY)["lugares"]["solo_presencial"] is False


def test_un_solo_dia_en_casa_basta_para_no_senalarlo():
    r = panel.resumen([reg(dias_atras=20, modo="supervisado"), reg(dias_atras=13, modo="supervisado"), reg(dias_atras=2, modo="autoguiado")], HOY)
    assert r["lugares"]["solo_presencial"] is False and r["lugares"]["casa"] == 1


def test_solo_se_miran_las_ultimas_cuatro_semanas_no_todo_el_historial():
    # presenciales hace 5 y 6 semanas, y en casa esta semana: lo viejo no pesa, y lo nuevo es en casa
    r = panel.resumen([reg(dias_atras=40, modo="supervisado"), reg(dias_atras=35, modo="supervisado"), reg(dias_atras=1, modo="autoguiado")], HOY)
    assert r["lugares"]["presencial"] == 0 and r["lugares"]["solo_presencial"] is False


def test_sin_actividad_no_se_senala_nada():
    assert panel.resumen([], HOY)["lugares"] == {"semanas": 4, "casa": 0, "presencial": 0, "solo_presencial": False}


# ------------------------------------------------------------------------------------------------ en el panel del kinesiólogo
def test_quien_solo_entrena_cuando_viene_queda_en_revisar_y_el_motivo_lo_dice():
    registros = {1: [reg(dias_atras=d, modo="supervisado") for d in (20, 13, 6)]}
    (f,) = panel_kine.filas([paciente(1, "Ana")], registros, {1: estado("al_dia")}, HOY)
    assert f["nivel"] == "revisar" and f["lugares"]["solo_presencial"]
    assert f["motivos"] == ["Solo entrena cuando viene al centro: ningún día en casa en las últimas 4 semanas"]


def test_quien_entrena_en_casa_no_recibe_ese_motivo():
    registros = {1: [reg(dias_atras=d) for d in (20, 13, 6)]}
    (f,) = panel_kine.filas([paciente(1, "Ana")], registros, {1: estado("al_dia")}, HOY)
    assert f["nivel"] == "al_dia" and f["motivos"] == [] and f["lugares"]["casa"] == 3


def test_los_motivos_de_revisar_no_se_ocultan_cuando_la_persona_ya_esta_en_atencion():
    # calidad que empeora (atencion) y ademas solo entrena en el centro (revisar): el nivel es el mas grave, y se dicen los dos
    registros = {1: [reg(dias_atras=23, modo="supervisado"), reg(dias_atras=16, modo="supervisado"), reg(dias_atras=9, modo="supervisado", alertas=6)]}
    (f,) = panel_kine.filas([paciente(1, "Ana")], registros, {1: estado("al_dia")}, HOY)
    assert f["nivel"] == "atencion" and f["motivos"][0] == "La calidad del movimiento viene bajando"
    assert any("viene al centro" in m for m in f["motivos"])
