"""Anular lo que quedó en la ficha equivocada, en Chrome real y contra la base local con sus permisos de verdad."""

from axe_playwright_python.sync_playwright import Axe

from tests.e2e.ayudas import esperar_animaciones
from tests.e2e.test_persona_mayor import esperar_texto

AXE = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}, "resultTypes": ["violations"]}


def sin_violaciones(pagina, donde):
    """WCAG 2.2 AA, como el resto de las pantallas del kinesiólogo."""
    esperar_animaciones(pagina)
    malas = [f"{v['id']}: {[n['target'] for n in v['nodes']][:3]}" for v in Axe().run(pagina, options=AXE).response["violations"]]
    assert not malas, f"{donde}: {malas}"


def _anular(pagina, caja, motivo):
    caja.locator("summary").click()
    caja.locator("[name=motivo]").fill(motivo)
    with pagina.expect_navigation():
        caja.locator("button[type=submit]").click()


def test_una_observacion_y_una_evaluacion_se_anulan_con_motivo_y_quedan_tachadas(sesion_kine, servidor, evaluacion, repo):
    id_paciente = evaluacion["paciente"]
    ejercicio = repo._tabla("RutinaEjercicios").select("fk_id_ejercicio").eq("fk_id_rutina", evaluacion["rutina"]).execute().data[0]["fk_id_ejercicio"]
    registro = repo._tabla("Registros").insert({"fk_id_paciente": id_paciente, "fk_id_ejercicio": ejercicio, "repeticiones": 7, "duracion": 20,
                                                "finalizado_en": "2026-12-27T15:00:00+00:00", "modo": "presencial", "medicion": "camara"}).execute().data[0]["id"]
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/paciente/{id_paciente}?pestana=evolucion")
        esperar_texto(pagina, "#observaciones", "no se puede modificar", segundos=10)
        pagina.fill("[name=texto]", "Observación E2E de otra persona")
        with pagina.expect_navigation():
            pagina.click("button:has-text('Guardar observación')")
        esperar_texto(pagina, "body", "guardada en la ficha de Paciente E2E", segundos=10)
        pagina.locator("#observaciones summary").click()
        sin_violaciones(pagina, "observación con el motivo abierto")
        pagina.locator("#observaciones summary").click()
        _anular(pagina, pagina.locator("#observaciones li").first, "Era de otro paciente")
        pagina.wait_for_selector("#observaciones s")
        assert pagina.locator("#observaciones s").inner_text() == "Observación E2E de otra persona"
        assert "Anulada" in pagina.inner_text("#observaciones") and "Era de otro paciente" in pagina.inner_text("#observaciones")
        sin_violaciones(pagina, "observación anulada")
        fila = repo._tabla("Observaciones").select("*").eq("fk_id_paciente", id_paciente).execute().data[0]
        assert fila["anulada_en"] and fila["anulada_por"] == fila["fk_id_usuario"] and fila["texto"] == "Observación E2E de otra persona"

        pagina.goto(f"{servidor}/paciente/{id_paciente}?pestana=historial")
        _anular(pagina, pagina.locator("tbody tr").first, "Evalué a otra persona")
        pagina.wait_for_selector("tbody s")
        assert "pestana=historial" in pagina.url and "Evalué a otra persona" in pagina.inner_text("tbody")
        assert pagina.locator("tbody summary").count() == 0
        sin_violaciones(pagina, "evaluación anulada")
        guardado = repo._tabla("Registros").select("*").eq("id", registro).execute().data[0]
        assert guardado["anulada_en"] and guardado["repeticiones"] == 7
    finally:
        pagina.close()


def test_al_cambiar_de_paciente_no_queda_el_resultado_del_anterior(sesion_kine, servidor, evaluacion):
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/video_template")
        pagina.click("#toggleButton")
        pagina.select_option("#selectorPaciente", str(evaluacion["paciente"]))
        assert "Se guardará en la ficha de Paciente E2E" in pagina.inner_text("#avisoModoLibre")
        assert "cuando estén listos" in pagina.inner_text("main") and "guardado (" not in pagina.inner_text("main")
    finally:
        pagina.close()
