#!/usr/bin/env python3
"""Genera el Documento de Requisitos de Adult-Trainer sobre la plantilla
oficial del ramo (`proyecto 4/FormatoDocumentoRequisitos.docx`).

POR QUÉ ESTE SCRIPT EXISTE (2026-09-08): la primera versión del documento se
rellenó desde un entorno temporal que ya no existe, así que no era
regenerable — cualquier corrección obligaba a rehacer el trabajo a mano. Este
script deja el documento reproducible: se edita el contenido acá, se ejecuta,
y sale el .docx.

QUÉ ACTUALIZA respecto de la versión del 07/09/2026:
  - Recoge el mandato real del cliente (`proyecto 4/base.pdf`), que la versión
    anterior no contemplaba: cápsulas de entrenamiento, refuerzo positivo
    ("felicitando el ejercicio bien realizado") y plan de mejora del paciente.
  - Incorpora a la persona mayor como usuaria del sistema (rol nuevo) y la
    ejecución autoguiada; antes solo existían kinesiólogo y administrador.
  - Corrige el cliente: firma Rodrigo Romo, kinesiólogo y contraparte del
    proyecto según base.pdf, en el contexto del Programa Más Adultos Mayores
    Autovalentes. La versión anterior nombraba a SENAMA como mandante.
  - Corrige el horizonte: el plan es hasta diciembre de 2026, según el
    calendario del ramo, no un plan a seis meses hasta febrero de 2027.
  - Amplía los requisitos funcionales de 15 a 22 y los no funcionales de 8 a
    10, manteniendo la numeración original para no romper la trazabilidad con
    el Modelo de Análisis, que cita esos identificadores.
  - Reformula RFN-2: el segundo factor de autenticación aplica a las cuentas
    clínicas (kinesiólogo y administrador), que acceden a datos de muchos
    pacientes, y no a la persona mayor, para quien sería una barrera de uso
    desproporcionada frente al riesgo — solo accede a lo suyo.

USO:  python generar_documento_requisitos.py
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "proyecto 4" / "FormatoDocumentoRequisitos.docx"
SALIDA = RAIZ / "proyecto 4" / "Documento_Requisitos_AdultTrainer.docx"

# --------------------------------------------------------------------------
# Contenido del documento
# --------------------------------------------------------------------------

NOMBRE_PROYECTO = "Adult-Trainer — Trainer for Senior Citizens (3rd Age)"
EQUIPO = "Juan Meneses, Andrea Navia"
CLIENTE_UNIDAD = (
    "Rodrigo Romo, kinesiólogo — contraparte del proyecto, en el contexto del "
    "Programa Más Adultos Mayores Autovalentes"
)
FECHA = "Arica, Chile — 08 de septiembre de 2026"

RESUMEN = (
    "Adult-Trainer es un sistema de apoyo kinesiológico que evalúa por cámara la "
    "ejecución de ejercicios de personas mayores, contando repeticiones y midiendo "
    "la calidad del movimiento mediante visión computacional, sin sensores ni "
    "dispositivos adicionales. El punto de partida de este proyecto es la etapa de "
    "Visión Computacional cerrada en julio de 2026, que dejó un motor de evaluación "
    "robusto sobre cuatro ejercicios. Esta segunda fase, encargada por el cliente, "
    "extiende ese motor hacia el ciclo clínico completo: cápsulas de entrenamiento "
    "que la persona mayor puede ejecutar de forma autoguiada, retroalimentación "
    "correctiva y motivacional durante el ejercicio, y registro del desempeño que "
    "sustente el seguimiento y el plan de mejora del paciente. Este documento reúne "
    "el contexto, el problema, la solución propuesta y los requisitos a desarrollar."
)

CONTEXTO = (
    "El Programa Más Adultos Mayores Autovalentes atiende a personas mayores con el "
    "objetivo de prevenir la pérdida de funcionalidad: reducir el riesgo de caídas, "
    "la dismovilidad y la atrofia muscular mediante ejercicio supervisado por un "
    "kinesiólogo. La cobertura profesional es limitada, de modo que buena parte del "
    "trabajo depende de que la persona ejercite por su cuenta entre sesiones, sin "
    "que nadie verifique si lo hace y si lo hace bien.\n\n"
    "Adult-Trainer responde a esa necesidad. El sistema pone a la persona frente a "
    "una cámara, reconoce su postura y evalúa el movimiento en tiempo real. El "
    "proyecto se originó en 2023 como prototipo; durante 2026 este mismo equipo "
    "completó una etapa de Visión Computacional que reforzó el motor de evaluación: "
    "suavizado temporal de los puntos anatómicos, medición de calidad y asimetría "
    "de cada repetición, validación de la postura inicial, manejo de persona ausente "
    "o múltiple, detección de errores de forma, y dos posturas nuevas del Programa "
    "Otago. Ese motor, verificado y en funcionamiento, es la base sobre la que se "
    "construye esta etapa.\n\n"
    "Bajo la guía de Rodrigo Romo, kinesiólogo y contraparte del proyecto, esta "
    "segunda fase extiende el sistema hacia lo que el motor todavía no alcanza: la "
    "prescripción de secuencias de entrenamiento, su ejecución autónoma por parte "
    "de la persona mayor, el acompañamiento durante el ejercicio y el seguimiento "
    "clínico del progreso."
)

PROBLEMA = (
    "Aunque el módulo de visión computacional es sólido, el ciclo clínico completo "
    "está cortado en la mitad. El sistema evalúa un ejercicio y muestra el resultado "
    "en pantalla, pero al cerrar esa pantalla el resultado se pierde: ninguna sesión "
    "queda registrada. Las rutinas se crean vacías, porque no existe forma de "
    "asociarles ejercicios concretos, y la pantalla de evaluación no sabe qué "
    "ejercicio ni qué paciente está midiendo. Sin registro no hay historial, y sin "
    "historial no hay seguimiento ni plan de mejora posible.\n\n"
    "A eso se suma lo que el sistema todavía no contempla y el cliente requiere. No "
    "existe el concepto de cápsula de entrenamiento: una secuencia ordenada de "
    "ejercicios con sus series, repeticiones y descansos, que la persona ejecute de "
    "principio a fin. La persona mayor no es usuaria del sistema —solo el "
    "kinesiólogo y el administrador tienen acceso—, de modo que no puede ejercitar "
    "sin que un profesional opere el computador por ella. La retroalimentación es "
    "únicamente visual y únicamente correctiva: no hay guía por voz que permita "
    "seguir el ejercicio sin mirar la pantalla, ni reconocimiento del esfuerzo bien "
    "realizado. Finalmente, el sistema arrastra deudas de seguridad heredadas del "
    "prototipo original —contraseñas sin cifrar y datos sin control de acceso— que "
    "resultan incompatibles con el manejo de información de salud."
)

SOLUCION = (
    "Se propone completar el sistema durante el semestre en curso, con cierre en "
    "diciembre de 2026, organizando el trabajo en seis ciclos quincenales y "
    "construyendo sobre el motor de visión ya implementado, que no se modifica.\n\n"
    "El trabajo se ordena según la dependencia entre partes. Primero se cierra el "
    "ciclo de datos: los ejercicios se asocian a las rutinas, la cámara evalúa el "
    "ejercicio prescrito y cada sesión se registra automáticamente en la ficha del "
    "paciente. Sobre esa base se introduce la cápsula de entrenamiento, que el "
    "kinesiólogo compone con series, repeticiones y descansos, y asigna a un "
    "paciente con vigencia y frecuencia definidas. Luego se incorpora la persona "
    "mayor como usuaria del sistema, con una interfaz accesible a su perfil que le "
    "permite ejecutar su cápsula completa de forma autoguiada, avanzando sola entre "
    "ejercicios. A continuación se agrega el acompañamiento durante el ejercicio: "
    "guía por voz sincronizada con el conteo, correcciones expresadas en lenguaje "
    "corriente y reconocimiento explícito cuando la ejecución es correcta. "
    "Finalmente se entrega al kinesiólogo la vista de evolución del paciente y el "
    "registro de observaciones que sustenta el ajuste del plan, y se cierran las "
    "deudas de seguridad exigidas por el manejo de datos de salud.\n\n"
    "El sistema opera en dos modos complementarios: supervisado, cuando el "
    "kinesiólogo acompaña la sesión en su box, y autoguiado, cuando la persona "
    "mayor ejecuta su cápsula por su cuenta. La validación final se realiza con el "
    "kinesiólogo y con personas mayores del programa antes de la entrega."
)

ALTO_NIVEL = [
    "El sistema debe permitir registrar pacientes junto con su limitación física real.",
    "El sistema debe permitir componer cápsulas de entrenamiento: secuencias ordenadas "
    "de ejercicios con series, repeticiones y descansos, a partir de una biblioteca "
    "categorizada y buscable.",
    "El sistema debe permitir asignar una cápsula a un paciente, con vigencia y "
    "frecuencia definidas.",
    "El sistema debe permitir que la persona mayor ejecute su cápsula de forma "
    "autoguiada, sin que un tercero opere el equipo.",
    "El sistema debe evaluar la ejecución de los ejercicios mediante visión "
    "computacional en tiempo real, usando la cámara del computador.",
    "El sistema debe entregar retroalimentación visual y auditiva durante el "
    "ejercicio, tanto correctiva como de reconocimiento del esfuerzo bien realizado.",
    "El sistema debe registrar automáticamente los resultados de cada sesión en la "
    "ficha del paciente.",
    "El sistema debe permitir al kinesiólogo revisar la evolución del paciente y "
    "ajustar su plan de mejora a partir de esos datos.",
    "El sistema debe proteger los datos de los pacientes mediante contraseñas "
    "cifradas y control de acceso por rol.",
    "El sistema debe funcionar como aplicación web accesible desde un navegador, sin "
    "depender de un sistema operativo específico.",
]

# (id, requisito, descripción)
FUNCIONALES = [
    ("RF-1", "Autenticación por rol",
     "El sistema debe autenticar usuarios con rol Administrador, Kinesiólogo o Persona mayor, "
     "y mostrar a cada uno solo las funciones que le corresponden."),
    ("RF-2", "Gestión de pacientes",
     "El kinesiólogo debe poder crear, editar, listar y eliminar fichas de paciente."),
    ("RF-3", "Registro de limitación física",
     "La ficha del paciente debe capturar su limitación física real, elegida de un catálogo "
     "ampliable, y no un valor fijo por defecto."),
    ("RF-4", "Biblioteca de ejercicios",
     "El sistema debe permitir gestionar ejercicios categorizados por movilidad, fortalecimiento, "
     "equilibrio y flexibilidad, con búsqueda y filtro."),
    ("RF-5", "Composición de rutinas",
     "El kinesiólogo debe poder asociar ejercicios concretos de la biblioteca a la rutina de un "
     "paciente, ordenarlos y editar una rutina existente."),
    ("RF-6", "Evaluación del ejercicio prescrito",
     "El sistema debe cargar en la pantalla de evaluación el ejercicio real de la rutina o cápsula "
     "asignada, no uno fijo en el código."),
    ("RF-7", "Conteo y medición",
     "El sistema debe contar repeticiones, medir ángulos articulares y evaluar rango de movimiento, "
     "velocidad y asimetría izquierda/derecha."),
    ("RF-8", "Detección de errores de forma",
     "El sistema debe advertir errores de postura durante el ejercicio, como inclinación excesiva "
     "del tronco o pérdida de alineación corporal."),
    ("RF-9", "Guía por voz",
     "El sistema debe entregar retroalimentación auditiva sincronizada con el conteo y con las "
     "indicaciones de movimiento, para poder seguir el ejercicio sin mirar la pantalla."),
    ("RF-10", "Registro persistente de evaluaciones",
     "Al finalizar una sesión, el sistema debe guardar automáticamente repeticiones, métricas y "
     "alertas en la ficha del paciente, con fecha y hora."),
    ("RF-11", "Historial y evolución",
     "El sistema debe mostrar el historial de sesiones de un paciente y su evolución en el tiempo, "
     "distinguiendo mejora de deterioro."),
    ("RF-12", "Reporte de progreso",
     "El sistema debe permitir exportar un reporte del progreso de un paciente para compartirlo con "
     "el equipo clínico."),
    ("RF-13", "Gestión de cuentas",
     "El administrador debe poder crear, listar y dar de baja cuentas de usuario, asignando su rol."),
    ("RF-14", "Adaptación por limitación física",
     "El sistema debe advertir cuando se incluye en una cápsula un ejercicio no apto para la "
     "limitación registrada del paciente."),
    ("RF-15", "Selector de cámara",
     "El sistema debe permitir elegir qué cámara usar cuando el equipo tenga más de una conectada."),
    ("RF-16", "Composición de cápsulas de entrenamiento",
     "El kinesiólogo debe poder componer una cápsula: una secuencia ordenada de ejercicios donde "
     "cada uno define series, repeticiones objetivo y tiempo de descanso."),
    ("RF-17", "Asignación de cápsulas",
     "El kinesiólogo debe poder asignar una cápsula a un paciente indicando fecha de inicio, "
     "término y frecuencia semanal, y reutilizar una cápsula existente como plantilla."),
    ("RF-18", "Acceso de la persona mayor",
     "La persona mayor debe poder ingresar al sistema mediante un acceso simple y ver únicamente "
     "la cápsula que tiene vigente."),
    ("RF-19", "Ejecución autoguiada",
     "El sistema debe conducir a la persona mayor a través de su cápsula completa, avanzando "
     "automáticamente de un ejercicio al siguiente, intercalando los descansos con cuenta regresiva "
     "y permitiendo detener la sesión sin perder lo realizado."),
    ("RF-20", "Refuerzo positivo",
     "El sistema debe reconocer explícitamente la ejecución correcta: felicitar la repetición sin "
     "alertas de calidad y destacar el logro al completar un ejercicio."),
    ("RF-21", "Corrección en lenguaje corriente",
     "El sistema debe expresar los errores detectados en lenguaje comprensible para la persona "
     "mayor, mostrando una corrección a la vez."),
    ("RF-22", "Observaciones y plan de mejora",
     "El kinesiólogo debe poder registrar observaciones fechadas sobre el paciente y ajustar la "
     "cápsula asignada a partir de los resultados observados."),
]

NO_FUNCIONALES = [
    ("RFN-1", "Seguridad de credenciales",
     "Las contraseñas deben almacenarse cifradas mediante un resumen criptográfico verificable, "
     "nunca en texto plano."),
    ("RFN-2", "Segundo factor para cuentas clínicas",
     "El acceso de las cuentas con alcance clínico —Kinesiólogo y Administrador, que acceden a datos "
     "de múltiples pacientes— debe exigir un segundo factor de autenticación. No se aplica a la "
     "cuenta de la persona mayor, que accede únicamente a su propia información y para quien un "
     "segundo factor constituiría una barrera de uso desproporcionada frente al riesgo."),
    ("RFN-3", "Tiempo real",
     "La evaluación por cámara debe operar sin degradar la fluidez del video, manteniendo la tasa "
     "de cuadros verificada en las mediciones del proyecto."),
    ("RFN-4", "Portabilidad",
     "El sistema debe ejecutarse desde el navegador en Linux, macOS y Windows, sin depender de "
     "hardware exclusivo ni de un sistema operativo específico."),
    ("RFN-5", "Despliegue reproducible",
     "El backend debe ejecutarse en contenedores, con configuración por variables de entorno y sin "
     "credenciales en el código. Las versiones de las bibliotecas de visión computacional y del "
     "modelo de detección de pose deben estar fijadas, de modo que dos construcciones distintas "
     "produzcan el mismo comportamiento de evaluación."),
    ("RFN-6", "Usabilidad para el público objetivo",
     "La interfaz y la retroalimentación deben ser comprensibles para personas mayores y para "
     "kinesiólogos sin perfil técnico."),
    ("RFN-7", "Trazabilidad",
     "Cada cambio relevante del sistema debe quedar registrado en la bitácora del proyecto, como "
     "sustento del informe final ante el cliente."),
    ("RFN-8", "Disponibilidad de los datos",
     "La información de pacientes, cápsulas y evaluaciones debe persistir entre sesiones y no "
     "depender del estado de una única pantalla abierta."),
    ("RFN-9", "Accesibilidad",
     "Las pantallas dirigidas a la persona mayor deben cumplir criterios verificables de "
     "accesibilidad: contraste suficiente para baja visión, texto legible a distancia de brazo "
     "extendido y un máximo de dos acciones visibles por pantalla."),
    ("RFN-10", "Operación fuera del establecimiento",
     "El sistema debe poder utilizarse desde el domicilio de la persona mayor sobre una conexión "
     "residencial y mediante un canal cifrado, condición necesaria para que el navegador habilite "
     "el uso de la cámara."),
]

ACTA = (
    "Yo, __________________________, en representación de __________________________, "
    "en adelante cliente usuario del proyecto “Adult-Trainer — Trainer for Senior "
    "Citizens (3rd Age)”. Estoy de acuerdo con los requisitos planteados en este "
    "documento y autorizo al equipo de software compuesto por Juan Meneses y Andrea "
    "Navia, ambos estudiantes de la carrera Ingeniería Civil en Computación e "
    "Informática de la Universidad de Tarapacá, el desarrollo del sistema "
    "(subsistema o aplicación) sugerido."
)

# --------------------------------------------------------------------------
# Utilidades de python-docx
# --------------------------------------------------------------------------


def limpiar_parrafo(parrafo):
    """Vacía el texto de un párrafo conservando su formato.

    BUG CORREGIDO (2026-09-07, se conserva la solución): usar `parrafo.runs`
    no basta. En esta plantilla algunos marcadores "Tabla" viven dentro de un
    elemento <w:hyperlink> (referencias cruzadas de Word), y python-docx no
    expone esos runs — el texto quedaba visible en el documento final. Se
    vacían todos los nodos <w:t> descendientes por XML directo.
    """
    for nodo in parrafo._p.iter(qn("w:t")):
        nodo.text = ""


def escribir(parrafo, texto, negrita=False, tamano=None):
    """Reemplaza el contenido de un párrafo por `texto`."""
    limpiar_parrafo(parrafo)
    if parrafo.runs:
        run = parrafo.runs[0]
        run.text = texto
    else:
        run = parrafo.add_run(texto)
    run.bold = negrita
    if tamano:
        run.font.size = Pt(tamano)
    return run


def escribir_bloques(parrafo, texto):
    """Escribe texto con saltos de párrafo en el lugar de `parrafo`."""
    bloques = texto.split("\n\n")
    escribir(parrafo, bloques[0])
    anterior = parrafo
    for bloque in bloques[1:]:
        nuevo = copiar_parrafo_despues(anterior)
        escribir(nuevo, bloque)
        anterior = nuevo
    return anterior


def copiar_parrafo_despues(parrafo):
    """Crea un párrafo nuevo, con el mismo estilo, justo después de `parrafo`."""
    from copy import deepcopy

    nuevo_xml = deepcopy(parrafo._p)
    for nodo in nuevo_xml.findall(qn("w:r")):
        nuevo_xml.remove(nodo)
    parrafo._p.addnext(nuevo_xml)
    from docx.text.paragraph import Paragraph

    nuevo = Paragraph(nuevo_xml, parrafo._parent)
    limpiar_parrafo(nuevo)
    return nuevo


def poner_bordes(tabla):
    """Dibuja los bordes de la tabla por XML.

    El estilo "Table Grid" no está definido en esta plantilla: aplicarlo no
    produce ningún efecto y tampoco lanza error, así que las tablas salían sin
    líneas. Se fijan los bordes explícitamente.
    """
    tblPr = tabla._tbl.tblPr
    bordes = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{lado}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        bordes.append(el)
    tblPr.append(bordes)


def insertar_tabla(doc, parrafo_marcador, encabezados, filas, anchos=None):
    """Reemplaza el párrafo marcador ("Tabla") por una tabla real."""
    limpiar_parrafo(parrafo_marcador)
    tabla = doc.add_table(rows=1, cols=len(encabezados))
    poner_bordes(tabla)

    for celda, texto in zip(tabla.rows[0].cells, encabezados):
        celda.text = ""
        run = celda.paragraphs[0].add_run(texto)
        run.bold = True
        run.font.size = Pt(9)

    for fila in filas:
        celdas = tabla.add_row().cells
        for celda, texto in zip(celdas, fila):
            celda.text = ""
            run = celda.paragraphs[0].add_run(str(texto))
            run.font.size = Pt(9)

    parrafo_marcador._p.addnext(tabla._tbl)
    return tabla


# --------------------------------------------------------------------------
# Generación
# --------------------------------------------------------------------------


def main():
    doc = Document(str(PLANTILLA))
    p = doc.paragraphs

    # --- Portada -----------------------------------------------------------
    escribir(p[9], NOMBRE_PROYECTO, negrita=True)
    escribir(p[18], f"Equipo de Desarrollo: {EQUIPO}")
    escribir(p[20], f"Empresa o Unidad: {CLIENTE_UNIDAD}")
    escribir(p[30], FECHA)

    # --- Resumen -----------------------------------------------------------
    escribir(p[34] if p[34].text.strip() == "" else p[34], RESUMEN)

    # --- Definición del proyecto ------------------------------------------
    escribir_bloques(p[41], CONTEXTO)
    escribir_bloques(p[44], PROBLEMA)
    escribir_bloques(p[47], SOLUCION)

    # --- Tablas de requisitos ---------------------------------------------
    # Se buscan por texto para no depender de índices que se corren al
    # insertar párrafos nuevos en las secciones anteriores.
    marcadores = [q for q in doc.paragraphs if q.text.strip() == "Tabla"]
    if len(marcadores) < 3:
        raise SystemExit(
            f"Se esperaban 3 marcadores 'Tabla' en la plantilla, se encontraron "
            f"{len(marcadores)}. ¿Cambió la plantilla oficial?"
        )

    insertar_tabla(
        doc, marcadores[0], ["N°", "Descripción"],
        [(i, texto) for i, texto in enumerate(ALTO_NIVEL, start=1)],
    )
    insertar_tabla(
        doc, marcadores[1], ["ID", "Requisito", "Descripción"], FUNCIONALES,
    )
    insertar_tabla(
        doc, marcadores[2], ["ID", "Requisito", "Descripción"], NO_FUNCIONALES,
    )

    # --- Acta de acuerdo ---------------------------------------------------
    for q in doc.paragraphs:
        if q.text.strip().startswith("Yo __________"):
            escribir(q, ACTA)
            q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            break
    # El párrafo "Ejemplo" de la plantilla no corresponde al documento final.
    for q in doc.paragraphs:
        if q.text.strip() == "Ejemplo":
            limpiar_parrafo(q)
            break

    doc.save(str(SALIDA))
    print(f"Documento generado: {SALIDA}")
    print(f"  Requisitos de alto nivel: {len(ALTO_NIVEL)}")
    print(f"  Requisitos funcionales:   {len(FUNCIONALES)}")
    print(f"  Requisitos no funcionales:{len(NO_FUNCIONALES)}")


if __name__ == "__main__":
    main()
