# -*- coding: utf-8 -*-
"""
Genera el Documento de requisitos y Acta de acuerdo de Adult-Trainer para
firma de SENAMA, siguiendo la plantilla del ramo (Proyecto IV ICCI, Diego
Aracena Pizarro) usada por otros equipos: portada institucional,
Definición del proyecto (Contexto/Problema/Solución), Requisitos del
sistema (alto nivel + funcionales + no funcionales) y Acta de acuerdo
formal con espacio de firma.

Es un documento para ENVIAR ANTES de la primera reunión con el cliente
(SENAMA / Rodrigo Romo) — la firma queda en blanco.

Salida: Acta_Acuerdo_AdultTrainer.pdf
"""

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
    Table, TableStyle, KeepTogether, PageBreak, NextPageTemplate,
)

SALIDA = "Acta_Acuerdo_AdultTrainer.pdf"

# ---------------------------------------------------------------- paleta
PINO      = colors.HexColor("#0F5C4A")
TINTA     = colors.HexColor("#16211F")
TINTA_SUA = colors.HexColor("#4A5551")
GRIS      = colors.HexColor("#78827E")
REGLA     = colors.HexColor("#D2D8D4")
FONDO     = colors.HexColor("#F1F4F2")

# ---------------------------------------------------------------- estilos
_ss = getSampleStyleSheet()

institucional = ParagraphStyle(
    "institucional", parent=_ss["Normal"], fontName="Helvetica-Bold",
    fontSize=10.5, leading=14, textColor=TINTA, alignment=TA_CENTER,
)
institucional_sub = ParagraphStyle(
    "institucionalSub", parent=institucional, fontName="Helvetica",
    fontSize=9.5, textColor=TINTA_SUA,
)
titulo_portada = ParagraphStyle(
    "tituloPortada", parent=_ss["Title"], fontName="Helvetica-Bold",
    fontSize=19, leading=24, textColor=TINTA, alignment=TA_CENTER, spaceAfter=0,
)
subtitulo_portada = ParagraphStyle(
    "subPortada", parent=_ss["Normal"], fontName="Helvetica-Oblique",
    fontSize=11.5, leading=16, textColor=TINTA_SUA, alignment=TA_CENTER,
)
portada_meta_label = ParagraphStyle(
    "portadaMetaLabel", parent=_ss["Normal"], fontName="Helvetica-Bold",
    fontSize=9.6, leading=15, textColor=TINTA,
)
portada_meta_val = ParagraphStyle(
    "portadaMetaVal", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=9.6, leading=15, textColor=TINTA_SUA,
)
portada_fecha = ParagraphStyle(
    "portadaFecha", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=10, leading=14, textColor=TINTA_SUA, alignment=TA_CENTER,
)
h1 = ParagraphStyle(
    "h1", parent=_ss["Heading1"], fontName="Helvetica-Bold",
    fontSize=13.5, leading=17, textColor=TINTA,
    spaceBefore=15, spaceAfter=6,
)
h2 = ParagraphStyle(
    "h2", parent=_ss["Heading2"], fontName="Helvetica-Bold",
    fontSize=11, leading=14, textColor=PINO,
    spaceBefore=11, spaceAfter=4,
)
cuerpo = ParagraphStyle(
    "cuerpo", parent=_ss["BodyText"], fontName="Helvetica",
    fontSize=9.8, leading=14.4, textColor=TINTA_SUA,
    alignment=TA_JUSTIFY, spaceAfter=7,
)
vineta = ParagraphStyle(
    "vineta", parent=cuerpo, leftIndent=13, bulletIndent=3, spaceAfter=4.5,
)
celda = ParagraphStyle(
    "celda", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=8.7, leading=12.2, textColor=TINTA_SUA,
)
celda_id = ParagraphStyle(
    "celdaId", parent=celda, fontName="Helvetica-Bold", textColor=PINO,
)
celda_encab = ParagraphStyle(
    "celdaEncab", parent=celda, fontName="Helvetica-Bold",
    fontSize=7.8, textColor=GRIS,
)
acuerdo_texto = ParagraphStyle(
    "acuerdoTexto", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=11, leading=18, textColor=TINTA, alignment=TA_JUSTIFY,
)
firma_label = ParagraphStyle(
    "firmaLabel", parent=_ss["Normal"], fontName="Helvetica",
    fontSize=9, leading=13, textColor=GRIS, alignment=TA_CENTER,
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


# ---------------------------------------------------------------- página
def decorar_portada(canvas, doc):
    canvas.saveState()
    ancho, alto = A4
    canvas.setStrokeColor(PINO)
    canvas.setLineWidth(1.3)
    canvas.line(2.3 * cm, alto - 2.0 * cm, ancho - 2.3 * cm, alto - 2.0 * cm)
    canvas.restoreState()


def decorar_pagina(canvas, doc):
    canvas.saveState()
    ancho, alto = A4
    canvas.setFont("Helvetica", 7.4)
    canvas.setFillColor(GRIS)
    canvas.drawString(
        2.3 * cm, 1.35 * cm,
        "Departamento de Ingeniería en Computación e Informática · "
        "Facultad de Ingeniería · Universidad de Tarapacá")
    canvas.drawRightString(ancho - 2.3 * cm, 1.35 * cm, str(doc.page))
    canvas.setStrokeColor(REGLA)
    canvas.setLineWidth(0.4)
    canvas.line(2.3 * cm, 1.72 * cm, ancho - 2.3 * cm, 1.72 * cm)
    canvas.restoreState()


def fila_meta(etiqueta_txt, valor_txt):
    return [Paragraph(etiqueta_txt, portada_meta_label),
            Paragraph(valor_txt, portada_meta_val)]


def construir():
    doc = BaseDocTemplate(
        SALIDA, pagesize=A4,
        leftMargin=2.6 * cm, rightMargin=2.6 * cm,
        topMargin=2.6 * cm, bottomMargin=2.2 * cm,
        title="Adult-Trainer — Documento de requisitos y Acta de acuerdo",
        author="Juan Meneses, Andrea Navia",
        subject="Documento de requisitos y Acta de acuerdo para SENAMA",
    )
    marco = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="principal")
    doc.addPageTemplates([
        PageTemplate(id="portada", frames=[marco], onPage=decorar_portada),
        PageTemplate(id="base", frames=[marco], onPage=decorar_pagina),
    ])

    F = []  # flujo

    # ================================================== PORTADA
    F.append(Spacer(1, 30))
    F.append(Paragraph("UNIVERSIDAD DE TARAPACÁ", institucional))
    F.append(Spacer(1, 3))
    F.append(Paragraph("FACULTAD DE INGENIERÍA", institucional_sub))
    F.append(Paragraph("INGENIERÍA CIVIL EN COMPUTACIÓN E INFORMÁTICA", institucional_sub))
    F.append(Paragraph("ARICA – CHILE", institucional_sub))
    F.append(Spacer(1, 90))

    F.append(Paragraph("Documento de requisitos y", subtitulo_portada))
    F.append(Paragraph("Acta de acuerdo para el proyecto", subtitulo_portada))
    F.append(Spacer(1, 10))
    F.append(Paragraph("Adult-Trainer", titulo_portada))
    F.append(Paragraph("“Trainer for Senior Citizens (3rd Age)”", subtitulo_portada))
    F.append(Spacer(1, 90))

    meta = Table([
        fila_meta("Equipo de desarrollo:", "Juan Meneses<br/>Andrea Navia"),
        fila_meta("Empresa o unidad:", "Servicio Nacional del Adulto Mayor (SENAMA)<br/>"
                                        "Programa Más Adultos Mayores Autovalentes<br/>"
                                        "Contraparte: Rodrigo Romo, Kinesiólogo (HdC)"),
        fila_meta("Curso:", "Proyecto IV ICCI"),
        fila_meta("Profesor:", "Diego Aracena Pizarro"),
    ], colWidths=[3.6 * cm, 11.2 * cm])
    meta.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    F.append(meta)
    F.append(Spacer(1, 60))
    F.append(Paragraph("Arica, Chile — septiembre de 2026", portada_fecha))
    F.append(Paragraph(
        "<i>Documento enviado para revisión previa a la primera reunión de trabajo — "
        "la firma se completa una vez validado en conjunto con SENAMA.</i>",
        ParagraphStyle("nota_borrador", parent=portada_fecha, fontSize=8.4,
                        textColor=GRIS, spaceBefore=8)))

    F.append(NextPageTemplate("base"))
    F.append(PageBreak())

    # ================================================== RESUMEN
    F.append(Paragraph("Resumen o introducción", h1))
    F.append(Paragraph(
        "Adult-Trainer es un sistema de apoyo kinesiológico que permite evaluar la "
        "ejecución de ejercicios de un adulto mayor frente a una cámara, contando "
        "repeticiones y midiendo la calidad del movimiento mediante visión computacional "
        "(OpenCV, MediaPipe), sin sensores ni dispositivos adicionales. Fue entregado en "
        "diciembre de 2023 por otro equipo de la Universidad de Tarapacá bajo encargo de "
        "SENAMA, dentro del Programa Más Adultos Mayores Autovalentes.",
        cuerpo))
    F.append(Paragraph(
        "El presente documento reúne, en el formato de acta de acuerdo del ramo, el "
        "contexto, el problema detectado al auditar el sistema entregado en 2023, la "
        "solución propuesta y los requisitos del sistema a desarrollar durante este "
        "proyecto. Su finalidad es dejar constancia formal de lo acordado con SENAMA y "
        "obtener su autorización para el trabajo a realizar.",
        cuerpo))

    # ================================================== I. DEFINICIÓN
    F.append(Paragraph("I. Definición del proyecto", h1))

    F.append(Paragraph("Contexto", h2))
    F.append(Paragraph(
        "El Programa Más Adultos Mayores Autovalentes de SENAMA busca reducir el riesgo "
        "de caídas, la dismovilidad y la atrofia muscular en personas mayores mediante "
        "ejercicio físico supervisado. En este marco, la Universidad de Tarapacá "
        "desarrolló en 2023 Adult-Trainer, un sistema que permite a un kinesiólogo poner "
        "a un paciente frente a una cámara, elegir un ejercicio y recibir conteo de "
        "repeticiones y retroalimentación en tiempo real. El presente proyecto retoma ese "
        "sistema, bajo la guía de Rodrigo Romo, kinesiólogo del Hospital del Carmen (HdC), "
        "para cerrar las brechas entre lo comprometido a SENAMA en 2023 y el estado real "
        "del software.",
        cuerpo))

    F.append(Paragraph("Descripción del problema", h2))
    F.append(Paragraph(
        "Al auditar el código entregado en 2023 contra lo comprometido en su informe "
        "final, se confirmó que el sistema quedó como un prototipo demostrativo: el "
        "módulo de evaluación por cámara funciona de forma aislada, pero el ciclo clínico "
        "completo — asignar una rutina, evaluarla con la cámara, registrar el resultado y "
        "hacer seguimiento del progreso — nunca se cerró. De las cuatro funcionalidades "
        "comprometidas en 2023 (medición de ángulos, contador de repeticiones, "
        "retroalimentación en tiempo real y ayuda de voz), la ayuda de voz — que SENAMA "
        "llegó a ver funcionando en una prueba con un paciente real — no quedó "
        "implementada en el código entregado. A esto se suma que las contraseñas de los "
        "usuarios se almacenan sin cifrar y no existe autenticación de dos factores, pese "
        "a que el informe de 2023 comprometía explícitamente “datos encriptados y "
        "autenticación de dos factores”.",
        cuerpo))

    F.append(Paragraph("Descripción de la solución", h2))
    F.append(Paragraph(
        "Se propone cerrar estas brechas en un plan de trabajo de seis meses, ordenado "
        "según la dependencia entre tareas: primero se habilita el registro de "
        "información, porque sin él ninguna de las funcionalidades de seguimiento puede "
        "construirse; al final quedan la autenticación de dos factores y las pruebas de "
        "uso con profesionales y personas mayores.",
        cuerpo))

    plan = [
        [Paragraph("PERÍODO", celda_encab), Paragraph("TRABAJO COMPROMETIDO", celda_encab)],
        [Paragraph("Mes 1", celda_id),
         Paragraph("Registro persistente de los resultados de cada evaluación en la "
                   "ficha del paciente. Cifrado de contraseñas y creación de cuentas "
                   "desde el sistema.", celda)],
        [Paragraph("Mes 2", celda_id),
         Paragraph("Composición de rutinas con ejercicios reales. Conexión de la "
                   "biblioteca de ejercicios al módulo de evaluación (categorías, "
                   "búsqueda, instrucciones y video).", celda)],
        [Paragraph("Mes 3", celda_id),
         Paragraph("Implementación de la ayuda de voz, sincronizada con la "
                   "retroalimentación visual existente.", celda)],
        [Paragraph("Mes 4", celda_id),
         Paragraph("Seguimiento de progreso: historial por paciente, evolución de las "
                   "mediciones entre sesiones y reporte para el profesional.", celda)],
        [Paragraph("Mes 5", celda_id),
         Paragraph("Registro de limitaciones físicas y adaptación de rutinas. "
                   "Incorporación de ejercicios adicionales del Programa Otago, según "
                   "priorización de SENAMA.", celda)],
        [Paragraph("Mes 6", celda_id),
         Paragraph("Autenticación de dos factores. Pruebas de uso con profesionales y "
                   "personas mayores. Documentación y entrega final.", celda)],
    ]
    F.append(tabla(plan, [2.1 * cm, 13.5 * cm]))

    # ================================================== II. REQUISITOS
    F.append(Paragraph("II. Requisitos del sistema", h1))

    F.append(Paragraph("Requisitos de alto nivel", h2))
    for texto in [
        "El sistema debe permitir registrar pacientes junto con sus limitaciones "
        "físicas reales.",
        "El sistema debe permitir componer rutinas de ejercicio a partir de una "
        "biblioteca categorizada y buscable.",
        "El sistema debe evaluar la ejecución de ejercicios mediante visión "
        "computacional en tiempo real, usando la cámara del computador.",
        "El sistema debe registrar automáticamente los resultados de cada evaluación "
        "en la ficha del paciente.",
        "El sistema debe entregar retroalimentación visual y auditiva durante el "
        "ejercicio.",
        "El sistema debe proteger los datos de los pacientes mediante contraseñas "
        "cifradas y autenticación de dos factores.",
        "El sistema debe funcionar como aplicación web accesible desde un navegador, "
        "sin depender de un sistema operativo específico.",
    ]:
        F.append(Paragraph(texto, vineta, bulletText="—"))

    F.append(Paragraph("Requisitos funcionales", h2))
    rf = [
        [Paragraph("ID", celda_encab), Paragraph("REQUISITO", celda_encab),
         Paragraph("DESCRIPCIÓN", celda_encab)],
        ["RF-1", "Autenticación por rol",
         "El sistema debe autenticar usuarios con rol Administrador o Kinesiólogo."],
        ["RF-2", "Gestión de pacientes",
         "El kinesiólogo debe poder crear, editar, listar y eliminar fichas de paciente."],
        ["RF-3", "Registro de limitación física",
         "La ficha del paciente debe capturar su limitación física real (silla de "
         "ruedas, sin brazos, ninguna u otra), no un valor fijo por defecto."],
        ["RF-4", "Biblioteca de ejercicios",
         "El sistema debe permitir gestionar ejercicios categorizados por movilidad, "
         "fortalecimiento, equilibrio y flexibilidad, con búsqueda."],
        ["RF-5", "Composición de rutinas",
         "El kinesiólogo debe poder asociar ejercicios concretos de la biblioteca a la "
         "rutina de un paciente, y editar una rutina existente."],
        ["RF-6", "Evaluación por cámara",
         "El sistema debe cargar en la pantalla de evaluación el ejercicio real de la "
         "rutina asignada, no uno fijo en el código."],
        ["RF-7", "Conteo y medición",
         "El sistema debe contar repeticiones, medir ángulos articulares, y evaluar "
         "rango de movimiento, velocidad y asimetría izquierda/derecha."],
        ["RF-8", "Detección de errores de forma",
         "El sistema debe advertir visualmente errores de postura durante el ejercicio "
         "(inclinación excesiva, pérdida de alineación corporal)."],
        ["RF-9", "Ayuda de voz",
         "El sistema debe entregar retroalimentación auditiva sincronizada con el "
         "conteo y las indicaciones de movimiento."],
        ["RF-10", "Registro persistente de evaluaciones",
         "Al finalizar una sesión de cámara, el sistema debe guardar automáticamente "
         "repeticiones y métricas en la ficha del paciente."],
        ["RF-11", "Historial y evolución",
         "El sistema debe mostrar el historial de sesiones de un paciente y su "
         "evolución en el tiempo."],
        ["RF-12", "Reporte de progreso",
         "El sistema debe permitir exportar un reporte del progreso de un paciente."],
        ["RF-13", "Gestión de cuentas",
         "El administrador debe poder crear cuentas de usuario desde el sistema y ver "
         "el listado real de usuarios."],
        ["RF-14", "Adaptación por limitación física",
         "El sistema debe filtrar o advertir ejercicios no aptos según la limitación "
         "física registrada del paciente."],
        ["RF-15", "Selector de cámara",
         "El sistema debe permitir elegir qué cámara usar cuando el equipo tenga más "
         "de una conectada."],
    ]
    rf_filas = [rf[0]] + [
        [Paragraph(r[0], celda_id), Paragraph(r[1], celda), Paragraph(r[2], celda)]
        for r in rf[1:]
    ]
    F.append(tabla(rf_filas, [1.5 * cm, 4.3 * cm, 9.8 * cm]))

    F.append(Paragraph("Requisitos no funcionales", h2))
    rfn = [
        [Paragraph("ID", celda_encab), Paragraph("REQUISITO", celda_encab),
         Paragraph("DESCRIPCIÓN", celda_encab)],
        ["RFN-1", "Seguridad de credenciales",
         "Las contraseñas deben almacenarse cifradas (hash), nunca en texto plano."],
        ["RFN-2", "Autenticación de dos factores",
         "El acceso al sistema debe exigir un segundo factor, dado que se manejan "
         "datos de salud de pacientes."],
        ["RFN-3", "Tiempo real",
         "El módulo de evaluación por cámara debe operar sin degradar la fluidez del "
         "video (mínimo ~15 fps medido en pruebas previas)."],
        ["RFN-4", "Portabilidad",
         "El sistema debe ejecutarse desde el navegador en Linux, macOS y Windows, "
         "sin depender de hardware exclusivo de un sistema operativo."],
        ["RFN-5", "Despliegue reproducible",
         "El backend debe ejecutarse en contenedores Docker, con configuración por "
         "variables de entorno y sin credenciales en el código."],
        ["RFN-6", "Usabilidad para el público objetivo",
         "La interfaz y la retroalimentación visual y auditiva deben ser "
         "comprensibles para adultos mayores y para kinesiólogos sin perfil técnico."],
        ["RFN-7", "Trazabilidad",
         "Cada cambio relevante del sistema debe quedar registrado en la bitácora del "
         "proyecto, como sustento del informe final ante SENAMA."],
        ["RFN-8", "Disponibilidad de datos",
         "La información de pacientes, rutinas y evaluaciones debe persistir entre "
         "sesiones y no depender del estado de una única pantalla abierta."],
    ]
    rfn_filas = [rfn[0]] + [
        [Paragraph(r[0], celda_id), Paragraph(r[1], celda), Paragraph(r[2], celda)]
        for r in rfn[1:]
    ]
    F.append(tabla(rfn_filas, [1.5 * cm, 4.3 * cm, 9.8 * cm]))

    # ================================================== III. ACTA
    F.append(PageBreak())
    F.append(Paragraph("III. Acta de acuerdo formal", h1))
    F.append(Spacer(1, 10))

    recuadro = Table([[Paragraph(
        "Yo _______________________________________________ en representación de "
        "<b>Servicio Nacional del Adulto Mayor (SENAMA)</b>, en adelante cliente usuario "
        "del proyecto <b>“Adult-Trainer — Trainer for Senior Citizens (3rd Age)”</b>. "
        "Estoy de acuerdo con los requisitos planteados en este documento y autorizo al "
        "equipo de software compuesto por <b>Juan Meneses</b> y <b>Andrea Navia</b>, "
        "ambos estudiantes de la carrera Ingeniería Civil en Computación e Informática "
        "de la Universidad de Tarapacá, el desarrollo del sistema (subsistema o "
        "aplicación) sugerido.",
        acuerdo_texto)]], colWidths=[15.3 * cm])
    recuadro.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FONDO),
        ("BOX", (0, 0), (-1, -1), 0.6, REGLA),
        ("LEFTPADDING", (0, 0), (-1, -1), 18),
        ("RIGHTPADDING", (0, 0), (-1, -1), 18),
        ("TOPPADDING", (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
    ]))
    F.append(recuadro)
    F.append(Spacer(1, 55))

    firma = Table([
        ["_______________________________", "_______________________________"],
        [Paragraph("Firma y nombre del cliente<br/>(SENAMA)", firma_label),
         Paragraph("Fecha", firma_label)],
    ], colWidths=[8.5 * cm, 6.8 * cm])
    firma.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 1), (-1, 1), 4),
    ]))
    F.append(firma)

    doc.build(F)
    print(f"Generado: {SALIDA}")


if __name__ == "__main__":
    construir()
