"""Pruebas de punta a punta: Chrome real con una cámara falsa que reproduce un video.

Recorren lo que las demás pruebas no ven: el navegador capturando, el canal en tiempo
real, el motor con MediaPipe y la base. Sirven para HU-04 (Detener y cerrar la pestaña),
para medir el caudal (HT-27) y como base de la aceptación de HU-28.

Solo en local y a pedido: ``E2E=1 pytest tests/e2e``. Requieren:
  - ``pip install -r requirements-e2e.txt`` (Playwright; usa el Chrome instalado),
  - ``ffmpeg`` (convierte el video en la cámara falsa),
  - ``supabase start`` con las migraciones y el seed, y el ``.env`` apuntando a esa base,
  - el modelo de pose descargado (app/models/descargar_modelo.sh).
"""

import os
import shutil
import socket
import subprocess
import sys
import time

import httpx
import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VIDEOS = os.path.join(RAIZ, "app", "static", "videos")

try:
    import axe_playwright_python  # noqa: F401
    import playwright  # noqa: F401
except ImportError:
    collect_ignore_glob = ["test_*.py"]


def pytest_collection_modifyitems(items):
    motivo = None
    if os.environ.get("E2E") != "1":
        motivo = "pruebas de punta a punta: activar con E2E=1"
    elif not shutil.which("ffmpeg"):
        motivo = "falta ffmpeg"
    for item in items:
        if "tests/e2e/" in item.nodeid.replace(os.sep, "/"):
            item.add_marker(pytest.mark.e2e)
            if motivo:
                item.add_marker(pytest.mark.skip(reason=motivo))


def _puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def camara_falsa(tmp_path_factory):
    """``squat2.mp4`` (vertical) como una webcam de 640x480 a 30 fps, sin deformarlo:
    se escala a 480 de alto y se rellena a los lados (estirarlo cambiaría los ángulos)."""
    destino = tmp_path_factory.mktemp("camara") / "squat2.mjpeg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(VIDEOS, "squat2.mp4"),
                    "-vf", "scale=-2:480,pad=640:480:(ow-iw)/2:0,fps=30", "-q:v", "3", str(destino)],
                   check=True)
    return destino


@pytest.fixture(scope="session")
def servidor():
    """La app real con gunicorn, igual que en el contenedor, en un puerto libre."""
    puerto = _puerto_libre()
    # tests/conftest.py fija claves de mentira en el entorno; la app real debe leer el .env.
    entorno = {k: v for k, v in os.environ.items()
               if k not in ("FLASK_SECRET_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY",
                            "SUPABASE_JWT_SECRET", "PASSWORD_SCRYPT_N")}
    proceso = subprocess.Popen(
        [sys.executable, "-m", "gunicorn", "--worker-class", "gthread", "--workers", "1",
         "--threads", "50", "--bind", f"127.0.0.1:{puerto}", "app:app"],
        cwd=RAIZ, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    url = f"http://127.0.0.1:{puerto}"
    limite = time.monotonic() + 30
    while time.monotonic() < limite:
        try:
            if httpx.get(f"{url}/login", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.3)
    else:
        proceso.terminate()
        pytest.fail("El servidor no arrancó: " + proceso.stderr.read().decode(errors="replace")[-2000:])
    yield url
    proceso.terminate()
    proceso.wait(timeout=10)


@pytest.fixture(scope="session")
def chrome(camara_falsa):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        # En el CI se usa el Chromium de Playwright (E2E_CANAL=chromium); en el equipo, el Chrome instalado.
        canal = os.environ.get("E2E_CANAL", "chrome")
        navegador = p.chromium.launch(channel=None if canal == "chromium" else canal, headless=True, args=[
            "--use-fake-ui-for-media-stream",          # concede la cámara sin preguntar
            "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-video-capture={camara_falsa}",
            "--autoplay-policy=no-user-gesture-required",
        ])
        yield navegador
        navegador.close()


@pytest.fixture(scope="session")
def sesion_kine(chrome, servidor):
    """Un solo inicio de sesión para toda la corrida (el login tiene límite por minuto)."""
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    pagina.goto(f"{servidor}/login")
    pagina.fill("[name=nombreUsuario]", "kine")
    pagina.fill("[name=password]", "kine123")
    with pagina.expect_navigation():
        pagina.click("[type=submit]")
    assert "/login" not in pagina.url, "no se pudo iniciar sesión como kine: " + pagina.inner_text("body")[:300]
    pagina.close()
    yield contexto
    contexto.close()


@pytest.fixture
def repo():
    """Repositorio contra la base local real (las claves de mentira de tests/conftest.py no sirven)."""
    from dotenv import dotenv_values
    from supabase import create_client

    from app.repositories import Repositorio
    ajustes = dotenv_values(os.path.join(RAIZ, ".env"))
    return Repositorio(create_client(ajustes["SUPABASE_URL"], ajustes["SUPABASE_SERVICE_ROLE_KEY"]))


@pytest.fixture
def evaluacion(repo, servidor):
    """Paciente de «kine» con una rutina que tiene una sentadilla; se borra al terminar."""
    t = repo._tabla
    kine = t("Usuarios").select("id").eq("username", "kine").execute().data[0]["id"]
    ninguna = t("Limitaciones").select("id").eq("nombre", "Ninguna").execute().data[0]["id"]
    paciente = t("Pacientes").insert({"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna,
                                      "nombre_completo": "Paciente E2E"}).execute().data[0]
    rutina = t("Rutinas").insert({"fk_id_paciente": paciente["id_paciente"], "titulo": "Rutina E2E"}).execute().data[0]
    ejercicio = t("Ejercicios").insert({"nombre": "Sentadilla E2E", "tipo_evaluacion": "squat"}).execute().data[0]
    item = t("RutinaEjercicios").insert({"fk_id_rutina": rutina["id"], "fk_id_ejercicio": ejercicio["id"],
                                         "orden": 10}).execute().data[0]
    yield {"url": f"{servidor}/rutina/{rutina['id']}/ejercicios/{item['id']}/evaluar",
           "rutina": rutina["id"], "paciente": paciente["id_paciente"]}
    t("Pacientes").delete().eq("id_paciente", paciente["id_paciente"]).execute()   # cascada
    t("Ejercicios").delete().eq("id", ejercicio["id"]).execute()


def registros_de(repo, rutina, esperar=0.0):
    """Filas de ``Registros`` de la rutina; espera hasta ``esperar`` s a que aparezca alguna."""
    limite = time.monotonic() + esperar
    while True:
        filas = repo._tabla("Registros").select("*").eq("fk_id_rutina", rutina).execute().data
        if filas or time.monotonic() >= limite:
            return filas
        time.sleep(0.3)
