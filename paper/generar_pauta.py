# -*- coding: utf-8 -*-
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.enums import TA_LEFT

OUT = "/home/duju/Escritorio/proyectoVision/Pauta_Presentacion.pdf"

styles = getSampleStyleSheet()
h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, spaceAfter=6)
h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12.5, spaceBefore=16,
                     spaceAfter=4)
body = ParagraphStyle("body", parent=styles["Normal"], fontSize=11, leading=15.5,
                       alignment=TA_LEFT)

slides = [
    ("1 · Portada",
     "Este es el cierre de mi aporte de visión computacional a Adult-Trainer, una "
     "aplicación de tele-rehabilitación para adultos mayores. La etapa previa mejoró "
     "la robustez del conteo de repeticiones; este cierre valida la calidad del "
     "movimiento y extiende el sistema a nuevas posturas terapéuticas."),
    ("2 · Contexto: Adult-Trainer y la etapa previa",
     "Adult-Trainer usa MediaPipe para obtener 33 landmarks por cuadro y, a partir de "
     "ahí, contar repeticiones de sentadilla y flexión sin supervisión presencial. En "
     "la etapa previa se diagnosticó que el jitter de los landmarks generaba falsos "
     "conteos, y se aportaron tres mejoras integrables sin reescribir la lógica "
     "heredada."),
    ("3 · Tres mejoras de visión computacional (etapa previa)",
     "El filtro OneEuro redujo el jitter angular entre 33% y 50%, y corrigió el conteo "
     "de una flexión de 14 a 4 repeticiones. La máquina de estados valida la postura "
     "inicial y gestiona la ausencia o multiplicidad de personas. La detección de "
     "errores de forma llegó a cero falsas alarmas sobre repeticiones correctas."),
    ("4 · Marco teórico: Programa Otago y sit-to-stand",
     "El Programa de Ejercicios Otago es un protocolo de fuerza y equilibrio con "
     "evidencia de ensayo controlado aleatorizado que reduce caídas en adultos "
     "mayores en más de un tercio, promovido en Chile por SENAMA — la misma entidad "
     "para la que se desarrolló Adult-Trainer. Incluye sentarse-y-pararse y extensión "
     "de rodilla sentado. El 30-second chair stand test es un instrumento clínico "
     "estándar de Rikli y Jones para cuantificar fuerza funcional de piernas. Hwang "
     "et al. validaron que la pose 2D mide este movimiento con un ICC de 0.83 a 0.89 "
     "en ángulos articulares y 0.94 en potencia pico."),
    ("5 · Métricas de calidad y simetría del movimiento",
     "El rango de movimiento es la diferencia entre el máximo y el mínimo del ángulo "
     "dentro de la ventana de la repetición. La velocidad angular es instantánea "
     "entre cuadros consecutivos, comparada contra un umbral máximo para señalar "
     "movimiento brusco. La asimetría izquierda-derecha es la diferencia absoluta "
     "del ángulo por lado, un indicador clínico de compensación o dolor no "
     "diagnosticado. Ninguna de las tres modifica la lógica de conteo heredada."),
    ("6 · Extensión a dos nuevas posturas terapéuticas",
     "Sentarse-y-pararse reutiliza el ángulo de cadera de la sentadilla; el ciclo "
     "arranca en ángulo bajo, sentado, así que la validación de postura inicial "
     "exige un máximo en vez de un mínimo. Extensión de rodilla sentado reutiliza el "
     "ángulo de rodilla, cadera-rodilla-tobillo. Es un ejercicio unilateral, así que "
     "la métrica de asimetría se omite a propósito y se sigue la rodilla más "
     "extendida."),
    ("7 · Auditoría y hardening de la retroalimentación en vivo",
     "La flecha de dirección que indica al paciente si debe subir o bajar mostraba "
     "el sentido invertido en sentadilla, por reutilizar sin traducir flags internos "
     "heredados. El semáforo del estado de sesión nunca marcaba en amarillo el "
     "estado persona perdida, por una rama de código inalcanzable en la interfaz."),
    ("8 · Resultados: validación de calidad y simetría con datos reales",
     "En sentadilla, las 8 repeticiones reales pasan las tres métricas: 8 de 8 en "
     "rango, 8 de 8 en velocidad, 8 de 8 en asimetría. En flexión, las 4 "
     "repeticiones pasan 4 de 4 en rango y 3 de 4 en velocidad. En asimetría, 0 de "
     "4 — las 4 repeticiones correctas disparan la alerta. La causa es que el video "
     "no está grabado en ángulo frontal estricto, por lo que la proyección 2D ve "
     "los codos a distancia de cámara distinta. No se ajustó el umbral a ciegas "
     "para no sobreajustarlo a un único video."),
    ("9 · Verificación de posturas nuevas y discusión",
     "Un ciclo completo en ambas posturas nuevas cuenta exactamente una repetición. "
     "La validación de postura inicial rechaza correctamente un inicio en el "
     "extremo equivocado. En extensión de rodilla, un ciclo unilateral no genera "
     "alerta de asimetría, confirmando el diseño. La invalidación del umbral de "
     "asimetría en flexión expone una limitación de la pose 2D monocámara: un "
     "ángulo simétrico en 3D deja de verse simétrico si el plano no es frontal. Un "
     "umbral heurístico debe declararse con sus condiciones de captura, no como "
     "constante universal."),
    ("10 · Conclusiones: cierre y trabajo futuro",
     "Se validaron las métricas de calidad: los umbrales de sentadilla se "
     "confirmaron, y en flexión se identificó que el umbral de asimetría generaba "
     "falsos positivos. Se agregaron dos posturas terapéuticas adicionales, "
     "sentarse-y-pararse y extensión de rodilla sentado, fundamentadas en Otago y "
     "en Hwang et al., integradas reutilizando la arquitectura ya validada. Se "
     "corrigieron tres defectos de la retroalimentación en vivo sin alterar la "
     "lógica de conteo. Como trabajo futuro queda grabar videos propios de las "
     "posturas nuevas, validar en vivo con usuarios reales, y completar el aporte "
     "de equilibrio postural."),
]

doc = SimpleDocTemplate(OUT, pagesize=letter, topMargin=2 * cm, bottomMargin=2 * cm,
                         leftMargin=2.2 * cm, rightMargin=2.2 * cm)
story = [Paragraph("Pauta de presentación", h1), Spacer(1, 4)]
for title, text in slides:
    story.append(Paragraph(title, h2))
    story.append(Paragraph(text, body))

doc.build(story)
print("OK ->", OUT)
