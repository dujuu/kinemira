"""Perfil sensorial en Chrome real: cada perfil enciende lo que debe en la pantalla de la persona mayor y las pantallas con los estilos
nuevos pasan axe-core (WCAG 2.2 AA y contraste mejorado).

La voz es la falsa de ``test_persona_mayor`` (anota lo que DIRÍA): este equipo no la oye, así que lo que se comprueba es QUÉ se dice y CUÁNDO,
no cómo suena. Lo que no se puede probar aquí (suena bien, se entiende, el lado izquierdo/derecho con una persona real) está en el registro de cambios."""

import os

from tests.e2e.ayudas import esperar_animaciones
from tests.e2e.test_persona_mayor import VOZ_FALSA, sin_violaciones


def _capturar(pagina, nombre):
    carpeta = os.environ.get("E2E_CAPTURAS")
    if carpeta:
        pagina.screenshot(path=os.path.join(carpeta, nombre), full_page=True, animations="disabled")


def _perfil(repo, persona, **campos):
    repo._tabla("Pacientes").update(campos).eq("id_paciente", persona["paciente"]).execute()


def _entrar(chrome, persona, ancho=1280):
    """Abre el navegador de la persona, entra con su enlace y deja la sesión lista (sin pasar a la sesión todavía)."""
    pagina = chrome.new_context(viewport={"width": ancho, "height": 900}).new_page()
    pagina.add_init_script(VOZ_FALSA)
    pagina.goto(persona["enlace"])
    with pagina.expect_navigation():
        pagina.click("button:has-text('Entrar')")
    return pagina


def _a_la_sesion(pagina):
    with pagina.expect_navigation():
        pagina.click("a:has-text('Empezar')")


def _hasta_presentando(pagina):
    pagina.wait_for_selector("[data-pantalla=video]:not([hidden])")
    pagina.click("[data-accion=saltar-video]")
    pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")


def test_quien_no_ve_oye_el_ejercicio_salta_el_video_y_maneja_con_teclado(chrome, servidor, persona, repo):
    _perfil(repo, persona, vision="ausente")
    pagina = _entrar(chrome, persona)
    try:
        _a_la_sesion(pagina)
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")                # el video se saltó solo: no tuvo que buscar el botón
        dichas = pagina.evaluate("window.__dichas")
        assert len(dichas) == 1 and dichas[0].startswith("Ejercicio 1 de 3. Caminar con el talón.") and dichas[0].endswith("presiona Escape o usa el botón Detener.")
        assert "toca la pantalla o presiona Enter" in dichas[0]
        sin_violaciones(pagina, "presentación para quien no ve")
        _capturar(pagina, "perfil-no-ve.png")

        pagina.keyboard.press("Enter")                                                       # empieza sin tocar ningún botón
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        assert pagina.evaluate("window.__hablando") is False                                  # y la lectura se cortó
        pagina.keyboard.press("Escape")                                                       # detiene sin buscar el botón
        pagina.wait_for_selector("[data-pantalla=detenida]:not([hidden])")
        assert "Guardamos lo que hiciste" in pagina.inner_text("main")
    finally:
        pagina.context.close()


def test_un_toque_en_la_pantalla_empieza_pero_nunca_sobre_un_boton(chrome, servidor, persona, repo):
    _perfil(repo, persona, vision="ausente")
    pagina = _entrar(chrome, persona)
    try:
        _a_la_sesion(pagina)
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")
        pagina.click("[data-pantalla=presentando] h1")                                       # un toque en el título (no es un control)
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
    finally:
        pagina.context.close()


def test_quien_ve_normal_no_recibe_ninguna_ayuda_ni_lectura_ni_atajos(chrome, servidor, persona, repo):
    pagina = _entrar(chrome, persona)
    try:
        _a_la_sesion(pagina)
        _hasta_presentando(pagina)
        assert pagina.evaluate("window.__dichas") == [] and pagina.locator("#sesion[data-ayuda-visual], #sesion[data-texto-grande]").count() == 0
        pagina.keyboard.press("Enter")                                                       # sin las ayudas, Enter en el cuerpo no hace nada
        pagina.wait_for_timeout(400)
        assert pagina.locator("[data-pantalla=presentando]:not([hidden])").count() == 1
        pagina.keyboard.press("Escape")
        pagina.wait_for_timeout(400)
        assert pagina.locator("[data-pantalla=presentando]:not([hidden])").count() == 1
    finally:
        pagina.context.close()


def test_quien_ve_poco_recibe_letra_mas_grande_sin_scroll_horizontal_y_pasa_axe(chrome, servidor, persona, repo):
    _perfil(repo, persona, vision="reducida")
    pagina = _entrar(chrome, persona, ancho=390)                                              # celular
    try:
        _a_la_sesion(pagina)
        assert pagina.locator("#sesion[data-texto-grande]").count() == 1
        _hasta_presentando(pagina)
        tamano = pagina.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-campo=nombre]')).fontSize)")
        assert tamano >= 3.75 * 16 - 1                                                        # --px-titulo subió de 3 rem a 3,75 rem
        assert pagina.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        sin_violaciones(pagina, "presentación con letra grande en celular")
        _capturar(pagina, "perfil-ve-poco.png")
        assert pagina.evaluate("window.__dichas") == []                                       # ve poco: no se le lee nada que no pidió
    finally:
        pagina.context.close()


def test_quien_no_oye_no_oye_nada_y_los_avisos_escritos_pasan_axe_en_grande(chrome, servidor, persona, repo):
    _perfil(repo, persona, audicion="ausente")
    pagina = _entrar(chrome, persona)
    try:
        _a_la_sesion(pagina)
        assert pagina.locator("#sesion[data-ayuda-visual]").count() == 1
        _hasta_presentando(pagina)
        pagina.click("[data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        assert pagina.evaluate("window.__dichas") == []                                       # la voz no se usa
        # Los estados de la cámara no se pueden provocar sin cuadros del motor: se muestran a mano para medir sus estilos nuevos.
        pagina.evaluate("""() => {
            document.querySelector('[data-bloque=camara]').hidden = false;
            for (const [campo, texto] of [['correccion', 'Baja un poco más.'], ['refuerzo', 'Muy bien, sigue así.']]) {
                const p = document.querySelector(`[data-campo=${campo}]`); p.hidden = false; p.textContent = texto; }
            document.querySelector('[data-campo=conteo]').textContent = '3 de 10';
            document.querySelector('[data-campo=estado-camara]').textContent = 'Sigue así.';
        }""")
        esperar_animaciones(pagina)
        assert pagina.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-campo=conteo]')).fontSize)") >= 8 * 16 - 1
        assert pagina.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-campo=correccion]')).fontSize)") >= 2.25 * 16 - 1
        sin_violaciones(pagina, "avisos escritos grandes para quien no oye")
        _capturar(pagina, "perfil-no-oye.png")
    finally:
        pagina.context.close()


def test_quien_no_ve_ni_oye_ve_el_aviso_de_sesion_acompanada_en_el_inicio_y_en_la_sesion(chrome, servidor, persona, repo):
    _perfil(repo, persona, vision="ausente", audicion="ausente")
    pagina = _entrar(chrome, persona)
    try:
        assert "se hacen con alguien que acompañe" in pagina.inner_text("main")
        sin_violaciones(pagina, "inicio con aviso de acompañante")
        _a_la_sesion(pagina)
        assert "se hace con alguien que acompañe" in pagina.inner_text("main")
        _hasta_presentando(pagina)                                                           # ni voz ni atajos: depende de quien acompaña
        assert pagina.evaluate("window.__dichas") == []
        sin_violaciones(pagina, "sesión con aviso de acompañante")
        _capturar(pagina, "perfil-sordociego.png")
    finally:
        pagina.context.close()
