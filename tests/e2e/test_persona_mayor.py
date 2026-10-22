"""HU-12, HU-13, HU-14, HU-15, HU-16 y HT-07 en Chrome real: la persona mayor entra con su enlace y hace su cápsula sola.

La cámara es el video de sentadillas (squat2.mp4): el ejercicio de cámara de la cápsula es una sentadilla de prueba.
Cada pantalla se revisa con axe-core (WCAG 2.2 AA y contraste mejorado) y se comprueba que tenga como máximo dos acciones."""

import time
from datetime import date, timedelta

import pytest
from axe_playwright_python.sync_playwright import Axe

from app.auth import hash_password
from app.services import acceso_paciente

AXE = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]},
       "rules": {"color-contrast-enhanced": {"enabled": True}}, "resultTypes": ["violations"]}


def sin_violaciones(pagina, donde):
    resultado = Axe().run(pagina, options=AXE)
    malas = [f"{v['id']}: {v['help']} -> {[n['target'] for n in v['nodes']][:3]}" for v in resultado.response["violations"]]
    assert not malas, f"{donde}: {malas}"


def acciones_visibles(pagina):
    """Botones y enlaces que la persona puede tocar en la pantalla actual (los ocultos no cuentan)."""
    return pagina.locator("main button:visible, main a:visible, main input[type=submit]:visible").count()


@pytest.fixture
def persona(repo, evaluacion, servidor):
    """La capsula de la persona (declarado, tiempo y camara), su asignacion y un enlace de acceso."""
    t = repo._tabla
    kine = t("Pacientes").select("fk_id_kinesiologo").eq("id_paciente", evaluacion["paciente"]).execute().data[0]["fk_id_kinesiologo"]
    por_nombre = {e["nombre"]: e["id"] for e in t("Ejercicios").select("id,nombre").in_("nombre", [
        "Caminar con el talón", "Pararse de talón a puntas de los pies"]).execute().data}
    sentadilla = t("Ejercicios").insert({"nombre": "Sentadilla E2E", "tipo": "fortalecimiento", "unidad_dosis": "repeticiones",
                                         "tipo_evaluacion": "squat", "descripcion": "Dobla las rodillas.\nVuelve a subir."}).execute().data[0]["id"]
    # Video de ejemplo del repositorio para el primer ejercicio (HU-14); los demás no tienen.
    t("Ejercicios").update({"link_video": "videos/abs3.mp4"}).eq("id", por_nombre["Caminar con el talón"]).execute()

    def fila(ej, series, cantidad, descanso):
        return {"fk_id_ejercicio": ej, "series": series, "cantidad": cantidad, "descanso_seg": descanso,
                "nivel": None, "apoyo": None, "tobillera_kg": None}
    capsula = repo.guardar_capsula(None, kine, {"nombre": "Cápsula persona E2E", "objetivo": "equilibrio", "notas": "", "items": [
        fila(por_nombre["Caminar con el talón"], 1, 10, 0),
        fila(por_nombre["Pararse de talón a puntas de los pies"], 1, 3, 0),     # 3 segundos por pie: dos tramos
        fila(sentadilla, 2, 2, 8)]})
    hoy = date.today()
    asignacion = t("AsignacionesCapsula").insert({"fk_id_capsula": capsula, "fk_id_paciente": evaluacion["paciente"],
                                                  "fecha_inicio": (hoy - timedelta(days=1)).isoformat(),
                                                  "fecha_termino": (hoy + timedelta(days=30)).isoformat(), "frecuencia_semanal": 3}).execute().data[0]["id"]
    usuario = t("Usuarios").insert({"username": f"paciente-{evaluacion['paciente']}", "password": hash_password("no-se-usa-12345"), "rol": "Paciente",
                                    "nombre_completo": "Persona E2E", "fk_id_paciente": evaluacion["paciente"]}).execute().data[0]["id"]
    codigo = acceso_paciente.generar_codigo()
    from dotenv import dotenv_values

    from tests.e2e.conftest import RAIZ
    secreto = dotenv_values(f"{RAIZ}/.env")["FLASK_SECRET_KEY"]
    t("AccesosPaciente").insert({"fk_id_paciente": evaluacion["paciente"], "huella": acceso_paciente.huella(codigo, secreto),
                                 "expira_en": (date.today() + timedelta(days=30)).isoformat() + "T00:00:00+00:00"}).execute()
    yield {"enlace": f"{servidor}/ingreso/{codigo}", "paciente": evaluacion["paciente"], "capsula": capsula, "codigo": codigo, "usuario": usuario}
    t("Registros").delete().eq("fk_id_paciente", evaluacion["paciente"]).execute()
    t("AsignacionesCapsula").delete().eq("id", asignacion).execute()
    t("Capsulas").delete().eq("id", capsula).execute()
    t("Ejercicios").delete().eq("id", sentadilla).execute()
    t("Ejercicios").update({"link_video": None}).eq("id", por_nombre["Caminar con el talón"]).execute()


def esperar_texto(pagina, selector, texto, segundos=30):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if texto in (pagina.inner_text(selector) if pagina.locator(selector).count() else ""):
            return
        pagina.wait_for_timeout(200)
    raise AssertionError(f"no apareció {texto!r} en {selector}: {pagina.inner_text('main')[:300]}")


# Voz falsa: el navegador de pruebas no habla; esto registra cada frase y cuenta las veces que se empezo a decir una encima de otra.
VOZ_FALSA = """
window.__dichas = []; window.__encimadas = 0; window.__hablando = false;
window.SpeechSynthesisUtterance = function (t) { this.text = t; };
Object.defineProperty(window, "speechSynthesis", { configurable: true, value: {
  speak(f) { if (!f.text) return; if (window.__hablando) window.__encimadas++; window.__hablando = true; window.__dichas.push(f.text);
             setTimeout(() => { window.__hablando = false; f.onend && f.onend(); }, 200); },
  cancel() { window.__hablando = false; }, getVoices() { return []; }, addEventListener() {},
} });
"""


def test_la_persona_mayor_hace_su_capsula_sola_de_principio_a_fin(chrome, servidor, persona, repo):
    contexto = chrome.new_context()                      # sin la sesión del kinesiólogo: es otro navegador
    pagina = contexto.new_page()
    consola = []
    pagina.on("console", lambda m: consola.append((m.type, m.text)))
    pagina.on("pageerror", lambda e: consola.append(("pageerror", str(e))))
    pagina.add_init_script(VOZ_FALSA)                   # anota lo que la pantalla diria en voz alta
    try:
        # ---- HU-12: el enlace saluda y tiene UN botón; recién al pulsarlo entra
        pagina.goto(persona["enlace"])
        assert "Hola, Paciente" in pagina.inner_text("main") and acciones_visibles(pagina) == 1
        sin_violaciones(pagina, "saludo del enlace")
        with pagina.expect_navigation():
            pagina.click("button:has-text('Entrar')")

        # ---- HU-13: la secuencia y en cuál va
        assert pagina.url.endswith("/mi") and "Ejercicio 1 de 3" in pagina.inner_text("main")
        assert pagina.locator(".px-paso").count() == 3 and acciones_visibles(pagina) == 2          # Empezar + Salir
        sin_violaciones(pagina, "inicio")
        with pagina.expect_navigation():
            pagina.click("a:has-text('Empezar')")

        # ---- HU-14 + HU-15: primero el video (se puede saltar), luego la presentación
        pagina.wait_for_selector("[data-pantalla=video]:not([hidden])")
        assert acciones_visibles(pagina) == 2
        sin_violaciones(pagina, "video")
        pagina.click("[data-accion=saltar-video]")
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")
        assert "Caminar con el talón" in pagina.inner_text("main") and acciones_visibles(pagina) == 2
        sin_violaciones(pagina, "presentación")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")

        # ---- paso declarado: «Terminé»
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        assert pagina.locator("[data-accion=termine]").is_visible() and acciones_visibles(pagina) == 2
        sin_violaciones(pagina, "ejecución declarada")
        pagina.click("[data-accion=termine]")

        # ---- paso de tiempo con dos lados: presenta, cuenta regresiva y «otro lado»
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")
        assert "Pararse de talón" in pagina.inner_text("main")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-bloque=tiempo]:not([hidden])")
        assert acciones_visibles(pagina) == 1
        sin_violaciones(pagina, "cuenta regresiva")
        esperar_texto(pagina, "[data-pantalla=presentando]:not([hidden]) [data-campo=aviso]", "otro lado", segundos=15)                    # terminó el primer pie
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-bloque=tiempo]:not([hidden])")

        # ---- paso con cámara: el motor cuenta 2 sentadillas del video, descansa y hace la segunda serie
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=15_000)
        assert "Sentadilla E2E" in pagina.inner_text("main")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-bloque=camara]:not([hidden])")
        esperar_texto(pagina, "[data-pantalla=descansando]:not([hidden])", "Descansa", segundos=60)             # llegó a 2 repeticiones
        assert acciones_visibles(pagina) == 2 and "Más tiempo" in pagina.inner_text("main")
        sin_violaciones(pagina, "descanso")
        assert 1 <= int(pagina.inner_text("[data-campo=segundos-descanso]")) <= 8             # cuenta regresiva en pantalla
        esperar_texto(pagina, "[data-pantalla=ejecutando]:not([hidden])", "Serie 2 de 2", segundos=30)       # y sigue sola con la segunda serie
        esperar_texto(pagina, "[data-pantalla=terminada]:not([hidden])", "terminaste", segundos=90)
        assert acciones_visibles(pagina) == 1
        sin_violaciones(pagina, "final")

        # ---- HU-18/HU-19: la voz dijo el numero de cada repeticion (la unica que cuenta el motor), sin encimarse
        dichas = pagina.evaluate("window.__dichas")
        assert "1" in dichas and "2" in dichas and dichas.index("1") < dichas.index("2"), dichas
        assert pagina.evaluate("window.__encimadas") == 0

        # ---- HU-21: el resumen, comprensible para un tercero y con una sola accion
        with pagina.expect_navigation():
            pagina.click("a:has-text('Ver cómo me fue')")
        resumen = pagina.inner_text("main")
        assert "Muy bien" in resumen and "Hiciste todos tus ejercicios" in resumen and "Sentadilla E2E" in resumen
        assert acciones_visibles(pagina) == 1
        sin_violaciones(pagina, "resumen")

        # ---- lo guardado: dos series con cámara, una de tiempo por lado y una declarada, todas «autoguiado»
        filas = repo._tabla("Registros").select("*").eq("fk_id_paciente", persona["paciente"]).execute().data
        assert {f["modo"] for f in filas} == {"autoguiado"}
        por_medicion = {m: [f for f in filas if f["medicion"] == m] for m in ("camara", "tiempo", "declarada")}
        assert len(por_medicion["camara"]) == 2 and all(f["repeticiones"] >= 2 and f["repeticiones_objetivo"] == 2 for f in por_medicion["camara"])
        assert sorted(f["serie"] for f in por_medicion["camara"]) == [1, 2] and len(por_medicion["tiempo"]) == 2
        assert len(por_medicion["declarada"]) == 1 and all(f["fk_id_capsula"] == persona["capsula"] for f in filas)

        # ---- volver al inicio: ya terminó por hoy
        with pagina.expect_navigation():
            pagina.click("a:has-text('Volver al inicio')")
        assert "terminaste por hoy" in pagina.inner_text("main") and acciones_visibles(pagina) == 2     # «Ver cómo me fue» y «Salir»
        violaciones = [t for k, t in consola if "Content Security Policy" in t or k == "pageerror"]
        assert not violaciones, violaciones
    finally:
        pagina.close()
        contexto.close()


def test_detener_en_plena_serie_con_camara_guarda_lo_realizado(chrome, servidor, persona, repo):
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    try:
        pagina.goto(persona["enlace"])
        with pagina.expect_navigation():
            pagina.click("button:has-text('Entrar')")
        with pagina.expect_navigation():
            pagina.click("a:has-text('Empezar')")
        pagina.wait_for_selector("[data-pantalla=video]:not([hidden])")
        pagina.click("[data-accion=saltar-video]")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.click("[data-accion=termine]")
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        esperar_texto(pagina, "[data-pantalla=presentando]:not([hidden])", "otro lado", segundos=15)
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=15_000)
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-bloque=camara]:not([hidden])")
        pagina.wait_for_timeout(4000)                                                          # unos segundos de movimiento
        pagina.click("[data-pantalla=ejecutando] [data-accion=detener]")
        pagina.wait_for_selector("[data-pantalla=detenida]:not([hidden])", timeout=10_000)
        assert "Guardamos lo que hiciste" in pagina.inner_text("main") and acciones_visibles(pagina) == 1
        sin_violaciones(pagina, "detenida")
        camara = repo._tabla("Registros").select("*").eq("fk_id_paciente", persona["paciente"]).eq("medicion", "camara").execute().data
        assert len(camara) == 1 and camara[0]["modo"] == "autoguiado" and camara[0]["serie"] == 1
    finally:
        pagina.close()
        contexto.close()


def test_un_codigo_equivocado_dice_lo_mismo_y_no_entra(chrome, servidor):
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    try:
        pagina.goto(f"{servidor}/ingreso")
        sin_violaciones(pagina, "ingreso")
        pagina.fill("#codigo", "ZZZZZ-ZZZZZ")
        with pagina.expect_navigation():
            pagina.click("button:has-text('Entrar')")
        assert "No reconocemos ese código" in pagina.inner_text("main") and acciones_visibles(pagina) == 1
        sin_violaciones(pagina, "ingreso con error")
    finally:
        pagina.close()
        contexto.close()


def test_el_kinesiologo_conduce_la_misma_capsula_en_sesion_supervisada(sesion_kine, servidor, persona, repo):
    pagina = sesion_kine.new_page()
    consola = []
    pagina.on("pageerror", lambda e: consola.append(str(e)))
    try:
        pagina.goto(f"{servidor}/paciente/{persona['paciente']}/supervisada")
        assert "Detalle técnico" in pagina.inner_text("main")
        pagina.click("[data-accion=empezar]")
        pagina.wait_for_selector("[data-accion=saltar-video]:not([disabled])")
        pagina.click("[data-accion=saltar-video]")
        pagina.click("[data-accion=comenzar]:not([disabled])")
        pagina.wait_for_selector("[data-accion=termine]:not([disabled])")
        pagina.click("[data-accion=termine]")
        pagina.wait_for_selector("[data-accion=saltar-paso]:not([disabled])")
        pagina.click("[data-accion=saltar-paso]")                                               # salta el ejercicio de tiempo
        pagina.click("[data-accion=detener]:not([disabled])")
        pagina.wait_for_timeout(800)
        filas = repo._tabla("Registros").select("*").eq("fk_id_paciente", persona["paciente"]).execute().data
        assert [(f["modo"], f["medicion"]) for f in filas] == [("supervisado", "declarada")]      # lo saltado no se guarda
        assert not consola, consola

        # ---- HU-22: el interruptor cambia en vivo y queda guardado en la ficha del paciente
        def voz_guardada():
            return repo._tabla("Pacientes").select("guia_por_voz").eq("id_paciente", persona["paciente"]).execute().data[0]["guia_por_voz"]
        assert voz_guardada() is True and pagina.is_checked("#interruptor-voz")
        pagina.uncheck("#interruptor-voz")
        pagina.wait_for_timeout(800)
        assert voz_guardada() is False
        pagina.check("#interruptor-voz")
        pagina.wait_for_timeout(800)
        assert voz_guardada() is True
    finally:
        pagina.close()
