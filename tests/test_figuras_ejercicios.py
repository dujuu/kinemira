"""Cada ejercicio de Otago que mide la cámara tiene su figura de demostración (front/src/lib/figuras.json)."""
import json
from pathlib import Path

from app import vision_perfiles

RUTA = Path(__file__).resolve().parent.parent / "front" / "src" / "lib" / "figuras.json"


def _figuras():
    return json.loads(RUTA.read_text(encoding="utf-8"))


def test_los_23_ejercicios_medidos_tienen_figura():
    medidos = set(vision_perfiles.PERFILES) | set(vision_perfiles.PROCESADORES_PROPIOS)
    assert len(medidos) == 23
    assert medidos | {"squat", "pushup"} == set(_figuras()), "figuras.json = ejercicios del motor de visión + sentadilla y flexión"


def test_la_vista_de_la_figura_es_la_que_pide_el_perfil():
    """La persona se demuestra desde donde la cámara debe verla: perfil o frente."""
    for clave, perfil in vision_perfiles.PERFILES.items():
        assert _figuras()[clave]["vista"] == perfil.vista, clave


def test_cada_figura_tiene_un_rotulo_por_pose():
    for clave, f in _figuras().items():
        assert len(f["rotulos"]) == len(f["poses"]) >= 2, clave
