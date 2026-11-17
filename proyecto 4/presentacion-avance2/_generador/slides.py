"""Constructores de diapositivas. Cada función recibe `prs` y devuelve la diapositiva."""
import copy
from pathlib import Path

from lxml import etree
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from lib import (AQUI, FIG, GRAY, GREEN, INK, LEFT, NAVY, ORANGE, RIGHT, add_fig, add_table,
                 add_text, caption, heading)

_SLDNUM = (AQUI / "sldnum.xml").read_bytes()

OK = {"color": GREEN, "bold": True}
WIP = {"color": ORANGE, "bold": True}
OFF = {"color": GRAY, "bold": True}


def _layout(prs, nombre):
    return next(l for l in prs.slide_layouts if l.name == nombre)


def _numero(slide):
    el = etree.fromstring(_SLDNUM)
    ids = [int(i) for i in slide.shapes._spTree.xpath(".//p:cNvPr/@id")]
    el.xpath(".//p:cNvPr", namespaces={"p": "http://schemas.openxmlformats.org/presentationml/2006/main"})[0].set(
        "id", str(max(ids + [1]) + 1))
    slide.shapes._spTree.append(el)


def nueva(prs, titulo):
    s = prs.slides.add_slide(_layout(prs, "CONTENIDO"))
    t = s.shapes.title
    tf = t.text_frame
    tf.text = ""
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = titulo
    r.font.name = "Calibri"
    r.font.bold = True
    r.font.size = Pt(26 if len(titulo) > 72 else 28)
    r.font.color.rgb = NAVY
    _numero(s)
    return s


def _vacia(prs):
    s = prs.slides.add_slide(_layout(prs, "PORTADA"))
    for sh in list(s.placeholders):
        sh._element.getparent().remove(sh._element)
    return s


# ============================================================================ portada y cierre


def portada(prs):
    s = _vacia(prs)
    s.shapes.add_picture(str(FIG / "escudo_uta.png"), Inches(0.7), Inches(0.6), Inches(1.1), Inches(1.63))
    add_text(s, 2.1, 0.8, 9.0, 1.3, [
        {"t": "UNIVERSIDAD DE TARAPACÁ", "size": 20, "bold": True, "color": NAVY, "space": 4},
        {"t": "Facultad de Ingeniería · Departamento de Ingeniería en Computación e Informática",
         "size": 12, "color": GRAY, "space": 2},
        {"t": "Ingeniería Civil en Computación e Informática", "size": 12, "color": GRAY},
    ])
    add_text(s, 0.7, 2.7, 9.0, 1.0, ["Kinemira"], size=60, bold=True, color=NAVY)
    add_text(s, 0.7, 3.8, 11.0, 0.6, ["Evaluación automática del ejercicio terapéutico"], size=28)
    add_text(s, 0.7, 4.45, 11.5, 0.45, ["Informe de Avance 2 · Parte 2: diseño e implementación"],
             size=18, bold=True, color=ORANGE)
    add_text(s, 0.7, 5.3, 9.5, 1.2, [
        "**Integrantes:**  Juan Meneses, Andrea Navia",
        "**Profesor:**  Diego Aracena · Proyecto IV",
        "**Cliente:**  Hogar de Cristo · contraparte: Rodrigo Romo, kinesiólogo",
    ], size=16, space_after=3)
    add_text(s, 0.7, 6.7, 7.0, 0.35, ["Informe entregado el 30 de octubre de 2026 · Arica, Chile"],
             size=14, color=GRAY)
    s.shapes.add_picture(str(FIG / "logo_ingenieria.png"), Inches(10.0), Inches(6.2), Inches(2.7), Inches(0.81))
    return s


def cierre(prs):
    s = _vacia(prs)
    s.shapes.add_picture(str(FIG / "escudo_uta.png"), Inches(0.7), Inches(0.6), Inches(1.1), Inches(1.63))
    add_text(s, 0.7, 3.0, 11.0, 1.0, ["¿Preguntas?"], size=54, bold=True, color=NAVY)
    add_text(s, 0.7, 4.2, 11.5, 0.5, ["Kinemira: evaluación automática del ejercicio terapéutico"], size=24)
    add_text(s, 0.7, 4.95, 11.5, 0.4, ["Juan Meneses · Andrea Navia"], size=18, bold=True, color=ORANGE)
    add_text(s, 0.7, 5.5, 11.5, 0.4, ["Proyecto IV · Universidad de Tarapacá · Arica, Chile"], size=14, color=GRAY)
    s.shapes.add_picture(str(FIG / "logo_ingenieria.png"), Inches(10.0), Inches(6.2), Inches(2.7), Inches(0.81))
    return s


# ============================================================================ herramientas y GitHub


def mirada(prs):
    s = nueva(prs, "Kinemira: tres perfiles de usuario y cinco subsistemas")
    heading(s, LEFT, 1.5, 7.0, "Quién usa qué")
    add_table(s, LEFT, 1.9, [1.8, 5.5], [
        ["Perfil", "Qué hace en Kinemira"],
        ["Kinesiólogo", "Arma cápsulas con la biblioteca del Programa de Ejercicios de Otago, las asigna, "
                        "ve la evolución y la adherencia, deja observaciones, ajusta el plan y descarga el reporte en PDF"],
        ["Persona mayor", "Entra con un código personal y hace sus ejercicios en casa, con guía por voz y por texto; "
                          "la cámara del navegador cuenta las repeticiones y recibe refuerzo positivo"],
        ["Administrador", "Gestiona las cuentas, la biblioteca de ejercicios y la auditoría"],
    ], size=16, bold_first=True)
    heading(s, 8.3, 1.5, 4.4, "Cómo se reparte el sistema")
    add_table(s, 8.3, 1.9, [2.75, 1.68], [
        ["Subsistema", "Casos de uso"],
        ["SS-01 Cuentas y acceso", "CU-01, CU-13"],
        ["SS-02 Gestión clínica", "CU-03 a CU-06"],
        ["SS-03 Evaluación por visión", "CU-08"],
        ["SS-04 Acompañamiento en sesión", "CU-07"],
        ["SS-05 Seguimiento y reportes", "CU-09 a CU-12"],
    ], size=15)
    add_text(s, LEFT, 6.2, 12.1, 0.6, [
        "Cliente: **Hogar de Cristo**, Programa Más Adultos Mayores Autovalentes · contraparte clínica: Rodrigo Romo, kinesiólogo."
    ], size=15, color=GRAY)
    return s


def herr(prs):
    s = nueva(prs, "Herramientas elegidas: Python, Flask y Postgres en un contenedor")
    x, y, w, h = add_fig(s, "arquitectura", LEFT, 1.55, 7.3, 4.75)
    caption(s, LEFT, y + h + 0.06, 7.3, "Arquitectura de Kinemira con las herramientas elegidas (figura 1 del informe).")
    add_table(s, 8.2, 1.55, [1.45, 3.08], [
        ["Capa", "Herramienta"],
        ["Lenguaje", "Python 3.12"],
        ["Servidor", "Flask 3.1 · Flask-SocketIO · gunicorn"],
        ["Visión", "MediaPipe 0.10 · OpenCV 5 · NumPy"],
        ["Datos", "PostgreSQL 17 con Supabase local"],
        ["Interfaz", "Páginas del servidor; Vue 3 con Vite en piloto"],
        ["Empaquetado", "Docker · Caddy para el HTTPS"],
        ["Calidad", "pytest · Playwright · axe-core · ruff · bandit"],
        ["Código", "Git · GitHub · GitHub Actions"],
    ], size=12.5, bold_first=True)
    add_text(s, 8.2, 5.55, 4.53, 1.1, [
        "El motor de visión corre dentro del mismo proceso del servidor: no hay una segunda conexión de red entre la aplicación y el motor."
    ], size=13, color=GRAY)
    return s


def criterios(prs):
    s = nueva(prs, "Por qué estas herramientas y qué se descartó")
    heading(s, LEFT, 1.5, 5.5, "Cinco criterios de selección")
    add_table(s, LEFT, 1.9, [1.75, 3.75], [
        ["Criterio", "En la práctica"],
        ["Continuidad", "Flask, el inicio de sesión y el esquema de Postgres venían del prototipo de 2023; se modernizaron sin cambiar de framework"],
        ["Reproducibilidad", "Dependencias fijadas con ==, imagen base fija y modelo de pose verificado con SHA-256"],
        ["Portabilidad", "Todo corre desde el navegador en Linux, macOS y Windows, sin hardware exclusivo"],
        ["Datos de salud", "Contraseñas derivadas, control de acceso por fila, auditoría de solo agregar y CSP estricta"],
        ["Verificabilidad", "Cada herramienta se puede probar en el CI sin intervención manual"],
    ], size=13, bold_first=True)
    heading(s, 6.4, 1.5, 6.3, "Alternativas descartadas")
    add_table(s, 6.4, 1.9, [1.9, 1.5, 2.93], [
        ["Se eligió", "En vez de", "Porque"],
        ["Cámara capturada en el navegador", "Capturar en el servidor", "El contenedor no accede al hardware y la cámara es la de cada casa"],
        ["MediaPipe Tasks API", "API antigua", "La antigua fue retirada"],
        ["Postgres local con Supabase", "Proyecto de 2023", "Dejó de existir; se recreó con migraciones"],
        ["Un proceso con hilos", "Varios procesos", "Las sesiones de cámara y los topes viven en memoria"],
        ["Seguridad también en la base", "Solo permisos en rutas", "Si una ruta olvidara un permiso, la base igual lo negaría"],
    ], size=13, bold_first=True)
    return s


def github(prs):
    s = nueva(prs, "El código está en GitHub y cada cambio pasa por ocho trabajos de pruebas automáticas")
    heading(s, LEFT, 1.5, 6.0, "Ramas y pull requests")
    h = add_table(s, LEFT, 1.9, [2.45, 3.65], [
        ["Rama", "Qué contiene"],
        ["main", "Sprints 1 a 3"],
        ["proyecto4-hogar-de-cristo", "Línea de trabajo de Proyecto IV; origen del PR #4"],
        ["sprint6", "Cambios del sprint 6, aún sin subir"],
        ["piloto-vue", "Interfaz en Vue 3; todavía local"],
    ], size=13.5, bold_first=True)
    add_text(s, LEFT, 1.9 + h + 0.25, 6.1, 2.2, [
        {"t": "**PR #1, #2 y #3** (sprints 1 a 3): unidos. **PR #4** (sprints 4 y 5): abierto.", "bullet": True},
        {"t": "En los PR #1 a #4 todos los trabajos del CI terminaron con éxito.", "bullet": True},
        {"t": "El historial conserva la línea original de 2023 y los cambios de portabilidad de julio de 2026.", "bullet": True},
        {"t": "No hay protección de ramas: decisión del equipo.", "bullet": True},
    ], size=14.5, space_after=6)
    add_text(s, LEFT, 6.55, 6.0, 0.3, ["github.com/dujuu/kinemira"], size=12, color=GRAY)
    heading(s, 7.0, 1.5, 5.7, "Integración continua: ocho trabajos")
    add_table(s, 7.0, 1.9, [2.1, 3.63], [
        ["Trabajo", "Qué revisa"],
        ["Calidad y seguridad", "ruff, bandit, pip-audit"],
        ["Secretos", "gitleaks sobre el historial"],
        ["Análisis estático", "semgrep"],
        ["Pruebas de la aplicación", "pytest, sin videos"],
        ["Motor de visión", "Pruebas con videos reales"],
        ["Migraciones y RLS", "Contra un Postgres real"],
        ["Imagen del contenedor", "Que construya"],
        ["Navegador", "Playwright con axe-core"],
    ], size=13.5, bold_first=True)
    return s


# ============================================================================ alcance y producto

_CU = [
    ["CU-01 Autenticarse", "SS-01", ("Implementado, sin segundo factor", OK)],
    ["CU-02 Verificar segundo factor", "SS-01", ("Descartado", OFF)],
    ["CU-03 Gestionar pacientes", "SS-02", ("Implementado", OK)],
    ["CU-04 Gestionar ejercicios", "SS-02", ("Implementado", OK)],
    ["CU-05 Componer cápsula", "SS-02", ("Implementado", OK)],
    ["CU-06 Asignar cápsula", "SS-02", ("Implementado", OK)],
    ["CU-07 Ejecutar cápsula autoguiada", "SS-04", ("En proceso", WIP)],
    ["CU-08 Evaluar ejercicio por cámara", "SS-03", ("Implementado", OK)],
    ["CU-09 Registrar sesión", "SS-05", ("Implementado", OK)],
    ["CU-10 Consultar evolución", "SS-05", ("Implementado (sprint 6, sin subir)", OK)],
    ["CU-11 Exportar reporte de progreso", "SS-05", ("Implementado (sprint 6, sin subir)", OK)],
    ["CU-12 Registrar observaciones y plan", "SS-05", ("Implementado", OK)],
    ["CU-13 Gestionar cuentas", "SS-01", ("Implementado (sprint 6, sin subir)", OK)],
]


def alcance(prs):
    s = nueva(prs, "Alcance: 11 de 13 casos de uso implementados, uno en proceso y uno descartado")
    add_table(s, LEFT, 1.5, [3.55, 0.95, 3.9], [["Caso de uso", "Subsist.", "Estado"]] + _CU,
              size=13.5, min_h=0.34)
    add_text(s, 9.55, 1.55, 3.2, 1.6, [
        {"t": "**11** implementados", "size": 22, "space": 4},
        {"t": "**1** en proceso: ejecutar la cápsula autoguiada", "size": 15, "space": 4},
        {"t": "**1** descartado: el segundo factor", "size": 15},
    ])
    add_text(s, 9.55, 3.35, 3.2, 3.2, [
        {"t": "«Implementado» significa que hay código y pruebas automáticas.", "space": 8},
        {"t": "Ninguno cuenta aún con validación de usuarios reales: es la historia HU-34.", "space": 8},
        {"t": "Los tres marcados «sin subir» son del sprint 6, que todavía no está en el remoto."},
    ], size=13.5, color=GRAY)
    return s


def pend(prs):
    s = nueva(prs, "Lo pendiente y los límites que imponen las herramientas")
    heading(s, LEFT, 1.5, 7.5, "Queda fuera o pendiente")
    add_table(s, LEFT, 1.9, [2.35, 5.25], [
        ["Elemento", "Situación"],
        ["Segundo factor (HU-36)", "Descartado. El riesgo se acepta y lo compensan scrypt, límites de intentos, sesión de 8 horas, auditoría y políticas de fila"],
        ["Uso desde el domicilio", "El código está listo (Caddy, HTTPS); faltan el dominio y el servidor"],
        ["Medición en domicilios", "El caudal se midió con una conexión emulada; faltan dos o tres domicilios reales"],
        ["Alertas (HU-33)", "El script existe; falta validarlas con repeticiones mal hechas de adultos mayores"],
        ["Pruebas con personas mayores y el kinesiólogo (HU-34)", "Protocolo y consentimiento en borrador listos; no se han ejecutado"],
        ["Datos clínicos", "Matriz de ejercicios no aptos vacía; tiempos y frases por validar; umbral de abandono provisional en 7 días"],
    ], size=13, bold_first=True)
    heading(s, 8.4, 1.5, 4.3, "Límites que imponen las herramientas")
    add_text(s, 8.4, 1.95, 4.33, 4.6, [
        {"t": "**La cámara exige contexto seguro.** El navegador solo habilita la cámara en localhost o con HTTPS; desde otro equipo o desde casa hace falta un certificado.", "space": 10},
        {"t": "**Un proceso con hilos.** Las sesiones de cámara viven en memoria; un segundo servidor exigiría externalizarlas.", "space": 10},
        {"t": "**Despliegue cliente/servidor.** El alojamiento, institucional o de la Universidad, está por definir con el cliente."},
    ], size=14.5)
    return s


def bpmn(prs):
    s = nueva(prs, "Proceso de negocio revisado: cuatro carriles, uno por actor")
    x, y, w, h = add_fig(s, "bpmn", LEFT, 1.45, 12.1, 4.45)
    caption(s, LEFT, y + h + 0.06, 12.1, "Proceso de Kinemira tal como quedó implementado (sección 4.4 del informe). Usa los símbolos básicos de BPMN.")
    add_text(s, LEFT, y + h + 0.42, 12.1, 0.5, [
        "**Cambió desde la parte 1:** ingreso con código personal, biblioteca de Otago, asignación sin solapes, "
        "ciclo por serie (con o sin cámara), sesión guardada solo si hubo actividad y ajuste del plan por copia."
    ], size=14)
    return s


def proto(prs, titulo="Prototipo: las pantallas siguen los mockups, con dos decisiones de la población usuaria",
          inferior=None):
    s = nueva(prs, titulo)
    h = 3.9
    xs = LEFT
    cap = {"pm_ejercicio": "Persona mayor: ejercicio en curso", "pm_resumen": "Persona mayor: resumen al terminar"}
    for n in ("pm_ejercicio", "pm_resumen"):
        px, py, pw, ph = add_fig(s, n, xs, 1.55, 99, h)
        caption(s, px, py + ph + 0.05, pw, cap[n], size=11)
        xs += pw + 0.2
    px, py, pw, ph = add_fig(s, "k_evolucion", xs + 0.25, 1.55, RIGHT - xs - 0.25, h)
    caption(s, px, py + ph + 0.05, pw, "Kinesiólogo: evolución de un paciente de ejemplo", size=11)
    add_text(s, LEFT, 6.05, 12.1, 0.8, inferior or [
        "**Persona mayor:** texto de 24 px, objetivos táctiles de 72 px y no más de dos acciones a la vez.  "
        "**Kinesiólogo:** llega a cada paciente desde su ficha.  Capturas de la versión del sprint 6."
    ], size=14)
    return s


def proto_alcance(prs):
    return proto(
        prs, "Lo construido: 11 de 13 casos de uso implementados",
        ["**11** implementados · **1** en proceso (ejecutar la cápsula autoguiada) · **1** descartado (segundo factor).  "
         "«Implementado» = código y pruebas automáticas; aún sin validación con personas mayores reales."])


def proto_pm(prs):
    s = nueva(prs, "La persona mayor ve poco texto, botones grandes y dos acciones como máximo")
    textos = [("pm_inicio", "Inicio: la cápsula del día"),
              ("pm_ejercicio", "Ejercicio en curso, con guía por voz y por texto"),
              ("pm_resumen", "Resumen al terminar el recorrido")]
    x = LEFT
    for n, t in textos:
        px, py, pw, ph = add_fig(s, n, x, 1.5, 99, 4.3)
        caption(s, px, py + ph + 0.06, pw, t, size=12)
        x += pw + 0.25
    add_text(s, LEFT, 6.4, 12.1, 0.4, [
        "Texto de 24 px, objetivos táctiles de 72 px y no más de dos acciones a la vez (RNF-06, RNF-09). Capturas del sprint 6."
    ], size=13.5, color=GRAY)
    return s


def proto_k(prs):
    s = nueva(prs, "El kinesiólogo llega a cada paciente desde su ficha")
    items = [("k_evolucion", "Evolución del paciente: plan actual, adherencia e historial"),
             ("k_capsula", "Composición de una cápsula de ejercicios")]
    x, h = LEFT, 4.3
    for n, t in items:
        px, py, pw, ph = add_fig(s, n, x, 1.55, 99, h)
        caption(s, px, py + ph + 0.06, pw, t, size=12)
        x += pw + 0.35
    add_text(s, LEFT, 6.3, 12.1, 0.5, [
        "Datos de ejemplo. Desde la ficha se ajusta el plan, se deja una observación y se descarga el reporte en PDF."
    ], size=14, color=GRAY)
    return s


# ============================================================================ interacciones


def inter_crit(prs):
    s = nueva(prs, "Diagramas de interacción: uno por caso de uso y uno colaborativo por subsistema")
    heading(s, LEFT, 1.5, 6.3, "Lo que se hizo")
    add_table(s, LEFT, 1.9, [2.35, 3.95], [
        ["Qué", "Cantidad"],
        ["Diagramas de secuencia", "13, para los 12 casos de uso vigentes (CU-01 tiene dos)"],
        ["Mensajes", "157, con los nombres reales de rutas, eventos y funciones"],
        ["Rutas alternativas", "53: errores, rechazos de seguridad y opciones"],
        ["Diagramas de comunicación", "5, uno por subsistema"],
        ["Vínculos", "32, derivados de las mismas secuencias"],
    ], size=14, bold_first=True)
    heading(s, 7.2, 1.5, 5.5, "Cómo se leen")
    add_table(s, 7.2, 1.9, [0.95, 4.58], [
        ["Marco", "Significado"],
        ["BREAK", "Ruta que interrumpe el flujo: un error o un rechazo"],
        ["OPT", "Opción que puede o no ocurrir"],
        ["ALT", "Ramas que se excluyen entre sí"],
        ["LOOP", "Repetición"],
        ["REF", "Remite a otra interacción que el caso de uso incluye"],
    ], size=14, bold_first=True)
    add_text(s, LEFT, 5.45, 12.1, 1.3, [
        {"t": "**Participantes:** las capas reales del sistema: actor, navegador, rutas Flask, servicios, repositorio con base de datos, canal Socket.IO y motor de visión.", "space": 6},
        {"t": "**Criterio:** el flujo principal va sin marco y se dibuja cada rechazo que el código implementa, no solo los que nombra el documento de requisitos."},
    ], size=15)
    return s


def _sec(prs, fig, titulo, resumen, filas, fuente, fig_h=5.25):
    s = nueva(prs, titulo)
    x, y, w, h = add_fig(s, fig, LEFT, 1.5, 5.0, fig_h)
    tx = x + w + 0.4
    tw = RIGHT - tx
    add_text(s, tx, 1.5, tw, 1.0, [resumen], size=15)
    hh = add_table(s, tx, 2.65, [tw * 0.45, tw * 0.55], [["Cuando…", "Qué ocurre"]] + filas, size=14)
    add_text(s, tx, 2.65 + hh + 0.15, tw, 0.4, [fuente], size=12, color=GRAY)
    return s


def sec08(prs):
    return _sec(
        prs, "sec08", "Ejemplo: evaluar un ejercicio por cámara (CU-08)",
        "El navegador envía los cuadros por el canal en tiempo real y el motor devuelve conteo, esqueleto y alertas. "
        "17 mensajes, 7 en rutas alternativas.",
        [["Sin cámara o permiso denegado", "Aviso y permite elegir otra cámara"],
         ["Sin sesión iniciada o token inválido", "Conexión rechazada"],
         ["Cuadro inválido, sobre el tope o cola llena", "Se descarta ese cuadro"],
         ["El motor falla con un cuadro", "La sesión sigue"],
         ["No hay persona en cuadro", "Pausa, con gracia de 15 cuadros"],
         ["Hay varias personas", "Elige a la más cercana"],
         ["Postura inicial inválida", "No cuenta las repeticiones"]],
        "Fuente en el código: app/socket_events.py")


def sec07(prs):
    return _sec(
        prs, "sec07", "Ejemplo: ejecutar la cápsula autoguiada (CU-07)",
        "La persona mayor recorre su cápsula de hoy: el servidor decide el ejercicio de cada serie con un token firmado "
        "y, al final, muestra el resumen. 18 mensajes, 4 en rutas alternativas.",
        [["No tiene cápsula vigente", "Aviso: hoy no tienes ejercicios"],
         ["No tiene cámara", "La serie se registra por tiempo o declarada"],
         ["Detiene la sesión", "Lo hecho queda guardado"]],
        "Fuente en el código: app/blueprints/mi.py")


_CHECKS = [
    ["Secuencias, mensajes y rutas alternativas", "13 · 157 · 53"],
    ["Vínculos en los cinco diagramas de comunicación", "32, que reúnen los 157 mensajes"],
    ["Vínculos que existen solo en una ruta alternativa", "0"],
    ["Rutas HTTP citadas en los mensajes", "20 citadas; 0 no existen en el código"],
]


def colab_coher(prs):
    s = nueva(prs, "Los diagramas colaborativos se derivan de las secuencias y se verifican con un script")
    x, y, w, h = add_fig(s, "ss03", LEFT, 1.55, 5.7, 3.0)
    caption(s, LEFT, y + h + 0.06, 5.7, "SS-03 · Evaluación por visión (figura 17 del informe)")
    add_text(s, LEFT, 4.95, 5.7, 1.7, [
        {"t": "**Qué no verifica el script:** que el texto de cada mensaje describa fielmente la función. "
              "Eso se revisó leyendo el código de cada ruta y evento.", "space": 6},
    ], size=13.5, color=GRAY)
    add_text(s, 6.6, 1.5, 6.13, 1.2, [
        "Un diagrama de comunicación muestra los mismos mensajes sin el orden en el tiempo. No se dibujaron aparte: "
        "un script los deriva de las 13 secuencias, así que un vínculo existe si y solo si algún mensaje lo recorre."
    ], size=14)
    hh = add_table(s, 6.6, 2.85, [3.4, 2.73], [["Comprobación", "Resultado"]] + _CHECKS, size=12.5)
    add_text(s, 6.6, 2.85 + hh + 0.2, 6.13, 1.3, [
        "**Relaciones entre interacciones:** CU-07 incluye a CU-08; CU-08 incluye a CU-09; CU-10 puede pedir CU-11; CU-12 termina en CU-05."
    ], size=13.5)
    return s


def colab(prs):
    s = nueva(prs, "Diagramas colaborativos: los mismos mensajes, vistos como quién habla con quién")
    x1, y1, w1, h1 = add_fig(s, "ss03", LEFT, 1.6, 5.95, 3.1)
    x2, y2, w2, h2 = add_fig(s, "ss05", 6.8, 1.6, 5.93, 3.1)
    caption(s, x1, y1 + h1 + 0.06, w1, "SS-03 · Evaluación por visión")
    caption(s, x2, y2 + h2 + 0.06, w2, "SS-05 · Seguimiento y reportes")
    add_text(s, LEFT, 5.0, 5.95, 1.7, [
        "No pasa por las rutas Flask: el navegador habla directo con el canal Socket.IO y este con el motor, que corre en el mismo proceso. "
        "Mientras evalúa, el servidor no escribe en la base."
    ], size=13.5)
    add_text(s, 6.8, 5.0, 5.93, 1.7, [
        "Tiene dos entradas: el canal en tiempo real, que guarda lo realizado (CU-09), y las rutas del kinesiólogo, que lo leen (CU-10, CU-11) o lo anotan (CU-12)."
    ], size=13.5)
    return s


def coher(prs):
    s = nueva(prs, "La coherencia entre los diagramas se comprueba con un script")
    add_text(s, LEFT, 1.5, 12.1, 0.8, [
        "Los diagramas de comunicación no se dibujaron aparte: un script los deriva de las mismas 13 secuencias. "
        "Un vínculo existe si y solo si al menos un mensaje de una secuencia del subsistema lo recorre; así, las rutas alternativas quedan dentro por construcción."
    ], size=14.5)
    heading(s, LEFT, 2.55, 6.5, "Qué se verificó")
    add_table(s, LEFT, 2.95, [3.7, 2.9], [["Comprobación", "Resultado"]] + _CHECKS, size=14)
    heading(s, 7.6, 2.55, 5.1, "Relaciones entre interacciones")
    add_table(s, 7.6, 2.95, [1.45, 3.68], [
        ["Desde → hacia", "Relación"],
        ["CU-07 → CU-08", "Cada serie medida con cámara incluye la evaluación"],
        ["CU-08 → CU-09", "Al detener la serie se registra el resultado"],
        ["CU-10 → CU-11", "El kinesiólogo puede pedir el reporte"],
        ["CU-12 → CU-05", "Ajustar el plan termina editando la copia"],
    ], size=13.5, bold_first=True)
    add_text(s, LEFT, 5.75, 12.1, 0.9, [
        "**Qué no verifica:** que el texto de cada mensaje describa fielmente la función. Eso se revisó leyendo el código de cada ruta y evento."
    ], size=14, color=GRAY)
    return s


def inter5(prs):
    s = nueva(prs, "Cada caso de uso tiene su diagrama de secuencia, y los diagramas no se contradicen")
    x, y, w, h = add_fig(s, "sec08", LEFT, 1.5, 4.0, 5.2)
    tx = x + w + 0.5
    tw = RIGHT - tx
    add_text(s, tx, 1.5, tw, 1.0, [
        "Evaluar un ejercicio por cámara (CU-08): el navegador envía los cuadros y el motor devuelve conteo, esqueleto y alertas."
    ], size=15)
    add_table(s, tx, 2.6, [tw * 0.62, tw * 0.38], [
        ["En el informe", "Cantidad"],
        ["Diagramas de secuencia", "13"],
        ["Mensajes", "157"],
        ["Rutas alternativas", "53"],
        ["Diagramas de comunicación", "5 (32 vínculos)"],
    ], size=14, bold_first=True)
    add_text(s, tx, 4.7, tw, 2.0, [
        {"t": "Si no hay persona en cuadro, la sesión se pausa; si hay varias, elige a la más cercana.", "bullet": True},
        {"t": "Los diagramas de comunicación se derivan de las secuencias con un script, que también comprueba que las 20 rutas HTTP citadas existen en el código.", "bullet": True},
    ], size=14, color=GRAY, space_after=6)
    return s


# ============================================================================ datos


def datos(prs):
    s = nueva(prs, "Modelo de datos: PostgreSQL con Supabase, 16 tablas y 30 políticas de seguridad por fila")
    x, y, w, h = add_fig(s, "er_prescripcion", LEFT, 1.55, 7.3, 4.8)
    caption(s, LEFT, y + h + 0.06, 7.3, "Vista 2 de 4: biblioteca, cápsulas y asignaciones (figura 21 del informe).")
    hh = add_table(s, 8.2, 1.55, [3.2, 1.33], [
        ["Esquema real", "Cantidad"],
        ["Tablas", "16"], ["Columnas", "157"], ["Claves foráneas", "34"],
        ["Restricciones declaradas aparte", "21"], ["Índices", "23"], ["Funciones", "18"],
        ["Políticas de seguridad por fila", "30"], ["Migraciones versionadas", "20"],
    ], size=12.5)
    add_text(s, 8.2, 1.55 + hh + 0.2, 4.53, 1.6, [
        "Todas las tablas tienen seguridad por fila. La base se crea y se cambia solo con migraciones SQL que el CI aplica contra un Postgres real."
    ], size=13, color=GRAY)
    return s


def seguridad(prs):
    s = nueva(prs, "La base también se defiende: las reglas viven en Postgres")
    heading(s, LEFT, 1.5, 4.5, "Seguridad por fila")
    add_text(s, LEFT, 1.95, 4.5, 4.7, [
        {"t": "Activada en las 16 tablas, con 30 políticas.", "bullet": True},
        {"t": "Cada petición consulta con un token de 2 minutos, firmado por el servidor, con la identidad de quien la hace: usuario, rol y paciente.", "bullet": True},
        {"t": "Un kinesiólogo solo alcanza a sus pacientes; la persona mayor, solo a lo suyo; ninguna identidad de usuario puede leer la contraseña.", "bullet": True},
        {"t": "La clave de servicio, que omite las políticas, queda para el ingreso, la auditoría y lo que el servidor guarda tras verificar un token firmado.", "bullet": True},
    ], size=14.5, space_after=8)
    heading(s, 5.4, 1.5, 7.3, "Decisiones de modelado")
    add_table(s, 5.4, 1.9, [2.9, 4.43], [
        ["Decisión", "Por qué"],
        ["Baja lógica de pacientes", "Conserva el historial clínico"],
        ["Restricción de exclusión sobre las fechas de cada asignación", "La base impide el solapamiento aunque dos peticiones lleguen a la vez"],
        ["Funciones SQL para lo que toca varias tablas", "Una sola transacción: queda todo o no queda nada"],
        ["Ajustar el plan es copiar la cápsula", "Editar en el lugar rompería la trazabilidad de qué hizo la persona bajo qué plan"],
        ["Solo la huella del código de acceso", "Un volcado de la base no permite calcular los códigos"],
        ["Auditoría de solo agregar", "Un registro de accesos que se pudiera editar no sirve"],
    ], size=13.5, bold_first=True)
    return s


def dif_modelo(prs):
    s = nueva(prs, "Del modelo objetivo de septiembre al esquema real")
    add_text(s, LEFT, 1.5, 12.1, 0.4, [
        "El modelo objetivo del 9 de septiembre tenía 17 tablas; el esquema real tiene 16 y lo sigue en lo esencial, pero decidió distinto en estos puntos."
    ], size=15)
    add_table(s, LEFT, 2.25, [3.0, 3.35, 5.75], [
        ["Modelo objetivo", "Esquema real", "Motivo"],
        ["Bitacora", "Auditoria", "Registra accesos y acciones con resultado; es de solo agregar"],
        ["Reportes (guarda cada reporte)", "No existe: el PDF se genera al pedirlo", "Es un dato de salud derivado; no guardarlo evita una copia que se desfase. La descarga queda en la auditoría"],
        ["PacienteLimitacion (varias por paciente)", "Una limitación por paciente", "Basta para el catálogo actual; falta confirmar con el cliente si un paciente puede tener varias"],
        ["EjercicioLimitacion", "EjercicioIncompatibilidades", "La relación es de exclusión (no apto), no de pertenencia"],
        ["Retroalimentaciones", "No existe", "La guía, la corrección y el refuerzo se calculan con servicios y frases configurables; no se guardan"],
        ["Campos del segundo factor en Usuarios", "No existen", "Se descartó el segundo factor"],
    ], size=14.5, bold_first=True)
    return s


# ============================================================================ implementación


def sprints(prs):
    s = nueva(prs, "Seis sprints: tres unidos, dos en un pull request abierto y uno sin subir")
    add_table(s, LEFT, 1.55, [0.85, 8.4, 2.85], [
        ["Sprint", "Qué entregó", "Estado"],
        ["S1", "Seguridad del servidor y de la base, separación en capas, rediseño de la interfaz, auditoría de accesos; la cámara evalúa el ejercicio de la rutina y el resultado se guarda", "PR #1, unido"],
        ["S2", "Renombre a Kinemira, modelo de datos, limitaciones, biblioteca de Otago, historial, cápsulas y asignaciones", "PR #2, unido"],
        ["S3", "Acceso con código para la persona mayor, recorrido autoguiado y supervisado, accesibilidad verificable", "PR #3, unido"],
        ["S4", "Contraseñas derivadas, canal de cámara protegido, control de acceso por fila, guía por voz, corrección, refuerzo y resumen", "PR #4, abierto"],
        ["S5", "Conexión adaptable, evolución y observaciones, advertencia de ejercicio no apto, publicación con certificado, validación de alertas", "PR #4, abierto"],
        ["S6", "Adherencia, reporte en PDF, cuentas; manuales y protocolo de pruebas", "Rama sprint6, sin subir"],
    ], size=14.5, bold_first=True)
    add_text(s, LEFT, 6.25, 12.1, 0.6, [
        "Cada historia se cerró con su código, sus pruebas y, si tocaba la base, su migración. El CI corre en cada subida."
    ], size=14, color=GRAY)
    return s


def refinado(prs):
    s = nueva(prs, "El refinamiento no fue solo agregar: siete decisiones cambiaron al avanzar")
    add_table(s, LEFT, 1.5, [3.5, 3.85, 4.75], [
        ["Antes", "Ahora", "Por qué"],
        ["Rutinas vacías por paciente", "Cápsulas, la unidad que pidió el cliente", "Las rutinas siguen enlazadas para no perder lo evaluado antes"],
        ["Seguridad solo en las rutas", "También en la base, con políticas por rol", "Son datos de salud; hubo que revisar cada uso de la clave de servicio"],
        ["Contraseña para todos", "Código personal para la persona mayor", "No debe recordar una clave; se guarda solo su huella"],
        ["Advertir al componer la cápsula", "Advertir al asignarla", "Una cápsula no tiene limitación hasta que se asigna"],
        ["Contraseñas en texto", "Contraseñas derivadas", "La base ahora rechaza guardar texto plano"],
        ["Segundo factor", "Descartado; riesgo aceptado", "Decisión del equipo del 22 de octubre, por confirmar con el cliente"],
        ["Un transporte de cámara fijo", "Adaptado a la conexión medida", "Primero se midió el caudal (HT-27) y después se adaptó la calidad"],
    ], size=14.5, bold_first=True)
    return s


_SPR = [
    ["Sprint", "Foco", "Estado"],
    ["S1", "Seguridad y capas", "PR #1, unido"],
    ["S2", "Cápsulas y biblioteca de Otago", "PR #2, unido"],
    ["S3", "Persona mayor: acceso y recorrido", "PR #3, unido"],
    ["S4", "Voz, corrección y acceso por fila", "PR #4, abierto"],
    ["S5", "Conexión adaptable y evolución", "PR #4, abierto"],
    ["S6", "Adherencia y reporte en PDF", "Sin subir"],
]


def impl(prs):
    s = nueva(prs, "Implementación por sprints y lo que se corrigió al avanzar")
    heading(s, LEFT, 1.5, 6.5, "Del sprint 1 al 6")
    add_table(s, LEFT, 1.9, [0.8, 3.7, 1.9], _SPR, size=14, bold_first=True)
    heading(s, 7.7, 1.5, 5.0, "Lo que se corrigió")
    add_text(s, 7.7, 1.95, 5.03, 4.6, [
        {"t": "De rutinas vacías a **cápsulas**, la unidad que pidió el cliente.", "bullet": True},
        {"t": "De seguridad solo en las rutas a **seguridad también en la base**.", "bullet": True},
        {"t": "De una clave a un **código personal** para la persona mayor.", "bullet": True},
        {"t": "De advertir al componer a **advertir al asignar** un ejercicio no apto.", "bullet": True},
        {"t": "Del segundo factor al **riesgo aceptado**.", "bullet": True},
        {"t": "De un transporte de cámara fijo a uno **adaptable** a la conexión.", "bullet": True},
    ], size=15, space_after=9)
    return s


_HITOS = [["23 de noviembre", "30 de noviembre", "7 de diciembre", "14 de diciembre"],
          ["Pruebas y presentación del producto al cliente", "Entrega técnica y carta de aprobación",
           "Informe final", "Feria de proyecto"]]


def impl_pend(prs):
    s = nueva(prs, "Cómo llegamos hasta aquí y qué falta")
    heading(s, LEFT, 1.5, 6.5, "Seis sprints")
    add_table(s, LEFT, 1.9, [0.8, 3.7, 1.9], _SPR, size=14, bold_first=True)
    heading(s, 7.7, 1.5, 5.0, "Lo que falta")
    add_text(s, 7.7, 1.95, 5.03, 3.0, [
        {"t": "Validar con **personas mayores** y con el **kinesiólogo** (HU-34).", "bullet": True},
        {"t": "Medir la conexión en **domicilios reales**.", "bullet": True},
        {"t": "**Dominio y servidor** para publicar; el cliente aún no decide.", "bullet": True},
        {"t": "Que el cliente defina lo clínico: vigencia del código, umbral de abandono, varias limitaciones.", "bullet": True},
        {"t": "Subir el sprint 6 y unir el PR #4.", "bullet": True},
    ], size=14.5, space_after=7)
    _hitos(s, 5.35)
    return s


def _hitos(s, y):
    heading(s, LEFT, y - 0.4, 6, "Hitos que quedan del ramo")
    add_table(s, LEFT, y, [3.025] * 4, [
        [(t, {"bold": True, "color": NAVY}) for t in _HITOS[0]],
        _HITOS[1],
    ], size=14, header=False, zebra=False)


def proximos(prs):
    s = nueva(prs, "Qué sigue: pendientes con el cliente, en terreno y del equipo")
    cols = [
        ("Con el cliente", [
            "Avisar que el segundo factor se descartó y reflejarlo en el documento de requisitos",
            "Decidir dominio y servidor, o el alojamiento en la Universidad",
            "Confirmar si un paciente puede tener varias limitaciones, la vigencia del código y el umbral de abandono",
            "Firma de la carta de aprobación"]),
        ("En terreno", [
            "Agendar las pruebas y firmar los consentimientos",
            "Probar con personas mayores y con el kinesiólogo (HU-34)",
            "Validar las alertas con repeticiones mal hechas (HU-33)",
            "Medir el caudal en dos o tres domicilios"]),
        ("Del equipo", [
            "Subir el sprint 6 y abrir su PR con la corrida del CI",
            "Unir el PR #4 (sprints 4 y 5)",
            "Volver a tomar las capturas cuando la interfaz en Vue 3 se suba"]),
    ]
    x = LEFT
    for titulo, items in cols:
        heading(s, x, 1.5, 3.8, titulo, size=16)
        add_text(s, x, 1.95, 3.8, 3.3, [{"t": t, "bullet": True} for t in items], size=14.5, space_after=7)
        x += 4.15
    _hitos(s, 5.55)
    return s
