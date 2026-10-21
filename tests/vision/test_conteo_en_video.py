"""Conteo de repeticiones sobre los videos reales del repositorio (HT-03).

Reproducen la cadena completa: OpenCV -> MediaPipe -> filtro OneEuro ->
maquina de estados de sesion -> contador. Son la red de seguridad de la
congelacion de versiones (docs/registro_cambios.md): si actualizar OpenCV,
MediaPipe o el modelo cambia el conteo, fallan.

Referencias, verificadas viendo el video cuadro a cuadro (hojas de contacto en
docs/ablacion/*_hoja_de_contacto.jpg), no a partir de lo que el motor detecta:

  squat2.mp4 -> 8 sentadillas profundas, con extension completa entre una y otra.
  push1.mp4  -> NO tiene un conteo unico: es un compilado de variantes ("Narrow",
                "Staggered", "Archer", "Hand Release") con mas de 14 flexiones, la
                persona encadena repeticiones sin extender del todo el codo y los
                primeros ~185 cuadros son una introduccion arrodillado. Ver abajo.
"""



SENTADILLAS_REALES = 8
FLEXIONES_COMPLETAS_MINIMAS = 4  # cota inferior estable entre entornos, no el total del video


# ------------------------------------------------------------- squat2.mp4
def test_sentadilla_cuenta_las_8_repeticiones_reales(sentadilla):
    assert sentadilla.frames == 395
    assert sentadilla.cuenta_final == SENTADILLAS_REALES


def test_sentadilla_no_pierde_a_la_persona_y_arma_el_conteo(sentadilla):
    assert not sentadilla.se_perdio_la_persona
    assert sentadilla.frame_de_armado is not None


def test_sentadilla_ninguna_repeticion_se_cuenta_antes_de_armar(sentadilla):
    assert all(frame > sentadilla.frame_de_armado for frame, _, _ in sentadilla.repeticiones)


def test_sentadilla_sin_filtro_puede_perder_la_primera_repeticion_pero_no_inventa(sentadilla, modelo_de_pose):
    """Sin OneEuro el angulo de cadera oscila y la postura inicial se valida mas
    tarde (frame ~49 contra ~8): la primera repeticion (frame ~42) ya paso y no
    se cuenta. Con filtro se cuentan las 8. Sin filtro nunca debe contar de mas."""
    from tests.vision.conftest import reproducir
    sin_filtro = reproducir("squat2.mp4", "squat", usar_filtro=False)
    assert SENTADILLAS_REALES - 1 <= sin_filtro.cuenta_final <= SENTADILLAS_REALES
    assert sin_filtro.frame_de_armado > sentadilla.frame_de_armado


# -------------------------------------------------------------- push1.mp4
def test_flexion_solo_cuenta_recorrido_completo_y_no_inventa_repeticiones(flexion):
    """El motor cuenta una flexion cuando el codo baja a <= 90 y vuelve a >= 150
    grados (recorrido completo). En push1.mp4 eso da entre 4 y 7 segun el entorno
    (4 en la ablacion documentada, 6 en el equipo de desarrollo, 7 en el CI),
    porque varias flexiones bajan justo cerca de 90 grados.

    NO es un sobreconteo: cada repeticion contada contiene al menos un fondo real
    de flexion (verificado a mano). Al contrario, el video tiene mas de 14 y el
    motor cuenta pocas porque la persona encadena repeticiones sin extender el codo
    hasta 150 grados (picos de 117-147): son flexiones validas que no cumplen la
    regla de extension completa. Cambiar esa regla es una decision clinica, no un
    arreglo de errores; ver docs/trabajo_futuro.md."""
    assert flexion.frames == 1016
    assert 4 <= flexion.cuenta_final <= 8


def test_flexion_no_cuenta_nada_durante_la_introduccion_arrodillado(flexion):
    """Los primeros ~185 cuadros son la persona arrodillada hablando a camara."""
    assert all(frame > 185 for frame, _, _ in flexion.repeticiones)


def test_flexion_las_repeticiones_profundas_no_se_pierden(flexion):
    """Las de mayor recorrido (rango de codo >= ~85 grados) deben seguir contandose."""
    profundas = [r for _, _, r in flexion.repeticiones if r is not None and r >= 85]
    assert len(profundas) >= FLEXIONES_COMPLETAS_MINIMAS


def test_flexion_el_conteo_arranca_solo_con_la_postura_validada(flexion):
    assert flexion.frame_de_armado is not None and flexion.frame_de_armado > 0
    assert all(frame > flexion.frame_de_armado for frame, _, _ in flexion.repeticiones)
    assert not flexion.se_perdio_la_persona


def test_flexion_el_contador_nunca_retrocede(flexion):
    conteos = [n for _, n, _ in flexion.repeticiones]
    assert conteos == sorted(conteos) and conteos == list(range(1, len(conteos) + 1))
