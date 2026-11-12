"""Los modos de los perfiles que no cuentan repeticiones (app/vision_perfiles.py), contra el motor real con poses sintéticas.

* ``sostenida``    cuenta los segundos que la persona pasa en la postura;
* ``alternancia``  cuenta pasos (cada cambio de lado) o vueltas (cada dos cambios);
* ``actividad``    cuenta los minutos en que se siguen detectando pasos.

Como en test_perfiles_otago.py, esto fija el **mecanismo** (qué suma y qué no), no que los umbrales sirvan para una persona real.
"""

import pytest

from app import functions as F
from app import vision_perfiles as VP
from app.services import recorrido
from tests.vision import sintetico as S
from tests.vision import sintetico_otago as O

SOSTENIDAS = [c for c in O.CONTINUOS if VP.PERFILES[c].modo == "sostenida"]
PASOS = [c for c in O.CONTINUOS if VP.PERFILES[c].modo == "alternancia" and VP.PERFILES[c].por_cuenta == 1]


@pytest.fixture
def motor(monkeypatch):
    def crear(clave, **kw):
        r = O.ReproductorPerfil(monkeypatch, clave, **kw)
        return r
    return crear


def armar(r, valor=0.0):
    r.recorrer(S.quieto(valor, 0.6))
    assert r.sesion.estado_sesion == F.ESTADO_CONTANDO
    return r


def fuera(perfil):
    """Un valor claramente más allá del umbral de llegada."""
    return perfil.llegada * 1.6


def test_los_modos_continuos_cubren_todos_los_perfiles_que_no_son_de_repeticion():
    assert set(O.CONTINUOS) == {c for c, p in VP.PERFILES.items() if p.modo != "repeticion"}
    assert set(O.PERFILES) == {c for c, p in VP.PERFILES.items() if p.modo == "repeticion"}


@pytest.mark.parametrize("clave", O.CONTINUOS)
def test_las_poses_sinteticas_reproducen_el_valor(clave):
    perfil = VP.PERFILES[clave]
    for valor in (0.0, perfil.reposo, perfil.llegada, fuera(perfil)) + ((-fuera(perfil),) if perfil.con_signo else ()):
        medido, _ = VP.medir(perfil, O.pose_perfil(clave, valor), S.ANCHO, S.ALTO)
        assert medido == pytest.approx(valor, abs=0.5), (clave, valor)


def test_el_tobillo_del_lado_lejano_se_acepta_a_medias_tapado_pero_no_perdido():
    """De perfil la otra pierna tapa a medias el tobillo lejano (visibilidad ~0,4 en los videos reales): los pasos igual se miden."""
    perfil = VP.PERFILES["walk_backward"]
    lm = O.pose_perfil("walk_backward", 25.0)
    lm[28].visibility = 0.4
    assert VP.medir(perfil, lm, S.ANCHO, S.ALTO)[0] == pytest.approx(25.0, abs=0.5)
    assert F._pares_visibles(lm, perfil.puntos_requeridos)
    lm[28].visibility = 0.1                         # perdido del todo: no se inventa un paso
    assert VP.medir(perfil, lm, S.ANCHO, S.ALTO)[0] is None
    lm[27].visibility = lm[28].visibility = 0.4     # ninguno de los dos se ve bien: no se arma la sesión
    assert not F._pares_visibles(lm, perfil.puntos_requeridos)


# ------------------------------------------------------------------------------------------------------ sostenida
@pytest.mark.parametrize("clave", SOSTENIDAS)
def test_cuenta_los_segundos_en_la_postura_y_no_los_de_fuera(motor, clave):
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    r.recorrer(S.quieto(fuera(perfil), 5.2))
    assert r.cuenta == 5
    assert r.infos[-1]["sosteniendo"] and r.infos[-1]["direccion_sugerida"] == perfil.cue_reposo
    r.recorrer(S.quieto(0.0, 3.0))                 # baja el pie / junta los pies: el tiempo no corre
    assert r.cuenta == 5 and r.infos[-1]["direccion_sugerida"] == perfil.cue_llegada
    r.recorrer(S.quieto(fuera(perfil), 3.2))       # y se acumula con lo anterior (10 segundos se pueden hacer en dos tramos)
    assert r.cuenta == 8
    assert r.infos[-1]["unidad_cuenta"] == "segundos" and r.infos[-1]["repeticion_incompleta"] is False


@pytest.mark.parametrize("clave", SOSTENIDAS)
def test_una_postura_que_no_llega_al_umbral_no_suma(motor, clave):
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    r.recorrer(S.quieto((perfil.reposo + perfil.llegada) / 2, 4.0))
    assert r.cuenta == 0


@pytest.mark.parametrize("clave", SOSTENIDAS)
def test_entre_reposo_y_llegada_la_postura_se_mantiene_si_ya_se_habia_alcanzado(motor, clave):
    """Histéresis: un temblor que baja un poco del umbral de llegada no corta la cuenta."""
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    r.recorrer(S.quieto(fuera(perfil), 1.0) + S.quieto((perfil.reposo + perfil.llegada) / 2, 2.2))
    assert r.cuenta == 3


@pytest.mark.parametrize("clave", SOSTENIDAS)
def test_perder_a_la_persona_conserva_los_segundos_y_no_regala_los_del_corte(motor, clave):
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    r.recorrer(S.quieto(fuera(perfil), 2.2))
    r.nadie(90)                                    # tres segundos sin nadie
    assert r.cuenta == 2
    r.recorrer(S.quieto(fuera(perfil), 0.6))       # vuelve ya en la postura: primero hay que validar que se ve
    assert r.cuenta == 2
    r.recorrer(S.quieto(fuera(perfil), 2.2))
    assert r.cuenta == 4


# ---------------------------------------------------------------------------------------------------- alternancia
def pasos(perfil, n, segundos=0.6):
    """``n`` pasos: el valor va de un lado al otro del cero, partiendo de parado."""
    a = fuera(perfil)
    valores, actual = [], 0.0
    for i in range(n):
        destino = a if i % 2 == 0 else -a
        valores += S.tramo(actual, destino, segundos)
        actual = destino
    return valores


@pytest.mark.parametrize("clave", PASOS)
def test_cada_cambio_de_pie_es_un_paso(motor, clave):
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    r.recorrer(pasos(perfil, 7))
    assert r.cuenta == 7 and r.infos[-1]["unidad_cuenta"] == "pasos"


@pytest.mark.parametrize("clave", PASOS)
def test_con_el_filtro_oneeuro_activo_los_pasos_son_los_mismos(motor, clave):
    perfil = VP.PERFILES[clave]
    r = motor(clave, usar_filtro=True)
    armar(r)
    r.recorrer(pasos(perfil, 6, segundos=0.8))
    r.recorrer(S.quieto(-fuera(perfil), 0.5))      # el filtro retrasa el valor una fracción de segundo: se espera a que llegue
    assert r.cuenta == 6


@pytest.mark.parametrize("clave", PASOS)
def test_balancearse_sin_llegar_al_umbral_no_cuenta_pasos(motor, clave):
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    corto = (perfil.reposo + perfil.llegada) / 2
    for _ in range(4):
        r.recorrer(S.tramo(0.0, corto, 0.4) + S.tramo(corto, -corto, 0.4) + S.tramo(-corto, 0.0, 0.4))
    assert r.cuenta == 0


@pytest.mark.parametrize("clave", PASOS)
def test_no_cuenta_pasos_antes_de_ver_a_la_persona_parada(motor, clave):
    """Quien ya viene caminando no arma la sesión: hay que partir de pie con los pies juntos."""
    perfil = VP.PERFILES[clave]
    r = motor(clave)
    r.recorrer(pasos(perfil, 5)[10:])
    assert r.cuenta == 0 and r.sesion.estado_sesion == F.ESTADO_VALIDANDO_POSTURA


@pytest.mark.parametrize("clave", PASOS)
def test_salir_del_cuadro_conserva_los_pasos_y_hay_que_volver_a_pararse(motor, clave):
    perfil = VP.PERFILES[clave]
    r = armar(motor(clave))
    r.recorrer(pasos(perfil, 4))
    r.nadie(40)
    assert r.cuenta == 4
    r.recorrer(S.quieto(0.0, 0.6) + pasos(perfil, 3))
    assert r.cuenta == 7


def test_caminar_en_ocho_cuenta_vueltas(motor):
    perfil = VP.PERFILES["figure_eight"]
    a = fuera(perfil)
    r = armar(motor("figure_eight"), valor=a)          # se arma con solo verse: ya está de lado y caminando
    r.recorrer(S.quieto(a, 1.0))
    assert r.cuenta == 0                               # la primera orientación solo fija la referencia
    r.recorrer(S.tramo(a, -a, 1.0) + S.quieto(-a, 1.0))
    assert r.cuenta == 0                               # media vuelta
    r.recorrer(S.tramo(-a, a, 1.0) + S.quieto(a, 1.0))
    assert r.cuenta == 1
    r.recorrer(S.tramo(a, -a, 1.0) + S.tramo(-a, a, 1.0))
    assert r.cuenta == 2 and r.infos[-1]["unidad_cuenta"] == "vueltas"


def test_mirar_a_la_camara_al_girar_no_cuenta_como_cambio(motor):
    perfil = VP.PERFILES["figure_eight"]
    a = fuera(perfil)
    r = armar(motor("figure_eight"), valor=a)
    for _ in range(3):                                 # pasa por el frente (valor ~0) y vuelve al mismo lado
        r.recorrer(S.tramo(a, 0.0, 0.5) + S.tramo(0.0, a, 0.5))
    assert r.cuenta == 0


# ------------------------------------------------------------------------------------------------------ actividad
def test_la_caminata_cuenta_los_minutos_en_que_hay_pasos(motor):
    perfil = VP.PERFILES["walking_plan"]
    r = armar(motor("walking_plan"))
    r.recorrer(pasos(perfil, 250, segundos=0.5))       # 125 segundos caminando
    assert r.cuenta == 2 and r.infos[-1]["unidad_cuenta"] == "minutos"
    medido = r.infos[-1]["segundos_medidos"]
    assert 120 <= medido <= 125
    r.recorrer(S.quieto(0.0, 60.0))                    # un minuto parada: solo corre la ventana de gracia tras el último paso
    assert r.cuenta == 2
    assert r.infos[-1]["segundos_medidos"] - medido <= VP.VENTANA_ACTIVIDAD_MS / 1000 + 0.1


def test_estar_de_pie_frente_a_la_camara_no_cuenta_como_caminar(motor):
    r = armar(motor("walking_plan"))
    r.recorrer(S.quieto(0.0, 90.0))
    assert r.cuenta == 0 and r.infos[-1]["segundos_medidos"] == 0


# -------------------------------------------------------------------------------- el recorrido de la persona mayor
@pytest.mark.parametrize("clave, unidad", [(c, p.cuenta) for c, p in VP.PERFILES.items()])
def test_el_recorrido_usa_la_camara_en_la_unidad_del_ejercicio(clave, unidad):
    assert recorrido.tipo_de_paso({"tipo_evaluacion": clave, "unidad_dosis": unidad}) == "camara"


def test_un_movimiento_que_cuenta_otra_unidad_no_se_usa_con_camara():
    assert recorrido.tipo_de_paso({"tipo_evaluacion": "sit_to_stand", "unidad_dosis": "segundos"}) == "tiempo"
    assert recorrido.tipo_de_paso({"tipo_evaluacion": "one_leg_stand", "unidad_dosis": "repeticiones"}) == "declarado"
    assert recorrido.tipo_de_paso({"tipo_evaluacion": None, "unidad_dosis": "segundos"}) == "tiempo"


def test_el_objetivo_de_una_postura_por_lado_son_los_segundos_de_los_dos_lados():
    catalogo = {21: {"id": 21, "nombre": "Pararse sobre una pierna", "unidad_dosis": "segundos", "por_lado": True,
                     "tipo_evaluacion": "one_leg_stand"}}
    (paso,) = recorrido.armar([{"id": 1, "fk_id_ejercicio": 21, "cantidad": 10, "series": 1}], catalogo, {})
    assert paso["tipo"] == "camara" and paso["objetivo_camara"] == 20 and paso["unidad"] == "segundos"
