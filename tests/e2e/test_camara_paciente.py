"""Fallos de cámara, red y navegador en la pantalla de la persona mayor (Bug 3 de Juan: «a veces no se ve la cámara o el ejercicio»).

Cada prueba recorre la pantalla real en Chrome y fuerza UN fallo (cámara negada, sin cámara, ocupada, navegador sin soporte, internet
cortado, cápsula quitada...). Lo que importa: la persona SIEMPRE ve en palabras simples qué pasó y qué hacer, nunca una pantalla en blanco,
y no quedan registros duplicados ni huérfanos. Los datos llevan el prefijo «[T7]» y se borran al terminar."""

import time
from datetime import date, timedelta

import pytest

from app.auth import hash_password
from app.services import acceso_paciente

from .test_persona_mayor import esperar_texto


@pytest.fixture
def t7(repo, servidor):
    """Un paciente con una cápsula de DOS ejercicios (sentadilla con cámara y uno declarado), su cuenta y su enlace."""
    from dotenv import dotenv_values
    from tests.e2e.conftest import RAIZ

    t = repo._tabla
    kine = t("Usuarios").select("id").eq("username", "kine").execute().data[0]["id"]
    ninguna = t("Limitaciones").select("id").eq("nombre", "Ninguna").execute().data[0]["id"]
    paciente = t("Pacientes").insert({"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna,
                                      "nombre_completo": "[T7] Persona camara"}).execute().data[0]["id_paciente"]
    sentadilla = t("Ejercicios").insert({"nombre": "[T7] Sentadilla", "tipo": "fortalecimiento", "unidad_dosis": "repeticiones",
                                         "tipo_evaluacion": "squat", "descripcion": "Dobla las rodillas.\nVuelve a subir."}).execute().data[0]["id"]
    declarado = t("Ejercicios").insert({"nombre": "[T7] Declarado", "tipo": "fortalecimiento", "unidad_dosis": "repeticiones",
                                        "descripcion": "Haz el ejercicio."}).execute().data[0]["id"]

    def fila(ej, series, cantidad):
        return {"fk_id_ejercicio": ej, "series": series, "cantidad": cantidad, "descanso_seg": 0, "nivel": None, "apoyo": None, "tobillera_kg": None}
    capsula = repo.guardar_capsula(None, kine, {"nombre": "[T7] Cápsula", "objetivo": "equilibrio", "notas": "",
                                                "items": [fila(sentadilla, 1, 2), fila(declarado, 1, 5)]})
    hoy = date.today()
    asignacion = t("AsignacionesCapsula").insert({"fk_id_capsula": capsula, "fk_id_paciente": paciente,
                                                  "fecha_inicio": (hoy - timedelta(days=1)).isoformat(),
                                                  "fecha_termino": (hoy + timedelta(days=30)).isoformat(), "frecuencia_semanal": 3}).execute().data[0]["id"]
    usuario = t("Usuarios").insert({"username": f"paciente-{paciente}", "password": hash_password("no-se-usa-12345"), "rol": "Paciente",
                                    "nombre_completo": "[T7] Persona", "fk_id_paciente": paciente}).execute().data[0]["id"]
    codigo = acceso_paciente.generar_codigo()
    secreto = dotenv_values(f"{RAIZ}/.env")["FLASK_SECRET_KEY"]
    t("AccesosPaciente").insert({"fk_id_paciente": paciente, "huella": acceso_paciente.huella(codigo, secreto),
                                 "expira_en": (hoy + timedelta(days=30)).isoformat() + "T00:00:00+00:00"}).execute()
    yield {"enlace": f"{servidor}/ingreso/{codigo}", "paciente": paciente, "capsula": capsula, "asignacion": asignacion}
    t("Registros").delete().eq("fk_id_paciente", paciente).execute()
    t("AsignacionesCapsula").delete().eq("fk_id_paciente", paciente).execute()
    t("Capsulas").delete().eq("id", capsula).execute()
    t("Usuarios").delete().eq("id", usuario).execute()
    t("Pacientes").delete().eq("id_paciente", paciente).execute()
    t("Ejercicios").delete().in_("id", [sentadilla, declarado]).execute()


def abrir_sesion(chrome, enlace, init=None):
    """Entra con el enlace y llega a la pantalla de presentación del primer ejercicio. Devuelve (contexto, pagina, consola)."""
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    consola = []
    pagina.on("pageerror", lambda e: consola.append(str(e)))
    if init:
        pagina.add_init_script(init)
    pagina.goto(enlace)
    with pagina.expect_navigation():
        pagina.click("button:has-text('Entrar')")
    with pagina.expect_navigation():
        pagina.click("a:has-text('Empezar')")
    pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=15_000)
    return contexto, pagina, consola


def en_blanco(pagina):
    return len(pagina.inner_text("body").strip()) < 20


def mensaje(pagina):
    return pagina.inner_text("[data-campo=error]").strip()


# Cada fallo de cámara que el navegador puede dar, simulado en getUserMedia (el navegador de pruebas siempre tiene la cámara falsa).
def falla_de_camara(nombre_error):
    return f"""
    navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('x', '{nombre_error}'));
    """


SIN_SOPORTE = "Object.defineProperty(navigator, 'mediaDevices', {value: undefined, configurable: true});"


# Deja el socket y las cámaras abiertas a mano para cortarlos o contarlos desde la prueba.
ESPIA = """
(() => {
  let real; window.__flujos = [];
  Object.defineProperty(window, 'io', { configurable: true, get() { return real && ((...a) => { const s = real(...a); window.__sock = s; return s; }); }, set(v) { real = v; } });
  const gum = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = async (c) => { await new Promise(r => setTimeout(r, window.__retrasoCamara || 0)); const f = await gum(c); window.__flujos.push(f); return f; };
})();
"""
CAMARAS_VIVAS = "window.__flujos.flatMap(f => f.getTracks()).filter(t => t.readyState === 'live').length"


# El servidor «no contesta» (motor caído o trabado): se traga el pedido de iniciar la sesión de cámara.
SERVIDOR_MUDO = """
(() => {
  let real;
  Object.defineProperty(window, 'io', { configurable: true, set(v) { real = v; },
    get() { return real && ((...a) => { const s = real(...a); const emitir = s.emit.bind(s); s.emit = (n, ...r) => (n === 'iniciar_sesion' ? s : emitir(n, ...r)); return s; }); } });
})();
"""


def a_la_camara(pagina):
    pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
    pagina.wait_for_selector("[data-bloque=camara]:not([hidden])")


def registros(repo, paciente):
    return repo._tabla("Registros").select("*").eq("fk_id_paciente", paciente).execute().data


def esperar_conteo(pagina, texto, segundos=40):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if pagina.inner_text("[data-campo=conteo]").startswith(texto):
            return
        pagina.wait_for_timeout(50)
    raise AssertionError("no llegó el conteo " + texto)


def pantalla_visible(pagina):
    return pagina.evaluate("[...document.querySelectorAll('[data-pantalla]')].filter(s => !s.hidden).map(s => s.dataset.pantalla)")


@pytest.mark.parametrize("fallo,debe_decir", [
    ("NotAllowedError", "permiso"),            # la persona (o el navegador) negó la cámara
    ("NotFoundError", "no encontr"),           # no hay cámara conectada
    ("NotReadableError", "otra aplic"),        # la tiene ocupada otro programa
    ("OverconstrainedError", "cámara"),
])
def test_si_la_camara_falla_la_persona_lo_entiende_y_puede_seguir(chrome, servidor, t7, repo, fallo, debe_decir):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], falla_de_camara(fallo))
    try:
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        esperar_texto(pagina, "[data-campo=error]", "cámara", segundos=10)
        texto = mensaje(pagina).lower()
        assert debe_decir in texto, texto
        assert "terminé" in texto or "toca" in texto, texto         # y le dice qué hacer
        assert not en_blanco(pagina) and not consola, consola
        pagina.click("[data-accion=termine]")                       # puede seguir sin cámara
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=10_000)
        assert "[T7] Declarado" in pagina.inner_text("main")
        assert mensaje(pagina) == "", "el aviso de la cámara quedó pegado en el ejercicio siguiente"
    finally:
        pagina.close()
        contexto.close()


def test_un_navegador_sin_camara_ni_soporte_lo_dice_y_deja_seguir(chrome, servidor, t7):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], SIN_SOPORTE)
    try:
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        esperar_texto(pagina, "[data-campo=error]", "cámara", segundos=10)
        assert not en_blanco(pagina) and not consola, consola
        assert pagina.locator("[data-accion=termine]").is_visible()
    finally:
        pagina.close()
        contexto.close()


def test_un_corte_breve_de_internet_se_avisa_y_la_serie_no_queda_duplicada(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], ESPIA)
    try:
        a_la_camara(pagina)
        esperar_conteo(pagina, "1 de 2")
        pagina.evaluate("window.__sock.io.engine.close()")          # se corta el WebSocket; socket.io reconecta solo
        pagina.wait_for_timeout(150)
        aviso = pagina.inner_text("[data-campo=corte]").lower()
        assert "internet" in aviso and "detener" in aviso, "no avisó del corte: " + repr(aviso)
        assert pagina.inner_text("[data-campo=estado-camara]") == ""                # y no deja lo último que veía la cámara
        esperar_texto(pagina, "[data-pantalla=presentando]:not([hidden])", "Declarado", segundos=60)     # y la serie se completa sola
        assert mensaje(pagina) == "", "el aviso del corte quedó pegado: " + mensaje(pagina)
        camara = [r for r in registros(repo, t7["paciente"]) if r["medicion"] == "camara"]
        completas = [r for r in camara if r["motivo_fin"] == "finalizada"]
        assert len(completas) == 1 and completas[0]["repeticiones"] >= 2
        assert not consola, consola
    finally:
        pagina.close()
        contexto.close()


def test_detener_mientras_el_navegador_pide_permiso_no_deja_la_camara_prendida(chrome, servidor, t7):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], "window.__retrasoCamara = 2000;" + ESPIA)
    try:
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        pagina.click("[data-pantalla=ejecutando] [data-accion=detener]")           # la persona se arrepiente mientras el navegador pregunta
        pagina.wait_for_selector("[data-pantalla=detenida]:not([hidden])")
        pagina.wait_for_timeout(4000)                                               # llega el permiso (tarde)
        assert pagina.evaluate(CAMARAS_VIVAS) == 0, "la cámara quedó prendida después de detener"
    finally:
        pagina.close()
        contexto.close()


def test_si_quitan_la_capsula_mientras_hace_el_ejercicio_se_le_explica(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"])
    try:
        repo.eliminar_asignacion(t7["asignacion"])                                  # el kinesiólogo la quita en ese momento
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_timeout(2500)
        cuerpo = pagina.inner_text("main").lower()
        assert "cápsula" in cuerpo and ("cambi" in cuerpo or "ya no" in cuerpo), cuerpo
        assert pagina.locator("a:has-text('Volver al inicio')").is_visible()
        assert [r for r in registros(repo, t7["paciente"])] == []
    finally:
        pagina.close()
        contexto.close()


def test_si_se_pierde_la_sesion_a_mitad_se_le_dice_que_abra_su_enlace(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"])
    try:
        contexto.clear_cookies()                                                    # venció o la borraron
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_timeout(2500)
        cuerpo = pagina.inner_text("main").lower()
        assert "enlace" in cuerpo or "sesión" in cuerpo, cuerpo
        assert not en_blanco(pagina) and not consola, consola
    finally:
        pagina.close()
        contexto.close()


def test_doble_toque_en_empezar_no_cae_sobre_otro_boton(chrome, servidor, t7, repo):
    """El primer toque cambia la pantalla y el segundo caía sobre «Ver ejemplo», que dejaba el ejercicio en pausa."""
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], ESPIA)
    try:
        pagina.dblclick("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-bloque=camara]:not([hidden])")
        pagina.wait_for_timeout(1500)
        assert pantalla_visible(pagina) == ["ejecutando"]
        assert "pausa" not in pagina.inner_text("main").lower()
        assert pagina.locator("[data-bloque=camara]").is_visible()
        pagina.dblclick("[data-pantalla=ejecutando] [data-accion=detener]")             # y doble toque en Detener: una sola vez
        pagina.wait_for_selector("[data-pantalla=detenida]:not([hidden])")
        pagina.wait_for_timeout(1500)
        assert pantalla_visible(pagina) == ["detenida"] and not consola, consola
        assert pagina.evaluate(CAMARAS_VIVAS) == 0
    finally:
        pagina.close()
        contexto.close()


def test_cerrar_la_pestana_a_mitad_guarda_lo_hecho_y_al_volver_sigue_sin_duplicar(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"])
    try:
        a_la_camara(pagina)
        esperar_conteo(pagina, "1 de 2")
        pagina.close()                                                              # cierra la pestaña
        limite = time.monotonic() + 10
        while time.monotonic() < limite and not registros(repo, t7["paciente"]):
            time.sleep(0.3)
        parciales = registros(repo, t7["paciente"])
        assert len(parciales) == 1 and parciales[0]["motivo_fin"] == "desconexion" and parciales[0]["repeticiones"] >= 1
        pagina = contexto.new_page()                                                # y vuelve a abrir su enlace
        pagina.goto(servidor + "/mi")
        assert "T7" in pagina.inner_text("main") or "Ejercicio" in pagina.inner_text("main")
        assert not en_blanco(pagina)
    finally:
        contexto.close()


def test_con_el_permiso_de_camara_negado_de_verdad_por_el_navegador(chrome, servidor, t7):
    """Sin simular nada: Chrome sin la concesión automática y con los avisos de permiso rechazados (como una persona que toca «Bloquear»;
    el Chrome sin pantalla responde NotSupportedError)."""
    navegador = chrome.browser_type.launch(headless=True, args=["--use-fake-device-for-media-stream", "--deny-permission-prompts"])
    try:
        contexto, pagina, consola = abrir_sesion(navegador, t7["enlace"])
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        esperar_texto(pagina, "[data-campo=error]", "cámara", segundos=15)
        assert "«Terminé»" in mensaje(pagina) and not consola, consola
        pagina.click("[data-accion=termine]")
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=10_000)
    finally:
        navegador.close()



def test_si_el_servidor_no_confirma_la_camara_no_se_queda_esperando_en_silencio(chrome, servidor, t7):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], SERVIDOR_MUDO)
    try:
        a_la_camara(pagina)
        esperar_texto(pagina, "[data-campo=error]", "contador", segundos=30)       # a los ~20 s se rinde y lo dice
        assert "«Terminé»" in mensaje(pagina) and not consola, consola
        pagina.click("[data-accion=termine]")                                       # y puede seguir sin cámara
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=10_000)
    finally:
        pagina.close()
        contexto.close()


def test_sin_internet_por_un_buen_rato_la_persona_sigue_sin_camara_y_sin_perder_nada(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], ESPIA)
    try:
        a_la_camara(pagina)
        esperar_conteo(pagina, "1 de 2")
        contexto.set_offline(True)
        pagina.evaluate("window.__sock.io.engine.close()")
        esperar_texto(pagina, "[data-campo=corte]", "internet", segundos=5)
        esperar_texto(pagina, "[data-campo=error]", "Sigue sin haber internet", segundos=45)       # a los ~30 s deja de esperar
        assert pagina.locator("[data-accion=termine]").is_visible() and pagina.inner_text("[data-campo=corte]") == ""
        contexto.set_offline(False)
        pagina.click("[data-accion=termine]")                                                    # ya con red: se guarda como declarada
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=15_000)
        assert "[T7] Declarado" in pagina.inner_text("main") and not consola, consola
        limite = time.monotonic() + 8
        while time.monotonic() < limite and not any(r["medicion"] == "declarada" for r in registros(repo, t7["paciente"])):
            time.sleep(0.3)
        medidas = sorted((r["medicion"], r["motivo_fin"]) for r in registros(repo, t7["paciente"]))
        assert ("declarada", "finalizada") in medidas and len([m for m in medidas if m[0] == "camara"]) == 1, medidas
    finally:
        pagina.close()
        contexto.close()


def test_si_quitan_la_capsula_justo_antes_de_guardar_un_ejercicio_se_guarda_igual_sin_error_500(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], falla_de_camara("NotAllowedError"))
    try:
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.click("[data-accion=termine]")                                       # sin cámara pasa al ejercicio declarado
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])")
        assert "[T7] Declarado" in pagina.inner_text("main")
        pagina.click("[data-pantalla=presentando] [data-accion=empezar]")
        pagina.wait_for_selector("[data-pantalla=ejecutando]:not([hidden])")
        pagina.wait_for_timeout(500)                                                # ya tiene su token de la serie
        repo.eliminar_asignacion(t7["asignacion"])                                  # el kinesiólogo la quita
        respuestas = []
        pagina.on("response", lambda r: respuestas.append((r.url.rsplit("/", 1)[-1], r.status)) if "/mi/sesion/" in r.url else None)
        pagina.click("[data-accion=termine]")
        pagina.wait_for_timeout(2500)
        assert all(estado < 500 for _, estado in respuestas), respuestas
        assert not en_blanco(pagina) and not consola, consola
        limite = time.monotonic() + 8
        while time.monotonic() < limite and not registros(repo, t7["paciente"]):
            time.sleep(0.3)
        filas = registros(repo, t7["paciente"])
        assert sorted((r["fk_id_ejercicio"], r["fk_id_asignacion"] is None) for r in filas)[-1][1] and len(filas) == 2, filas   # lo hecho se guardó, sin la asignación
        assert all(r["fk_id_capsula"] == t7["capsula"] for r in filas)                                       # y la cápsula, que sigue existiendo, queda
        assert "terminaste" in pagina.inner_text("main")
    finally:
        pagina.close()
        contexto.close()


def test_recargar_la_pagina_a_mitad_de_la_serie_retoma_sin_duplicar_ni_quedar_en_blanco(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], ESPIA)
    try:
        a_la_camara(pagina)
        esperar_conteo(pagina, "1 de 2")
        pagina.reload()                                                              # la persona toca «actualizar»
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=15_000)
        assert "[T7] Sentadilla" in pagina.inner_text("main") and not en_blanco(pagina)       # vuelve a empezar ese ejercicio
        a_la_camara(pagina)
        esperar_texto(pagina, "[data-pantalla=presentando]:not([hidden])", "Declarado", segundos=60)      # y lo completa
        camara = [(r["serie"], r["motivo_fin"]) for r in registros(repo, t7["paciente"]) if r["medicion"] == "camara"]
        assert sorted(camara) == [(1, "desconexion"), (1, "finalizada")], camara     # lo parcial y lo completo, cada uno una vez
        assert not consola, consola
    finally:
        pagina.close()
        contexto.close()


def test_si_se_desconecta_la_camara_a_mitad_se_dice_y_se_puede_seguir(chrome, servidor, t7, repo):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], ESPIA)
    try:
        a_la_camara(pagina)
        esperar_conteo(pagina, "1 de 2")
        pagina.evaluate("window.__flujos[0].getVideoTracks()[0].dispatchEvent(new Event('ended'))")      # como si sacaran el cable USB
        esperar_texto(pagina, "[data-campo=error]", "cámara", segundos=5)
        texto = mensaje(pagina).lower()
        assert "desconect" in texto and "terminé" in texto, texto
        assert pagina.evaluate(CAMARAS_VIVAS) == 0
        pagina.click("[data-accion=termine]")
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=10_000)
    finally:
        pagina.close()
        contexto.close()


def test_si_el_video_de_muestra_no_carga_se_pasa_solo_al_ejercicio_en_vez_de_quedar_en_negro(chrome, servidor, t7, repo):
    repo._tabla("Ejercicios").update({"link_video": "videos/abs3.mp4"}).eq("nombre", "[T7] Sentadilla").execute()
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    try:
        pagina.route("**/static/videos/**", lambda ruta: ruta.abort())          # se cayó la red justo al pedir el video
        pagina.goto(t7["enlace"])
        with pagina.expect_navigation():
            pagina.click("button:has-text('Entrar')")
        with pagina.expect_navigation():
            pagina.click("a:has-text('Empezar')")
        pagina.wait_for_selector("[data-pantalla=presentando]:not([hidden])", timeout=10_000)     # sin tocar nada
        assert "[T7] Sentadilla" in pagina.inner_text("main")
    finally:
        pagina.close()
        contexto.close()


def test_la_pantalla_no_se_apaga_sola_mientras_dura_la_sesion(chrome, servidor, t7):
    """Una tableta apaga la pantalla a los pocos segundos y con ella la cámara: se pide el «wake lock» y se suelta al terminar."""
    espia = """
    window.__candados = [];
    Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: { request: async () => {
      const c = { released: false, addEventListener() {}, release: async () => { c.released = true; } };
      window.__candados.push(c); return c; } } });
    """
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], espia)
    try:
        pagina.wait_for_timeout(300)
        assert pagina.evaluate("window.__candados.length") == 1 and pagina.evaluate("!window.__candados[0].released")
        a_la_camara(pagina)
        pagina.click("[data-pantalla=ejecutando] [data-accion=detener]")
        pagina.wait_for_selector("[data-pantalla=detenida]:not([hidden])")
        pagina.wait_for_timeout(300)
        assert pagina.evaluate("window.__candados.every(c => c.released)")             # al terminar se suelta
        assert not consola, consola
    finally:
        pagina.close()
        contexto.close()


def test_atras_y_adelante_a_mitad_del_ejercicio_no_dejan_la_pantalla_congelada(chrome, servidor, t7):
    contexto, pagina, consola = abrir_sesion(chrome, t7["enlace"], ESPIA)
    try:
        a_la_camara(pagina)
        esperar_conteo(pagina, "1 de 2")
        pagina.goto(servidor + "/mi")                                                 # se va a otra pantalla...
        pagina.go_back()                                                               # ...y vuelve con «atrás»
        pagina.wait_for_timeout(1500)
        assert not en_blanco(pagina)
        # o bien retoma desde cero (presentando) o sigue viva: nunca el ejercicio en pantalla con la cámara y la conexión muertas
        if pantalla_visible(pagina) == ["ejecutando"]:
            esperar_conteo(pagina, "1 de 2", segundos=40)
        else:
            assert pantalla_visible(pagina) == ["presentando"], pantalla_visible(pagina)
        assert not consola, consola
    finally:
        pagina.close()
        contexto.close()
