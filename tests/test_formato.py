"""Formato de fechas y numeros en espanol (Babel) y parseo tolerante."""

from datetime import date

import pytest

from app.utils import formato
from app.utils.texto import normalizar


def test_fecha_hora_usa_la_zona_de_chile():
    # 12:00 UTC en octubre es 09:00 en Santiago (UTC-3, horario de verano).
    assert formato.fecha_hora("2026-10-03T12:00:00+00:00") == "3 oct 2026, 09:00"


def test_fecha_dia_corta_y_larga():
    assert formato.fecha_dia("1948-03-14") == "14 mar 1948"
    assert formato.fecha_dia("2026-09-28", largo=True) == "28 de septiembre de 2026"


@pytest.mark.parametrize("valor", [None, "", "no-es-fecha", 5])
def test_fechas_invalidas_usan_el_texto_vacio(valor):
    assert formato.fecha_hora(valor, vacio="-") == "-"
    assert formato.fecha_dia(valor, vacio="-") == "-"


def test_numero_texto_usa_coma_y_sin_ceros_sobrantes():
    assert formato.numero_texto(62.5) == "62,5"
    assert formato.numero_texto("1,55") == "1,55"
    assert formato.numero_texto(70) == "70"
    assert formato.numero_texto("") == ""


@pytest.mark.parametrize("valor", ["nan", "inf", "abc", True, None])
def test_a_numero_rechaza_no_finitos_y_basura(valor):
    assert formato.a_numero(valor) is None


def test_a_numero_acepta_coma_y_punto():
    assert formato.a_numero("70,5") == formato.a_numero("70.5") == 70.5


def test_edad_y_su_texto(monkeypatch):
    monkeypatch.setattr(formato, "hoy", lambda: date(2026, 10, 15))
    assert formato.edad("1950-10-15") == 76
    assert formato.edad("1950-10-16") == 75
    assert formato.edad_texto("2025-10-15") == "1 año"
    assert formato.edad_texto("2020-01-01") == "6 años"
    assert formato.edad_texto("basura", vacio="?") == "?"


def test_normalizar_ignora_tildes_y_mayusculas():
    assert normalizar("María GONZÁLEZ") == normalizar("maria gonzalez")
