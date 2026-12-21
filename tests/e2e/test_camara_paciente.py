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
        pagina.close(); contexto.close()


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
        pagina.close(); contexto.close()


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
        pagina.close(); contexto.close()
