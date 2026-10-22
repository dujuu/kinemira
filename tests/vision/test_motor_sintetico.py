"""Motor de visión con poses sintéticas: conteo, alertas de calidad y máquina de estados (HT-03).

Sin video ni modelo (ver tests/vision/sintetico.py): corre en segundos dentro de la
batería normal. Lo que aquí se fija es el comportamiento ACTUAL del motor, que no se
modifica; donde ese comportamiento no cumple lo que pide el backlog, la prueba lo
deja escrito como ``xfail`` estricto en vez de esconderlo.
"""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app import functions as F
from tests.vision import sintetico as S


@pytest.fixture
def motor(monkeypatch):
    return lambda tipo, **kw: S.Reproductor(monkeypatch, tipo, **kw)


def armado(motor, tipo, **kw):
    r = motor(tipo, **kw)
    r.recorrer(S.armado(tipo))
    assert r.sesion.estado_sesion == F.ESTADO_CONTANDO
    return r


# ------------------------------------------------------------------ conteo
@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_n_ciclos_completos_dan_n_repeticiones(motor, tipo):
    r = armado(motor, tipo)
    for _ in range(4):
        r.recorrer(S.ciclo(tipo))
    assert r.cuenta == 4


@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_con_el_filtro_oneeuro_activo_el_conteo_no_cambia(motor, tipo):
    r = armado(motor, tipo, usar_filtro=True)
    for _ in range(3):
        r.recorrer(S.ciclo(tipo, segundos=2.5))
    r.recorrer(S.armado(tipo))   # el filtro va con retraso: se deja asentar antes de mirar
    assert r.cuenta == 3


@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_un_recorrido_que_no_llega_al_umbral_no_se_cuenta(motor, tipo):
    reposo, llegada = S.CICLO[tipo]
    a_medias = reposo + (llegada - reposo) * 0.35
    r = armado(motor, tipo)
    for _ in range(3):
        r.recorrer(S.ciclo(tipo, llegada=a_medias))
    assert r.cuenta == 0


@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_no_se_cuenta_nada_antes_de_validar_la_postura_inicial(motor, tipo):
    """Se arranca en el punto de llegada (p. ej. agachado): el primer regreso al reposo
    solo arma la sesión, no suma; recién el ciclo siguiente cuenta."""
    reposo, llegada = S.CICLO[tipo]
    r = motor(tipo)
    r.recorrer(S.quieto(llegada, 0.5) + S.tramo(llegada, reposo, 0.8))
    assert r.cuenta == 0
    r.recorrer(S.armado(tipo) + S.ciclo(tipo))
    assert r.cuenta == 1


@settings(max_examples=30, deadline=None, derandomize=True)
@given(tipo=st.sampled_from(S.EJERCICIOS),
       repeticiones=st.lists(st.tuples(st.floats(0.15, 1.0),     # cuánto pasa del umbral (fracción)
                                       st.floats(0.8, 3.0),      # duración del ciclo (s)
                                       st.floats(0.0, 0.6)),     # pausa en reposo (s)
                             min_size=1, max_size=5))
def test_propiedad_cada_ciclo_que_cruza_los_umbrales_suma_exactamente_uno(tipo, repeticiones):
    """Profundidad, ritmo y pausas al azar (pero reproducibles): el conteo es el número de ciclos."""
    reposo, llegada = S.CICLO[tipo]
    umbral = {"squat": 110.0, "pushup": 90.0, "sit_to_stand": 160.0, "knee_extension": 160.0}[tipo]
    with pytest.MonkeyPatch.context() as mp:
        r = S.Reproductor(mp, tipo)
        r.recorrer(S.armado(tipo))
        for fraccion, segundos, pausa in repeticiones:
            destino = umbral + (llegada - umbral) * fraccion + (3.0 if llegada > umbral else -3.0)
            r.recorrer(S.ciclo(tipo, segundos=segundos, llegada=destino) + S.quieto(reposo, pausa))
        assert r.cuenta == len(repeticiones)


# ---------------------------------------------------------- alertas de calidad
@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_un_movimiento_rapido_dispara_movimiento_brusco(motor, tipo):
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo, segundos=0.4))   # ~95°/0.2 s: muy por encima de 300°/s
    assert r.alguna("movimiento_brusco")


@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_un_movimiento_controlado_no_es_brusco(motor, tipo):
    r = armado(motor, tipo)
    for _ in range(2):
        r.recorrer(S.ciclo(tipo, segundos=2.0))
    assert not r.alguna("movimiento_brusco")


@pytest.mark.parametrize("tipo", ["squat", "sit_to_stand", "pushup"])
def test_un_lado_mas_flexionado_que_el_otro_dispara_asimetria(motor, tipo):
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo), asimetria=25.0)
    assert r.alguna("alerta_asimetria")


@pytest.mark.parametrize("tipo", ["squat", "sit_to_stand", "pushup"])
def test_una_diferencia_pequena_entre_lados_no_es_asimetria(motor, tipo):
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo), asimetria=8.0)
    assert not r.alguna("alerta_asimetria")


def test_la_extension_de_rodilla_no_alerta_asimetria_porque_es_unilateral(motor):
    """Una pierna extendida y la otra flexionada es la ejecución correcta (Otago)."""
    r = armado(motor, "knee_extension")
    r.recorrer(S.ciclo("knee_extension"))
    assert r.cuenta == 1 and not r.alguna("alerta_asimetria")


def test_sentadilla_sin_volver_a_extenderse_es_repeticion_incompleta(motor):
    """El único caso en que el motor marca «incompleta»: entre una sentadilla y la
    siguiente la persona no se vuelve a estirar (se queda entre 105° y 125°)."""
    r = armado(motor, "squat")
    r.recorrer(S.tramo(170, 90, 1.0) + S.tramo(90, 125, 0.6))        # 1ª: completa
    primera = r.infos[-1]
    r.recorrer(S.tramo(125, 105, 0.5) + S.tramo(105, 125, 0.5))       # 2ª: rango ~20°
    segunda = r.infos[-1]
    assert (r.cuenta, primera["repeticion_incompleta"], segunda["repeticion_incompleta"]) == (2, False, True)
    assert segunda["rango_movimiento"] < F.RANGO_MINIMO_CADERA_GRADOS


@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_una_repeticion_completa_no_es_incompleta(motor, tipo):
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo))
    assert r.cuenta == 1 and not r.alguna("repeticion_incompleta")


@pytest.mark.xfail(strict=True, reason=(
    "HALLAZGO HT-03: para contar, el motor exige cruzar dos umbrales cuya distancia ya supera el "
    "rango mínimo (flexión 150-90=60>40, sit-to-stand 160-100=60>50, extensión 160-110=50>40); una "
    "repetición poco profunda no se cuenta ni se marca incompleta. Cambiarlo es una decisión clínica "
    "y app/functions.py no se toca en este sprint. Si alguien lo cambia, esta prueba pasa a fallar."))
@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_backlog_una_repeticion_corta_dispara_repeticion_incompleta(motor, tipo):
    reposo, llegada = S.CICLO[tipo]
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo, llegada=reposo + (llegada - reposo) * 0.5))
    assert r.alguna("repeticion_incompleta")


def test_tronco_muy_inclinado_en_la_sentadilla_es_error_de_forma(motor):
    r = armado(motor, "squat")
    r.recorrer(S.ciclo("squat"), tronco=60.0)
    errores = [e for i in r.infos for e in i.get("errores_forma", []) if e["alerta"]]
    assert errores and errores[0]["nombre"] == "inclinacion_tronco"


def test_cadera_hundida_en_la_flexion_es_error_de_forma(motor):
    r = armado(motor, "pushup")
    r.recorrer(S.ciclo("pushup"), cadera_hundida=80.0)
    errores = [e for i in r.infos for e in i.get("errores_forma", []) if e["alerta"]]
    assert errores and errores[0]["nombre"] == "alineacion_cuerpo"


@pytest.mark.parametrize("tipo", ["squat", "pushup"])
def test_una_ejecucion_correcta_no_tiene_errores_de_forma(motor, tipo):
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo))
    assert not r.alguna("alerta_forma")


# ------------------------------------------------------------ máquina de estados
@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_recorrido_completo_de_la_maquina_de_estados(motor, tipo):
    r = motor(tipo)
    assert r.nadie(3)["estado_sesion"] == F.ESTADO_SIN_PERSONA
    assert r.cuadro(S.CICLO[tipo][0])["estado_sesion"] == F.ESTADO_VALIDANDO_POSTURA
    r.recorrer(S.armado(tipo))
    assert r.sesion.estado_sesion == F.ESTADO_CONTANDO
    r.recorrer(S.ciclo(tipo))
    # Gracia de ~0,5 s (15 cuadros a 30 fps) antes de dar la sesión por perdida del todo.
    assert r.nadie(10)["estado_sesion"] == F.ESTADO_PERSONA_PERDIDA
    assert r.nadie(6)["estado_sesion"] == F.ESTADO_SIN_PERSONA
    assert r.cuenta == 1   # perder a la persona no borra lo contado


@pytest.mark.parametrize("tipo", S.EJERCICIOS)
def test_volver_tras_perderse_exige_validar_la_postura_otra_vez(motor, tipo):
    r = armado(motor, tipo)
    r.recorrer(S.ciclo(tipo))
    r.nadie(5)
    assert r.cuadro(S.CICLO[tipo][0])["estado_sesion"] == F.ESTADO_VALIDANDO_POSTURA
    r.recorrer(S.armado(tipo) + S.ciclo(tipo))
    assert r.cuenta == 2


def test_una_repeticion_a_medias_al_perder_a_la_persona_se_descarta(motor):
    r = armado(motor, "squat")
    r.recorrer(S.tramo(170, 90, 1.0))      # bajó...
    r.nadie(3)                              # ...y desapareció antes de subir
    r.recorrer(S.armado("squat"))           # vuelve ya de pie: no debe contar esa mitad
    assert r.cuenta == 0


def test_postura_inicial_con_puntos_ocluidos_no_arma(motor):
    r = motor("squat")
    r.recorrer(S.armado("squat", segundos=1.0), visibilidad=0.2)
    assert r.sesion.estado_sesion == F.ESTADO_VALIDANDO_POSTURA


def test_moverse_antes_de_quedarse_quieto_no_arma(motor):
    """Hacen falta ~0,3 s (8 cuadros) seguidos en postura; uno fuera reinicia la cuenta."""
    r = motor("squat")
    r.cuadro(170)                                   # aparece la persona
    for _ in range(4):
        r.recorrer([170.0] * 6 + [120.0])           # 0,2 s quieta y se mueve
    assert r.sesion.estado_sesion == F.ESTADO_VALIDANDO_POSTURA and r.cuenta == 0
    r.recorrer([170.0] * 8)
    assert r.sesion.estado_sesion == F.ESTADO_CONTANDO
