# -*- coding: utf-8 -*-
"""
Genera el documento de presentación para SENAMA:
revisión del estado del sistema Adult-Trainer y plan de trabajo a seis meses.

Salida: Adult-Trainer_Revision_SENAMA.pdf
"""

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
    Table, TableStyle, KeepTogether,
)

SALIDA = "Adult-Trainer_Revision_SENAMA.pdf"

# ---------------------------------------------------------------- paleta
PINO      = colors.HexColor("#0F5C4A")   # acento institucional
TINTA     = colors.HexColor("#16211F")
TINTA_SUA = colors.HexColor("#4A5551")
GRIS      = colors.HexColor("#78827E")
REGLA     = colors.HexColor("#D2D8D4")
FONDO     = colors.HexColor("#F1F4F2")
OK        = colors.HexColor("#2C6E49")
PARCIAL   = colors.HexColor("#8A6410")
FALTA     = colors.HexColor("#8C2F1E")

# ---------------------------------------------------------------- estilos
_ss = getSampleStyleSheet()

titulo_portada = ParagraphStyle(
    "tituloPortada", parent=_ss["Title"], fontName="Helvetica-Bold",
    fontSize=25, leading=29, textColor=TINTA, alignment=TA_LEFT, spaceAfter=0,
)
subtitulo_portada = ParagraphStyle(
    "subPortada", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=13, leading=18, textColor=TINTA_SUA, alignment=TA_LEFT,
)
etiqueta = ParagraphStyle(
    "etiqueta", parent=_ss["Normal"], fontName="Helvetica-Bold",
    fontSize=8, leading=11, textColor=PINO, alignment=TA_LEFT,
)
meta = ParagraphStyle(
    "meta", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=9, leading=14, textColor=GRIS, alignment=TA_LEFT,
)
h1 = ParagraphStyle(
    "h1", parent=_ss["Heading1"], fontName="Helvetica-Bold",
    fontSize=13.5, leading=17, textColor=TINTA,
    spaceBefore=15, spaceAfter=6,
)
h2 = ParagraphStyle(
    "h2", parent=_ss["Heading2"], fontName="Helvetica-Bold",
    fontSize=10.5, leading=14, textColor=PINO,
    spaceBefore=10, spaceAfter=3.5,
)
cuerpo = ParagraphStyle(
    "cuerpo", parent=_ss["BodyText"], fontName="Helvetica",
    fontSize=9.7, leading=14, textColor=TINTA_SUA,
    alignment=TA_JUSTIFY, spaceAfter=6.5,
)
vineta = ParagraphStyle(
    "vineta", parent=cuerpo, leftIndent=13, bulletIndent=3, spaceAfter=4,
)
celda = ParagraphStyle(
    "celda", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=8.8, leading=12.4, textColor=TINTA_SUA,
)
celda_fuerte = ParagraphStyle(
    "celdaFuerte", parent=celda, fontName="Helvetica-Bold", textColor=TINTA,
)
celda_encab = ParagraphStyle(
    "celdaEncab", parent=celda, fontName="Helvetica-Bold",
    fontSize=7.8, textColor=GRIS,
)
nota = ParagraphStyle(
    "nota", parent=cuerpo, fontSize=9, leading=13, textColor=GRIS,
)


def estado(texto, color):
    return Paragraph(
        f'<font color="#{color.hexval()[2:]}"><b>{texto}</b></font>', celda
    )


def tabla(datos, anchos, alto_encabezado=True):
    t = Table(datos, colWidths=anchos, repeatRows=1 if alto_encabezado else 0)
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, REGLA),
    ]
    if alto_encabezado:
        estilo += [
            ("LINEBELOW", (0, 0), (-1, 0), 0.9, colors.HexColor("#B9C1BC")),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ]
    t.setStyle(TableStyle(estilo))
    return t


def bloque_destacado(titulo, texto):
    """Recuadro con fondo suave para puntos que no deben pasarse por alto."""
    interior = [
        [Paragraph(f"<b>{titulo}</b>", ParagraphStyle(
            "bdT", parent=cuerpo, fontName="Helvetica-Bold",
            textColor=TINTA, spaceAfter=3, alignment=TA_LEFT))],
        [Paragraph(texto, ParagraphStyle(
            "bdC", parent=cuerpo, fontSize=9.2, leading=13.4, spaceAfter=0))],
    ]
    t = Table(interior, colWidths=[16.4 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FONDO),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (0, 0), 9),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 9),
        ("TOPPADDING", (0, 1), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 0),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, PINO),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


# ---------------------------------------------------------------- página
def decorar_pagina(canvas, doc):
    canvas.saveState()
    ancho, alto = A4
    canvas.setFont("Helvetica", 7.4)
    canvas.setFillColor(GRIS)
    canvas.drawString(2.3 * cm, 1.35 * cm,
                      "Adult-Trainer  ·  Revisión de estado y plan de trabajo  ·  SENAMA")
    canvas.drawRightString(ancho - 2.3 * cm, 1.35 * cm, str(doc.page))
    canvas.setStrokeColor(REGLA)
    canvas.setLineWidth(0.4)
    canvas.line(2.3 * cm, 1.72 * cm, ancho - 2.3 * cm, 1.72 * cm)
    canvas.restoreState()


def construir():
    doc = BaseDocTemplate(
        SALIDA, pagesize=A4,
        leftMargin=2.3 * cm, rightMargin=2.3 * cm,
        topMargin=2.1 * cm, bottomMargin=2.2 * cm,
        title="Adult-Trainer — Revisión de estado y plan de trabajo",
        author="Juan Meneses",
        subject="Revisión del sistema Adult-Trainer y plan de trabajo a seis meses",
    )
    marco = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="principal")
    doc.addPageTemplates([PageTemplate(id="base", frames=[marco], onPage=decorar_pagina)])

    F = []   # flujo

    # ------------------------------------------------ portada
    F.append(Paragraph("PROYECTO 4  ·  UNIVERSIDAD DE TARAPACÁ", etiqueta))
    F.append(Spacer(1, 13))
    F.append(Paragraph("Adult-Trainer", titulo_portada))
    F.append(Spacer(1, 7))
    F.append(Paragraph(
        "Revisión del estado del sistema y plan de trabajo a seis meses",
        subtitulo_portada))
    F.append(Spacer(1, 15))

    linea = Table([[""]], colWidths=[16.4 * cm], rowHeights=[2])
    linea.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PINO),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    F.append(linea)
    F.append(Spacer(1, 11))
    F.append(Paragraph(
        "Presentado a: Servicio Nacional del Adulto Mayor (SENAMA)<br/>"
        "Elaborado por: Juan Meneses<br/>"
        "Agosto de 2026",
        meta))
    F.append(Spacer(1, 20))

    # ------------------------------------------------ 1. propósito
    F.append(Paragraph("1. Propósito de este documento", h1))
    F.append(Paragraph(
        "El sistema Adult-Trainer fue entregado en diciembre de 2023 como resultado del "
        "proyecto desarrollado para SENAMA. Al retomarlo en esta nueva etapa se revisó el "
        "estado real de cada funcionalidad comprometida en el informe final de ese proyecto.",
        cuerpo))
    F.append(Paragraph(
        "De esa revisión surge que varias funcionalidades descritas en el informe no se "
        "encuentran implementadas en el sistema. Este documento presenta esas brechas, el "
        "plan para completarlas durante los próximos seis meses y los insumos que se "
        "requieren de SENAMA para poder ejecutarlo.",
        cuerpo))

    # ------------------------------------------------ 2. funcionalidades
    F.append(Paragraph("2. Estado de las funcionalidades comprometidas", h1))
    F.append(Paragraph(
        "El informe final de 2023 comprometió cuatro funcionalidades principales. "
        "Tres se encuentran operativas y fueron ampliadas; una no está implementada.",
        cuerpo))

    datos = [
        [Paragraph("FUNCIONALIDAD", celda_encab),
         Paragraph("ESTADO", celda_encab),
         Paragraph("OBSERVACIÓN", celda_encab)],
        [Paragraph("Medición de ángulos articulares", celda_fuerte),
         estado("Operativa", OK),
         Paragraph("Ampliada: ahora se registran los lados izquierdo y derecho por "
                   "separado, lo que permite detectar asimetrías.", celda)],
        [Paragraph("Contador de repeticiones", celda_fuerte),
         estado("Operativa", OK),
         Paragraph("Ampliada: se agregó validación de la postura inicial y filtrado de "
                   "las señales para evitar conteos erróneos.", celda)],
        [Paragraph("Retroalimentación visual en tiempo real", celda_fuerte),
         estado("Operativa", OK),
         Paragraph("Es el componente más sólido del sistema. Se sumó detección de "
                   "errores de ejecución.", celda)],
        [Paragraph("Ayuda de voz", celda_fuerte),
         estado("No implementada", FALTA),
         Paragraph("Comprometida en el informe final. No existe en el sistema "
                   "entregado.", celda)],
    ]
    F.append(tabla(datos, [4.9 * cm, 2.7 * cm, 8.8 * cm]))

    # ------------------------------------------------ 3. brechas
    F.append(Paragraph("3. Brechas principales", h1))
    F.append(Paragraph(
        "Se listan únicamente las brechas de mayor impacto, ordenadas por su efecto "
        "sobre el uso clínico del sistema.",
        cuerpo))

    brechas = [
        ("3.1. Los resultados de cada evaluación no quedan registrados",
         "El seguimiento de progreso del paciente figura en el informe final como una de las "
         "funcionalidades del sistema, con su propio módulo. Sin embargo, las repeticiones y "
         "mediciones que la cámara obtiene durante una evaluación no se almacenan: se pierden "
         "al cerrar la pantalla. La estructura para guardarlas existe en la base de datos, "
         "pero no está conectada al sistema.",
         "Efecto práctico: hoy el sistema mide correctamente, pero no conserva nada. Sin "
         "historial no es posible comparar sesiones ni mostrar la evolución de un paciente "
         "en el tiempo, que es el objetivo central de la herramienta."),

        ("3.2. Resguardo de los datos de los pacientes",
         "Entre los requisitos levantados en las reuniones con SENAMA se incluyó un sistema de "
         "cuentas seguro con autenticación de dos factores y datos protegidos según la "
         "regulación de privacidad aplicable. En el sistema actual las contraseñas se almacenan "
         "y comparan sin cifrado, no existe segundo factor de autenticación y no hay una "
         "pantalla para crear cuentas: los usuarios deben cargarse manualmente en la base "
         "de datos.",
         "Efecto práctico: el sistema no está en condiciones de operar con datos reales de "
         "pacientes. Al tratarse de información de salud de personas mayores, corresponde "
         "resolverlo antes de cualquier uso en terreno."),

        ("3.3. Ayuda de voz",
         "El informe final compromete la integración de un sistema de voz que entregue "
         "instrucciones y comentarios durante la ejecución de cada ejercicio, acompañando a la "
         "retroalimentación visual. Esta funcionalidad no se encuentra en el sistema.",
         "Efecto práctico: la persona mayor recibe indicaciones únicamente por pantalla. Para "
         "el público objetivo, el canal auditivo es especialmente relevante, ya que permite "
         "seguir el ejercicio sin mantener la vista fija en el monitor."),

        ("3.4. Las rutinas no se pueden componer con ejercicios",
         "El sistema permite crear una rutina para un paciente e indicar su objetivo y "
         "duración, pero no permite asociarle ejercicios: la pantalla destinada a "
         "seleccionarlos no llega a abrirse y la relación entre rutina y ejercicio no se "
         "registra en ninguna parte.",
         "Efecto práctico: la personalización de rutinas, comprometida como funcionalidad "
         "central, no puede completarse. Una rutina existe como título y objetivo, sin "
         "contenido."),

        ("3.5. La biblioteca de ejercicios está separada del módulo de evaluación",
         "El administrador puede crear ejercicios con su descripción y su video demostrativo, "
         "pero el módulo de cámara no consulta esa biblioteca: reconoce una lista fija de "
         "cinco ejercicios definida en el propio código. Tampoco existen las categorías de "
         "movilidad, fortalecimiento, equilibrio y flexibilidad solicitadas, ni una función "
         "de búsqueda.",
         "Efecto práctico: los ejercicios que SENAMA cargue en la biblioteca no quedan "
         "disponibles para evaluar con la cámara, y los videos e instrucciones asociados no "
         "se muestran durante la sesión."),

        ("3.6. Las limitaciones físicas del paciente no se registran",
         "El sistema contempla adaptar las rutinas a las limitaciones físicas de cada persona "
         "y ofrecer alternativas de baja intensidad o realizables sentado. La ficha del "
         "paciente, sin embargo, guarda siempre el mismo valor fijo en el campo de "
         "limitación, tanto al crear como al editar: el dato nunca llega a capturarse.",
         "Efecto práctico: la adaptación por limitación física no puede operar, porque el "
         "sistema no sabe qué limitación tiene cada paciente. La alternativa de ejercicios "
         "sentados sí está disponible y se detalla en el punto siguiente."),
    ]

    for titulo, descripcion, efecto in brechas:
        F.append(KeepTogether([
            Paragraph(titulo, h2),
            Paragraph(descripcion, cuerpo),
            Paragraph(f"<i>{efecto}</i>", nota),
        ]))

    # ------------------------------------------------ 4. operativo
    F.append(Paragraph("4. Avances ya incorporados", h1))
    F.append(Paragraph(
        "Durante la etapa previa se trabajó sobre el módulo de visión computacional, que es "
        "la base técnica del sistema. Los siguientes avances ya están incorporados y "
        "verificados sobre video real:",
        cuerpo))

    for texto in [
        "<b>Estabilización de la detección.</b> La aplicación de un filtro de suavizado "
        "temporal sobre los puntos corporales redujo entre un 19 % y un 50 % la fluctuación "
        "de las mediciones. En una prueba de control, esto eliminó alrededor de diez "
        "repeticiones contadas por error.",

        "<b>Evaluación de la calidad del movimiento.</b> Además de contar, el sistema mide "
        "el rango de movimiento alcanzado, la velocidad de ejecución y la diferencia entre "
        "el lado izquierdo y el derecho, y avisa cuando una repetición queda incompleta o "
        "se realiza de forma brusca.",

        "<b>Detección de errores de ejecución.</b> Se incorporó el aviso de inclinación "
        "excesiva del tronco y de pérdida de alineación corporal, con umbrales calibrados "
        "sobre video real y no estimados.",

        "<b>Dos ejercicios nuevos del Programa Otago.</b> Sentarse y pararse desde una "
        "silla, y extensión de rodilla en posición sentada. Ambos corresponden al protocolo "
        "de prevención de caídas que SENAMA promueve, y ambos son realizables sentado, lo "
        "que responde al requisito de alternativas de baja intensidad.",

        "<b>Robustez de la sesión.</b> El sistema valida que la persona esté en la posición "
        "inicial correcta antes de comenzar a contar, y maneja adecuadamente los momentos en "
        "que la persona sale del encuadre.",
    ]:
        F.append(Paragraph(texto, vineta, bulletText="—"))

    # ------------------------------------------------ 5. plan
    F.append(Paragraph("5. Plan de trabajo a seis meses", h1))
    F.append(Paragraph(
        "El orden responde a las dependencias entre tareas: primero se habilita el registro "
        "de información, porque sin él ninguna de las funcionalidades de seguimiento puede "
        "construirse.",
        cuerpo))

    plan = [
        [Paragraph("PERÍODO", celda_encab),
         Paragraph("TRABAJO COMPROMETIDO", celda_encab),
         Paragraph("RESULTADO ESPERADO", celda_encab)],

        [Paragraph("Mes 1", celda_fuerte),
         Paragraph("Registro de los resultados de cada evaluación en la ficha del paciente. "
                   "Cifrado de contraseñas y creación de cuentas desde el sistema. "
                   "Corrección de las pantallas que hoy no completan su operación.", celda),
         Paragraph("Las evaluaciones dejan de perderse y quedan asociadas al paciente.", celda)],

        [Paragraph("Mes 2", celda_fuerte),
         Paragraph("Composición de rutinas con ejercicios. Conexión de la biblioteca de "
                   "ejercicios con el módulo de evaluación, incluyendo sus categorías, "
                   "instrucciones y videos, y función de búsqueda.", celda),
         Paragraph("Una rutina pasa a tener contenido real y evaluable con la cámara.", celda)],

        [Paragraph("Mes 3", celda_fuerte),
         Paragraph("Implementación de la ayuda de voz, sincronizada con la retroalimentación "
                   "visual existente.", celda),
         Paragraph("La persona mayor recibe indicaciones habladas durante el ejercicio.", celda)],

        [Paragraph("Mes 4", celda_fuerte),
         Paragraph("Seguimiento de progreso: historial por paciente, evolución de las "
                   "mediciones entre sesiones y reporte para el profesional.", celda),
         Paragraph("El kinesiólogo puede mostrar y comparar la evolución del paciente.", celda)],

        [Paragraph("Mes 5", celda_fuerte),
         Paragraph("Registro de limitaciones físicas y adaptación de las rutinas. "
                   "Incorporación de ejercicios adicionales del Programa Otago, según la "
                   "priorización que defina SENAMA.", celda),
         Paragraph("El sistema se ajusta a la condición de cada persona.", celda)],

        [Paragraph("Mes 6", celda_fuerte),
         Paragraph("Autenticación de dos factores. Pruebas de uso con profesionales y "
                   "personas mayores. Documentación y entrega final.", celda),
         Paragraph("Sistema en condiciones de ser utilizado en terreno.", celda)],
    ]
    F.append(tabla(plan, [1.9 * cm, 8.2 * cm, 6.3 * cm]))

    # ------------------------------------------------ 6. requerimientos
    F.append(Paragraph("6. Insumos requeridos de SENAMA", h1))
    F.append(Paragraph(
        "Las siguientes definiciones y materiales condicionan el plan anterior, y se "
        "solicita resolverlas durante el primer mes.",
        cuerpo))

    F.append(Paragraph("6.1. Definición sobre la ayuda de voz", h2))
    F.append(Paragraph(
        "Existen dos alternativas para implementarla, y la elección corresponde a SENAMA:",
        cuerpo))
    F.append(Paragraph(
        "<b>Locución grabada.</b> SENAMA facilita las grabaciones de las indicaciones "
        "habladas, con la voz y el tratamiento que la institución considere adecuados para "
        "personas mayores. Entrega mayor calidez y control sobre el mensaje, y requiere "
        "regrabar si se agregan ejercicios.",
        vineta, bulletText="—"))
    F.append(Paragraph(
        "<b>Voz sintetizada.</b> El sistema genera la locución por software a partir del "
        "texto de cada indicación. Permite cubrir cualquier ejercicio nuevo sin grabar de "
        "nuevo y ajustar los mensajes en cualquier momento, con una voz de timbre "
        "artificial.",
        vineta, bulletText="—"))

    F.append(Paragraph("6.2. Videos demostrativos de los ejercicios", h2))
    F.append(Paragraph(
        "Cada ejercicio de la biblioteca debe acompañarse de un video que muestre su "
        "ejecución correcta, según lo comprometido en el informe original. Se solicita que "
        "SENAMA los provea, dado que deben reflejar el criterio profesional de la "
        "institución.",
        cuerpo))

    F.append(Paragraph("6.3. Videos de ejecución para calibración", h2))
    F.append(Paragraph(
        "Para incorporar ejercicios nuevos y ajustar los avisos de ejecución incorrecta se "
        "requiere video de personas mayores realizando los ejercicios, incluyendo ejecuciones "
        "deficientes: los umbrales se calibran a partir de ese material y no pueden definirse "
        "sin él. Se solicita coordinar con SENAMA la forma de obtenerlo, con los resguardos y "
        "consentimientos que la institución determine.",
        cuerpo))

    F.append(Paragraph("6.4. Definiciones de alcance", h2))
    F.append(Paragraph(
        "Se requieren tres definiciones adicionales:",
        cuerpo))
    F.append(Paragraph(
        "<b>Acceso de la persona mayor y su cuidador.</b> Definir si tendrán cuenta propia "
        "para consultar su progreso, o si toda la operación seguirá mediada por el "
        "kinesiólogo. Esto modifica el modelo de usuarios y la interfaz.",
        vineta, bulletText="—"))
    F.append(Paragraph(
        "<b>Uso de datos reales de pacientes.</b> Definir si el sistema operará con "
        "información real durante esta etapa y qué exigencias de resguardo aplica SENAMA "
        "para datos de salud.",
        vineta, bulletText="—"))
    F.append(Paragraph(
        "<b>Priorización de ejercicios.</b> Definir qué ejercicios del Programa Otago "
        "conviene incorporar primero, según criterio clínico de la institución.",
        vineta, bulletText="—"))

    F.append(Spacer(1, 6))
    F.append(KeepTogether(bloque_destacado(
        "Punto de decisión del primer mes",
        "La definición sobre la ayuda de voz y la disponibilidad de los videos son los dos "
        "insumos que condicionan el resto del plan. Ambos pueden resolverse en esta primera "
        "reunión o en las semanas siguientes, sin detener el trabajo comprometido para el "
        "mes 1, que no depende de ellos.")))

    # ------------------------------------------------ 7. cierre
    F.append(KeepTogether([
        Paragraph("7. Cierre", h1),
        Paragraph(
            "El sistema cuenta con una base técnica sólida en su módulo de evaluación por "
            "cámara, que fue reforzada y ampliada durante la etapa previa. Las brechas "
            "identificadas se concentran en el registro de la información y en las "
            "funcionalidades que dependen de él, y son abordables dentro del plazo de seis "
            "meses propuesto.",
            cuerpo),
        Paragraph(
            "Se propone revisar el avance de este plan en reuniones periódicas con SENAMA, y "
            "ajustar la priorización según las necesidades que la institución identifique en "
            "el camino.",
            cuerpo),
    ]))

    doc.build(F)
    print(f"Generado: {SALIDA}")


if __name__ == "__main__":
    construir()
