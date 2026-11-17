"""Genera las cuatro presentaciones (5, 10, 15 y 20 min) del Informe de Avance 2 · Parte 2 de Kinemira.

Uso:   python3 preparar.py   (una vez; saca las figuras del PDF y arma la plantilla)
       python3 generar.py    (escribe los .pptx en la carpeta superior)

Quién habla cada diapositiva está en DECKS: "J" = Juan, "A" = Andrea. Para intercambiar,
cambiar la letra. El tiempo que aparece en las notas se calcula con la cantidad de palabras
del guion a VELOCIDAD palabras por minuto.
"""
import re
import sys
from pathlib import Path

from pptx import Presentation

import slides as S
from notas import N

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI.parent
VELOCIDAD = 140          # palabras por minuto al exponer
TRANSICION = 2           # segundos por cambio de diapositiva
NOMBRE = {"J": "Juan", "A": "Andrea"}

# (id de diapositiva, quién habla, nivel de guion)
DECKS = {
    5: [
        ("portada", "J", "S"), ("herr", "J", "M"), ("datos", "J", "M"),
        ("proto_alcance", "A", "S"), ("inter5", "A", "S"), ("impl_pend", "A", "S"), ("cierre", "A", "S"),
    ],
    10: [
        ("portada", "J", "S"), ("herr", "J", "S"), ("github", "J", "S"),
        ("alcance", "A", "M"), ("bpmn", "A", "M"), ("proto", "A", "M"),
        ("inter_crit", "J", "S"), ("sec08", "J", "S"), ("colab_coher", "J", "M"), ("datos", "J", "S"),
        ("impl", "A", "M"), ("proximos", "A", "S"), ("cierre", "A", "S"),
    ],
    15: [
        ("portada", "J", "M"), ("herr", "J", "M"), ("criterios", "J", "M"), ("github", "J", "S"),
        ("alcance", "A", "M"), ("pend", "A", "M"), ("bpmn", "A", "M"), ("proto", "A", "M"),
        ("inter_crit", "J", "S"), ("sec08", "J", "M"), ("colab_coher", "J", "M"),
        ("datos", "J", "M"), ("seguridad", "J", "M"),
        ("sprints", "A", "S"), ("refinado", "A", "M"), ("dec_sup", "A", "M"), ("proximos", "A", "S"),
        ("cierre", "A", "S"),
    ],
    20: [
        ("portada", "J", "M"), ("mirada", "J", "M"),
        ("herr", "J", "M"), ("criterios", "J", "M"), ("github", "J", "M"),
        ("alcance", "A", "M"), ("pend", "A", "M"), ("bpmn", "A", "M"), ("proto_pm", "A", "M"), ("proto_k", "A", "M"),
        ("inter_crit", "J", "M"), ("sec07", "J", "M"), ("sec08", "J", "M"),
        ("colab", "A", "M"), ("coher", "A", "M"),
        ("datos", "J", "M"), ("seguridad", "J", "M"), ("dif_modelo", "J", "M"),
        ("sprints", "A", "M"), ("refinado", "A", "M"), ("decisiones", "A", "M"), ("supuestos", "A", "M"),
        ("proximos", "A", "S"), ("cierre", "A", "S"),
    ],
}

CONSTRUCTORES = {
    "portada": S.portada, "cierre": S.cierre, "mirada": S.mirada, "herr": S.herr, "criterios": S.criterios,
    "github": S.github, "alcance": S.alcance, "pend": S.pend, "bpmn": S.bpmn, "proto": S.proto,
    "proto_alcance": S.proto_alcance, "proto_pm": S.proto_pm, "proto_k": S.proto_k,
    "inter_crit": S.inter_crit, "sec08": S.sec08, "sec07": S.sec07, "colab_coher": S.colab_coher,
    "colab": S.colab, "coher": S.coher, "inter5": S.inter5, "datos": S.datos, "seguridad": S.seguridad,
    "dif_modelo": S.dif_modelo, "sprints": S.sprints, "refinado": S.refinado, "impl": S.impl,
    "impl_pend": S.impl_pend, "proximos": S.proximos, "dec_sup": None, "decisiones": None, "supuestos": None,
}


# --- diapositivas de decisiones y supuestos (tablas) -------------------------------------------------
def _decisiones(prs):
    s = S.nueva(prs, "Decisiones de diseño: cada una con su costo")
    S.add_table(s, S.LEFT, 1.5, [3.7, 4.0, 4.4], [
        ["Decisión", "Por qué", "Qué cuesta"],
        ["La cámara la captura el navegador", "El contenedor no necesita acceso a hardware", "Exige HTTPS fuera de localhost y consume subida de la casa"],
        ["Capas con reglas puras en el medio", "Las reglas se prueban sin servidor ni base", "Más archivos pequeños"],
        ["Seguridad en la base y no solo en las rutas", "Son datos de salud: si una ruta olvidara un permiso, la base lo negaría", "Un secreto más y políticas que probar contra Postgres real"],
        ["Pantalla de la persona mayor aparte", "Otra persona con otras necesidades", "Dos layouts que mantener"],
        ["Cápsulas privadas; ajustar el plan es copiar", "Conserva qué hizo la persona bajo qué plan", "Cápsulas duplicadas en el historial"],
        ["Lo clínico lo define el cliente", "El equipo no es el clínico; las advertencias informan y no bloquean", "Datos clínicos que nacen vacíos o por validar"],
        ["Sin segundo factor de autenticación", "Decisión del equipo (22 de octubre), por confirmar con el cliente", "Riesgo aceptado, compensado con otros controles"],
        ["Un solo proceso con hilos", "Las sesiones de cámara y los topes viven en memoria", "Un servidor por despliegue"],
    ], size=14, bold_first=True)
    return s


def _supuestos(prs):
    s = S.nueva(prs, "Supuestos: qué pasa si fallan y cómo se validan")
    S.add_table(s, S.LEFT, 1.5, [4.4, 3.4, 4.3], [
        ["Supuesto", "Si es falso", "Cómo se valida"],
        ["La persona mayor tiene computador o teléfono con cámara y navegador moderno", "No se puede usar el modo autoguiado; queda el supervisado", "Prueba con personas mayores (HU-34), todavía no hecha"],
        ["La conexión residencial alcanza para unos 20 cuadros por segundo", "El motor puede perder repeticiones", "El sistema adapta calidad y tamaño (HU-28); falta medirlo en domicilios"],
        ["Una persona mayor recuerda un código de 10 caracteres o usa su enlace personal", "No entra", "Pauta de HU-34; el kinesiólogo puede regenerar el código"],
        ["El código caduca a los 180 días y hay uno activo por paciente", "El kinesiólogo debe renovarlo", "Falta confirmar la vigencia con el cliente"],
        ["Un kinesiólogo solo ve a sus pacientes y sus cápsulas; el administrador no ve datos clínicos", "El kinesiólogo no podría cubrir a un colega", "Acta de requisitos firmada"],
        ["Siete días sin actividad marcan un posible abandono", "Falsos positivos o negativos", "Es configurable; el cliente define el valor final"],
        ["Las frases de la guía y los tiempos de cada ejercicio son razonables", "La guía diría algo clínicamente inadecuado", "Marcados PENDIENTE_VALIDAR hasta que el kinesiólogo los revise"],
    ], size=13.5)
    return s


def _dec_sup(prs):
    s = S.nueva(prs, "Decisiones de diseño y supuestos")
    S.heading(s, S.LEFT, 1.5, 6.0, "Decisiones y lo que cuestan")
    S.add_table(s, S.LEFT, 1.9, [2.9, 3.1], [
        ["Decisión", "Qué cuesta"],
        ["La cámara la captura el navegador", "Exige HTTPS fuera de localhost y consume subida de la casa"],
        ["Capas con reglas puras", "Más archivos pequeños"],
        ["Seguridad también en la base", "Un secreto más y políticas que probar en Postgres real"],
        ["Ajustar el plan es copiar la cápsula", "Cápsulas duplicadas en el historial"],
        ["Lo clínico lo define el cliente", "Datos que nacen vacíos o por validar"],
    ], size=12.5, bold_first=True)
    S.heading(s, 6.9, 1.5, 5.8, "Supuestos y cómo se validan")
    S.add_table(s, 6.9, 1.9, [3.0, 2.83], [
        ["Supuesto", "Cómo se valida"],
        ["La persona mayor tiene un dispositivo con cámara", "Prueba con personas mayores (HU-34), aún no hecha"],
        ["La conexión alcanza para unos 20 cuadros por segundo", "El sistema se adapta (HU-28); falta medir en domicilios"],
        ["Siete días sin actividad marcan un posible abandono", "Configurable; el cliente define el valor"],
        ["Las frases y los tiempos de la guía son razonables", "Marcados por validar hasta que el kinesiólogo los revise"],
    ], size=12.5)
    return s


CONSTRUCTORES["decisiones"] = _decisiones
CONSTRUCTORES["supuestos"] = _supuestos
CONSTRUCTORES["dec_sup"] = _dec_sup


def palabras(t):
    return len(re.findall(r"\S+", t))


def mmss(seg):
    seg = int(round(seg))
    return f"{seg // 60}:{seg % 60:02d}"


def armar(minutos, lista):
    prs = Presentation(str(AQUI / "plantilla_uta.pptx"))
    reparto = {"J": 0.0, "A": 0.0}
    filas = []
    total = 0.0
    for i, (sid, quien, nivel) in enumerate(lista):
        texto = N[sid][nivel]
        seg = palabras(texto) / VELOCIDAD * 60 + TRANSICION
        if i + 1 < len(lista) and lista[i + 1][1] != quien:
            texto += f"\n\n→ Pasa la palabra a {NOMBRE[lista[i + 1][1]].upper()}."
        sl = CONSTRUCTORES[sid](prs)
        sl.notes_slide.notes_text_frame.text = f"{NOMBRE[quien].upper()}  ·  ≈ {mmss(seg)}\n\n{texto}"
        reparto[quien] += seg
        total += seg
        filas.append((i + 1, sid, NOMBRE[quien], nivel, mmss(seg)))
    cp = prs.core_properties
    cp.title = f"Kinemira · Informe de Avance 2, Parte 2 · versión de {minutos} minutos"
    cp.author = "Juan Meneses · Andrea Navia"
    cp.subject = "Proyecto IV · Universidad de Tarapacá"
    cp.keywords = ""
    cp.comments = ""
    destino = SALIDA / f"Kinemira_Avance2_Parte2_{minutos:02d}min.pptx"
    prs.save(str(destino))
    return destino, filas, total, reparto


if __name__ == "__main__":
    solo = [int(a) for a in sys.argv[1:]] or list(DECKS)
    for m in solo:
        destino, filas, total, rep = armar(m, DECKS[m])
        print(f"\n== {m} min → {destino.name}: {len(filas)} diapositivas, habla ≈ {mmss(total)} "
              f"(Juan {mmss(rep['J'])} · Andrea {mmss(rep['A'])})")
        for f in filas:
            print("  {:>2} {:14s} {:7s} {} {}".format(*f))
