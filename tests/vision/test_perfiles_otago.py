"""Perfiles de Otago (app/vision_perfiles.py) contra el motor real con poses sintéticas.

Lo que fija: que cada perfil cuenta ciclos completos, no cuenta recorridos a medias ni antes de validar la postura, que no se rompe con un
solo lado a la vista ni al perder a la persona, y que la tabla de perfiles, el catálogo y la documentación no se desalineen.
**No** dice que los umbrales sean los correctos para una persona real: están sin calibrar (docs/calibracion_otago.md).
"""

import re
from math import cos, radians, sin

import pytest

from app import functions as F
from app import vision_perfiles as VP
from app.constants import EJERCICIOS_CAMARA
from tests.conftest import RAIZ
from tests.vision import sintetico as S
from tests.vision import sintetico_otago as O


@pytest.fixture
def motor(monkeypatch):
    return lambda clave, **kw: O.ReproductorPerfil(monkeypatch, clave, **kw)


def con_sesion_armada(motor, clave, **kw):
    r = motor(clave, **kw)
    r.recorrer(O.armado(clave))
    assert r.sesion.estado_sesion == F.ESTADO_CONTANDO
    return r


# ------------------------------------------------------------------------------------------------ geometría pura
def test_angulo_en_mide_el_angulo_del_vertice():
    assert VP.angulo_en((0, 0), (0, 10), (10, 10)) == pytest.approx(90.0)
    assert VP.angulo_en((0, 0), (0, 10), (0, 20)) == pytest.approx(180.0)
    assert VP.angulo_en((0, 10), (0, 10), (5, 5)) is None          # puntos coincidentes: no hay ángulo


@pytest.mark.parametrize("grados", [0.0, 10.0, 25.0, 40.0])
def test_inclinacion_del_pie_es_positiva_con_el_talon_alzado_y_negativa_con_la_punta_alzada(grados):
    r = radians(grados)
    alzado = {"talon": (100.0, 300.0), "punta": (100.0 + 80 * cos(r), 300.0 + 80 * sin(r))}      # la punta más abajo
    assert VP.inclinacion_pie(alzado) == pytest.approx(grados, abs=1e-6)
    punta_arriba = {"talon": (100.0, 300.0), "punta": (100.0 + 80 * cos(r), 300.0 - 80 * sin(r))}
    assert VP.inclinacion_pie(punta_arriba) == pytest.approx(-grados, abs=1e-6)


def test_abduccion_es_cero_con_la_pierna_recta_y_crece_al_separarla():
    assert VP.abduccion_pierna({"cadera": (100.0, 100.0), "tobillo": (100.0, 300.0)}) == pytest.approx(0.0)
    assert VP.abduccion_pierna({"cadera": (100.0, 100.0), "tobillo": (200.0, 200.0)}) == pytest.approx(45.0)


@pytest.mark.parametrize("clave", O.PERFILES)
def test_las_poses_sinteticas_reproducen_el_valor_que_miden_los_perfiles(clave):
    """Comprueba el propio generador de poses: si esto falla, las demás pruebas no dicen nada."""
    perfil = VP.PERFILES[clave]
    for valor in O.CICLO[clave]:
        medido, _ = VP.medir(perfil, O.pose_perfil(clave, valor), S.ANCHO, S.ALTO)
        assert medido == pytest.approx(valor, abs=0.5), (clave, valor)


def test_evaluar_agrega_solo_los_lados_que_se_ven():
    perfil = VP.PERFILES["knee_bend"]
    assert VP.evaluar(perfil, [None, None]) == (None, [None, None])
    valor, por_lado = VP.evaluar(perfil, [None, {"cadera": (0, 0), "rodilla": (0, 10), "tobillo": (10, 10)}])
    assert valor == pytest.approx(90.0) and por_lado[0] is None


# ------------------------------------------------------------------------------------------------------- conteo
@pytest.mark.parametrize("clave", O.PERFILES)
def test_n_ciclos_completos_dan_n_repeticiones(motor, clave):
    r = con_sesion_armada(motor, clave)
    for _ in range(4):
        r.recorrer(O.ciclo(clave))
    assert r.cuenta == 4


@pytest.mark.parametrize("clave", O.PERFILES)
def test_con_el_filtro_oneeuro_activo_el_conteo_no_cambia(motor, clave):
    r = con_sesion_armada(motor, clave, usar_filtro=True)
    for _ in range(3):
        r.recorrer(O.ciclo(clave, segundos=2.5))
    r.recorrer(O.armado(clave))
    assert r.cuenta == 3


@pytest.mark.parametrize("clave", O.PERFILES)
def test_un_recorrido_que_no_llega_al_umbral_no_se_cuenta(motor, clave):
    reposo, llegada = O.CICLO[clave]
    a_medias = reposo + (llegada - reposo) * 0.3
    r = con_sesion_armada(motor, clave)
    for _ in range(3):
        r.recorrer(O.ciclo(clave, llegada=a_medias))
    assert r.cuenta == 0


@pytest.mark.parametrize("clave", O.PERFILES)
def test_no_se_cuenta_nada_antes_de_validar_la_postura_inicial(motor, clave):
    """Se arranca en el punto de llegada: el primer regreso al reposo solo arma la sesión; recién el ciclo siguiente suma."""
    reposo, llegada = O.CICLO[clave]
    r = motor(clave)
    r.recorrer(S.quieto(llegada, 0.6) + S.tramo(llegada, reposo, 1.0))
    assert r.cuenta == 0


@pytest.mark.parametrize("clave", O.CON_UN_LADO)
def test_cuenta_con_un_solo_lado_a_la_vista(motor, clave):
    """En vista de perfil el lado lejano se tapa: no debe impedir armar ni contar."""
    r = motor(clave, lado_b_visible=False)
    r.recorrer(O.armado(clave))
    assert r.sesion.estado_sesion == F.ESTADO_CONTANDO
    for _ in range(2):
        r.recorrer(O.ciclo(clave))
    assert r.cuenta == 2


@pytest.mark.parametrize("clave", O.PERFILES)
def test_perder_a_la_persona_conserva_lo_contado_y_descarta_la_repeticion_a_medias(motor, clave):
    r = con_sesion_armada(motor, clave)
    r.recorrer(O.ciclo(clave))
    reposo, llegada = O.CICLO[clave]
    r.recorrer(S.tramo(reposo, llegada, 0.5))      # a mitad de una repetición...
    r.nadie(40)                                    # ...se pierde a la persona
    assert r.cuenta == 1
    assert r.sesion.estado_sesion in (F.ESTADO_PERSONA_PERDIDA, F.ESTADO_SIN_PERSONA)
    r.recorrer(O.armado(clave, 0.6))               # vuelve y hay que validar la postura de nuevo
    assert r.cuenta == 1


@pytest.mark.parametrize("clave", O.PERFILES)
def test_las_senales_son_las_que_espera_el_resto_de_la_app(motor, clave):
    r = con_sesion_armada(motor, clave)
    r.recorrer(O.ciclo(clave))
    info = r.infos[-1]
    perfil = VP.PERFILES[clave]
    for campo in ("angulo_principal", perfil.clave_info, "count", "direccion_sugerida", "movimiento_brusco",
                  "repeticion_incompleta", "rango_movimiento", "estado_sesion", "detectado"):
        assert campo in info, campo
    assert info["calibrado"] is False                       # la pantalla del kinesiólogo puede avisarlo
    assert info["rango_movimiento"] >= perfil.rango_minimo   # el ciclo de la prueba recorre más que el mínimo


@pytest.mark.parametrize("clave", O.PERFILES)
def test_la_direccion_sugerida_alterna_entre_los_dos_avisos_del_perfil(motor, clave):
    perfil = VP.PERFILES[clave]
    r = con_sesion_armada(motor, clave)
    r.recorrer(O.ciclo(clave))
    vistas = {i.get("direccion_sugerida") for i in r.infos if i.get("direccion_sugerida")}
    assert vistas == {perfil.cue_llegada, perfil.cue_reposo}


# --------------------------------------------------------------------------------- tabla, catálogo y documentos
def test_los_perfiles_estan_registrados_en_el_motor_y_en_el_catalogo():
    assert set(VP.PERFILES) <= set(F.EJERCICIOS_VALIDOS)
    assert set(VP.PERFILES) <= {k for k, _ in EJERCICIOS_CAMARA}
    for clave, perfil in VP.PERFILES.items():
        assert perfil.clave == clave and perfil.agregacion in ("max", "min", "media")
        assert (perfil.metrica in VP.METRICAS) != (perfil.metrica in VP.METRICAS_CUERPO)        # en una de las dos tablas
        assert perfil.modo in VP.MODOS and perfil.cuenta in VP.CUENTAS and perfil.unidad in ("°", "%")
        assert perfil.por_cuenta >= 1 and perfil.armado in ("reposo", "visible")
        assert perfil.metrica in VP.LECTURA_METRICA and perfil.segmentos() and perfil.puntos_requeridos
        assert perfil.sentido in ("sube", "baja") and perfil.vista in ("perfil", "frente")
        # reposo y llegada deben quedar en el orden del sentido, o el ciclo no puede completarse
        assert (perfil.reposo < perfil.llegada) if perfil.sentido == "sube" else (perfil.reposo > perfil.llegada)
        assert perfil.rango_minimo > 0 and perfil.supuesto


def test_ningun_perfil_se_declara_calibrado_sin_haberlo_calibrado():
    """Cuando se calibre uno con personas, se cambia ``calibrado`` a propósito y esta prueba se ajusta junto con docs/calibracion_otago.md."""
    assert [c for c, p in VP.PERFILES.items() if p.calibrado] == []


def _catalogo_otago():
    sql = open(f"{RAIZ}/supabase/migrations/20261023120000_catalogo_otago.sql", encoding="utf-8").read()
    return set(re.findall(r"^ \('([^']+)', '(?:flexibilidad|fortalecimiento|equilibrio|caminata)'", sql, flags=re.M))


def test_cada_ejercicio_de_otago_esta_medido_por_camara_o_dice_por_que_no():
    catalogo = _catalogo_otago()
    medidos = {p.nombre for p in VP.PERFILES.values()} | set(VP.PROCESADORES_PROPIOS.values())
    assert len(catalogo) == 23
    assert medidos | set(VP.SIN_MEDICION_POR_CAMARA) == catalogo
    assert not medidos & set(VP.SIN_MEDICION_POR_CAMARA)          # ninguno está en las dos listas
    assert all(motivo.strip() for motivo in VP.SIN_MEDICION_POR_CAMARA.values())


def test_las_migraciones_asocian_cada_perfil_con_su_ejercicio():
    """Los seis primeros llegaron en una migración y los quince restantes en otra, que además rehace la restricción con todos."""
    primera = open(f"{RAIZ}/supabase/migrations/20261029100000_otago_camara.sql", encoding="utf-8").read()
    segunda = open(f"{RAIZ}/supabase/migrations/20261112100000_otago_camara_completo.sql", encoding="utf-8").read()
    asociados = dict((n, c) for n, c in re.findall(r"\('([^']+)',\s+'([a-z_]+)'\)", primera + segunda))
    assert asociados == {p.nombre: p.clave for p in VP.PERFILES.values()}
    for clave in VP.PERFILES:
        assert f"'{clave}'" in segunda.split("check (")[1]         # y la restricción vigente de la columna los admite


def test_el_motor_cuenta_cada_ejercicio_en_la_unidad_en_que_la_biblioteca_lo_dosifica():
    """Si no coinciden, el recorrido de la persona mayor no usa la cámara en ese ejercicio (services/recorrido.tipo_de_paso)."""
    sql = open(f"{RAIZ}/supabase/migrations/20261023120000_catalogo_otago.sql", encoding="utf-8").read()
    for perfil in VP.PERFILES.values():
        fila = next(linea for linea in sql.splitlines() if linea.startswith(f" ('{perfil.nombre}',"))
        assert f"'{perfil.cuenta}'" in fila, (perfil.clave, perfil.cuenta, fila[:120])
    assert VP.cuenta_de("sit_to_stand") == VP.cuenta_de("squat") == "repeticiones" and VP.cuenta_de("no_existe") is None


def test_la_tabla_del_documento_de_calibracion_es_la_de_los_perfiles():
    doc = open(f"{RAIZ}/docs/calibracion_otago.md", encoding="utf-8").read()
    assert VP.tabla_markdown() in doc, "regenerar la tabla: python -c 'from app import vision_perfiles as V; print(V.tabla_markdown())'"
    for nombre in VP.SIN_MEDICION_POR_CAMARA:
        assert nombre in doc


# -------------------------------------------------------------------------------------------- ayudas de calibración
def test_percentil_interpola():
    assert VP.percentil([1, 2, 3, 4, 5], 50) == 3
    assert VP.percentil([0, 10], 25) == pytest.approx(2.5)
    with pytest.raises(ValueError):
        VP.percentil([], 50)


@pytest.mark.parametrize("clave", O.PERFILES)
def test_los_umbrales_sugeridos_sobre_un_ciclo_perfecto_cuentan_ese_mismo_ciclo(clave):
    """Si se calibra con los valores de un ciclo, los umbrales sugeridos deben dejar completar ese ciclo (en el orden del sentido)."""
    perfil = VP.PERFILES[clave]
    valores = O.ciclo(clave, segundos=4.0)
    sugerido = VP.sugerir_umbrales(perfil, valores, rangos_por_repeticion=[abs(O.CICLO[clave][1] - O.CICLO[clave][0])])
    reposo, llegada = O.CICLO[clave]
    assert perfil.sentido and ((sugerido["reposo"] < sugerido["llegada"]) == (perfil.sentido == "sube"))
    en_reposo = (reposo <= sugerido["reposo"]) if perfil.sentido == "sube" else (reposo >= sugerido["reposo"])
    en_llegada = (llegada >= sugerido["llegada"]) if perfil.sentido == "sube" else (llegada <= sugerido["llegada"])
    assert en_reposo and en_llegada
    assert 0 < sugerido["rango_minimo"] < abs(llegada - reposo)
