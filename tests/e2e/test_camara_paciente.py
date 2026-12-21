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
        pagina.close(); contexto.close()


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
        pagina.close(); contexto.close()
