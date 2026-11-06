"""HU-23: evolucion por ejercicio entre sesiones (reglas puras)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.services import evolucion


def reg(ejercicio=21, dias_atras=0, repeticiones=8, alertas=0, medicion="camara", duracion=None, nombre="Sentarse y pararse", **extra):
    fin = datetime.now(timezone.utc) - timedelta(days=dias_atras)
    return {"fk_id_ejercicio": ejercicio, "finalizado_en": fin.isoformat(), "medicion": medicion, "repeticiones": repeticiones,
            "duracion": duracion, "movimientos_bruscos": alertas, "repeticiones_incompletas": 0, "alertas_asimetria": 0,
            "Ejercicios": {"nombre": nombre}, "detalle": {}, **extra}


def serie(registros, i=0):
    return evolucion.por_ejercicio(registros)["series"][i]


@pytest.mark.parametrize("repeticiones, alertas, esperado", [(10, 0, 1.0), (10, 2, 0.8), (10, 10, 0.0), (10, 99, 0.0), (0, 0, None)])
def test_la_calidad_es_la_proporcion_de_repeticiones_sin_alertas(repeticiones, alertas, esperado):
    assert evolucion.calidad_de(repeticiones, alertas) == esperado


def test_agrupa_por_dia_y_por_ejercicio_sumando_las_series_del_dia():
    s = serie([reg(dias_atras=2, repeticiones=5), reg(dias_atras=2, repeticiones=4), reg(dias_atras=1, repeticiones=6),
               reg(ejercicio=22, nombre="Otro", repeticiones=3)])
    assert [p["valor"] for p in s["puntos"]] == [9, 6] and [p["series"] for p in s["puntos"]] == [2, 1]
    assert len(evolucion.por_ejercicio([reg(), reg(ejercicio=22, nombre="Otro")])["series"]) == 2


def test_lo_medido_de_otra_forma_no_se_mezcla_con_repeticiones_de_camara():
    r = evolucion.por_ejercicio([reg(dias_atras=1), reg(medicion="tiempo", repeticiones=None, duracion=30, dias_atras=0)])
    assert sorted(s["medicion"] for s in r["series"]) == ["camara", "tiempo"]
    assert {s["unidad"] for s in r["series"]} == {"repeticiones", "segundos"}


def test_lo_declarado_no_tiene_serie_pero_se_cuenta_en_cuantos_dias_se_hizo():
    r = evolucion.por_ejercicio([reg(medicion="declarada", dias_atras=2), reg(medicion="declarada", dias_atras=1),
                                 reg(medicion="declarada", dias_atras=1)])
    assert r["series"] == [] and r["declaradas"] == [{"nombre": "Sentarse y pararse", "dias": 2}]


def test_con_menos_de_tres_sesiones_no_se_sugiere_tendencia():
    s = serie([reg(dias_atras=1, repeticiones=5), reg(dias_atras=0, repeticiones=9)])
    assert s["sin_tendencia"] and s["tendencia_valor"] is None and s["texto_valor"] is None and s["tendencia_calidad"] is None
    assert s["sesiones"] == 2 and len(s["puntos"]) == 2           # pero los datos si se muestran


@pytest.mark.parametrize("repeticiones, esperado", [([8, 8, 12], "mejora"), ([10, 10, 6], "baja"), ([10, 10, 10], "estable"),
                                                    ([10, 10, 10.5], "estable"), ([10, 12, 10, 8, 5], "baja")])
def test_distingue_mejora_deterioro_y_estabilidad_comparando_con_la_mediana_anterior(repeticiones, esperado):
    registros = [reg(dias_atras=len(repeticiones) - i, repeticiones=n) for i, n in enumerate(repeticiones)]
    assert serie(registros)["tendencia_valor"] == esperado


def test_la_calidad_tambien_tiene_su_tendencia():
    registros = [reg(dias_atras=3, alertas=4), reg(dias_atras=2, alertas=4), reg(dias_atras=1, alertas=0)]
    s = serie(registros)
    assert [p["calidad"] for p in s["puntos"]] == [0.5, 0.5, 1.0] and s["tendencia_calidad"] == "mejora"
    assert s["grafico_calidad"] is not None


def test_el_grafico_une_los_puntos_reales_y_con_un_solo_dato_no_dibuja_linea():
    uno = serie([reg()])["grafico"]
    assert uno["une"] is False and len(uno["puntos"]) == 1
    tres = serie([reg(dias_atras=2, repeticiones=4), reg(dias_atras=1, repeticiones=8), reg(repeticiones=6)])["grafico"]
    assert tres["une"] and len(tres["puntos"]) == 3 and tres["puntos"][1]["y"] < tres["puntos"][0]["y"]      # 8 queda mas arriba que 4


def test_los_errores_de_forma_cuentan_como_alertas():
    s = serie([reg(repeticiones=10, detalle={"errores_forma": {"inclinacion_tronco": 3}})])
    assert s["puntos"][0]["calidad"] == 0.7


def test_sin_registros_no_hay_series():
    assert evolucion.por_ejercicio([]) == {"series": [], "declaradas": []}
