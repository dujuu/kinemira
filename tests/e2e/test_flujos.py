"""Recorridos completos en Chrome real, buscando lo que se rompe al USAR la aplicación (no solo al mirar cada pantalla).

Cubre: cada pantalla de cada rol (sin errores de JavaScript ni de la política de seguridad, con su contenido dibujado y sin violaciones graves
de accesibilidad), entrar y volver atrás, cerrar sesión y volver atrás, compartir un enlace (con otra sesión, sin sesión, con otro rol),
recargar, páginas de error, JavaScript apagado y la sesión que caduca a medias.
"""


import pytest
from axe_playwright_python.sync_playwright import Axe

from app.auth import hash_password
from tests.e2e.ayudas import esperar_animaciones

# Accesibilidad de las pantallas del profesional: lo mismo que se pidió a la persona mayor, salvo el contraste reforzado (AAA).
AXE = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}, "resultTypes": ["violations"]}


def url_de(endpoint, **valores):
    from app import app as flask_app
    with flask_app.test_request_context():
        from flask import url_for
        return url_for(endpoint, **valores)


class Vigilante:
    """Anota todo lo que el navegador reporta como error mientras se usa una pantalla."""

    def __init__(self, pagina):
        self.problemas = []
        pagina.on("pageerror", lambda e: self.problemas.append(("pageerror", str(e))))
        pagina.on("console", lambda m: self.problemas.append((m.type, m.text)) if m.type == "error" else None)
        pagina.on("requestfailed", lambda r: self.problemas.append(("requestfailed", f"{r.method} {r.url}")))

    def limpio(self):
        # Los 401/403/404 de una prueba que los provoca a propósito llegan como «Failed to load resource»: no son fallas de la pantalla.
        return [p for p in self.problemas if not (p[0] == "error" and "Failed to load resource" in p[1])]


def dibujada(pagina):
    """Espera a que Vue dibuje la pantalla: el <main> trae contenido y ya no queda el aviso de «necesita JavaScript»."""
    pagina.wait_for_selector("main#contenido", state="attached", timeout=15_000)
    pagina.wait_for_function("() => document.querySelector('main#contenido') && document.querySelector('main#contenido').innerText.trim().length > 0"
                             " && !document.querySelector('noscript main')", timeout=15_000)


def abrir(contexto, url, **kw):
    pagina = contexto.new_page()
    vigilante = Vigilante(pagina)
    respuesta = pagina.goto(url, **kw)
    return pagina, vigilante, respuesta


def revisar(pagina, vigilante, donde, axe=True):
    dibujada(pagina)
    assert not vigilante.limpio(), f"{donde}: {vigilante.limpio()}"
    assert pagina.locator("h1").count() >= 1, f"{donde}: sin título (h1)"
    assert pagina.evaluate("() => document.documentElement.lang") == "es"
    if axe:
        esperar_animaciones(pagina)
        malas = [f"{v['id']}: {v['help']} -> {[n['target'] for n in v['nodes']][:3]}" for v in Axe().run(pagina, options=AXE).response["violations"]]
        assert not malas, f"{donde}: {malas}"


def iniciar_sesion(contexto, servidor, usuario, clave):
    pagina = contexto.new_page()
    pagina.goto(f"{servidor}/login")
    pagina.fill("[name=nombreUsuario]", usuario)
    pagina.fill("[name=password]", clave)
    with pagina.expect_navigation():
        pagina.click("[type=submit]")
    assert "/login" not in pagina.url, pagina.inner_text("body")[:300]
    return pagina


@pytest.fixture(scope="module")
def sesion_admin(chrome, servidor):
    contexto = chrome.new_context()
    iniciar_sesion(contexto, servidor, "admin", "admin123").close()
    yield contexto
    contexto.close()


@pytest.fixture
def otro_kine(repo):
    """Un segundo kinesiólogo (para comprobar que un enlace compartido con él no le abre la ficha de otro)."""
    fila = repo._tabla("Usuarios").insert({"username": "kine-otro-e2e", "password": hash_password("otra-clave-12345"), "rol": "Kinesiologo",
                                           "nombre_completo": "Otro Kinesiólogo"}).execute().data[0]
    yield fila
    repo._tabla("Usuarios").delete().eq("id", fila["id"]).execute()


# ------------------------------------------------------------------------------ cada pantalla de cada rol
def test_cada_pantalla_del_kinesiologo_se_dibuja_sin_errores_y_accesible(sesion_kine, servidor, persona, repo):
    p, cap = persona["paciente"], persona["capsula"]
    rutina = persona_rutina(repo, persona)
    urls = ["/kinesiologo_main", "/pacientes", "/pacientes?q=zzz", "/pacientes/nuevo", f"/paciente/{p}", f"/paciente/{p}?pestana=sesiones",
            f"/paciente/{p}?pestana=rutinas", f"/paciente/{p}?pestana=programa", f"/paciente/{p}?pestana=evolucion", f"/paciente/{p}?pestana=historial",
            f"/paciente/{p}/editar", "/capsulas", "/capsulas/nueva", f"/capsulas/{cap}/editar", "/video_template", "/perfil",
            url_de("rutinas.editar", id_rutina=rutina), url_de("rutinas.seleccionar_ejercicio", id_rutina=rutina),
            url_de("programa.supervisada", id_paciente=p)]
    fallas = []
    for ruta in urls:
        pagina, vigilante, respuesta = abrir(sesion_kine, f"{servidor}{ruta}")
        try:
            assert respuesta.status == 200, f"{ruta}: {respuesta.status}"
            revisar(pagina, vigilante, ruta)
        except AssertionError as e:
            fallas.append(str(e))
        finally:
            pagina.close()
    assert not fallas, "\n".join(fallas)


def persona_rutina(repo, persona):
    return repo._tabla("Rutinas").select("id").eq("fk_id_paciente", persona["paciente"]).execute().data[0]["id"]


def test_cada_pantalla_del_administrador_se_dibuja_sin_errores_y_accesible(sesion_admin, servidor, repo):
    ejercicio = repo._tabla("Ejercicios").select("id").limit(1).execute().data[0]["id"]
    usuario = repo._tabla("Usuarios").select("id").eq("username", "kine").execute().data[0]["id"]
    urls = ["/administrador_main", "/usuarios", "/usuarios?q=zzz&rol=kinesiologo", "/usuarios/nuevo", f"/usuarios/{usuario}/editar",
            "/listar_ejercicios", "/listar_ejercicios?q=zzz", f"/editar_ejercicio/{ejercicio}", "/auditoria", "/auditoria?resultado=ok", "/perfil"]
    fallas = []
    for ruta in urls:
        pagina, vigilante, respuesta = abrir(sesion_admin, f"{servidor}{ruta}")
        try:
            assert respuesta.status == 200, f"{ruta}: {respuesta.status}"
            revisar(pagina, vigilante, ruta)
        except AssertionError as e:
            fallas.append(str(e))
        finally:
            pagina.close()
    assert not fallas, "\n".join(fallas)


def test_cada_pantalla_de_la_persona_mayor_se_dibuja_sin_errores(chrome, servidor, persona):
    contexto = chrome.new_context()
    pagina, vigilante, _ = abrir(contexto, persona["enlace"])
    revisar(pagina, vigilante, "saludo del enlace")
    with pagina.expect_navigation():
        pagina.click("button:has-text('Entrar')")
    for ruta in ("/mi", "/mi/resumen"):
        pagina.goto(f"{servidor}{ruta}")
        revisar(pagina, vigilante, ruta, axe=False)
    pagina.goto(f"{servidor}/mi/sesion")
    pagina.wait_for_selector("[data-pantalla=video]:not([hidden])")
    assert not vigilante.limpio(), vigilante.limpio()
    contexto.close()


def test_las_paginas_de_error_se_dibujan(sesion_kine, chrome, servidor):
    # 404 con sesión (con barra de navegación) y sin sesión (sin barra, con salida al login)
    pagina, vigilante, respuesta = abrir(sesion_kine, f"{servidor}/no-existe")
    assert respuesta.status == 404
    revisar(pagina, vigilante, "404 con sesión")
    assert "No encontramos esta página" in pagina.inner_text("main") and pagina.locator("nav[aria-label=Principal]").count() == 1
    pagina.close()
    anonimo = chrome.new_context()
    pagina, vigilante, respuesta = abrir(anonimo, f"{servidor}/no-existe")
    assert respuesta.status == 404
    revisar(pagina, vigilante, "404 sin sesión")
    assert pagina.locator("nav[aria-label=Principal]").count() == 0 and "Ir a iniciar sesión" in pagina.inner_text("main")
    anonimo.close()


# ------------------------------------------------------------------------------ entrar, volver atrás, compartir enlaces
def test_enlace_protegido_sin_sesion_lleva_al_login_y_despues_a_la_pagina_pedida(chrome, servidor, evaluacion):
    contexto = chrome.new_context()
    destino = f"/paciente/{evaluacion['paciente']}?pestana=sesiones"
    pagina, vigilante, _ = abrir(contexto, f"{servidor}{destino}")
    revisar(pagina, vigilante, "login desde un enlace compartido")
    assert "/login" in pagina.url and "next=" in pagina.url
    pagina.fill("[name=nombreUsuario]", "kine")
    pagina.fill("[name=password]", "kine123")
    with pagina.expect_navigation():
        pagina.click("[type=submit]")
    assert pagina.url.endswith(destino), pagina.url           # llegó a lo que le habían compartido, no al inicio
    dibujada(pagina)
    assert "Paciente E2E" in pagina.inner_text("main")
    contexto.close()


def test_el_enlace_de_next_no_puede_sacar_de_la_aplicacion(chrome, servidor):
    contexto = chrome.new_context()
    pagina = contexto.new_page()
    pagina.goto(f"{servidor}/login?next=https://ejemplo.com/robo")
    pagina.fill("[name=nombreUsuario]", "kine")
    pagina.fill("[name=password]", "kine123")
    with pagina.expect_navigation():
        pagina.click("[type=submit]")
    assert pagina.url.startswith(servidor), pagina.url
    contexto.close()


def test_cerrar_sesion_y_volver_atras_no_muestra_datos_del_paciente(chrome, servidor, evaluacion):
    contexto = chrome.new_context()
    pagina = iniciar_sesion(contexto, servidor, "kine", "kine123")
    vigilante = Vigilante(pagina)
    pagina.goto(f"{servidor}/paciente/{evaluacion['paciente']}")
    dibujada(pagina)
    assert "Paciente E2E" in pagina.inner_text("main")
    # cerrar sesión desde el menú de usuario (POST con CSRF)
    pagina.click(".gt-user-trigger")
    with pagina.expect_navigation():
        pagina.click("text=Cerrar sesión >> visible=true")
    dibujada(pagina)
    assert "/login" in pagina.url and "Cerraste sesión" in pagina.inner_text("main")
    # Atrás: no puede reaparecer la ficha (ni desde la caché ni desde la memoria del historial)
    pagina.go_back()
    pagina.wait_for_load_state("load")
    dibujada(pagina)
    assert "Paciente E2E" not in pagina.inner_text("body")
    assert "/login" in pagina.url, pagina.url
    pagina.go_forward()
    pagina.go_back()
    assert "Paciente E2E" not in pagina.inner_text("body")
    assert not vigilante.limpio(), vigilante.limpio()
    contexto.close()


def test_volver_atras_y_adelante_dentro_de_la_aplicacion(sesion_kine, servidor, evaluacion):
    pagina, vigilante, _ = abrir(sesion_kine, f"{servidor}/pacientes")
    dibujada(pagina)
    pagina.click(f"a[href='/paciente/{evaluacion['paciente']}']:visible >> nth=0")
    pagina.wait_for_url(f"**/paciente/{evaluacion['paciente']}")
    dibujada(pagina)
    pagina.click("a:has-text('Rutinas')")
    pagina.wait_for_url("**pestana=rutinas")
    dibujada(pagina)
    for _ in range(2):
        pagina.go_back()
        dibujada(pagina)
    assert pagina.url.endswith("/pacientes") and "Pacientes" in pagina.inner_text("h1")
    for _ in range(2):
        pagina.go_forward()
        dibujada(pagina)
    assert "pestana=rutinas" in pagina.url and "Rutinas" in pagina.inner_text("main")
    pagina.reload()
    dibujada(pagina)
    assert "Rutinas" in pagina.inner_text("main")
    assert not vigilante.limpio(), vigilante.limpio()
    pagina.close()


def test_volver_atras_despues_de_guardar_no_repite_ni_rompe(sesion_kine, servidor, evaluacion):
    pagina, vigilante, _ = abrir(sesion_kine, f"{servidor}/paciente/{evaluacion['paciente']}?pestana=sesiones")
    dibujada(pagina)
    pagina.fill("#objetivo", "Objetivo de flujo E2E")
    pagina.select_option("#evaluacion", index=1)
    with pagina.expect_navigation():
        pagina.click("button:has-text('Registrar sesión') >> visible=true")
    dibujada(pagina)
    assert "Sesión registrada" in pagina.inner_text("main") and "Objetivo de flujo E2E" in pagina.inner_text("main")
    pagina.go_back()                                   # al formulario de antes (la respuesta del POST fue una redirección: nada que reenviar)
    dibujada(pagina)
    pagina.go_forward()
    dibujada(pagina)
    assert pagina.inner_text("main").count("Objetivo de flujo E2E") == 1       # no se registró dos veces
    assert not vigilante.limpio(), vigilante.limpio()
    pagina.close()


def test_el_enlace_de_una_ficha_compartido_con_otro_kinesiologo_da_un_aviso_claro(chrome, servidor, evaluacion, otro_kine):
    contexto = chrome.new_context()
    iniciar_sesion(contexto, servidor, "kine-otro-e2e", "otra-clave-12345").close()
    for ruta in (f"/paciente/{evaluacion['paciente']}", f"/paciente/{evaluacion['paciente']}?pestana=evolucion", f"/rutina/{evaluacion['rutina']}/editar"):
        pagina, vigilante, respuesta = abrir(contexto, f"{servidor}{ruta}")
        # La ficha del paciente de otro da 403; la rutina de otro ni se ve (la base la oculta): 404. En ambos casos, un aviso claro y nada de datos.
        assert respuesta.status in (403, 404), (ruta, respuesta.status)
        revisar(pagina, vigilante, f"{respuesta.status} en {ruta}")
        assert ("No tienes permiso" in pagina.inner_text("main") or "No encontramos esta página" in pagina.inner_text("main"))
        assert "Paciente E2E" not in pagina.inner_text("body") and "Rutina E2E" not in pagina.inner_text("body")
        pagina.close()
    contexto.close()


def test_el_enlace_de_un_administrador_compartido_con_un_kinesiologo_da_un_aviso_claro(sesion_kine, servidor):
    for ruta in ("/usuarios", "/auditoria", "/listar_ejercicios"):
        pagina, vigilante, respuesta = abrir(sesion_kine, f"{servidor}{ruta}")
        assert respuesta.status == 403, (ruta, respuesta.status)
        revisar(pagina, vigilante, f"403 en {ruta}")
        assert "No tienes permiso" in pagina.inner_text("main")
        pagina.close()


def test_el_enlace_de_la_persona_mayor_se_puede_abrir_compartir_y_repetir(chrome, servidor, persona):
    # Abrirlo solo saluda: no inicia sesión por sí solo (p. ej. una vista previa de mensajería)
    contexto = chrome.new_context()
    pagina, vigilante, _ = abrir(contexto, persona["enlace"])
    dibujada(pagina)
    assert "Hola" in pagina.inner_text("main") and pagina.evaluate("() => document.querySelectorAll('main button').length") == 1
    pagina.reload()                                   # recargar el saludo sigue funcionando
    dibujada(pagina)
    with pagina.expect_navigation():
        pagina.click("button:has-text('Entrar')")
    dibujada(pagina)
    assert pagina.url.rstrip("/").endswith("/mi")
    # con la sesión ya abierta, el mismo enlace lleva a su inicio en vez de mostrar el saludo otra vez
    pagina.goto(persona["enlace"])
    dibujada(pagina)
    assert pagina.url.rstrip("/").endswith("/mi")
    # Salir y volver atrás no deja su cápsula a la vista
    pagina.click("button:has-text('Salir')")
    dibujada(pagina)
    assert "/ingreso" in pagina.url
    pagina.go_back()
    pagina.wait_for_load_state("load")
    dibujada(pagina)
    # Atrás deja a la persona en la pantalla de su código, no en el acceso del personal, y no muestra su cápsula
    assert "/ingreso" in pagina.url and "Mi código" in pagina.inner_text("main"), pagina.url
    assert "Ejercicio" not in pagina.inner_text("main")
    assert not vigilante.limpio(), vigilante.limpio()
    contexto.close()


def test_un_codigo_o_enlace_equivocado_da_un_mensaje_simple(chrome, servidor):
    contexto = chrome.new_context()
    pagina, vigilante, respuesta = abrir(contexto, f"{servidor}/ingreso/CODIGOMALO1")
    assert respuesta.status == 401
    dibujada(pagina)
    assert "No reconocemos ese código" in pagina.inner_text("main")
    pagina.fill("#codigo", "OTROERRADO2")
    with pagina.expect_navigation():
        pagina.click("button:has-text('Entrar')")
    dibujada(pagina)
    assert "No reconocemos ese código" in pagina.inner_text("main") and pagina.input_value("#codigo") == "OTROERRADO2"
    contexto.close()


# ------------------------------------------------------------------------------ lo que se rompe cuando algo falla
def test_con_javascript_apagado_la_pagina_avisa_en_vez_de_quedar_en_blanco(chrome, servidor):
    contexto = chrome.new_context(java_script_enabled=False)
    pagina = contexto.new_page()
    pagina.goto(f"{servidor}/login")
    assert "necesita JavaScript" in pagina.inner_text("body")
    contexto.close()


def test_si_la_sesion_caduca_a_medias_enviar_un_formulario_lleva_al_login_sin_romperse(chrome, servidor, evaluacion):
    contexto = chrome.new_context()
    pagina = iniciar_sesion(contexto, servidor, "kine", "kine123")
    vigilante = Vigilante(pagina)
    pagina.goto(f"{servidor}/paciente/{evaluacion['paciente']}?pestana=sesiones")
    dibujada(pagina)
    contexto.clear_cookies()                           # la sesión se perdió (caducó, o se cerró en otra pestaña)
    pagina.fill("#objetivo", "No debería guardarse")
    pagina.select_option("#evaluacion", index=1)
    pagina.click("button:has-text('Registrar sesión') >> visible=true")
    pagina.wait_for_load_state("load")
    dibujada(pagina)
    texto = pagina.inner_text("main")
    assert "/login" in pagina.url or "caducó" in texto, (pagina.url, texto[:200])     # o lo lleva a entrar, o le dice que la página caducó
    assert "Paciente E2E" not in pagina.inner_text("body")
    assert not vigilante.limpio(), vigilante.limpio()
    contexto.close()


def test_el_compositor_de_capsulas_sobrevive_a_una_sesion_caducada(chrome, servidor):
    contexto = chrome.new_context()
    pagina = iniciar_sesion(contexto, servidor, "kine", "kine123")
    pagina.goto(f"{servidor}/capsulas/nueva")
    dibujada(pagina)
    contexto.clear_cookies()
    pagina.select_option("#nuevoEjercicio", index=1)
    pagina.click("button[value=agregar]")
    pagina.wait_for_timeout(1500)
    texto = pagina.inner_text("body")
    assert "/login" in pagina.url or "caducó" in texto or "Inicia sesión" in texto, (pagina.url, texto[:200])
    contexto.close()


def test_el_menu_movil_y_el_ancho_de_telefono(chrome, servidor):
    contexto = chrome.new_context(viewport={"width": 375, "height": 740})
    iniciar_sesion(contexto, servidor, "kine", "kine123").close()
    pagina, vigilante, _ = abrir(contexto, f"{servidor}/pacientes")
    dibujada(pagina)
    assert pagina.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"), "scroll horizontal en teléfono"
    pagina.click(".gt-navbar__toggler")
    pagina.wait_for_selector("#gt-nav-collapse.show")
    assert pagina.locator("#gt-nav-collapse a:has-text('Cápsulas')").is_visible()
    pagina.keyboard.press("Escape")
    pagina.wait_for_selector("#gt-nav-collapse:not(.show)")
    assert not vigilante.limpio(), vigilante.limpio()
    contexto.close()


def test_los_modales_de_confirmacion_funcionan_en_pantallas_dibujadas_por_vue(sesion_admin, servidor, repo):
    usuario = repo._tabla("Usuarios").insert({"username": "usuario-modal-e2e", "password": hash_password("clave-modal-12345"), "rol": "Kinesiologo",
                                              "nombre_completo": "Usuario Modal E2E"}).execute().data[0]
    try:
        pagina, vigilante, _ = abrir(sesion_admin, f"{servidor}/usuarios?q=Modal")
        dibujada(pagina)
        pagina.click("button:has-text('Desactivar') >> visible=true")
        pagina.wait_for_selector("#confirmar-desactivar.show")
        assert "Usuario Modal E2E" in pagina.inner_text("#confirmar-desactivar")
        pagina.click("#confirmar-desactivar [data-confirm-cancel]")
        pagina.wait_for_selector("#confirmar-desactivar", state="hidden")   # cerrado de verdad (no «visible pero sin show»: esa ventana dura lo que dura la animación)
        pagina.wait_for_function("() => document.activeElement && document.activeElement.textContent.trim() === 'Desactivar'", timeout=3000)   # el foco vuelve al botón
        pagina.click("button:has-text('Restablecer contraseña') >> visible=true")
        pagina.wait_for_selector("#confirmar-restablecer.show")
        with pagina.expect_navigation():
            pagina.click("#confirmar-restablecer [data-confirm-submit]")
        dibujada(pagina)
        pagina.wait_for_selector("#clave-temporal.show")                  # la contraseña temporal se muestra una sola vez, en un modal
        assert "Contraseña temporal creada" in pagina.inner_text("#clave-temporal")
        assert not vigilante.limpio(), vigilante.limpio()
        pagina.close()
    finally:
        repo._tabla("Usuarios").delete().eq("id", usuario["id"]).execute()
