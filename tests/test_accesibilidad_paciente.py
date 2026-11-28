"""HT-07 / HU-16 / RFN-9: criterio de accesibilidad VERIFICABLE de las pantallas de la persona mayor.

Estandar: WCAG 2.2 nivel AA en todo el recorrido del paciente, con contraste MEJORADO (criterio 1.4.6, 7:1), objetivos de
72 px, texto base de 24 px y como maximo dos acciones visibles por pantalla (docs/accesibilidad.md). Aqui se comprueba
sin navegador lo que se puede calcular (colores, tamanos, acciones, vocabulario); axe-core lo revisa en el navegador
real en tests/e2e/test_persona_mayor.py."""

import os
import re

import pytest

from tests.conftest import RAIZ
from tests.test_recorrido import mundo  # noqa: F401  (fixture: paciente con una capsula vigente)

CSS = os.path.join(RAIZ, "app", "static", "css")
UMBRAL_CONTRASTE = 7.0          # WCAG 1.4.6 (AAA) para texto normal; mas exigente que el 4,5 del nivel AA


def _leer(nombre):
    with open(os.path.join(CSS, nombre), encoding="utf-8") as f:
        return f.read()


def tokens_px():
    return dict(re.findall(r"--(px-[\w-]+):\s*([^;]+);", _leer("tokens.css")))


def luminancia(hex_):
    r, g, b = (int(hex_.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contraste(a, b):
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def rem(valor):
    m = re.fullmatch(r"([\d.]+)rem", valor.strip())
    return float(m.group(1)) * 16 if m else None


# -------------------------------------------------------------- contraste (calculado)
PARES_TEXTO = [
    ("px-texto", "px-fondo"), ("px-texto", "px-fondo-suave"), ("px-texto-suave", "px-fondo"), ("px-texto-suave", "px-fondo-suave"),
    ("px-sobre-primario", "px-primario"), ("px-primario", "px-fondo"), ("px-sobre-peligro", "px-peligro"),
    ("px-texto", "px-aviso-fondo"), ("px-exito-texto", "px-exito-fondo"), ("px-error-texto", "px-error-fondo"),
    ("px-texto-suave", "px-primario"),
]


@pytest.mark.parametrize("texto_, fondo", [p for p in PARES_TEXTO if p != ("px-texto-suave", "px-primario")])
def test_cada_par_de_colores_de_texto_cumple_el_contraste_mejorado(texto_, fondo):
    t = tokens_px()
    ratio = contraste(t[texto_], t[fondo])
    assert ratio >= UMBRAL_CONTRASTE, f"{texto_} sobre {fondo}: {ratio:.1f}:1 (minimo {UMBRAL_CONTRASTE}:1)"


def test_los_bordes_y_el_foco_cumplen_el_contraste_de_componentes_no_textuales():
    t = tokens_px()
    assert contraste(t["px-borde"], t["px-fondo"]) >= 3.0 and contraste(t["px-texto"], t["px-fondo"]) >= 3.0


def _reglas(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(sel.strip(), dict(re.findall(r"([\w-]+)\s*:\s*([^;]+);?", cuerpo))) for sel, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def test_toda_regla_de_paciente_app_css_que_fija_color_y_fondo_cumple_el_contraste():
    """No basta con los pares declarados: se recorre el CSS real y se calcula cada combinacion que realmente se usa."""
    t = tokens_px()
    revisadas = 0
    for selector, decl in _reglas(_leer("paciente-app.css")):
        color, fondo = decl.get("color"), decl.get("background")
        if not (color and fondo):
            continue
        m1, m2 = re.search(r"var\(--(px-[\w-]+)\)", color), re.search(r"var\(--(px-[\w-]+)\)", fondo)
        if not (m1 and m2):
            continue
        revisadas += 1
        assert contraste(t[m1.group(1)], t[m2.group(1)]) >= UMBRAL_CONTRASTE, f"{selector}: {color} sobre {fondo}"
    assert revisadas >= 6


def test_paciente_app_css_usa_solo_colores_de_los_tokens():
    css = re.sub(r"/\*.*?\*/", "", _leer("paciente-app.css"), flags=re.S)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", css)


# ------------------------------------------------------------------- tamanos
def test_los_tamanos_de_texto_y_de_objetivos_cumplen_el_criterio():
    t = tokens_px()
    assert rem(t["px-texto-base"]) >= 24, "texto base: 24 px o mas (legible a distancia de brazo extendido)"
    assert rem(t["px-texto-grande"]) >= 32 and rem(t["px-titulo"]) >= 40 and rem(t["px-numero"]) >= 96
    assert rem(t["px-objetivo"]) >= 64, "todo lo que se toca: 64 px o mas de alto (WCAG 2.5.8 pide 24; 2.5.5 AAA, 44)"
    assert re.search(r"html\s*\{[^}]*font-size:\s*16px", _leer("paciente-app.css"))        # el rem de arriba son pixeles reales


def test_botones_y_campos_usan_el_alto_minimo_de_los_objetivos():
    reglas = dict(_reglas(_leer("paciente-app.css")))
    for selector in (".px-boton", ".px-entrada"):
        assert "var(--px-objetivo)" in reglas[selector]["min-height"], selector


def test_el_foco_es_visible_y_grueso_y_se_respeta_la_preferencia_de_menos_movimiento():
    css = _leer("paciente-app.css")
    assert re.search(r":focus-visible[^{]*\{[^}]*outline:\s*(\d+)px", css) and int(re.search(r":focus-visible[^{]*\{[^}]*outline:\s*(\d+)px", css).group(1)) >= 4
    assert "prefers-reduced-motion" in css


# ------------------------------------------------- HTML de cada pantalla (sin navegador)
def _acciones_posibles(fragmento):
    """Como ``_acciones`` pero contando tambien los botones que el script muestra u oculta segun el ejercicio: el peor caso."""
    return len(re.findall(r"<button\b", fragmento)) + len(re.findall(r"<a\b[^>]*\bhref=", fragmento))


def _acciones(fragmento):
    """Acciones tocables de un fragmento de HTML: botones, enlaces y envios (los hidden no cuentan)."""
    return len(re.findall(r"<button\b(?![^>]*\bhidden\b)", fragmento)) + len(re.findall(r"<a\b[^>]*\bhref=", fragmento)) \
        + len(re.findall(r"<input\b[^>]*type=\"submit\"", fragmento))



def test_ninguna_pantalla_de_la_sesion_tiene_mas_de_dos_acciones(login_as, mundo):
    html = login_as("paciente").get("/mi/sesion").get_data(as_text=True)
    cuenta = {m.group(1): _acciones_posibles(m.group(0)) for m in re.finditer(r"<section data-pantalla=\"(\w+)\".*?</section>", html, re.S)}
    assert set(cuenta) == {"video", "presentando", "ejecutando", "descansando", "terminada", "detenida"}
    assert all(n <= 2 for n in cuenta.values()), cuenta
    # En la ejecucion «Terminé» solo se muestra en los pasos declarados: aun asi el peor caso son dos acciones.
    assert cuenta["ejecutando"] == 2 and cuenta["video"] == 2 and cuenta["terminada"] == 1


def test_la_ejecucion_tiene_su_bloque_de_ejemplo_y_sigue_con_dos_acciones(login_as, mundo):
    html = login_as("paciente").get("/mi/sesion").get_data(as_text=True)
    ejecutando = re.search(r"<section data-pantalla=\"ejecutando\".*?</section>", html, re.S).group(0)
    assert 'data-bloque="ejemplo"' in ejecutando
    bloque = re.search(r"<div[^>]*data-bloque=\"ejemplo\"[^>]*>", ejecutando).group(0)
    assert re.search(r"\shidden(\s|=|>)", bloque), bloque         # sin pausa el ejemplo no se ve, ni antes de que cargue la página
    assert _acciones_posibles(ejecutando) == 2      # «Terminé», «Ver ejemplo» y «Seguir» comparten un solo botón + «Detener»


AVISO_GRABACION = "Se está grabando este ejercicio"


def test_el_aviso_de_grabacion_es_texto_dentro_del_bloque_de_la_camara_y_no_suma_acciones(login_as, mundo):
    """Quien hace el ejercicio sabe que se graba (transparencia), pero el aviso no es un boton: HU-16 / RFN-9 siguen en dos acciones."""
    html = login_as("paciente").get("/mi/sesion").get_data(as_text=True)
    ejecutando = re.search(r"<section data-pantalla=\"ejecutando\".*?</section>", html, re.S).group(0)
    camara = re.search(r"<div[^>]*data-bloque=\"camara\".*?data-bloque=\"tiempo\"", ejecutando, re.S).group(0)      # solo se ve con la camara y fuera de la pausa
    aviso = re.search(r"<p\b([^>]*data-campo=\"grabando\"[^>]*)>(.*?)</p>", camara, re.S)
    assert aviso, "falta el aviso de grabacion dentro del bloque de la camara"
    atributos, contenido = aviso.groups()
    assert AVISO_GRABACION in re.sub(r"<[^>]+>", "", contenido)
    assert re.search(r"\shidden(\s|=|$)", " " + atributos), "sin grabar, el aviso no se ve"
    assert 'role="status"' in atributos and "px-mensaje" in atributos
    assert not re.search(r"<(button|a|input)\b", contenido)
    assert _acciones_posibles(ejecutando) == 2


def test_el_aviso_de_grabacion_del_profesional_es_texto_con_colores_de_los_tokens():
    with open(os.path.join(RAIZ, "front", "src", "componentes", "VistaEvaluacion.vue"), encoding="utf-8") as f:
        vista = f.read()
    aviso = re.search(r"<p\b[^>]*class=\"aviso-grabacion\"[^>]*>(.*?)</p>", vista, re.S)
    assert aviso and AVISO_GRABACION in re.sub(r"<[^>]+>", "", aviso.group(1)) and 'v-if="ui.grabando"' in aviso.group(0)
    assert not re.search(r"<(button|a)\b", aviso.group(1))
    regla = dict(_reglas(_leer("camara.css"))).get(".aviso-grabacion")
    assert regla, "falta la regla .aviso-grabacion en camara.css"
    for propiedad in ("background", "color", "border"):
        assert "var(--gt-" in regla[propiedad], propiedad
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", " ".join(regla.values()))


def test_el_aviso_de_grabacion_no_es_un_mensaje_tecnico():
    for patron in PROHIBIDAS:
        assert not re.search(patron, AVISO_GRABACION, re.I), patron


def _paginas(login_as, mundo, client):
    c = login_as("paciente")
    sin_plan_antes = list(mundo.rows("AsignacionesCapsula"))
    paginas = {"inicio": c.get("/mi").get_data(as_text=True), "sesion": c.get("/mi/sesion").get_data(as_text=True),
               "resumen": c.get("/mi/resumen").get_data(as_text=True), "ingreso": client.get("/ingreso").get_data(as_text=True)}
    mundo.rows("AsignacionesCapsula").clear()
    paginas["inicio_sin_capsula"] = c.get("/mi").get_data(as_text=True)
    mundo.rows("AsignacionesCapsula").extend(sin_plan_antes)
    return paginas


def test_el_inicio_y_el_ingreso_tienen_como_maximo_dos_acciones(login_as, mundo, client):
    p = _paginas(login_as, mundo, client)
    assert _acciones(p["inicio"]) == 2 and _acciones(p["inicio_sin_capsula"]) == 1 and _acciones(p["ingreso"]) == 1


def test_cada_pantalla_tiene_idioma_titulo_un_solo_h1_y_zona_principal(login_as, mundo, client):
    for nombre, html in _paginas(login_as, mundo, client).items():
        assert '<html lang="es">' in html and re.search(r"<title>[^<]+</title>", html), nombre
        assert '<main id="contenido"' in html, nombre
        if nombre != "sesion":                      # la sesion tiene un h1 por pantalla, y solo se muestra una
            assert len(re.findall(r"<h1\b", html)) == 1, nombre


def test_todo_campo_tiene_su_etiqueta_y_toda_imagen_su_texto_alternativo(login_as, mundo, client):
    for nombre, html in _paginas(login_as, mundo, client).items():
        for campo in re.findall(r"<input\b[^>]*\bid=\"(\w+)\"", html):
            assert f'for="{campo}"' in html, (nombre, campo)
        assert not re.findall(r"<img\b(?![^>]*\balt=)", html), nombre
        for video in re.findall(r"<video\b[^>]*>", html):
            assert "aria-label" in video, (nombre, video)


# -------------------------------------------------------- vocabulario (RFN-6)
PROHIBIDAS = [r"\btoken\b", r"\bservidor\b", r"\bhttp", r"\b[45]\d\d\b", r"excepci[oó]n", r"\bbackend\b", r"websocket", r"\bnull\b",
              r"undefined", r"\b[aá]ngulo", r"landmark", r"\bmotor\b", r"\bsesi[oó]n de evaluaci[oó]n", r"\bapi\b", r"\bjson\b", r"\bcsrf\b"]


def _visible(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


def test_ninguna_pantalla_usa_vocabulario_tecnico(login_as, mundo, client):
    for nombre, html in _paginas(login_as, mundo, client).items():
        for patron in PROHIBIDAS:
            assert not re.search(patron, _visible(html), re.I), (nombre, patron)


def test_los_mensajes_del_javascript_y_de_las_rutas_de_la_persona_mayor_no_son_tecnicos():
    fuentes = []
    for ruta in ("../../front/src/componentes/VistaSesion.vue", "js/capsula/ejecutor.js", "js/guia/guia.js", "js/nucleo/voz.js"):
        with open(os.path.join(RAIZ, "app", "static", ruta), encoding="utf-8") as f:
            fuentes += re.findall(r"\"([^\"\n]{12,})\"", re.sub(r"//.*|/\*.*?\*/", "", f.read(), flags=re.S))
    import ast
    for ruta in ("blueprints/ingreso.py", "blueprints/_recorrido.py", "blueprints/mi.py", "services/resumen_dia.py"):
        with open(os.path.join(RAIZ, "app", ruta), encoding="utf-8") as f:
            arbol = ast.parse(f.read())
        docstrings = {id(n.body[0].value) for n in ast.walk(arbol) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
                      and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        fuentes += [n.value for n in ast.walk(arbol) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
                    and n.value[:1].isupper()]
    frases = [f for f in fuentes if " " in f and not re.search(r"[\w-]+\.(js|py)|/mi/|application/json|Content-Type|X-CSRF", f)]
    assert len(frases) >= 8
    for frase in frases:
        for patron in PROHIBIDAS:
            assert not re.search(patron, frase, re.I), (frase, patron)


# ----------------------------------------------------------- el criterio queda escrito
def test_el_criterio_de_aceptacion_esta_documentado_con_su_estandar_y_sus_umbrales():
    with open(os.path.join(RAIZ, "docs", "accesibilidad.md"), encoding="utf-8") as f:
        doc = f.read()
    for clave in ("WCAG 2.2", "AA", "1.4.6", "7:1", "72 px", "24 px", "dos acciones", "axe-core", "HU-12", "HU-13", "HU-14", "HU-15", "HU-16", "HU-17"):
        assert clave in doc, clave
