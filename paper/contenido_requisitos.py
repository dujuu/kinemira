#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contenido acordado con el cliente, en un solo lugar.

POR QUÉ EXISTE (2026-09-08): el Documento de Requisitos y el Acta de Acuerdo
describen el mismo compromiso, pero cada uno tenía su propia copia del texto.
La copia del acta quedó vieja —nombraba a SENAMA como mandante, expandía "HdC"
como Hospital del Carmen y prometía un plan a seis meses— mientras el documento
de requisitos ya estaba corregido. Con dos copias, la deriva es cuestión de
tiempo y termina en un documento firmado que no coincide con el backlog.

Desde acá lo consumen los dos generadores:
  - generar_documento_requisitos.py  → el .docx de la plantilla del ramo
  - generar_acta_acuerdo.py          → el PDF que firma el cliente

Si algo cambia, se cambia UNA vez, acá, y se vuelven a ejecutar los dos.
No importa bibliotecas externas a propósito: así cualquiera de los dos
generadores puede importarlo sin arrastrar dependencias del otro.
"""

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
# Calendario comprometido
#
# Debe coincidir con `redmine/generar_gantt_csv.py` (la carta Gantt) y con los
# sprints cargados en Jira. Si acá dice una fecha y la carta Gantt dice otra,
# el cliente firma algo que el tablero no cumple.
# --------------------------------------------------------------------------

FASE_CERO = (
    "Fase 0",
    "17/08 – 20/09",
    "Levantamiento del problema, alcance, objetivos, requisitos, modelo de "
    "análisis y planificación. Completada.",
)

PLAN_SPRINTS = [
    ("Sprint 1", "21/09 – 04/10",
     "Se cierra el ciclo de datos: los ejercicios se asocian a la rutina, la "
     "cámara evalúa el ejercicio prescrito y cada sesión queda registrada en la "
     "ficha del paciente."),
    ("Sprint 2", "05/10 – 18/10",
     "Cápsulas de entrenamiento: el kinesiólogo compone secuencias con series, "
     "repeticiones y descansos, las asigna a un paciente y dispone de la "
     "biblioteca de ejercicios buscable."),
    ("Sprint 3", "19/10 – 01/11",
     "Ejecución autoguiada: la persona mayor ingresa al sistema y recorre su "
     "cápsula completa por su cuenta, en una interfaz accesible a su perfil."),
    ("Sprint 4", "02/11 – 15/11",
     "Acompañamiento durante el ejercicio —guía por voz, corrección en lenguaje "
     "corriente y refuerzo positivo— y cierre de las deudas de seguridad de las "
     "cuentas."),
    ("Sprint 5", "16/11 – 29/11",
     "Seguimiento clínico: evolución del paciente entre sesiones, observaciones, "
     "plan de mejora y reporte de progreso. El sistema se publica sobre canal "
     "cifrado para poder usarse fuera del box."),
    ("Sprint 6", "30/11 – 14/12",
     "Validación con el kinesiólogo y con personas mayores del programa, "
     "corrección de lo observado, manual de usuario y entrega final."),
]

HITOS_RAMO = [
    ("13/09/2026", "Firma del cliente aceptando los requisitos"),
    ("28/09/2026", "Informe plan de proyecto (avance 1)"),
    ("19/10/2026", "Informe de avance 2"),
    ("09/11/2026", "Informe de avance 3"),
    ("23/11/2026", "Pruebas, análisis de resultados y presentación al cliente"),
    ("30/11/2026", "Entrega técnica y carta de aprobación del cliente"),
    ("07/12/2026", "Informe final"),
    ("14/12/2026", "Feria de proyecto"),
]
