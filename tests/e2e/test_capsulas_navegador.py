"""HU-08 / HU-10 en Chrome real: el compositor funciona sin recargar la página y cumple la CSP de la app."""

import re

from tests.e2e.conftest import RAIZ  # noqa: F401


def abrir(contexto, url):
    pagina = contexto.new_page()
    consola = []
    pagina.on("console", lambda m: consola.append((m.type, m.text)))
    pagina.on("pageerror", lambda e: consola.append(("pageerror", str(e))))
    pagina.goto(url)
    return pagina, consola


def agregar(pagina, nombre, nivel=""):
    pagina.select_option("#nuevoEjercicio", label=nombre)
    if nivel:
        pagina.select_option("#nuevoNivel", value=nivel)
    pagina.click("button[value=agregar]")
    pagina.wait_for_timeout(500)


def test_componer_reordenar_y_guardar_una_capsula_sin_recargar(sesion_kine, servidor, repo):
    pagina, consola = abrir(sesion_kine, f"{servidor}/capsulas/nueva")
    marca = pagina.evaluate("() => (window.__marca = Math.random())")            # sobrevive solo si NO se recarga
    pagina.fill("#nombre", "Cápsula E2E")
    pagina.select_option("#objetivo", value="equilibrio")
    agregar(pagina, "Sentarse y pararse", "A")
    agregar(pagina, "Pararse sobre una pierna", "C")
    assert pagina.evaluate("() => window.__marca") == marca                      # no recargó la página
    assert pagina.input_value("#items-0-cantidad") == "5"                        # Tabla 4, nivel A: 5 repeticiones
    assert pagina.input_value("#nombre") == "Cápsula E2E"                        # lo escrito se conserva

    pagina.click("button[value='subir:1']")                                      # reordenar antes de guardar
    pagina.wait_for_timeout(500)
    assert pagina.input_value("#items-0-nivel") == "C"
    assert re.search(r"min", pagina.inner_text("#titulo-duracion + p"))

    with pagina.expect_navigation():
        pagina.click(".gt-actions-row button[value=guardar]")
    assert pagina.url.endswith("/capsulas") and "Cápsula E2E" in pagina.inner_text("main")

    (cap,) = [c for c in repo._tabla("Capsulas").select("*").eq("nombre", "Cápsula E2E").execute().data]
    try:
        items = repo._tabla("CapsulaEjercicios").select("orden,nivel,cantidad").eq("fk_id_capsula", cap["id"]).order("orden").execute().data
        assert [(i["nivel"], i["cantidad"]) for i in items] == [("C", 10), ("A", 5)]
        violaciones = [t for k, t in consola if "Content Security Policy" in t or k == "pageerror"]
        assert not violaciones, violaciones
    finally:
        repo._tabla("Capsulas").delete().eq("id", cap["id"]).execute()
        pagina.close()


def test_duplicar_desde_la_lista(sesion_kine, servidor, repo):
    pagina, _ = abrir(sesion_kine, f"{servidor}/capsulas/nueva")
    pagina.fill("#nombre", "Original E2E")
    pagina.select_option("#objetivo", value="salud")
    agregar(pagina, "Caminar con el talón")
    with pagina.expect_navigation():
        pagina.click(".gt-actions-row button[value=guardar]")
    try:
        with pagina.expect_navigation():
            pagina.click("button[aria-label='Duplicar Original E2E']")
        assert "/editar" in pagina.url and "Original E2E (copia)" in pagina.input_value("#nombre")
    finally:
        pagina.close()
        for c in repo._tabla("Capsulas").select("id").like("nombre", "Original E2E%").execute().data:
            repo._tabla("Capsulas").delete().eq("id", c["id"]).execute()


def test_asignar_una_capsula_desde_la_ficha_y_terminarla(sesion_kine, servidor, repo, evaluacion):
    from datetime import date, timedelta

    kine = repo._tabla("Pacientes").select("fk_id_kinesiologo").eq("id_paciente", evaluacion["paciente"]).execute().data[0]["fk_id_kinesiologo"]
    ejercicio = repo._tabla("Ejercicios").select("id").eq("nombre", "Caminar con el talón").execute().data[0]["id"]
    capsula = repo.guardar_capsula(None, kine, {"nombre": "Asignable E2E", "objetivo": "salud", "notas": "",
                                                "items": [{"fk_id_ejercicio": ejercicio, "series": 1, "cantidad": 10,
                                                           "descanso_seg": 0, "nivel": None, "apoyo": None, "tobillera_kg": None}]})
    pagina, _ = abrir(sesion_kine, f"{servidor}/paciente/{evaluacion['paciente']}?pestana=programa")
    try:
        hoy = date.today()
        pagina.select_option("#fkIdCapsula", label="Asignable E2E")
        pagina.fill("#fechaTermino", (hoy + timedelta(days=30)).isoformat())
        with pagina.expect_navigation():
            pagina.click("button:has-text('Asignar cápsula')")
        assert "Cápsula vigente" in pagina.inner_text("main") and "Asignable E2E" in pagina.inner_text("main")
        assert "3 veces por semana" in pagina.inner_text("main")
        pagina.click("button:has-text('Quitar cápsula')")                    # abre el modal de confirmación
        with pagina.expect_navigation():
            pagina.click(".modal.show button:has-text('Quitar cápsula')")
        assert "quitada" in pagina.inner_text("main")                        # quitar es inmediato: el paciente deja de verla (bug 5; si empezó hoy se borra la asignación)
    finally:
        pagina.close()
        repo._tabla("AsignacionesCapsula").delete().eq("fk_id_capsula", capsula).execute()
        repo._tabla("Capsulas").delete().eq("id", capsula).execute()


def test_la_dosis_escrita_acompana_a_su_ejercicio_al_bajar_y_quitar(sesion_kine, servidor):
    """Regresión 05-1 (28/12/2026): lo tecleado se quedaba en la posición y pasaba a otro ejercicio.

    Los dos ejercicios parten con la MISMA dosis a propósito: es cuando el navegador no veía cambio y conservaba lo tecleado."""
    primero, segundo = "Fortalecimiento del frente de la rodilla", "Fortalecimiento del posterior de la rodilla"
    dosis = lambda i: (pagina.input_value(f"#items-{i}-series"), pagina.input_value(f"#items-{i}-cantidad"))  # noqa: E731
    pagina, consola = abrir(sesion_kine, f"{servidor}/capsulas/nueva")
    try:
        agregar(pagina, primero, "A")
        agregar(pagina, segundo, "A")
        original = dosis(1)
        assert dosis(0) == original
        pagina.fill("#items-0-series", "5")
        pagina.fill("#items-0-cantidad", "25")
        pagina.click("button[value='bajar:0']")
        pagina.wait_for_selector(f".gt-ejercicio-rutina:nth-child(2) strong:text-is('{primero}')", timeout=5000)
        pagina.wait_for_timeout(200)
        assert dosis(1) == ("5", "25") and dosis(0) == original
        assert pagina.evaluate("document.activeElement.value") in ("subir:1", "bajar:1")     # el foco sigue al ejercicio movido
        pagina.click("button[value='subir:1']")
        pagina.wait_for_selector(f".gt-ejercicio-rutina:nth-child(1) strong:text-is('{primero}')", timeout=5000)
        pagina.click("button[value='quitar:0']")
        pagina.wait_for_selector("text=Secuencia de ejercicios (1)", timeout=5000)
        assert dosis(0) == original
        assert not [t for k, t in consola if k == "pageerror"]
    finally:
        pagina.close()
