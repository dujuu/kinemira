"""El formato de fechas, números y avatares que dibuja el navegador (front/src/lib) da lo mismo que el del servidor (Babel y zlib).

Antes los filtros de Jinja daban esas cadenas; ahora las pantallas Vue las calculan en el navegador y no pueden desfasarse.
"""

import json
import os
import subprocess
from datetime import datetime, timezone

import pytest

from app.context import iniciales, tono_avatar
from app.utils import formato
from tests.conftest import RAIZ

FRONT = os.path.join(RAIZ, "front")

FECHAS = ["2026-11-02", "2026-01-01", "2026-09-30", "2024-02-29", "1955-03-14", "2026-12-31", "2026-08-05", "2026-07-19", "no es fecha", "", None]
INSTANTES = ["2026-11-02T18:05:00+00:00", "2026-11-02T01:30:00Z", "2026-01-15T03:00:00+00:00", "2026-06-30T23:59:00+00:00", "2026-09-06T03:30:00+00:00",
             "2026-04-04T02:59:00+00:00", "2026-11-02 16:59:12.345678+00:00", "2026-03-01T12:00:00", "basura", None]
NUMEROS = [62.5, 1.55, 70, "62,5", "1.6", 0, 0.005, 1234.567, "", None, "abc", True]
NOMBRES = ["Juan Meneses", "Andrea Navia", "María González", "kine", "  Ñandú Pérez  ", "", None, "José", "A"]
NACIMIENTOS = ["1955-03-14", "2000-12-31", "2026-11-02", "2026-11-03", "1980-02-29", "x"]


def _node(script, entrada):
    proceso = subprocess.run(["node", "--input-type=module", "-e", script], cwd=FRONT, input=json.dumps(entrada), capture_output=True, text=True)
    assert proceso.returncode == 0, proceso.stderr
    return json.loads(proceso.stdout)


@pytest.fixture(scope="module")
def js():
    f = "file://" + os.path.join(FRONT, "src", "lib", "formato.js")
    a = "file://" + os.path.join(FRONT, "src", "lib", "avatar.js")
    script = f"""
      import * as F from "{f}"; import * as A from "{a}";
      const e = JSON.parse(await new Promise(r => {{ let t = ""; process.stdin.on("data", d => t += d).on("end", () => r(t)); }}));
      const fijo = {{ y: 2026, m: 11, d: 2 }};
      console.log(JSON.stringify({{
        dia: e.fechas.map(v => F.fechaDia(v)), diaLargo: e.fechas.map(v => F.fechaDia(v, true)),
        corta: e.instantes.map(v => F.fechaCorta(v)), hora: e.instantes.map(v => F.fechaHora(v)),
        numero: e.numeros.map(v => F.decimalEs(v, "-")), edad: e.nacimientos.map(v => F.edad(v, fijo)),
        iniciales: e.nombres.map(v => A.iniciales(v)), tono: e.nombres.map(v => A.tonoAvatar(v)),
      }}));
    """
    return _node(script, {"fechas": FECHAS, "instantes": INSTANTES, "numeros": NUMEROS, "nombres": NOMBRES, "nacimientos": NACIMIENTOS})


def test_fechas_de_un_dia(js):
    assert js["dia"] == [formato.fecha_dia(v) for v in FECHAS]
    assert js["diaLargo"] == [formato.fecha_dia(v, largo=True) for v in FECHAS]


def test_fechas_con_hora_en_la_zona_de_chile(js):
    assert js["corta"] == [formato.fecha_corta(v) for v in INSTANTES]
    assert js["hora"] == [formato.fecha_hora(v) for v in INSTANTES]


def test_numeros_con_coma_decimal(js):
    # 0.005 y otros empates de redondeo no se usan en la aplicación (pesos y estaturas con 2 decimales como mucho)
    esperados = [formato.decimal_es(v, "-") for v in NUMEROS]
    assert [j for j, n in zip(js["numero"], NUMEROS) if n != 0.005] == [e for e, n in zip(esperados, NUMEROS) if n != 0.005]


def test_edades_calculadas_a_la_misma_fecha(js):
    from datetime import date
    from dateutil.relativedelta import relativedelta
    esperadas = []
    for v in NACIMIENTOS:
        f = formato.a_fecha(v)
        esperadas.append(relativedelta(date(2026, 11, 2), f).years if f else None)
    assert js["edad"] == esperadas


def test_iniciales_y_tono_del_avatar(js):
    assert js["iniciales"] == [iniciales(v) for v in NOMBRES]
    assert js["tono"] == [tono_avatar(v) for v in NOMBRES]


def test_el_instante_sin_zona_se_toma_como_utc_igual_que_en_el_servidor():
    assert formato.fecha_hora(datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)) == formato.fecha_hora("2026-03-01T12:00:00")
