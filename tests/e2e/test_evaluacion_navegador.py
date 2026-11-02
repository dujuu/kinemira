"""HU-04 en el navegador real: el resultado se guarda al detener y al cerrar la pestaña."""

import re
import time

from playwright.sync_api import expect

from tests.e2e.conftest import registros_de


VOZ_FALSA = """
window.__dichas = []; window.__encimadas = 0; window.__hablando = false;
window.SpeechSynthesisUtterance = function (t) { this.text = t; };
Object.defineProperty(window, "speechSynthesis", { configurable: true, value: {
  speak(f) { if (!f.text) return; if (window.__hablando) window.__encimadas++; window.__hablando = true; window.__dichas.push(f.text);
             setTimeout(() => { window.__hablando = false; f.onend && f.onend(); }, 200); },
  cancel() { window.__hablando = false; }, getVoices() { return []; }, addEventListener() {},
} });
"""


def iniciar(contexto, url, repeticiones_minimas, con_voz=False):
    pagina = contexto.new_page()
    if con_voz:
        pagina.add_init_script(VOZ_FALSA)
    pagina.goto(url)
    pagina.click("#toggleButton")
    if con_voz:
        pagina.check("#checkboxVoz")   # de la vista del tutorial a la de retroalimentación en vivo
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


def test_la_guia_por_voz_del_kinesiologo_cuenta_las_repeticiones_y_se_recuerda(sesion_kine, evaluacion, repo):
    """HU-18/HU-22 en la camara libre: dice cada numero sin encimarse, se apaga en vivo y la preferencia queda para la proxima vez."""
    pagina = iniciar(sesion_kine, evaluacion["url"], 2, con_voz=True)
    dichas = pagina.evaluate("window.__dichas")
    assert "1" in dichas and "2" in dichas and dichas.index("1") < dichas.index("2"), dichas
    assert pagina.evaluate("window.__encimadas") == 0
    assert pagina.evaluate("localStorage.getItem('kinemira.guia_por_voz')") == "1"
    antes = len(pagina.evaluate("window.__dichas"))
    pagina.uncheck("#checkboxVoz")                                  # en vivo, sin reiniciar la sesion ni perder el contador
    contador = int(pagina.text_content("#contadorTexto"))
    pagina.wait_for_timeout(1500)
    assert len(pagina.evaluate("window.__dichas")) == antes and int(pagina.text_content("#contadorTexto")) >= contador
    assert pagina.evaluate("localStorage.getItem('kinemira.guia_por_voz')") == "0"
    pagina.click("#botonDetener")
    pagina.close()
