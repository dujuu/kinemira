"""HU-04 en el navegador real: el resultado se guarda al detener y al cerrar la pestaña."""

import re
import time

from playwright.sync_api import expect

from tests.e2e.conftest import registros_de


def iniciar(contexto, url, repeticiones_minimas):
    pagina = contexto.new_page()
    pagina.goto(url)
    pagina.click("#toggleButton")   # de la vista del tutorial a la de retroalimentación en vivo
    pagina.click("#botonIniciar")
    # Sin wait_for_function: la política de seguridad de la app prohíbe evaluar texto como código.
    limite = time.monotonic() + 60
    while time.monotonic() < limite:
        if int(pagina.text_content("#contadorTexto") or 0) >= repeticiones_minimas:
            return pagina
        pagina.wait_for_timeout(300)
    raise AssertionError("la cámara falsa no llegó a contar: " + pagina.text_content("#estadoTexto"))


def test_detener_guarda_el_resultado_y_muestra_el_acuse(sesion_kine, evaluacion, repo):
    pagina = iniciar(sesion_kine, evaluacion["url"], 2)
    pagina.click("#botonDetener")
    expect(pagina.locator("#estadoTexto")).to_contain_text("Resultado guardado", timeout=5_000)
    mostradas = int(re.search(r"\((\d+) repeticiones\)", pagina.text_content("#estadoTexto")).group(1))
    pagina.close()

    (fila,) = registros_de(repo, evaluacion["rutina"])
    assert fila["motivo_fin"] == "finalizada" and fila["repeticiones"] == mostradas >= 2
    assert fila["fk_id_paciente"] == evaluacion["paciente"] and fila["duracion"] > 0


def test_cerrar_la_pestana_a_mitad_guarda_lo_realizado(sesion_kine, evaluacion, repo):
    pagina = iniciar(sesion_kine, evaluacion["url"], 1)
    pagina.close(run_before_unload=True)

    (fila,) = registros_de(repo, evaluacion["rutina"], esperar=10)
    assert fila["motivo_fin"] == "desconexion" and fila["repeticiones"] >= 1
