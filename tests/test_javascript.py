"""Pruebas del JavaScript sin navegador: ``node --test tests/js`` (el ejecutor de pruebas que trae Node).

El transporte de la camara y la maquina de estados del recorrido son JavaScript puro con un envoltorio que
permite cargarlos desde Node; aqui se corren junto con el resto de la bateria. Se saltan si Node no esta instalado."""

import glob
import os
import shutil
import subprocess

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVOS = sorted(glob.glob(os.path.join(RAIZ, "tests", "js", "*.test.js")))


@pytest.mark.skipif(not shutil.which("node"), reason="Node no está instalado")
def test_las_pruebas_de_javascript_pasan():
    r = subprocess.run(["node", "--test", *ARCHIVOS], capture_output=True, text=True, timeout=120, cwd=RAIZ)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
