# -*- coding: utf-8 -*-
"""Genera el informe final en PDF (dos columnas, estilo IEEE) con reportlab.

Alcance de este informe: NO repite en detalle el trabajo ya reportado en el
avance de 2 semanas (paper/Adult-Trainer_Avance.pdf — filtro OneEuro,
máquina de estados L5/L6, errores de forma, ablación, comparación de
métodos de suavizado y comparación clásico vs. profundo). Ese trabajo se
resume en la Sección IV-A a modo de contexto, con referencia al informe de
avance para el detalle metodológico completo. El cuerpo de este informe se
enfoca en lo que quedó pendiente para el cierre: validación de calidad y
simetría del movimiento (L2/L3) con datos reales, extensión a dos posturas
terapéuticas nuevas, y una auditoría de la retroalimentación en vivo."""
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, FrameBreak, Image, Table, TableStyle, KeepTogether)

OUT = "/home/duju/Escritorio/proyectoVision/paper/Meneses_AdultTrainer_VC.pdf"

import os
os.makedirs(os.path.dirname(OUT), exist_ok=True)

# ---- geometría ----
PW, PH = letter                     # 612 x 792
M = 50                              # margen
GUT = 16                            # canaleta entre columnas
COLW = (PW - 2*M - GUT) / 2         # ancho de columna
TOPH = 232                          # alto bloque título+abstract (1ª página)

# frames primera página
top_frame = Frame(M, PH-M-TOPH, PW-2*M, TOPH, id='top',
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
colL1 = Frame(M, M, COLW, PH-M-TOPH-M-6, id='cl1', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
colR1 = Frame(M+COLW+GUT, M, COLW, PH-M-TOPH-M-6, id='cr1', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
# frames páginas siguientes
colL = Frame(M, M, COLW, PH-2*M, id='cl', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
colR = Frame(M+COLW+GUT, M, COLW, PH-2*M, id='cr', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('Helvetica', 7.5)
    canvas.setFillColor(colors.grey)
    canvas.drawCentredString(PW/2, 30, "%d" % doc.page)
    canvas.drawString(M, 30, "Visión Computacional · Universidad de Tarapacá")
    canvas.drawRightString(PW-M, 30, "Informe final — 2026")
    canvas.restoreState()

doc = BaseDocTemplate(OUT, pagesize=letter,
                      leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=M,
                      title="Cierre del aporte de visión computacional en Adult-Trainer",
                      author="Juan Meneses")
doc.addPageTemplates([
    PageTemplate(id='first', frames=[top_frame, colL1, colR1], onPage=footer),
    PageTemplate(id='rest', frames=[colL, colR], onPage=footer),
])

# ---- estilos ----
def S(name, **kw):
    base = dict(fontName='Times-Roman', fontSize=9, leading=11, alignment=TA_JUSTIFY,
                spaceAfter=4)
    base.update(kw); return ParagraphStyle(name, **base)

st_title = S('title', fontName='Times-Bold', fontSize=16, leading=19, alignment=TA_CENTER, spaceAfter=8)
st_auth  = S('auth', fontSize=11, leading=13, alignment=TA_CENTER, spaceAfter=2)
st_aff   = S('aff', fontName='Times-Italic', fontSize=9, leading=11, alignment=TA_CENTER, spaceAfter=8)
st_abs   = S('abs', fontSize=8.5, leading=10.5, spaceAfter=4)
st_h1    = S('h1', fontName='Times-Bold', fontSize=9.5, leading=12, alignment=TA_CENTER, spaceBefore=8, spaceAfter=3)
st_h2    = S('h2', fontName='Times-BoldItalic', fontSize=9, leading=11, spaceBefore=4, spaceAfter=2)
st_body  = S('body', firstLineIndent=10)
st_eq    = S('eq', alignment=TA_CENTER, fontName='Times-Italic', spaceBefore=3, spaceAfter=3)
st_cap   = S('cap', fontSize=8, leading=10, alignment=TA_CENTER, spaceBefore=2, spaceAfter=6)
st_ref   = S('ref', fontSize=8, leading=9.5, leftIndent=10, firstLineIndent=-10, spaceAfter=2)

flow = []
def P(t, s=st_body): flow.append(Paragraph(t, s))
def H1(n, t): flow.append(Paragraph(("%s.&nbsp;&nbsp;%s" % (n, t.upper())) if n else t.upper(), st_h1))
def H2(t): flow.append(Paragraph(t, st_h2))
def SP(h=4): flow.append(Spacer(1, h))

# ================= BLOQUE SUPERIOR (título + abstract) =================
P("Cierre del aporte de visión computacional en una aplicación de "
  "tele-rehabilitación: validación de calidad de movimiento y extensión a "
  "nuevas posturas terapéuticas", st_title)
P("Juan Meneses", st_auth)
P("Curso de Visión Computacional — Prof. Diego Aracena Pizarro<br/>"
  "Departamento de Ingeniería, Universidad de Tarapacá, Arica, Chile", st_aff)

P("<b>Resumen —</b> En una etapa previa de este trabajo se aportaron tres "
  "mejoras de visión computacional a <i>Adult-Trainer</i>, una aplicación "
  "de tele-rehabilitación heredada que cuenta repeticiones de sentadilla y "
  "flexión a partir de la estimación de pose de MediaPipe: un filtro "
  "temporal OneEuro sobre los <i>landmarks</i> (que redujo el <i>jitter</i> "
  "angular entre 33&nbsp;% y 50&nbsp;% y corrigió el conteo de una flexión "
  "de 14 a 4 repeticiones, verificado con un estudio de ablación "
  "determinista), una máquina de estados que valida la postura inicial y "
  "gestiona la ausencia o multiplicidad de personas, y reglas geométricas "
  "de detección de errores de forma calibradas con datos (cero falsas "
  "alarmas). Este informe reporta el cierre de esa etapa, sin repetir el "
  "detalle ya reportado. Primero, se validan con datos reales dos métricas "
  "de calidad del movimiento que quedaban sin verificar: rango de "
  "movimiento/velocidad angular y asimetría izquierda-derecha; los "
  "umbrales de sentadilla se sostienen con margen amplio, pero se "
  "identifica —sin ocultarlo— que el umbral de asimetría no es válido "
  "para un video grabado en ángulo no frontal, un hallazgo metodológico "
  "sobre las limitaciones de la estimación de pose 2D de una sola cámara. "
  "Segundo, se extiende el sistema con dos posturas terapéuticas "
  "adicionales —sentarse-y-pararse y extensión de rodilla sentado— "
  "fundamentadas en protocolos clínicos publicados para adultos mayores "
  "(Programa de Ejercicios Otago, prueba de <i>sit-to-stand</i> de 30 "
  "segundos, y evidencia reciente de que la estimación de pose 2D es "
  "válida para medir ese movimiento), reutilizando íntegramente la "
  "arquitectura ya validada y continuando la línea de trabajo futuro que "
  "el equipo original del proyecto (2023) dejó planteada. Tercero, una "
  "auditoría de la retroalimentación en vivo encontró y corrigió tres "
  "defectos no relacionados con la lógica de conteo: una inversión en la "
  "indicación visual de dirección del movimiento, una rama de código "
  "inalcanzable en la señalización del estado de sesión, y una excepción "
  "no capturada que podía interrumpir el flujo de cuadros sin aviso.", st_abs)
P("<b>Palabras clave —</b> visión computacional, estimación de pose, "
  "MediaPipe, calidad de movimiento, tele-rehabilitación, ejercicio "
  "terapéutico, Programa Otago, sit-to-stand.", st_abs)

flow.append(FrameBreak())   # pasa a las dos columnas

# ================= I. INTRODUCCIÓN =================
H1("I", "Introducción")
P("La tele-rehabilitación asistida por visión computacional permite que un "
  "adulto mayor ejecute ejercicios pautados frente a una cámara común "
  "mientras el sistema cuenta las repeticiones y entrega retroalimentación, "
  "sin supervisión presencial continua. <i>Adult-Trainer</i> es una "
  "aplicación de este tipo, entregada por un equipo previo en 2023 [5], "
  "que emplea la estimación de pose de MediaPipe [1] para obtener 33 "
  "puntos anatómicos (<i>landmarks</i>) por cuadro y, a partir de los "
  "ángulos articulares, contar sentadillas y flexiones mediante una "
  "máquina de estados sobre el ángulo principal.")
P("En una etapa previa de este trabajo [ver <i>Adult-Trainer — Informe de "
  "avance</i>] se diagnosticó que el <i>jitter</i> de los <i>landmarks</i> "
  "se propagaba a los ángulos y generaba falsos conteos, y se aportaron "
  "tres mejoras integrables sin reescribir la lógica heredada: un filtro "
  "temporal OneEuro [2] sobre los <i>landmarks</i>, una máquina de estados "
  "de sesión, y reglas de detección de errores de forma. Un estudio de "
  "ablación determinista confirmó cuantitativamente el efecto del filtro, "
  "y una comparación con técnicas clásicas de visión (bordes, contornos, "
  "ORB) mostró que ningún método sin conocimiento anatómico aprendido "
  "iguala la robustez del modelo profundo; estos resultados se resumen a "
  "modo de contexto en la Sección&nbsp;IV-A.")
P("Este informe reporta el cierre de esa etapa con tres aportes "
  "adicionales, ninguno de los cuales modifica lo ya implementado: "
  "(i)&nbsp;la validación con datos reales de las métricas de calidad y "
  "simetría del movimiento, que habían quedado sin verificar "
  "(Sección&nbsp;III-A); (ii)&nbsp;la extensión del sistema a dos posturas "
  "terapéuticas adicionales, fundamentadas en protocolos clínicos "
  "publicados y continuando explícitamente la línea de trabajo futuro que "
  "el equipo original dejó planteada en sus conclusiones —<i>“se tiene "
  "planificado a futuro expandir la variedad de ejercicios "
  "disponibles”</i> [5]— (Sección&nbsp;III-B); y (iii)&nbsp;una auditoría "
  "de consistencia de la retroalimentación en vivo que corrigió tres "
  "defectos (Sección&nbsp;III-C).")

# ================= II. MARCO TEÓRICO =================
H1("II", "Marco teórico y trabajo relacionado")
H2("A. Estimación de pose y suavizado temporal")
P("MediaPipe Pose se basa en BlazePose [1], una red convolucional que "
  "regresa la posición de 33 <i>landmarks</i> corporales en tiempo real, "
  "con coordenadas normalizadas y una medida de visibilidad por punto. Al "
  "ser una predicción cuadro a cuadro, no impone coherencia temporal: los "
  "<i>landmarks</i> tiemblan (<i>jitter</i>) incluso con la persona "
  "quieta, ruido que se propaga a los ángulos articulares. En la etapa "
  "previa de este trabajo esto se corrigió aplicando el filtro OneEuro "
  "[2] —un pasa-bajos exponencial cuya frecuencia de corte se adapta a la "
  "velocidad de la señal— sobre las trayectorias de los <i>landmarks</i> "
  "antes de calcular cualquier ángulo; el detalle de la implementación y "
  "su validación cuantitativa se reportó en el informe de avance "
  "anterior y no se repite aquí.")
H2("B. Ejercicio terapéutico en adultos mayores")
P("Más allá de la estimación de pose, qué ejercicios rastrear debe "
  "fundamentarse en protocolos clínicos validados para el público "
  "objetivo, no en preferencia de ingeniería. El Programa de Ejercicios "
  "Otago [6] es un protocolo de fuerza y equilibrio con evidencia, en "
  "ensayos controlados aleatorizados, de reducir caídas en adultos "
  "mayores en más de un tercio; en Chile es promovido por el Servicio "
  "Nacional del Adulto Mayor (SENAMA) —la misma entidad para la que se "
  "desarrolló <i>Adult-Trainer</i> [5]— junto con el programa Vivifrail. "
  "Incluye, entre otros ejercicios de fuerza de tren inferior, "
  "sentarse-y-pararse y extensión de rodilla sentado. El ciclo completo "
  "de sentarse-y-pararse durante 30 segundos es además la base del "
  "<i>30-second chair stand test</i>, parte de la batería de aptitud "
  "física funcional para adultos mayores de Rikli y Jones [7], un "
  "instrumento clínico estándar para cuantificar la fuerza funcional de "
  "piernas en geriatría. La viabilidad de medir cinemáticamente este "
  "movimiento con estimación de pose 2D —y no solo con instrumentación "
  "clínica de laboratorio— fue validada recientemente en adultos mayores "
  "reales por Hwang <i>et al.</i> [8], quienes reportan una concordancia "
  "(ICC) de 0.83&#8211;0.89 entre los ángulos articulares (cadera, "
  "rodilla, tobillo) derivados de pose 2D y una referencia clínica, y de "
  "0.94 en la potencia pico del movimiento.")

# ================= III. METODOLOGÍA =================
H1("III", "Metodología")
P("Todas las mejoras, incluidas las de este informe, se diseñaron como "
  "capas que <i>envuelven</i> la lógica heredada de conteo sin modificar "
  "sus procesadores. La implementación es en Python sobre OpenCV [4] y "
  "MediaPipe [3]. Los tres aportes de la etapa previa —filtro OneEuro, "
  "máquina de estados de sesión (<i>sin persona</i> "
  "&#8594; <i>validando postura</i> &#8594; <i>contando</i> "
  "&#8594; <i>persona perdida</i>, que exige una postura inicial válida "
  "sostenida varios cuadros antes de habilitar el conteo) y detección de "
  "errores de forma (inclinación de tronco en sentadilla, alineación "
  "corporal en flexión, con umbrales calibrados sobre repeticiones "
  "reales)— se dan por establecidos y no se detallan de nuevo aquí; sus "
  "resultados cuantitativos se resumen en la Sección&nbsp;IV-A.")
H2("A. Calidad y simetría de la repetición")
P("Independiente del conteo, se calculan dos métricas de calidad sobre "
  "el mismo ángulo principal: el rango de movimiento (diferencia entre "
  "el máximo y el mínimo del ángulo dentro de la ventana de la "
  "repetición en curso, cerrada exactamente cuando el contador "
  "incrementa) y la velocidad angular instantánea entre cuadros "
  "consecutivos, comparada contra un umbral máximo para señalar "
  "movimiento brusco. Adicionalmente, como la ley de cosenos ya calcula "
  "el ángulo de cada lado del cuerpo por separado (cadera "
  "izquierda/derecha en la sentadilla, codo izquierdo/derecho en la "
  "flexión) para promediarlos, se expone también su diferencia absoluta "
  "como métrica de asimetría, clínicamente relevante como indicador de "
  "compensación de un lado más fuerte o de dolor no diagnosticado en el "
  "otro. Ninguna de las dos métricas modifica la lógica de conteo "
  "heredada. Su validación reutiliza los mismos dos videos y las mismas "
  "repeticiones reales ya procesadas en la etapa previa (ocho "
  "sentadillas, cuatro flexiones, con <i>ground truth</i> ya verificado "
  "visualmente), evitando grabar contenido nuevo solo para esta "
  "validación; los resultados se reportan en la Sección&nbsp;IV-B.")
H2("B. Extensión a nuevas posturas terapéuticas")
P("Con base en los protocolos de la Sección&nbsp;II-B, se extendió el "
  "sistema con dos posturas adicionales, reutilizando la arquitectura de "
  "las secciones anteriores sin introducir mecanismos nuevos. "
  "<i>Sentarse-y-pararse</i> reutiliza exactamente el mismo ángulo de "
  "cadera que la sentadilla (mismos <i>landmarks</i>, misma ley de "
  "cosenos); la diferencia es que el ciclo de repetición arranca en el "
  "extremo de ángulo bajo (sentado, cadera flexionada) en vez del alto "
  "(de pie), por lo que la validación de postura inicial pasa de exigir "
  "un ángulo mínimo a exigir un máximo. <i>Extensión de rodilla "
  "sentado</i> reutiliza el ángulo de rodilla "
  "(cadera&#8211;rodilla&#8211;tobillo) que la sentadilla ya calculaba "
  "internamente para el dibujo del esqueleto sin exponerlo; en esta "
  "postura pasa a ser la métrica principal. A diferencia de la "
  "sentadilla y de sentarse-y-pararse, este ejercicio se prescribe "
  "clínicamente de forma unilateral —una pierna a la vez— [6]; en "
  "consecuencia, la métrica de asimetría de la Sección&nbsp;III-A se "
  "omite a propósito para esta postura, dado que extender una sola "
  "pierna mientras la otra permanece flexionada es la ejecución correcta "
  "y no una compensación a alertar, y se sigue el ángulo de la rodilla "
  "más extendida en cada cuadro para no requerir que el evaluador "
  "indique de antemano qué pierna se está ejercitando.")
H2("C. Auditoría y hardening de la retroalimentación en vivo")
P("Como parte de esta extensión se auditó la consistencia de la "
  "retroalimentación existente para sentadilla y flexión, "
  "encontrándose y corrigiéndose tres defectos no relacionados con la "
  "lógica de conteo. Primero, la flecha de dirección del movimiento en "
  "la interfaz —que indica al paciente si debe subir o bajar— mostraba "
  "el sentido invertido durante buena parte de la repetición en "
  "sentadilla, resultado de reutilizar sin traducir el significado de "
  "los <i>flags</i> internos heredados de la máquina de conteo, cuyo "
  "significado está invertido entre sentadilla y flexión. Segundo, el "
  "semáforo visual del estado de sesión nunca marcaba en amarillo el "
  "estado <i>persona perdida</i> (los cuadros de gracia antes de dar por "
  "perdido el seguimiento), por una rama de código inalcanzable en la "
  "interfaz. Tercero, el cálculo geométrico del ángulo principal (ley de "
  "cosenos) no protegía contra lados de longitud casi nula ni contra el "
  "coseno saliéndose de [&#8722;1,&nbsp;1] por precisión de punto "
  "flotante, lo que podía lanzar una excepción no capturada e "
  "interrumpir silenciosamente el flujo de cuadros de una sesión. Los "
  "tres defectos se corrigieron y se verificaron con pruebas dirigidas, "
  "sin afectar la lógica de conteo.")

# ================= IV. RESULTADOS =================
H1("IV", "Resultados")
H2("A. Resumen del trabajo previo")
P("La Tabla&nbsp;I resume, a modo de contexto, los resultados "
  "cuantitativos ya reportados en la etapa previa de este trabajo; su "
  "detalle metodológico completo (diseño experimental, figuras, tablas "
  "por método) se encuentra en el informe de avance anterior y no se "
  "repite aquí.")

tab0 = Table([
    ["Aporte (etapa previa)", "Resultado clave"],
    ["Filtro OneEuro (L1)", "jitter −33 % a −50 %; "
                            "conteo flexión 14→4"],
    ["Máquina de estados (L5/L6)", "conteo solo con postura válida; "
                                   "bug de vista de perfil corregido"],
    ["Errores de forma (Aporte A)", "0 falsas alarmas sobre reps "
                                    "correctas"],
    ["Clásico vs. profundo", "ningún método clásico iguala la robustez "
                             "de MediaPipe"],
], colWidths=[COLW*0.40, COLW*0.60])
tab0.setStyle(TableStyle([
    ('FONTNAME',(0,0),(-1,-1),'Times-Roman'),('FONTSIZE',(0,0),(-1,-1),7.4),
    ('FONTNAME',(0,0),(-1,0),'Times-Bold'),
    ('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ('LINEABOVE',(0,0),(-1,0),0.8,colors.black),
    ('LINEBELOW',(0,0),(-1,0),0.5,colors.black),
    ('LINEBELOW',(0,-1),(-1,-1),0.8,colors.black),
    ('TOPPADDING',(0,0),(-1,-1),2.5),('BOTTOMPADDING',(0,0),(-1,-1),2.5),
]))
flow.append(KeepTogether([
    Paragraph("TABLA I<br/>Resumen del trabajo previo (detalle en el "
              "informe de avance anterior)", st_cap),
    tab0,
]))
SP(6)

H2("B. Validación de calidad y simetría (L2/L3)")
P("La Tabla&nbsp;II resume el resultado de validar las métricas de "
  "calidad y simetría (Sección&nbsp;III-A) contra sus propios umbrales "
  "heurísticos, por ejercicio. En la sentadilla, las 8 repeticiones "
  "reales se mantienen con margen amplio en las tres métricas — cero "
  "falsas alarmas. En la flexión, el rango de movimiento no presenta "
  "problema, la velocidad angular queda cerca del límite en la primera "
  "repetición (incluye la fase de armado del movimiento) y, de forma "
  "más relevante, el umbral de asimetría de 15° resulta <i>inválido</i> "
  "para este video: las 4 repeticiones correctas (confirmadas "
  "visualmente) disparan la alerta con valores de "
  "28°&#8211;130°. La causa más probable no es una asimetría real de la "
  "persona sino un artefacto de perspectiva: el video no está grabado "
  "en ángulo frontal estricto, por lo que la proyección 2D de MediaPipe "
  "ve los codos izquierdo y derecho a distancia de cámara distinta. No "
  "se ajustó el umbral a ciegas para no sobreajustarlo a un único video "
  "y queda documentado como limitación a resolver con vista frontal "
  "controlada y más sujetos (Sección&nbsp;VI).")

tab_l2l3 = Table([
    ["Ejercicio", "reps", "rango✓", "veloc.✓", "asim.✓"],
    ["Sentadilla", "8", "8/8", "8/8", "8/8"],
    ["Flexión", "4", "4/4", "3/4*", "0/4†"],
], colWidths=[COLW*0.30, COLW*0.14, COLW*0.19, COLW*0.19, COLW*0.18])
tab_l2l3.setStyle(TableStyle([
    ('FONTNAME',(0,0),(-1,-1),'Times-Roman'),('FONTSIZE',(0,0),(-1,-1),7.6),
    ('FONTNAME',(0,0),(-1,0),'Times-Bold'),
    ('ALIGN',(1,0),(-1,-1),'CENTER'),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ('LINEABOVE',(0,0),(-1,0),0.8,colors.black),
    ('LINEBELOW',(0,0),(-1,0),0.5,colors.black),
    ('LINEBELOW',(0,-1),(-1,-1),0.8,colors.black),
    ('TOPPADDING',(0,0),(-1,-1),1.5),('BOTTOMPADDING',(0,0),(-1,-1),1.5),
]))
flow.append(KeepTogether([
    Paragraph("TABLA II<br/>Validación de L2/L3 contra repeticiones reales "
              "(✓ = repeticiones sin falsa alarma / total). *incluye fase de "
              "armado. †artefacto de perspectiva, no asimetría real "
              "(ver texto)", st_cap),
    tab_l2l3,
]))
SP(6)

H2("C. Verificación de las posturas nuevas")
P("Las dos posturas nuevas (Sección&nbsp;III-B) se verificaron con "
  "<i>landmarks</i> sintéticos: un ciclo completo "
  "(sentado&#8594;de&nbsp;pie&#8594;sentado en sentarse-y-pararse; "
  "flexionada&#8594;extendida&#8594;flexionada en extensión de rodilla) "
  "cuenta exactamente una repetición, la validación de postura inicial "
  "rechaza correctamente un inicio en el extremo equivocado, y —para "
  "extensión de rodilla— un ciclo unilateral (una sola pierna se "
  "extiende, la otra permanece flexionada) cuenta igual y no genera "
  "ninguna alerta de asimetría, confirmando la decisión de diseño de la "
  "Sección&nbsp;III-B. Los tres defectos de la Sección&nbsp;III-C se "
  "verificaron con pruebas dirigidas sobre cada condición corregida, sin "
  "alterar el conteo de sentadilla y flexión (Tabla&nbsp;I). A "
  "diferencia de sentadilla y flexión, las posturas nuevas aún no "
  "cuentan con un video propio para una validación visual contra una "
  "repetición real (Sección&nbsp;VI).")

# ================= V. DISCUSIÓN =================
H1("V", "Discusión")
P("El experimento confirma la hipótesis del diagnóstico original: el "
  "<i>jitter</i> de la estimación de pose, y no un error del contador, "
  "era la causa de los conteos espurios, y ningún método clásico de "
  "visión iguala la robustez semántica de un modelo entrenado para "
  "reconocer anatomía humana (resultados detallados en el informe de "
  "avance anterior, resumidos en la Sección&nbsp;IV-A).")
P("La invalidación del umbral de asimetría en la flexión "
  "(Sección&nbsp;IV-B) es un hallazgo metodológico más allá de este "
  "umbral puntual: expone una limitación conocida de la estimación de "
  "pose 2D de una sola cámara —la proyección de un ángulo simétrico en "
  "3D deja de verse simétrica en la imagen si el plano del movimiento no "
  "es frontal a la cámara— y refuerza que un umbral heurístico debe "
  "declararse junto con las condiciones de captura bajo las que se "
  "midió, no como una constante universal. Por otro lado, que las dos "
  "posturas nuevas (Sección&nbsp;III-B) se hayan podido integrar "
  "reutilizando, sin modificar, la máquina de estados, el filtro y las "
  "métricas de calidad —cambiando solo los umbrales y, en extensión de "
  "rodilla, qué <i>landmarks</i> se leen— es evidencia de que el diseño "
  "en capas de la etapa previa generaliza más allá de los dos ejercicios "
  "para los que se concibió originalmente, y no es una solución ajustada "
  "específicamente a sentadilla y flexión.")

# ================= VI. CONCLUSIONES =================
H1("VI", "Conclusiones y trabajo futuro")
P("En una etapa previa de este trabajo se aportaron tres mejoras de "
  "visión computacional a <i>Adult-Trainer</i> —filtro OneEuro, máquina "
  "de estados de sesión y detección de errores de forma— con evidencia "
  "cuantitativa reproducible (Sección&nbsp;IV-A). Este informe cierra "
  "esa etapa con tres aportes adicionales. Se validaron las métricas de "
  "calidad y simetría (L2/L3) con datos reales, confirmando los umbrales "
  "de sentadilla e identificando —sin ocultarlo ni corregirlo a "
  "ciegas— que el umbral de asimetría de flexión no es válido para un "
  "video no grabado en ángulo frontal estricto. Se extendió el sistema "
  "con dos posturas terapéuticas adicionales (sentarse-y-pararse y "
  "extensión de rodilla sentado), fundamentadas en el Programa de "
  "Ejercicios Otago [6] y en la evidencia reciente de que la estimación "
  "de pose 2D es válida para medir cinemáticamente el sit-to-stand en "
  "adultos mayores [8], continuando explícitamente la línea de trabajo "
  "futuro que el equipo original de 2023 dejó planteada [5]. Y se "
  "auditó y corrigió la consistencia de la retroalimentación en vivo "
  "(Sección&nbsp;III-C), sin alterar la lógica de conteo. Como trabajo "
  "futuro queda: grabar un video propio de cada postura nueva para su "
  "validación visual y calibración de umbrales; recalibrar el umbral de "
  "asimetría de la flexión con una vista frontal controlada; validar en "
  "vivo con cámara y usuarios reales, incluyendo repeticiones "
  "deliberadamente defectuosas para confirmar que las alertas de L2/L3 y "
  "de errores de forma disparan cuando corresponde; y completar el "
  "aporte de equilibrio postural (<i>sway</i>), diseñado pero no "
  "implementado por falta de datos temporales para calibrarlo.")

# ================= REFERENCIAS =================
H1("", "Referencias")
refs = [
 "V. Bazarevsky <i>et al.</i>, “BlazePose: On-device Real-time Body Pose Tracking,” "
 "<i>arXiv:2006.10204</i>, 2020.",
 "G. Casiez, N. Roussel y D. Vogel, “1&#8364; Filter: A Simple Speed-based Low-pass "
 "Filter for Noisy Input in Interactive Systems,” en <i>Proc. ACM CHI</i>, 2012, "
 "pp. 2527&#8211;2530.",
 "C. Lugaresi <i>et al.</i>, “MediaPipe: A Framework for Building Perception "
 "Pipelines,” <i>arXiv:1906.08172</i>, 2019.",
 "G. Bradski, “The OpenCV Library,” <i>Dr. Dobb’s Journal of Software "
 "Tools</i>, 2000.",
 "R. Carvajal y M. Sandoval, “Sistema Integral de Información y Retroalimentación "
 "para Mejorar la Ejercitación en Adultos Mayores: ‘Adult Trainer’,” Proyecto de "
 "Título, Depto. de Ingeniería, Universidad de Tarapacá, Arica, Chile, dic. 2023.",
 "A. J. Campbell, M. C. Robertson, M. M. Gardner, R. N. Norton y D. M. Buchner, "
 "“Falls prevention over 2 years: a randomized controlled trial in women 80 years "
 "and older,” <i>Age and Ageing</i>, vol.&nbsp;28, no.&nbsp;6, pp.&nbsp;513&#8211;518, "
 "1999.",
 "R. E. Rikli y C. J. Jones, “Development and validation of a functional fitness "
 "test for community-residing older adults,” <i>Journal of Aging and Physical "
 "Activity</i>, vol.&nbsp;7, pp.&nbsp;129&#8211;161, 1999.",
 "W. Hwang <i>et al.</i>, “Sit-to-Stand Power From 2D Pose Estimation as an "
 "Indicator of Muscle Strength in Older Adults,” <i>Journal of Cachexia, Sarcopenia "
 "and Muscle</i>, 2026, doi: 10.1002/jcsm.70208.",
]
for i, r in enumerate(refs, 1):
    flow.append(Paragraph("[%d]&nbsp;&nbsp;%s" % (i, r), st_ref))

doc.build(flow)
print("OK ->", OUT)
