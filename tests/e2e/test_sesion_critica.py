"""Errores críticos de capa 8 en la pantalla del ejercicio, en Chrome real: lo que se pierde sin internet, lo que corre solo y los dobles clics."""

from tests.e2e.test_persona_mayor import acciones_visibles, esperar_texto, sin_violaciones

OCULTAR = """(oculta) => { Object.defineProperty(document, "hidden", { configurable: true, get: () => oculta });
  document.dispatchEvent(new Event("visibilitychange")); }"""


def _entrar(pagina, enlace):
    pagina.goto(enlace)
    with pagina.expect_navigation():
        pagina.click("button:has-text('Entrar')")
    with pagina.expect_navigation():
        pagina.click("a:has-text('Empezar')")
    pagina.click("[data-accion=saltar-video]")
    pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
    pagina.wait_for_selector("[data-accion=termine]:visible")


def _registros(repo, persona):
    return repo._tabla("Registros").select("*").eq("fk_id_paciente", persona["paciente"]).execute().data


def test_sin_internet_no_dice_que_quedo_guardado_y_se_puede_intentar_otra_vez(chrome, servidor, persona, repo):
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    try:
        _entrar(pagina, persona["enlace"])
        pagina.wait_for_timeout(500)
        contexto.set_offline(True)
        pagina.click("[data-accion=termine]")
        pagina.click("[data-pantalla=presentando] [data-accion=detener]")
        esperar_texto(pagina, "[data-pantalla=detenida]", "Faltó guardar una parte", segundos=20)
        assert "Una serie no se pudo guardar" in pagina.inner_text("main") and acciones_visibles(pagina) == 2
        assert "Guardamos lo que hiciste" not in pagina.inner_text("main") and _registros(repo, persona) == []
        sin_violaciones(pagina, "detenida con algo sin guardar")
        contexto.set_offline(False)
        pagina.click("[data-pantalla=detenida] [data-accion=guardar-otra-vez]")
        esperar_texto(pagina, "[data-pantalla=detenida]", "Guardamos lo que hiciste", segundos=10)
        assert [f["medicion"] for f in _registros(repo, persona)] == ["declarada"] and acciones_visibles(pagina) == 1
    finally:
        contexto.close()


def test_al_salir_de_la_pantalla_el_ejercicio_de_tiempo_se_pausa(chrome, servidor, persona, repo):
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    try:
        _entrar(pagina, persona["enlace"])
        pagina.click("[data-accion=termine]")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-bloque=tiempo]:not([hidden])")
        pagina.evaluate(OCULTAR, True)
        pagina.wait_for_timeout(4500)                                     # el ejercicio dura 3 segundos
        assert [f["medicion"] for f in _registros(repo, persona)] == ["declarada"]
        pagina.evaluate(OCULTAR, False)
        esperar_texto(pagina, "[data-pantalla=ejecutando]", "Ejercicio en pausa", segundos=5)
        assert acciones_visibles(pagina) == 2
        sin_violaciones(pagina, "tiempo en pausa")
        pagina.wait_for_timeout(800)
        pagina.click("[data-accion=reanudar]")
        esperar_texto(pagina, "[data-pantalla=presentando]:not([hidden]) [data-campo=aviso]", "otro lado", segundos=10)
        pagina.wait_for_timeout(500)
        assert sorted(f["medicion"] for f in _registros(repo, persona)) == ["declarada", "tiempo"]
    finally:
        contexto.close()


def test_doble_clic_en_termino_guarda_una_sola_serie(sesion_kine, servidor, persona, repo):
    items = repo._tabla("CapsulaEjercicios").select("id,orden").eq("fk_id_capsula", persona["capsula"]).order("orden").execute().data
    repo._tabla("CapsulaEjercicios").update({"series": 3}).eq("id", items[0]["id"]).execute()
    pagina = sesion_kine.new_page()
    try:
        pagina.goto(f"{servidor}/paciente/{persona['paciente']}/supervisada")
        pagina.click("[data-accion=empezar]")
        pagina.click("[data-accion=saltar-video]:not([disabled])")
        pagina.click("[data-accion=comenzar]:not([disabled])")
        pagina.wait_for_selector("[data-accion=termine]:not([disabled])")
        pagina.dblclick("[data-accion=termine]")
        pagina.wait_for_timeout(1200)
        assert "Serie 2 de 3" in pagina.inner_text("[data-campo=serie]")
        assert [f["serie"] for f in _registros(repo, persona)] == [1]
    finally:
        pagina.close()
