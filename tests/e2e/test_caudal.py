"""HT-27: caudal real de una sesión bajo distintos enlaces de subida.

Mide el esquema ACTUAL (un JPEG por cuadro, sin tocar nada) con Chrome real, la cámara
falsa y el servidor real. El enlace de casa se emula con Toxiproxy (contenedor Docker) entre
el navegador y el servidor: limita la subida y agrega latencia, y funciona con WebSocket
(la emulación de red de Chrome no).

Escribe ``docs/caudal/<perfil>.json`` con las muestras; ``scripts/analizar_caudal.py`` las resume. Las de antes de HU-28
(un cuadro a la vez, calidad fija) quedaron en ``docs/caudal/antes_hu28/`` para comparar.
Se activa con E2E=1 y CAUDAL=1 (tarda ~15 s por perfil).
"""

import json
import os
import shutil
import subprocess
import time
from urllib.parse import urlparse

import httpx
import pytest

from tests.e2e.conftest import RAIZ

SEGUNDOS = 30            # la adaptacion (HU-28) reajusta cada 2 s: necesita tiempo para asentarse
SALIDA = os.path.join(RAIZ, "docs", "caudal")
API = "http://127.0.0.1:8474"
# nombre -> (subida en KB/s, latencia en ms por sentido); None = sin límite
PERFILES = {
    "libre": (None, 0),
    "fibra_100mbps": (12500, 10),
    "cable_20mbps": (2500, 25),
    "adsl_3mbps": (375, 40),
    "rural_1mbps": (125, 80),
}

pytestmark = pytest.mark.skipif(os.environ.get("CAUDAL") != "1" or not shutil.which("docker"),
                                reason="medición de caudal: activar con CAUDAL=1 (requiere Docker)")


@pytest.fixture(scope="module")
def toxiproxy():
    subprocess.run(["docker", "rm", "-f", "toxiproxy-caudal"], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--rm", "--name", "toxiproxy-caudal", "--network", "host",
                    "ghcr.io/shopify/toxiproxy:2.13.0"], check=True, capture_output=True)
    for _ in range(40):
        try:
            httpx.get(f"{API}/version", timeout=1)
            break
        except httpx.HTTPError:
            time.sleep(0.25)
    yield
    subprocess.run(["docker", "rm", "-f", "toxiproxy-caudal"], capture_output=True)


def _enlace(servidor, perfil):
    """Proxy 127.0.0.1:<puerto proxy> -> servidor, con los toxics del perfil; devuelve la URL a usar."""
    subida, latencia = PERFILES[perfil]
    destino = urlparse(servidor).netloc
    puerto = int(destino.split(":")[1]) + 1000
    httpx.delete(f"{API}/proxies/app")
    httpx.post(f"{API}/proxies", json={"name": "app", "listen": f"127.0.0.1:{puerto}", "upstream": destino}).raise_for_status()
    if latencia:
        for sentido in ("upstream", "downstream"):
            httpx.post(f"{API}/proxies/app/toxics", json={"type": "latency", "stream": sentido,
                                                         "attributes": {"latency": latencia}}).raise_for_status()
    if subida:
        httpx.post(f"{API}/proxies/app/toxics", json={"type": "bandwidth", "stream": "upstream",
                                                     "attributes": {"rate": subida}}).raise_for_status()
    return f"http://127.0.0.1:{puerto}"


@pytest.mark.parametrize("perfil", PERFILES)
def test_medir_perfil(perfil, toxiproxy, chrome, servidor, evaluacion):
    base = _enlace(servidor, perfil)
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    pagina.goto(f"{base}/login")
    pagina.fill("[name=nombreUsuario]", "kine")
    pagina.fill("[name=password]", "kine123")
    with pagina.expect_navigation(timeout=60_000):
        pagina.click("[type=submit]")
    pagina.goto(evaluacion["url"].replace(servidor, base) + "?medir=1", timeout=60_000)
    pagina.click("#toggleButton")
    pagina.click("#botonIniciar")
    pagina.wait_for_timeout(SEGUNDOS * 1000)
    muestras = pagina.evaluate("window.__medicion")
    repeticiones = int(pagina.text_content("#contadorTexto") or 0)
    calidad = pagina.evaluate("window.__calidadJpeg")
    pagina.close()
    contexto.close()

    assert muestras, f"{perfil}: no llegó ningún cuadro"
    os.makedirs(SALIDA, exist_ok=True)
    with open(os.path.join(SALIDA, f"{perfil}.json"), "w") as f:
        json.dump({"perfil": perfil, "subida_kb_s": PERFILES[perfil][0], "latencia_ms": PERFILES[perfil][1],
                   "segundos": SEGUNDOS, "repeticiones": repeticiones, "calidad_final": calidad, "muestras": muestras}, f)
