"""Las pantallas conocen todos los movimientos de la cámara: selector, dibujo del esqueleto, frases de la guía y marca «sin calibrar»."""

import json
import re

import pytest

from app import vision_perfiles as VP
from app.constants import EJERCICIOS_CAMARA
from tests.conftest import RAIZ, texto


def _fuente(ruta):
    return open(f"{RAIZ}/{ruta}", encoding="utf-8").read()


def _claves_del_mapa(js, nombre, sangria=4):
    """Claves de un objeto literal `const NOMBRE = { clave: ..., };` (solo el primer nivel).

    `sangria` es la de las claves: 4 si el objeto está dentro de una función, 2 si es de primer nivel del módulo.
    """
    cuerpo = js.split(f"const {nombre} = {{")[1].split("\n" + " " * (sangria - 2) + "};")[0]
    return set(re.findall(rf"^\s{{{sangria}}}(\w+):", cuerpo, flags=re.M))


@pytest.mark.parametrize("mapa", ["JOINTS_DESTACADOS", "SEGMENTOS_PRINCIPALES"])
def test_el_dibujo_del_kinesiologo_conoce_todos_los_movimientos(mapa):
    claves = _claves_del_mapa(_fuente("front/src/overlay.js"), mapa, sangria=2)
    faltan = {k for k, _ in EJERCICIOS_CAMARA} - claves
    assert not faltan, f"{mapa} no dibuja: {sorted(faltan)}"


def test_el_esqueleto_de_la_persona_mayor_conoce_todos_los_movimientos():
    claves = _claves_del_mapa(_fuente("app/static/js/paciente/esqueleto.js"), "SEGMENTOS")
    assert {k for k, _ in EJERCICIOS_CAMARA} <= claves


def test_el_selector_de_la_camara_libre_ofrece_todos_los_movimientos(kine_a):
    # La lista de ejercicios vive en el componente Vue: las claves en sus listas y los nombres en NOMBRES_EJERCICIO.
    assert 'id="evaluacion"' in texto(kine_a.get("/video_template"))
    componente = _fuente("front/src/EvaluacionKine.vue")
    listadas = set(re.findall(r'"(\w+)"', componente.split("const PRINCIPALES = [")[1].split("];")[0])) \
        | set(re.findall(r'"(\w+)"', componente.split("const OTAGO = [")[1].split("];")[0])) | {"dibujar_articulaciones"}
    for clave, _ in EJERCICIOS_CAMARA:
        assert clave in listadas, clave
    assert "Otago (umbrales sin calibrar)" in componente


def test_los_nombres_de_cam_html_coinciden_con_los_del_catalogo():
    fuente = _fuente("front/src/EvaluacionKine.vue")
    nombres = dict(re.findall(r'^\s{2}(\w+): "([^"]+)",', fuente.split("const NOMBRES_EJERCICIO = {")[1], flags=re.M))
    for clave, etiqueta in EJERCICIOS_CAMARA:
        if clave in VP.PERFILES:
            assert nombres.get(clave) == etiqueta, clave


def test_cada_aviso_de_direccion_de_los_perfiles_tiene_su_frase():
    frases = json.loads(_fuente("app/static/datos/frases_guia.json"))["direccion"]
    for p in VP.PERFILES.values():
        assert frases.get(p.cue_llegada) and frases.get(p.cue_reposo), p.clave


def test_la_lista_de_ejercicios_avisa_que_la_camara_aun_no_esta_calibrada(admin, fake_db):
    fake_db.rows("Ejercicios")[0]["tipo_evaluacion"] = "knee_bend"
    t = texto(admin.get("/listar_ejercicios"))
    assert "Evaluable por cámara · sin calibrar" in t
