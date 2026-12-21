"""La pantalla de evaluación del kinesiólogo siempre dice qué pasó con la cámara y qué hacer (negada, ausente, ocupada, sin soporte)."""

import time

import pytest
from playwright.sync_api import expect

FALLA = "navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('x', '%s'));"
SIN_API = "Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: undefined });"


@pytest.mark.parametrize("script,esperado", [
    (FALLA % "NotAllowedError", "No hay permiso para usar la cámara"),
    (FALLA % "NotFoundError", "No se encontró ninguna cámara"),
    (FALLA % "NotReadableError", "ocupada por otra aplicación"),
    (SIN_API, "no permite usar la cámara"),
])
def test_la_camara_que_falla_se_explica_y_se_puede_reintentar(sesion_kine, servidor, script, esperado):
    pagina = sesion_kine.new_page()
    pagina.add_init_script(script)
    errores = []
    pagina.on("pageerror", lambda e: errores.append(str(e)))
    pagina.goto(f"{servidor}/video_template")
    pagina.click("#toggleButton")
    pagina.click("#botonIniciar")
    expect(pagina.locator("#estadoTexto")).to_contain_text(esperado, timeout=5_000)
    assert not errores, errores                                   # sin pantalla rota por la falta de API
    # el botón vuelve a estar disponible: se puede corregir el permiso y reintentar sin recargar
    assert pagina.locator("#botonIniciar").is_enabled()
    pagina.click("#botonIniciar")
    expect(pagina.locator("#estadoTexto")).to_contain_text(esperado, timeout=5_000)
    pagina.close()
