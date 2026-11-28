"""El doble de Supabase compara instantes, no texto.

Postgres compara ``timestamptz`` como instantes; el doble en memoria lo comparaba como
texto, y mezclar ``+00:00`` (UTC) con ``-03:00`` (Chile) daba resultados distintos a los de
la base real entre ~21:00 y 24:00 hora de Chile (el dia UTC ya cambio). Estas pruebas fijan
los instantes a mano, asi que no dependen de la hora en que se corran.
"""

from tests.conftest import FakeSupabase

# 02:04 UTC del 28/11 es el 27/11 a las 23:04 en Chile (-03:00).
_MADRUGADA_UTC = "2026-11-28T02:04:00+00:00"
_INICIO_DIA_CHILE = "2026-11-27T00:00:00-03:00"   # = 03:00 UTC del 27/11
_FIN_DIA_CHILE = "2026-11-28T00:00:00-03:00"      # = 03:00 UTC del 28/11


def _ids(fake, **rangos):
    consulta = fake.table("Sesiones").select("*")
    for operador, valor in rangos.items():
        consulta = getattr(consulta, operador)("fecha_hora", valor)
    return {f["id"] for f in consulta.execute().data}


def _fake_con(*filas):
    fake = FakeSupabase()
    fake.db["Sesiones"] = [dict(id=i, fecha_hora=ts) for i, ts in enumerate(filas, start=1)]
    return fake


def test_fila_de_las_23_04_en_chile_cae_dentro_del_dia_de_chile():
    fake = _fake_con(_MADRUGADA_UTC)
    # Como texto, "…-28T02:04…+00:00" > "…-28T00:00…-03:00" y quedaba fuera del dia 27.
    assert _ids(fake, gte=_INICIO_DIA_CHILE, lt=_FIN_DIA_CHILE) == {1}


def test_fila_del_dia_siguiente_en_chile_queda_fuera_del_dia():
    fake = _fake_con("2026-11-28T03:30:00+00:00")   # 00:30 del 28/11 en Chile
    assert _ids(fake, gte=_INICIO_DIA_CHILE, lt=_FIN_DIA_CHILE) == set()
    assert _ids(fake, gte=_FIN_DIA_CHILE) == {1}


def test_el_limite_inferior_es_inclusivo_y_el_superior_exclusivo():
    fake = _fake_con("2026-11-27T03:00:00+00:00", "2026-11-28T03:00:00+00:00")
    assert _ids(fake, gte=_INICIO_DIA_CHILE, lt=_FIN_DIA_CHILE) == {1}
    assert _ids(fake, lte=_INICIO_DIA_CHILE) == {1}


def test_las_fechas_sin_hora_y_los_numeros_siguen_comparandose_como_antes():
    fake = FakeSupabase()
    fake.db["Sesiones"] = [{"id": 1, "fecha_hora": "2026-11-27"}, {"id": 2, "fecha_hora": "2026-11-29"}]
    assert _ids(fake, gte="2026-11-28") == {2}
    assert _ids(fake, lt="2026-11-28") == {1}
