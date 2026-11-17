"""HU-23 y HU-25 en Chrome real: la pestaña Evolución (gráfico, tabla, observaciones) pasa axe-core y se puede usar."""

import os
from datetime import datetime, timedelta, timezone

from axe_playwright_python.sync_playwright import Axe

from tests.e2e.ayudas import esperar_animaciones

AXE = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}, "resultTypes": ["violations"]}


def sin_violaciones(pagina, donde):
    esperar_animaciones(pagina)
    malas = [f"{v['id']}: {v['help']} -> {[n['target'] for n in v['nodes']][:3]}" for v in Axe().run(pagina, options=AXE).response["violations"]]
    assert not malas, f"{donde}: {malas}"


def test_la_pestana_evolucion_se_ve_se_lee_y_se_puede_anotar(sesion_kine, servidor, evaluacion, repo):
    paciente = evaluacion["paciente"]
    ejercicio = repo._tabla("Ejercicios").select("id").eq("nombre", "Sentadilla E2E").execute().data[0]["id"]
    for dias, reps, bruscos in ((4, 6, 2), (3, 7, 1), (1, 11, 0)):
        fin = (datetime.now(timezone.utc) - timedelta(days=dias, hours=1)).isoformat()
        repo._tabla("Registros").insert({"fk_id_paciente": paciente, "fk_id_ejercicio": ejercicio, "medicion": "camara", "repeticiones": reps,
                                         "movimientos_bruscos": bruscos, "finalizado_en": fin, "iniciado_en": fin}).execute()
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/paciente/{paciente}?pestana=evolucion")
        assert "Evolución de Paciente E2E" in pagina.inner_text("main")
        assert pagina.locator("article[aria-labelledby='serie-1'] svg.gt-serie").count() == 1 and pagina.locator("article[aria-labelledby='serie-1'] svg.gt-serie circle").count() == 3
        assert "Mejoró respecto de las sesiones anteriores" in pagina.inner_text("main")
        sin_violaciones(pagina, "evolución")

        pagina.fill("#texto", "Se para sin apoyarse en la mesa")
        with pagina.expect_navigation():
            pagina.click("button:has-text('Guardar observación')")
        assert "Se para sin apoyarse en la mesa" in pagina.inner_text("#observaciones")
        sin_violaciones(pagina, "evolución con observaciones")

        carpeta = os.environ.get("E2E_CAPTURAS")
        if carpeta:
            pagina.screenshot(path=os.path.join(carpeta, "evolucion.png"), full_page=True)
    finally:
        pagina.close()
