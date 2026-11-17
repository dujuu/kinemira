"""Panel de rendimiento en Chrome real: la pantalla del kinesiólogo y la pestaña Evolución se ven, pasan axe-core y bajan su Excel."""

import os
from datetime import datetime, timedelta, timezone
from io import BytesIO

from openpyxl import load_workbook

from tests.e2e.test_evolucion_navegador import sin_violaciones


def _sembrar(repo, paciente, ejercicio, dias_y_repeticiones, modo="autoguiado"):
    """``dias_y_repeticiones``: (dias_atras, repeticiones, bruscos[, modo]); sin modo propio, el de la llamada (la persona sola)."""
    for dias, reps, bruscos, *propio in dias_y_repeticiones:
        fin = (datetime.now(timezone.utc) - timedelta(days=dias, hours=1)).isoformat()
        repo._tabla("Registros").insert({"fk_id_paciente": paciente, "fk_id_ejercicio": ejercicio, "medicion": "camara", "repeticiones": reps,
                                         "movimientos_bruscos": bruscos, "finalizado_en": fin, "iniciado_en": fin,
                                         "modo": propio[0] if propio else modo}).execute()


def _capturar(pagina, nombre):
    carpeta = os.environ.get("E2E_CAPTURAS")
    if carpeta:
        pagina.screenshot(path=os.path.join(carpeta, nombre), full_page=True, animations="disabled")   # al redimensionar, las animaciones de entrada reinician


def test_la_evolucion_muestra_el_rendimiento_y_la_sugerencia_y_baja_su_excel(sesion_kine, servidor, evaluacion, repo):
    paciente = evaluacion["paciente"]
    ejercicio = repo._tabla("Ejercicios").select("id").eq("nombre", "Sentadilla E2E").execute().data[0]["id"]
    repo._tabla("Ejercicios").update({"tipo": "fortalecimiento", "unidad_dosis": "repeticiones"}).eq("id", ejercicio).execute()
    _sembrar(repo, paciente, ejercicio, ((30, 10, 0, "supervisado"), (23, 11, 0), (16, 12, 1), (9, 13, 0, "supervisado"), (2, 16, 0), (1, 17, 0)))
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/paciente/{paciente}?pestana=evolucion")
        principal = pagina.inner_text("main")
        assert "Rendimiento general" in principal and "Repeticiones por semana" in principal
        assert pagina.locator("#rendimiento svg.gt-barras rect.gt-barras__barra").count() == 8
        assert pagina.locator("#rendimiento svg.gt-barras rect.gt-barras__barra--en-curso").count() == 1
        assert pagina.locator("#rendimiento svg.gt-barras rect.gt-barras__lugar--casa").count() >= 1       # el gráfico apilado: casa y presencial
        assert pagina.locator("#rendimiento svg.gt-barras rect.gt-barras__lugar--presencial").count() >= 1
        assert "4 en casa y 2 presenciales" in pagina.inner_text("#rendimiento") and pagina.locator("#rendimiento .gt-alert").count() == 0
        assert "Subir la exigencia: Sentadilla E2E" in pagina.inner_text("#sugerencias") and "decide el kinesiólogo" in pagina.inner_text("#sugerencias")
        sin_violaciones(pagina, "evolución con rendimiento y sugerencias")
        _capturar(pagina, "evolucion-rendimiento.png")

        with pagina.expect_download() as bajada:
            pagina.click("text=Descargar datos (Excel)")
        libro = load_workbook(BytesIO(open(bajada.value.path(), "rb").read()))
        assert libro.sheetnames == ["Resumen", "Por semana", "Por ejercicio", "Series", "Sugerencias", "Observaciones"]
        assert sorted({f[11] for f in libro["Series"].iter_rows(min_row=2, values_only=True)}) == ["En casa", "Presencial"]
        assert len(list(libro["Series"].iter_rows(min_row=2, values_only=True))) == 6
        assert [f[1] for f in libro["Sugerencias"].iter_rows(min_row=2, max_row=2, values_only=True)] == ["Subir la exigencia"]
    finally:
        pagina.close()


def test_el_panel_lista_al_paciente_pasa_axe_y_baja_el_excel_de_todos(sesion_kine, servidor, evaluacion, repo):
    paciente = evaluacion["paciente"]
    ejercicio = repo._tabla("Ejercicios").select("id").eq("nombre", "Sentadilla E2E").execute().data[0]["id"]
    _sembrar(repo, paciente, ejercicio, ((23, 12, 0), (16, 12, 0), (9, 12, 5), (2, 12, 6)), modo="supervisado")           # solo con el kinesiólogo
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/panel")
        assert "Panel de pacientes" in pagina.inner_text("h1")
        fila = pagina.locator("tbody tr", has_text="Paciente E2E")
        assert fila.count() == 1 and fila.locator("svg.gt-barras--mini rect.gt-barras__barra").count() == 8
        assert "Solo entrena cuando viene al centro" in fila.inner_text() and "0 · 4" in fila.inner_text()
        assert pagina.get_by_role("link", name="Panel").count() >= 1
        sin_violaciones(pagina, "panel de pacientes")
        _capturar(pagina, "panel-kine.png")
        pagina.set_viewport_size({"width": 390, "height": 844})                  # celular: tarjetas por fila, sin scroll horizontal
        assert pagina.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        sin_violaciones(pagina, "panel de pacientes en celular")
        _capturar(pagina, "panel-kine-celular.png")
        pagina.set_viewport_size({"width": 1280, "height": 720})

        with pagina.expect_download() as bajada:
            pagina.click("text=Descargar todo (Excel)")
        libro = load_workbook(BytesIO(open(bajada.value.path(), "rb").read()))
        nombres = [f[0] for f in libro["Pacientes"].iter_rows(min_row=2, values_only=True)]
        assert "Paciente E2E" in nombres
    finally:
        pagina.close()


def test_quien_solo_entrena_con_el_kinesiologo_ve_el_aviso_y_el_historial_dice_donde_se_hizo(sesion_kine, servidor, evaluacion, repo):
    paciente = evaluacion["paciente"]
    ejercicio = repo._tabla("Ejercicios").select("id").eq("nombre", "Sentadilla E2E").execute().data[0]["id"]
    _sembrar(repo, paciente, ejercicio, ((20, 10, 0), (13, 10, 0), (6, 10, 0)), modo="supervisado")
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/paciente/{paciente}?pestana=evolucion")
        assert "Solo entrena cuando viene al centro" in pagina.inner_text("#rendimiento")
        assert pagina.locator("#rendimiento svg.gt-barras rect.gt-barras__lugar--casa").count() == 0
        assert pagina.locator("#rendimiento svg.gt-barras rect.gt-barras__lugar--presencial").count() >= 1
        sin_violaciones(pagina, "evolución con aviso de solo en el centro")
        _capturar(pagina, "evolucion-solo-presencial.png")
        pagina.goto(f"{servidor}/paciente/{paciente}?pestana=historial")
        pagina.wait_for_selector("tbody tr")                                                                  # Vue dibuja la tabla tras cargar
        assert pagina.locator("tbody tr", has_text="Presencial").count() == 3 and pagina.locator("tbody tr", has_text="En casa").count() == 0
        sin_violaciones(pagina, "historial con la columna Dónde")
    finally:
        pagina.close()
