::: portada
UNIVERSIDAD DE TARAPACÁ
FACULTAD DE INGENIERÍA
Departamento de Ingeniería en Computación e Informática
Ingeniería Civil en Computación e Informática
:::

# Adult-Trainer — Trainer for Senior Citizens (3rd Age)

**Informe de Avance 1: plan de proyecto**

| | |
|---|---|
| **Integrantes** | Juan Carlos Meneses Muñoz · Andrea Navia |
| **Asignatura** | Proyecto IV |
| **Profesor** | Diego Aracena Pizarro |
| **Cliente** | Hogar de Cristo · Programa Más Adultos Mayores Autovalentes |
| **Contraparte del cliente** | Rodrigo Romo, kinesiólogo |
| **Fecha de entrega** | 7 de octubre de 2026 |

Arica, Chile

<!-- pagebreak -->

## Resumen ejecutivo

Adult-Trainer es una aplicación web que evalúa por cámara la ejecución de ejercicios de personas mayores mediante visión computacional, sin sensores ni dispositivos adicionales. El sistema no parte de cero: fue entregado como prototipo en diciembre de 2023 y, durante 2026, este mismo equipo cerró una etapa de Visión Computacional que dejó un motor de evaluación verificado. En Proyecto IV, el cliente real es Hogar de Cristo, a través del kinesiólogo Rodrigo Romo, y el encargo es extender ese motor hasta el ciclo clínico completo: cápsulas de entrenamiento, ejecución autoguiada por la persona mayor, acompañamiento con voz y refuerzo positivo, y seguimiento del progreso.

Este informe cubre las semanas 1 a 5 del ramo. Como el proyecto ya existía, la pauta se adaptó: las secciones de análisis describen lo que ya está implementado como hecho y lo que falta como planificado. Los hitos principales son:

- Se levantaron **22 requisitos funcionales y 10 no funcionales**, agrupados en **cinco subsistemas**, con trazabilidad a un backlog de **44 historias y 174 puntos** distribuidos en **seis sprints quincenales** que cierran el 14 de diciembre de 2026.
- El cliente firmó los requisitos. Falta adjuntar el documento firmado (sección 14).
- Todos los diagramas se elaboraron con la skill `diagram-design` en la variante minimal light.
- Lo que no está resuelto se marca `[PENDIENTE: …]` y se lista en el Anexo B.

<!-- pagebreak -->

## Índice de contenidos

1. Descripción del cliente y contexto del proyecto
2. Planteamiento del problema
3. Solución: alternativas y elección
4. Título, alcances y objetivos
5. Metodología de desarrollo de cara al cliente
6. Carta Gantt
7. Requerimientos
8. Modelo de contexto
9. Modelo de casos de uso
10. Diagramas de interacción, estados y despliegue
11. BPM de la propuesta
12. Prototipo y secuencia de interfaces
13. Herramientas a utilizar
14. Validación con el cliente
15. Conclusiones
- Anexo A. Equivalencia de identificadores de requisitos
- Anexo B. Pendientes

<!-- pagebreak -->

## 1. Descripción del cliente y contexto del proyecto

### 1.1 El cliente

El cliente es **Hogar de Cristo**. El proyecto se desarrolla para su **Programa Más Adultos Mayores Autovalentes**, con **Rodrigo Romo**, kinesiólogo, como contraparte y guía del proyecto. Él fue quien firmó los requisitos y validará el producto (sección 14). Esto quedó registrado en la carta del cliente del 28 de agosto de 2026 (`PLAN-KINE-ADULTO-MAYOR.pdf`) y en el Acta de Acuerdo.

Una salvedad de trazabilidad: la carta original escribía «Sename», y el prototipo de 2023 se construyó para SENAMA. Esa institución ya no participa en el proyecto. El equipo lo corrigió en los documentos de análisis (commit `a88bfce`, 09/09/2026). La interfaz del sistema todavía muestra la marca SENAMA (sección 12).

### 1.2 El programa y su propósito

El Programa Más Adultos Mayores Autovalentes atiende a personas mayores con el objetivo de **prevenir la pérdida de funcionalidad**. Según la carta del cliente, el foco está en cuatro riesgos:

- las caídas,
- la dismovilidad,
- la atrofia muscular,
- las lesiones por úlceras.

La herramienta con que el programa los enfrenta es el **ejercicio supervisado por un kinesiólogo**. El objetivo declarado del proyecto en la carta es «ejercicios y control kinesiológico». La cobertura profesional es limitada, por lo que buena parte del trabajo depende de que la persona ejercite por su cuenta entre sesiones (Acta de Acuerdo, sección «Contexto»).

`[PENDIENTE: datos institucionales del programa que no constan en el repositorio: sede o ciudad de operación, número de personas atendidas, número de kinesiólogos, frecuencia de sesiones y fuente citable sobre Hogar de Cristo.]`

### 1.3 Contexto del ambiente del proyecto

El proyecto tiene una historia previa que condiciona todo el análisis. La tabla siguiente la reconstruye con fechas del historial git de los dos repositorios y de los documentos del equipo.

| Fecha | Hito | Fuente |
|---|---|---|
| Diciembre de 2023 | Un equipo anterior de la UTA entrega Adult-Trainer como prototipo para SENAMA (informe «Sistema Integral de Información y Retroalimentación para Mejorar la Ejercitación en Adultos Mayores»). | Commit `01e7b5a`; informe de diagnóstico |
| 06/07/2026 | Se retoma el proyecto: control de versiones, corrección de dependencias y migración de MediaPipe a la Tasks API. | `docs/registro_cambios.md` |
| 07/07/2026 | Portabilidad a Linux, captura de cámara en el navegador, dockerización y recreación de la base de datos con Supabase local. | Commits `5f1f618`, `c459fa1`, `a6f9670` |
| 09/07 – 29/07/2026 | Etapa de Visión Computacional (L1 a L6 y Aporte A): filtro OneEuro, calidad y asimetría, máquina de estados de sesión, errores de forma y dos posturas del Programa Otago. | Commit `2ea3680`; registro de cambios |
| 17/08/2026 | Inicio de Proyecto IV. | Plan del profesor |
| 28/08/2026 | Carta del cliente con el encargo de la segunda fase. | `base.pdf` |
| 02/09 – 09/09/2026 | Diagnóstico, análisis del problema, Acta de Acuerdo, backlog (Jira), carta Gantt (Redmine) y trazabilidad de requisitos. | Commits `4e53bfa` a `a88bfce` |
| 08/09/2026 | Se congela la cadena de visión: versiones fijadas, imagen base por digest y verificación del modelo de pose. | Commit `509168a` |

### 1.4 Restricciones del ambiente

- **Usuario final.** Persona de setenta años o más, con cámara web común, sin marcadores ni calibración previa (análisis del problema, versión A).
- **Infraestructura.** El cliente no dispone de servidor. La instalación prevista es local, en el computador del cliente (sección 10.5).
- **Sistemas operativos.** El sistema debe funcionar en Linux, macOS y Windows desde el navegador (RNF-04).
- **Datos sensibles.** Se manejan datos de salud. Esto obliga a cifrar contraseñas, controlar el acceso por rol y proteger el canal (RNF-01, RNF-02, RNF-10).

<!-- pagebreak -->

## 2. Planteamiento del problema

### 2.1 El problema

El adulto mayor necesita ejercitarse porque dejar de moverse lo deteriora. Pero ejercitarse sin supervisión es riesgoso a esa edad, y no hay kinesiólogos suficientes para acompañar cada repetición. La indicación clínica existe; la supervisión no alcanza. Entre una sesión y la siguiente, el sistema de salud no sabe si la persona ejercitó, cuánto, ni si lo hizo de forma que ayude o que lesione.

El problema se descompone en tres capas:

| Capa | En qué consiste | Por qué importa |
|---|---|---|
| Clínica | La inactividad produce dismovilidad, atrofia y caídas; el ejercicio mal ejecutado produce la lesión que se quería evitar. | En esta población el ejercicio incorrecto no es neutro. |
| Operacional | El ejercicio se prescribe en el centro pero se ejecuta lejos del kinesiólogo. | Ahí ocurre casi todo el ejercicio, sin observación. |
| De información | El profesional no tiene registro objetivo de qué hizo el paciente, cuánto ni con qué calidad. | La progresión se ajusta por lo que el paciente recuerda. |

### 2.2 Quién sufre el problema

| Actor | Qué le duele | Cómo se manifiesta hoy |
|---|---|---|
| Persona mayor | No saber si lo está haciendo bien; nadie la corrige. | Abandona el programa o insiste con una técnica que puede lesionarla. |
| Kinesiólogo | No poder estar en todas partes; su tiempo se consume supervisando repeticiones. | Evalúa el avance con lo que el paciente recuerda, no con lo que hizo. |
| Programa | Financiar una intervención cuyo efecto no puede medir paciente por paciente. | La adherencia se pierde en silencio y no queda rastro. |

### 2.3 Estado del sistema heredado

El sistema existe, pero es un prototipo demostrativo. El diagnóstico técnico de julio de 2026 y la revisión posterior del código muestran dónde se corta el ciclo clínico:

- **Los resultados no se guardan.** La tabla `Registros` existe en la base de datos, pero ninguna ruta del controlador escribe en ella; las repeticiones contadas se pierden al cerrar la pantalla.
- **El ejercicio no viene de la rutina.** La pantalla de cámara ofrece un selector manual de ejercicio y no recibe qué prescribió el kinesiólogo. Además, las rutinas se crean vacías porque no existe la relación rutina–ejercicio.
- **No existen las cápsulas de entrenamiento.** Esta es la unidad de trabajo que pide el cliente: secuencias ordenadas de ejercicios con series, repeticiones y descansos.
- **La persona mayor no es usuaria.** Solo existen los roles Administrador y Kinesiólogo; sin un profesional operando el computador, la persona mayor no puede ejercitar.
- **La retroalimentación es solo del motor.** Existe una guía por voz básica, pero no está sincronizada con una cápsula ni hay refuerzo positivo ni corrección en lenguaje corriente.
- **Hay deuda de seguridad.** Las contraseñas se almacenan y comparan en texto plano, y el esquema de datos no aplica control de acceso por fila.

### 2.4 Lo que la etapa de Visión Computacional ya resolvió

El motor de visión no es el problema. Está cerrado, medido y documentado:

- **Ruido de la estimación.** El filtro OneEuro redujo el jitter entre 33 % y 50 %. En un video de 4 flexiones reales, el conteo pasó de 14 a 4.
- **Robustez del conteo.** Una máquina de estados de sesión exige una postura inicial válida antes de contar.
- **Errores de forma.** Se detectan la inclinación del tronco y la pérdida de alineación, con umbrales calibrados sobre repeticiones reales y 0 falsas alarmas.
- **Calidad y simetría.** Se miden rango de movimiento, velocidad y asimetría por repetición.
- **Posturas nuevas.** Se agregaron sentarse y pararse, y extensión de rodilla sentado (Programa Otago).

Estos resultados provienen de `docs/registro_cambios.md`, `docs/ablacion/` y del análisis del problema (síntesis).

### 2.4.1 Alcance de esa evidencia

Todo lo anterior se verificó con video grabado o con puntos anatómicos sintéticos, no con adultos mayores del programa frente a la cámara. Las alertas de calidad nunca se probaron con repeticiones deliberadamente mal ejecutadas. Este vacío está registrado como historia HU-33 (Sprint 5).

### 2.5 Implicancias

- **Clínicas.** Sin registro no hay historial, y sin historial no hay seguimiento ni plan de mejora. Este es el único criterio de éxito que el equipo considera válido: que el kinesiólogo pueda tomar una decisión clínica sobre un paciente a partir de lo que el sistema registró, sin haber estado presente.
- **Operacionales.** Si la persona mayor no puede usar el sistema sola, el ejercicio autónomo sigue sin supervisión, que es el problema original.
- **De seguridad y datos.** Con datos de pacientes reales de por medio, las deudas heredadas dejan de ser deuda técnica y pasan a ser un impedimento para operar con responsabilidad.
- **De continuidad.** El riesgo del proyecto no es técnico. Es repetir la historia de 2023: entregar algo que se ve bien en la demostración y no deja registro sobre el cual decidir.

<!-- pagebreak -->

## 3. Solución: alternativas y elección

El equipo comparó tres alternativas con los mismos criterios. Una cuarta opción, basada en sensores o dispositivos vestibles, se descartó de entrada porque contradice la restricción del cliente de trabajar solo con cámara común. La comparación es cualitativa, sobre el plazo real de 17 semanas y el estado actual del repositorio.

| Criterio | A. Extender el sistema existente (elegida) | B. Reescribir el sistema desde cero | C. Seguimiento manual, sin visión computacional |
|---|---|---|---|
| Descripción | Mantener Flask, MediaPipe y Supabase; cerrar el ciclo clínico y agregar cápsulas, persona mayor, voz, seguimiento y seguridad. | Diseñar una arquitectura nueva (por ejemplo, API más aplicación cliente separada) y reimplementar la evaluación. | Formulario o planilla en que el paciente o el kinesiólogo anotan lo que se ejecutó. |
| Costo | Bajo: no requiere licencias; se reutilizan motor y datos. | Alto: se repite trabajo ya hecho y verificado. | Bajo. |
| Complejidad | Media: integrar cinco frentes sobre un motor que no se modifica. | Alta: se reintroduce riesgo en el motor. | Baja. |
| Plazo | Cabe en 17 semanas, en 6 sprints con 174 puntos. | No cabe con margen para validar con el cliente. | Cabe, pero entrega poco. |
| Cumple el mandato del cliente | Sí: cápsulas, refuerzo positivo y plan de mejora sobre evaluación por cámara. | Sí, en teoría, si se termina. | No: no observa la ejecución. |
| Riesgo principal | Deuda heredada en el controlador y en el esquema de datos. | Llegar a diciembre sin el mismo nivel de calidad en el motor. | Repite el problema actual: depende de la memoria del paciente. |
| Viabilidad | **Alta** | Baja | Alta, pero insuficiente |

### 3.1 Justificación de la alternativa elegida

La alternativa A es la más viable por cuatro razones:

1. **El motor está verificado y reproducible.** El 08/09/2026 se congelaron las versiones (OpenCV 5.0.0, MediaPipe 0.10.35, NumPy 2.5.1, Flask 3.1.3), la imagen base por digest y el modelo de pose por suma SHA-256, de modo que dos construcciones producen el mismo comportamiento de evaluación (RNF-05).
2. **Lo que falta es el ciclo, no la visión.** Los cuatro frentes abiertos (persistencia, cápsulas, persona mayor, seguridad) se construyen alrededor del motor sin modificarlo.
3. **El plan está dimensionado.** El backlog de 44 historias y 174 puntos reparte entre 25 y 31 puntos por sprint, con trazabilidad a los requisitos que comprueba `paper/verificar_coherencia.py`.
4. **La alternativa C no resuelve el dolor del cliente.** Un registro manual mantiene al kinesiólogo «ciego» respecto de la ejecución real.

La solución elegida es la que el repositorio implementa: una aplicación web Flask con WebSocket, MediaPipe para la pose y Supabase (PostgreSQL) para los datos, desplegada en contenedor (sección 13).

### 3.2 Modos de operación

El sistema opera en dos modos complementarios: **supervisado**, cuando el kinesiólogo acompaña la sesión en su box, y **autoguiado**, cuando la persona mayor ejecuta su cápsula por su cuenta (Acta de Acuerdo).

<!-- pagebreak -->

## 4. Título, alcances y objetivos

### 4.1 Título del proyecto

**Adult-Trainer — Trainer for Senior Citizens (3rd Age): sistema web de evaluación por visión computacional para el ejercicio autoguiado y el seguimiento kinesiológico de personas mayores.**

### 4.2 Alcances

**El proyecto incluye:**

- La gestión de pacientes con su limitación física real y de una biblioteca de ejercicios categorizada y buscable.
- La composición de cápsulas de entrenamiento y su asignación a pacientes con vigencia y frecuencia.
- El acceso de la persona mayor y la ejecución autoguiada de su cápsula completa.
- La evaluación por cámara en tiempo real: conteo, ángulos, rango, velocidad, asimetría y errores de forma.
- La retroalimentación visual y auditiva, correctiva y de refuerzo positivo.
- El registro automático de cada sesión y la vista de evolución, observaciones, plan de mejora y reporte de progreso.
- La seguridad de datos de salud: contraseñas cifradas, segundo factor para cuentas clínicas y control de acceso por rol.
- El despliegue en contenedor, la validación con el cliente y el manual de usuario.

**El proyecto no incluye:**

- **Modificar el motor de visión.** Está congelado y verificado; solo se consume (Acta de Acuerdo).
- **Equilibrio y riesgo de caída (sway).** Se decidió no implementarlo por falta de datos temporales y de un estándar de referencia para calibrar un umbral (`docs/trabajo_futuro.md`).
- **Sensores, marcadores o hardware adicional.** El sistema opera con cámara web común.
- **Aplicación móvil nativa.** El sistema es una aplicación web accesible desde el navegador.
- **Un servidor de alojamiento remoto.** No hay servidor; la instalación prevista es local. El acceso desde el domicilio queda como escenario pendiente (sección 10.5).
- **Validación clínica formal de los umbrales o del efecto terapéutico.** El proyecto valida que el kinesiólogo pueda decidir con lo registrado, no la eficacia clínica del programa. Esta exclusión es criterio del equipo. `[PENDIENTE: confirmar con el cliente.]`

### 4.3 Objetivo general

Desarrollar e implementar, entre el 17 de agosto y el 14 de diciembre de 2026, un sistema web que permita a personas mayores del Programa Más Adultos Mayores Autovalentes ejecutar de forma autoguiada cápsulas de entrenamiento evaluadas por visión computacional, y al kinesiólogo prescribirlas y hacer el seguimiento de su ejecución.

### 4.4 Objetivos específicos

| N.º | Objetivo (verificable) | Sprint | Requisitos |
|---|---|---|---|
| OE-1 | Cerrar el ciclo de datos: asociar ejercicios a las rutinas, evaluar en cámara el ejercicio prescrito y guardar automáticamente cada sesión, comprobando que un resultado persiste al reabrir la ficha. | 1 | RF-05, RF-06, RF-10 |
| OE-2 | Implementar las cápsulas de entrenamiento: componerlas con series, repeticiones y descansos, asignarlas con vigencia y frecuencia, y buscar en la biblioteca de ejercicios. | 2 | RF-03, 04, 16, 17 |
| OE-3 | Habilitar el acceso de la persona mayor y su ejecución autoguiada de una cápsula completa, con una interfaz que cumpla los criterios de accesibilidad definidos. | 3 | RF-18, RF-19, RNF-09 |
| OE-4 | Incorporar el acompañamiento durante el ejercicio: guía por voz sincronizada con el conteo, corrección en lenguaje corriente y refuerzo positivo. | 4 | RF-09, RF-20, RF-21 |
| OE-5 | Proteger los datos de salud mediante contraseñas cifradas, segundo factor en las cuentas clínicas y control de acceso por rol. | 4 | RF-01, RNF-01, RNF-02 |
| OE-6 | Entregar el seguimiento clínico: evolución del paciente, observaciones, plan de mejora y reporte exportable, con el sistema operable sobre canal cifrado. | 5 y 6 | RF-11, 12, 14, 22, RNF-10 |
| OE-7 | Validar el sistema con el kinesiólogo y con personas mayores del programa, corregir lo observado y entregar el manual de usuario y el informe final. | 6 | RNF-06, RNF-07 |

**Coherencia con el título.** Cada elemento del título (sistema web, visión computacional, ejercicio autoguiado, seguimiento kinesiológico) tiene al menos un objetivo específico que lo cubre.

<!-- pagebreak -->

## 5. Metodología de desarrollo de cara al cliente

### 5.1 Metodología adoptada

El equipo trabaja con **Scrum**, con el backlog en Jira (proyecto `SCRUM`, `adult-treiner.atlassian.net`) y la carta Gantt en Redmine (`pomerape.uta.cl/redmine`, 57 peticiones). Se justifica por tres razones:

- **Dependencias.** El trabajo tiene dependencias claras entre partes: primero el ciclo de datos, luego las cápsulas, luego la persona mayor, luego el acompañamiento.
- **Cliente sin especificación cerrada.** La carta del cliente da el mandato, pero no lista el protocolo de ejercicios ni cómo operará la persona mayor. Esa incertidumbre se resuelve iterando.
- **Trabajo pequeño e incremental.** Un equipo de dos personas necesita ciclos cortos y visibles.

`[PENDIENTE: confirmar los roles Scrum (Product Owner y Scrum Master) y quién ejerce la voz del cliente en cada revisión.]`

**Estado real.** La planificación en Jira y Redmine está cargada. Las ceremonias de Scrum (planificación, revisión y retrospectiva) todavía no comienzan. Las instancias de validación con el cliente se concentran desde fines de noviembre (sección 5.3).

### 5.2 Ciclos y entregables

El trabajo se organiza en una fase inicial completada y seis sprints quincenales. Las fechas coinciden con la carta Gantt y el tablero de seguimiento.

| Ciclo | Fechas | Entregable comprometido | Historias | Puntos |
|---|---|---|---|---|
| Fase 0 | 17/08 – 20/09 | Levantamiento, alcance, requisitos, modelo de análisis y planificación. **Completada.** | — | — |
| Sprint 1 | 21/09 – 04/10 | Ciclo de datos: ejercicio de la rutina evaluado en cámara y sesión registrada en la ficha. | 7 | 28 |
| Sprint 2 | 05/10 – 18/10 | Cápsulas: composición, asignación y biblioteca de ejercicios buscable. | 9 | 31 |
| Sprint 3 | 19/10 – 01/11 | Ejecución autoguiada: acceso de la persona mayor y recorrido de su cápsula. | 7 | 31 |
| Sprint 4 | 02/11 – 15/11 | Voz, corrección en lenguaje corriente, refuerzo positivo y seguridad de cuentas. | 9 | 31 |
| Sprint 5 | 16/11 – 29/11 | Seguimiento clínico y canal cifrado. | 7 | 28 |
| Sprint 6 | 30/11 – 14/12 | Validación con el cliente, manual de usuario y entrega final. | 5 | 25 |
| **Total** | | | **44** | **174** |

Los sprints 1 y 2 están detallados hasta el nivel exigido por la Definition of Ready, con subtareas. Los sprints 3 a 6 llevan descripción y criterios de aceptación, y se detallan en el refinamiento de su propio sprint; así se evita planificar hoy trabajo de noviembre que luego se descartaría.

### 5.3 Instancias de validación con el cliente

| Instancia | Fecha | Estado |
|---|---|---|
| Firma de los requisitos por el cliente | Hito previsto el 13/09/2026 | **Realizada.** `[PENDIENTE: fecha real y copia del documento firmado.]` |
| Presentación del producto al cliente y pruebas | 23/11/2026 (semana 14) | Planificada |
| Carta de aprobación del cliente | 30/11/2026 (semana 15) | Planificada |
| Pruebas con el kinesiólogo y personas mayores reales (HU-34) | Sprint 6 (30/11 – 14/12); se recomienda adelantar una versión reducida con una persona al cerrar el Sprint 3 | Planificada |
| Feria de proyecto | 14/12/2026 | Planificada |

`[PENDIENTE: definir revisiones intermedias con el cliente al cierre de cada sprint; hoy solo constan las instancias de noviembre.]`

<!-- pagebreak -->

## 6. Carta Gantt

![Figura 1. Carta Gantt de Adult-Trainer (17/08 – 14/12/2026).](diagramas/gantt-avance1.png)

Las barras sólidas corresponden a trabajo realizado y las punteadas a trabajo planificado; a la fecha de este informe ningún sprint se ha ejecutado. La línea vertical marca el 30/09/2026.

### 6.1 Trabajo realizado (fechas sacadas del historial git y de los documentos)

| Tarea | Inicio | Fin | Fuente |
|---|---|---|---|
| Control de versiones y portabilidad del prototipo | 06/07/2026 | 07/07/2026 | `registro_cambios.md`; commits `5f1f618`, `c459fa1`, `a6f9670` |
| Etapa de Visión Computacional (L1–L6, Aporte A) | 09/07/2026 | 29/07/2026 | commit `2ea3680` |
| Fase 0: análisis y planificación | 17/08/2026 | 20/09/2026 | Acta de Acuerdo; Redmine #6189 |
| Carta del cliente | — | 28/08/2026 | `base.pdf`; análisis del problema |
| Diagnóstico, Acta, backlog y carga a Jira y Redmine | 02/09/2026 | 09/09/2026 | commits `4e53bfa` a `a88bfce` |
| Congelamiento de la cadena de visión | — | 08/09/2026 | commit `509168a` |

### 6.2 Trabajo planificado

| Tarea | Inicio | Fin | Estado |
|---|---|---|---|
| Sprint 1: ciclo de datos | 21/09/2026 | 04/10/2026 | Planificado |
| Sprint 2: cápsulas | 05/10/2026 | 18/10/2026 | Planificado |
| Sprint 3: ejecución autoguiada | 19/10/2026 | 01/11/2026 | Planificado |
| Sprint 4: acompañamiento y seguridad | 02/11/2026 | 15/11/2026 | Planificado |
| Sprint 5: seguimiento clínico | 16/11/2026 | 29/11/2026 | Planificado |
| Sprint 6: validación y cierre | 30/11/2026 | 14/12/2026 | Planificado |

### 6.3 Hitos del ramo

| Clave | Fecha | Hito |
|---|---|---|
| A1 | 07/10/2026 | Informe de Avance 1: plan de proyecto (este documento). El Acta de Acuerdo y el plan del profesor lo ubican en la semana 6, con fecha original 28/09; el equipo entrega el 07/10. |
| A2 | 19/10/2026 | Informe de Avance 2 |
| A3 | 09/11/2026 | Informe de Avance 3 |
| P | 23/11/2026 | Pruebas, análisis de resultados y presentación al cliente |
| C | 30/11/2026 | Entrega técnica y carta de aprobación del cliente |
| IF | 07/12/2026 | Informe final |
| F | 14/12/2026 | Feria de proyecto |

**Reparto de esfuerzo.** Andrea: 86 puntos; Juan: 78 puntos; ambos en conjunto: 10 puntos.

<!-- pagebreak -->

## 7. Requerimientos

Los requisitos provienen del Acta de Acuerdo firmada con el cliente (`paper/contenido_requisitos.py`). Se normalizaron los identificadores al formato de la pauta: `RF-01…RF-22` y `RNF-01…RNF-10`. El Anexo A da la equivalencia con los identificadores usados en Jira y Redmine.

### 7.1 Documento de requisitos de alto nivel

**Características principales del sistema.** Adult-Trainer es un sistema de apoyo kinesiológico que evalúa por cámara la ejecución de ejercicios de personas mayores, cuenta repeticiones y mide la calidad del movimiento, sin sensores ni dispositivos adicionales. Los requisitos de alto nivel acordados con el cliente son:

1. Registrar pacientes junto con su limitación física real.
2. Componer cápsulas de entrenamiento a partir de una biblioteca categorizada y buscable.
3. Asignar una cápsula a un paciente, con vigencia y frecuencia definidas.
4. Permitir que la persona mayor ejecute su cápsula de forma autoguiada, sin que un tercero opere el equipo.
5. Evaluar la ejecución mediante visión computacional en tiempo real, con la cámara del computador.
6. Entregar retroalimentación visual y auditiva, correctiva y de reconocimiento del esfuerzo bien realizado.
7. Registrar automáticamente los resultados de cada sesión en la ficha del paciente.
8. Permitir al kinesiólogo revisar la evolución y ajustar el plan de mejora.
9. Proteger los datos con contraseñas cifradas y control de acceso por rol.
10. Funcionar como aplicación web accesible desde un navegador, sin depender de un sistema operativo.

**Alcance del ambiente del software: sistema y subsistemas.** El sistema se descompone en cinco subsistemas más una base de datos compartida (Figura 3, sección 8):

| ID | Subsistema | Responsabilidad | Estado |
|---|---|---|---|
| SS-01 | Cuentas y acceso | Autenticación por rol, gestión de cuentas, acceso de la persona mayor, cifrado de contraseñas y segundo factor. | Parcial: login de Administrador y Kinesiólogo |
| SS-02 | Gestión clínica | Pacientes, limitación física, biblioteca de ejercicios, rutinas y cápsulas, asignación. | Parcial: CRUD de pacientes, ejercicios y rutinas vacías |
| SS-03 | Evaluación por visión | Detección de pose, conteo, ángulos, calidad, asimetría, errores de forma y selector de cámara. | **Implementado** (excepto ejercicio prescrito) |
| SS-04 | Acompañamiento en sesión | Ejecución autoguiada, guía por voz, corrección en lenguaje corriente y refuerzo positivo. | Parcial: voz básica |
| SS-05 | Seguimiento y reportes | Registro de sesiones, historial, evolución, observaciones, plan de mejora y reporte. | Planificado |

### 7.2 Requisitos funcionales

**Regla de prioridad.** Los documentos del proyecto no asignan prioridad. La tabla la deriva del sprint en que se comienza a construir cada requisito: Sprints 1 y 2, **Alta**; Sprints 3 y 4, **Media**; Sprints 5 y 6, **Baja**. Lo que ya está implementado en la base se marca **Alta**, por ser el núcleo del sistema. `[PENDIENTE: validar la prioridad con el cliente.]`

| ID | Requisito | Descripción | Subsistema | Prioridad | Estado | Historias |
|---|---|---|---|---|---|---|
| RF-01 | Autenticación por rol | Autenticar usuarios con rol Administrador, Kinesiólogo o Persona mayor y mostrar a cada uno solo las funciones que le corresponden. | SS-01 | Media | Parcial (falta rol Persona mayor) | HU-12, HU-30 |
| RF-02 | Gestión de pacientes | El kinesiólogo crea, edita, lista y elimina fichas de paciente. | SS-02 | Alta | Parcial | HU-37 |
| RF-03 | Registro de limitación física | La ficha captura la limitación física real, elegida de un catálogo ampliable, y no un valor por defecto. | SS-02 | Alta | Planificado (Sprint 2) | HU-06 |
| RF-04 | Biblioteca de ejercicios | Gestionar ejercicios categorizados por movilidad, fortalecimiento, equilibrio y flexibilidad, con búsqueda y filtro. | SS-02 | Alta | Parcial (CRUD sin categorías ni búsqueda) | HU-07, HU-37 |
| RF-05 | Composición de rutinas | Asociar ejercicios de la biblioteca a la rutina de un paciente, ordenarlos y editar una rutina existente. | SS-02 | Alta | Planificado (Sprint 1) | HU-01, HU-02 |
| RF-06 | Evaluación del ejercicio prescrito | La pantalla de evaluación carga el ejercicio real de la rutina o cápsula asignada, no uno elegido a mano ni fijo en el código. | SS-03 | Alta | Planificado (Sprint 1) | HU-03, HU-17 |
| RF-07 | Conteo y medición | Contar repeticiones, medir ángulos articulares y evaluar rango de movimiento, velocidad y asimetría izquierda–derecha. | SS-03 | Alta | Implementado | HT-03 |
| RF-08 | Detección de errores de forma | Advertir errores de postura, como inclinación excesiva del tronco o pérdida de alineación. | SS-03 | Alta | Implementado; validación con repeticiones defectuosas pendiente | HT-03, HU-33 |
| RF-09 | Guía por voz | Retroalimentación auditiva sincronizada con el conteo y con las indicaciones, para seguir el ejercicio sin mirar la pantalla. | SS-04 | Media | Parcial (voz básica ya implementada) | HU-18, HU-22 |
| RF-10 | Registro persistente de evaluaciones | Al finalizar una sesión, guardar automáticamente repeticiones, métricas y alertas con fecha y hora. | SS-05 | Alta | Planificado (Sprint 1) | HU-04 |
| RF-11 | Historial y evolución | Mostrar el historial de sesiones y su evolución en el tiempo, distinguiendo mejora de deterioro. | SS-05 | Alta | Planificado (Sprints 2, 5 y 6) | HU-05, HU-23, HU-24 |
| RF-12 | Reporte de progreso | Exportar un reporte de progreso para compartirlo con el equipo clínico. | SS-05 | Baja | Planificado (Sprint 6) | HU-26 |
| RF-13 | Gestión de cuentas | El administrador crea, lista y da de baja cuentas, asignando su rol. | SS-01 | Baja | Planificado (Sprint 6) | HU-32 |
| RF-14 | Adaptación por limitación física | Advertir cuando se incluye en una cápsula un ejercicio no apto para la limitación registrada. | SS-02 | Baja | Planificado (Sprint 5) | HU-11 |
| RF-15 | Selector de cámara | Elegir qué cámara usar cuando el equipo tenga más de una conectada. | SS-03 | Alta | Implementado | — |
| RF-16 | Composición de cápsulas | Componer una cápsula: secuencia ordenada de ejercicios, cada uno con series, repeticiones objetivo y descanso. | SS-02 | Alta | Planificado (Sprint 2) | HU-08 |
| RF-17 | Asignación de cápsulas | Asignar una cápsula a un paciente con fecha de inicio, término y frecuencia semanal, y reutilizar una existente como plantilla. | SS-02 | Alta | Planificado (Sprint 2) | HU-09, HU-10 |
| RF-18 | Acceso de la persona mayor | Ingresar mediante un acceso simple y ver únicamente la cápsula vigente. | SS-01 | Media | Planificado (Sprint 3) | HU-12, HU-13 |
| RF-19 | Ejecución autoguiada | Conducir a la persona mayor por su cápsula completa, avanzando entre ejercicios, con descansos con cuenta regresiva y posibilidad de detener sin perder lo realizado. | SS-04 | Media | Planificado (Sprints 3 y 4) | HU-14, HU-15, HU-21 |
| RF-20 | Refuerzo positivo | Reconocer la ejecución correcta: felicitar la repetición sin alertas y destacar el logro al completar un ejercicio. | SS-04 | Media | Planificado (Sprint 4) | HU-19 |
| RF-21 | Corrección en lenguaje corriente | Expresar los errores en lenguaje comprensible para la persona mayor, mostrando una corrección a la vez. | SS-04 | Media | Planificado (Sprint 4) | HU-20 |
| RF-22 | Observaciones y plan de mejora | El kinesiólogo registra observaciones fechadas y ajusta la cápsula asignada según los resultados. | SS-05 | Baja | Planificado (Sprints 5 y 6) | HU-24, HU-25 |

### 7.3 Requisitos no funcionales

| ID | Requisito | Descripción | Subsistema | Prioridad | Estado | Historias |
|---|---|---|---|---|---|---|
| RNF-01 | Seguridad de credenciales | Las contraseñas se almacenan cifradas con un resumen criptográfico verificable, nunca en texto plano. | SS-01 | Media | Planificado (Sprint 4) | HU-29 |
| RNF-02 | Segundo factor para cuentas clínicas | Las cuentas de Kinesiólogo y Administrador exigen un segundo factor. No se aplica a la persona mayor, para quien sería una barrera de uso desproporcionada al riesgo. | SS-01 | Media | Planificado (Sprint 4) | HU-36 |
| RNF-03 | Tiempo real | La evaluación por cámara opera sin degradar la fluidez del video, manteniendo la tasa de cuadros verificada en las mediciones del proyecto. | SS-03 | Alta | Implementado; medición con conexión residencial planificada | HT-27, HU-28 |
| RNF-04 | Portabilidad | Ejecución desde el navegador en Linux, macOS y Windows, sin hardware exclusivo ni sistema operativo específico. | Transversal | Alta | Implementado | — |
| RNF-05 | Despliegue reproducible | El backend corre en contenedores, con configuración por variables de entorno, sin credenciales en el código y con versiones de visión y modelo de pose fijadas. | Transversal | Alta | Implementado | — |
| RNF-06 | Usabilidad para el público objetivo | Interfaz y retroalimentación comprensibles para personas mayores y kinesiólogos sin perfil técnico. | Transversal | Media | Planificado (Sprints 3 y 6) | HU-16, HU-34 |
| RNF-07 | Trazabilidad | Cada cambio relevante queda registrado en la bitácora del proyecto, como sustento del informe final. | Transversal | Alta | Parcial (`registro_cambios.md`) | HT-04, HT-08, HU-35 |
| RNF-08 | Disponibilidad de los datos | La información de pacientes, cápsulas y evaluaciones persiste entre sesiones y no depende de una única pantalla abierta. | SS-05 | Alta | Planificado (Sprints 1 y 2) | HU-04, HT-06 |
| RNF-09 | Accesibilidad | Las pantallas de la persona mayor cumplen criterios verificables: contraste suficiente para baja visión, texto legible a distancia de brazo extendido y máximo dos acciones visibles por pantalla. | SS-04 | Media | Planificado (Sprint 3) | HU-16, HT-07 |
| RNF-10 | Operación fuera del establecimiento | El sistema puede usarse desde el domicilio de la persona mayor sobre conexión residencial y canal cifrado, condición para que el navegador habilite la cámara. | Transversal | Alta | Planificado; alojamiento pendiente | HT-27, HU-28, HU-31, HT-09 |

<!-- pagebreak -->

## 8. Modelo de contexto

### 8.1 Nivel 0: sistema y entorno externo

![Figura 2. Contexto de Adult-Trainer: sistema y entorno externo.](diagramas/contexto-nivel0.png)

El **límite del sistema** encierra la aplicación web, su servidor y su base de datos. Fuera quedan cuatro entidades externas:

| Entidad externa | Tipo | Flujo hacia el sistema | Flujo desde el sistema |
|---|---|---|---|
| Persona mayor | Actor humano (paciente) | Acceso y ejecución de la cápsula | Cápsula, guía por voz, corrección y refuerzo |
| Kinesiólogo | Actor humano (profesional tratante) | Fichas de pacientes, cápsulas y plan | Progreso, evolución y reporte |
| Administrador | Actor humano | Alta y baja de cuentas | Estado de las cuentas |
| Cámara web | Dispositivo del equipo | Video en vivo | Selección de la cámara |

El navegador es el vehículo por el que las tres personas y la cámara se conectan con el sistema. Las cuentas clínicas usan además una aplicación autenticadora en su teléfono como segundo factor (RNF-02), que no intercambia datos directos con el sistema.

### 8.2 Nivel 1: subsistemas

![Figura 3. Subsistemas de Adult-Trainer y sus flujos internos.](diagramas/contexto-subsistemas.png)

| Flujo | Origen → destino | Contenido | Requisitos |
|---|---|---|---|
| Video | Cámara web → SS-03 | Cuadros de video de la persona | RF-15 |
| Ejercicio prescrito | SS-02 → SS-03 | Ejercicio, series y repeticiones a evaluar | RF-06 |
| Conteo y alertas | SS-03 → SS-04 | Repeticiones, ángulos, errores y calidad | RF-07, RF-08 |
| Métricas de sesión | SS-03 → SS-05 | Resultado de la sesión para registrar | RF-10 |
| Plan y fichas | Kinesiólogo → SS-02 | Pacientes, ejercicios y cápsulas | RF-02 a RF-05, RF-16 |
| Progreso | SS-05 → Kinesiólogo | Historial, evolución y reporte | RF-11, RF-12 |
| Guía | SS-04 → Persona mayor | Voz, corrección y felicitación | RF-09, RF-20, RF-21 |
| Alta de cuentas | Administrador → SS-01 | Cuentas y roles | RF-13 |

SS-01 y SS-02 leen y escriben en la base de datos; el diagrama solo dibuja el vínculo de SS-04 y SS-05 para no cruzar flujos. Todo actor pasa por SS-01 para autenticarse. La cámara solo alimenta a SS-03.

<!-- pagebreak -->

## 9. Modelo de casos de uso

![Figura 4. Casos de uso de Adult-Trainer.](diagramas/casos-de-uso.png)

La skill `diagram-design` no incluye un tipo nativo de caso de uso UML. Se usó el tipo más cercano (*architecture*), respetando la notación: actores, límite del sistema, óvalos y relaciones «include» y «extend». Los óvalos de borde punteado son casos planificados. CU-01 es común a los tres actores, por lo que su asociación se indica en el propio óvalo.

### 9.1 Catálogo

| ID | Caso de uso | Actores | Requisitos | Estado |
|---|---|---|---|---|
| CU-01 | Autenticarse | Administrador, Kinesiólogo, Persona mayor | RF-01, RF-18 | Parcial |
| CU-02 | Verificar segundo factor (extiende CU-01) | Administrador, Kinesiólogo | RNF-02 | Planificado |
| CU-03 | Gestionar pacientes | Kinesiólogo | RF-02, RF-03 | Parcial |
| CU-04 | Gestionar ejercicios | Administrador | RF-04 | Parcial |
| CU-05 | Componer cápsula | Kinesiólogo | RF-05, RF-14, RF-16 | Planificado |
| CU-06 | Asignar cápsula a paciente | Kinesiólogo | RF-17 | Planificado |
| CU-07 | Ejecutar cápsula autoguiada | Persona mayor | RF-09, RF-18 a RF-21 | Planificado |
| CU-08 | Evaluar ejercicio por cámara (incluido por CU-07) | Kinesiólogo, Persona mayor | RF-06, RF-07, RF-08, RF-15 | Implementado |
| CU-09 | Registrar sesión (incluido por CU-07 y CU-08) | Sistema | RF-10 | Planificado |
| CU-10 | Consultar evolución | Kinesiólogo | RF-11 | Planificado |
| CU-11 | Exportar reporte de progreso (extiende CU-10) | Kinesiólogo | RF-12 | Planificado |
| CU-12 | Registrar observaciones y plan | Kinesiólogo | RF-22 | Planificado |
| CU-13 | Gestionar cuentas | Administrador | RF-13 | Planificado |

### 9.2 Descripción de los casos de uso principales

**CU-01. Autenticarse**

| Campo | Contenido |
|---|---|
| Actores | Administrador, Kinesiólogo, Persona mayor |
| Precondiciones | Existe una cuenta activa para el usuario. |
| Flujo básico | 1. El usuario ingresa sus credenciales. 2. El sistema verifica las credenciales. 3. Si el rol es Administrador o Kinesiólogo, el sistema solicita el segundo factor (CU-02). 4. El sistema crea la sesión y muestra el menú de las funciones del rol. |
| Flujos alternativos | 2a. Credenciales inválidas: el sistema lo informa y no da acceso. 3a. Persona mayor: entra con un acceso simple y sin segundo factor (RNF-02), y solo ve su propia cápsula. 2b. Cuenta dada de baja: el sistema rechaza el ingreso. |
| Postcondiciones | Sesión iniciada con los permisos exclusivos del rol. |
| RF asociados | RF-01, RF-18, RNF-01, RNF-02 |

**CU-03. Gestionar pacientes**

| Campo | Contenido |
|---|---|
| Actores | Kinesiólogo |
| Precondiciones | El kinesiólogo está autenticado. |
| Flujo básico | 1. El kinesiólogo abre el listado de sus pacientes. 2. Crea o edita una ficha (nombre, fecha de nacimiento, género, peso, estatura). 3. Selecciona la limitación física real del paciente en un catálogo ampliable. 4. Guarda la ficha. |
| Flujos alternativos | 4a. Datos incompletos o inválidos: el sistema los señala y no guarda. 1a. Elimina un paciente: el sistema pide confirmación antes de borrar. |
| Postcondiciones | La ficha queda persistida y asociada al kinesiólogo. |
| RF asociados | RF-02, RF-03 |

**CU-05. Componer cápsula**

| Campo | Contenido |
|---|---|
| Actores | Kinesiólogo |
| Precondiciones | Autenticado; existen ejercicios en la biblioteca. |
| Flujo básico | 1. Busca y filtra ejercicios en la biblioteca. 2. Agrega ejercicios a la cápsula y los ordena. 3. Define para cada ejercicio series, repeticiones objetivo y descanso. 4. Guarda la cápsula con un nombre. |
| Flujos alternativos | 2a. El ejercicio no es apto para la limitación registrada del paciente: el sistema advierte y el kinesiólogo decide (RF-14). 1a. Parte de una cápsula existente como plantilla. |
| Postcondiciones | La cápsula queda guardada en estado «Compuesta» (Figura 8). |
| RF asociados | RF-04, RF-05, RF-14, RF-16 |

**CU-06. Asignar cápsula a paciente**

| Campo | Contenido |
|---|---|
| Actores | Kinesiólogo |
| Precondiciones | Existe una cápsula compuesta y un paciente registrado. |
| Flujo básico | 1. Selecciona la cápsula y el paciente. 2. Indica fecha de inicio, fecha de término y frecuencia semanal. 3. Confirma la asignación. |
| Flujos alternativos | 2a. Fechas incoherentes (término anterior al inicio): el sistema rechaza la asignación. |
| Postcondiciones | La cápsula queda «Asignada» y pasa a «Vigente» al llegar la fecha de inicio; el paciente ve solo su cápsula vigente. |
| RF asociados | RF-17 |

**CU-07. Ejecutar cápsula autoguiada**

| Campo | Contenido |
|---|---|
| Actores | Persona mayor |
| Precondiciones | Cuenta activa; cápsula vigente asignada; cámara disponible y permitida en el navegador. |
| Flujo básico | 1. La persona ingresa con acceso simple (CU-01). 2. Ve su cápsula y en qué ejercicio va. 3. Ve el video del ejercicio y comienza. 4. El sistema evalúa el ejercicio (CU-08) y entrega voz, corrección y felicitación. 5. Al terminar una serie, el sistema muestra un descanso con cuenta regresiva y avanza solo al siguiente ejercicio. 6. Al terminar la cápsula, muestra un resumen. 7. El sistema registra la sesión (CU-09). |
| Flujos alternativos | 4a. La persona sale de cuadro: la sesión se pausa y se reanuda tras validar de nuevo la postura (Figura 7). 5a. Detiene la sesión: se conserva lo realizado (RF-19). 3a. No hay cámara disponible: el sistema lo informa y permite elegir otra (RF-15). 2a. No tiene cápsula vigente: el sistema lo informa. |
| Postcondiciones | Las series realizadas quedan registradas en la ficha del paciente. |
| RF asociados | RF-09, RF-18, RF-19, RF-20, RF-21 |

**CU-08. Evaluar ejercicio por cámara**

| Campo | Contenido |
|---|---|
| Actores | Kinesiólogo (modo supervisado); Persona mayor (a través de CU-07) |
| Precondiciones | Sesión autenticada; cámara con permiso del navegador. |
| Flujo básico | 1. Se determina el ejercicio y la cámara. 2. El navegador inicia la sesión de evaluación y envía cuadros de video. 3. El motor detecta la pose, suaviza los puntos, valida la postura inicial, cuenta repeticiones y mide ángulos, rango, velocidad y asimetría. 4. El sistema devuelve el conteo, el esqueleto y las alertas. 5. El usuario detiene la sesión. |
| Flujos alternativos | 3a. Sin persona en cuadro: pausa con gracia de 15 cuadros. 3b. Más de una persona: se elige la más cercana. 3c. Un cuadro falla: se descarta y se avisa sin cortar la sesión. 3d. Postura inicial inválida: no se cuenta. |
| Postcondiciones | El detector se libera al cerrar la sesión. |
| RF asociados | RF-06, RF-07, RF-08, RF-15, RNF-03 |
| Estado | Implementado. Hoy el ejercicio se elige a mano en un selector; RF-06 lo tomará de la rutina o cápsula. |

**CU-10. Consultar evolución**

| Campo | Contenido |
|---|---|
| Actores | Kinesiólogo |
| Precondiciones | Paciente con al menos una sesión registrada. |
| Flujo básico | 1. Abre la ficha del paciente. 2. Consulta el historial de sesiones. 3. Consulta la evolución en el tiempo, que distingue mejora de deterioro. |
| Flujos alternativos | 2a. Sin sesiones registradas: el sistema lo informa. 3a. Solicita exportar el reporte (CU-11). |
| Postcondiciones | Ninguna (consulta). |
| RF asociados | RF-11, RF-12 |

**CU-12. Registrar observaciones y plan**

| Campo | Contenido |
|---|---|
| Actores | Kinesiólogo |
| Precondiciones | Ficha con historial de sesiones. |
| Flujo básico | 1. Registra una observación fechada. 2. Decide un ajuste del plan. 3. Modifica la cápsula asignada. 4. Guarda. |
| Flujos alternativos | 3a. No requiere ajuste: solo guarda la observación. |
| Postcondiciones | Observación persistida; cápsula ajustada, si corresponde. |
| RF asociados | RF-22 |

**CU-13. Gestionar cuentas**

| Campo | Contenido |
|---|---|
| Actores | Administrador |
| Precondiciones | Autenticado como Administrador. |
| Flujo básico | 1. Lista las cuentas. 2. Crea una cuenta y le asigna su rol. 3. Da de baja una cuenta. |
| Flujos alternativos | 2a. Nombre de usuario ya existente: el sistema lo rechaza. 2b. Cuenta clínica: el alta incluye la inscripción del segundo factor. |
| Postcondiciones | La cuenta queda creada o dada de baja. |
| RF asociados | RF-13, RNF-01, RNF-02 |

<!-- pagebreak -->

## 10. Diagramas de interacción, estados y despliegue

Se incluyeron los diagramas que aportan a las características del software. La justificación de cada uno acompaña a su figura.

### 10.1 Secuencia: evaluación por cámara en vivo

![Figura 5. Secuencia de una evaluación por cámara.](diagramas/secuencia-evaluacion.png)

**Justificación.** El flujo clave del sistema es en tiempo real y cruza cuatro capas (usuario, navegador, servidor y motor). La secuencia muestra la cadencia de ida y vuelta por cuadro y el punto donde falta el registro (mensaje 10, planificado en HU-04). Los mensajes 2, 5, 6 y 8 corresponden a los eventos reales `iniciar_sesion`, `frame` y `frame_procesado` de `app/socket_events.py`. Los criterios utilizados son: quién inicia, qué viaja por WebSocket y dónde se guarda.

### 10.2 Secuencia: ejecución autoguiada de una cápsula

![Figura 6. Secuencia de la ejecución autoguiada (planificada).](diagramas/secuencia-capsula.png)

**Justificación.** CU-07 es el caso central del proyecto y aún no existe. Se secuencia ahora para fijar qué datos debe entregar el servidor al navegador (cápsula, series, descansos) y dónde se produce la voz y el registro. Está planificado para los Sprints 3 y 4.

### 10.3 Estados: sesión de evaluación

![Figura 7. Estados de una sesión de evaluación.](diagramas/estados-sesion.png)

**Justificación.** La sesión de evaluación es una entidad con ciclo de vida propio, implementada en `EjercicioSession` (`app/functions.py`). Los estados y umbrales del diagrama (8 cuadros de postura estable; 15 cuadros de gracia sin persona) son los del código. El diagrama muestra que el conteo solo corre en el estado «contando» y que perder a la persona conserva el contador acumulado.

### 10.4 Estados: cápsula de entrenamiento

![Figura 8. Estados de una cápsula de entrenamiento (propuesta).](diagramas/estados-capsula.png)

**Justificación.** La cápsula tiene un ciclo definido por el requisito RF-17 (fecha de inicio y término) y por RF-18 («cápsula vigente»). Los cuatro estados son una propuesta de diseño del equipo, planificada para el Sprint 2. `[PENDIENTE: validar los estados con el cliente.]`

### 10.5 Despliegue

![Figura 9. Despliegue de Adult-Trainer.](diagramas/despliegue.png)

**Escenario implementado (local).** Todo corre en el computador del cliente:

- el navegador se comunica con el contenedor `adult-trainer` por HTTP y WebSocket en el puerto 5000;
- el contenedor consulta el servicio Supabase local por HTTP en el puerto 54321;
- la cámara se captura en el navegador (`getUserMedia`), no en el servidor.

**Comunicación LAN y WAN.** La pauta pide que el despliegue involucre comunicación LAN o WAN. El estado real es este:

- El sistema ya está diseñado sobre una arquitectura cliente-servidor por red (navegador y servidor separados por HTTP y WebSocket), de modo que la comunicación en red existe incluso en el escenario local.
- La cámara del navegador solo opera en contexto seguro (HTTPS o `localhost`). Desde otro equipo de la LAN o desde el domicilio se requiere HTTPS (HU-31, RNF-10).
- No hay servidor. El alojamiento para acceso remoto no está decidido, y la instalación probable es local en el computador del cliente. `[PENDIENTE: decidir dónde se alojará el sistema para el uso domiciliario y quién provee el certificado.]`

### 10.6 Diagrama de comunicación: no se incluye

Un diagrama de comunicación muestra las mismas interacciones que la secuencia, organizadas por objetos en vez de por tiempo. Los flujos clave son lineales y de pocos participantes, y la secuencia ya los representa completos; agregarlo duplicaría información sin aportar. La colaboración entre subsistemas la cubre la Figura 3.

<!-- pagebreak -->

## 11. BPM de la propuesta

### 11.1 Proceso AS-IS

![Figura 10. Proceso AS-IS del seguimiento entre sesiones.](diagramas/bpm-asis.png)

El proceso actual se reconstruyó a partir de la carta del cliente y del análisis del problema: el kinesiólogo prescribe ejercicios en la sesión, la persona ejercita por su cuenta entre sesiones sin que nadie verifique si lo hace bien, y el kinesiólogo evalúa el avance con lo que la persona recuerda haber hecho. No queda registro de la ejecución. `[PENDIENTE: validar este proceso con Rodrigo Romo; hoy el equipo no dispone de otra información del proceso actual.]`

### 11.2 Proceso TO-BE

![Figura 11. Proceso TO-BE propuesto, con carriles por actor.](diagramas/bpm-tobe.png)

El diagrama usa carriles por actor (Administrador, Kinesiólogo, Sistema y Persona mayor), evento de inicio y de fin, tareas y una compuerta. La skill no tiene un tipo BPMN nativo; se usó el tipo *swimlane*, respetando esa notación.

El proceso propuesto es este:

1. El administrador crea las cuentas.
2. El kinesiólogo registra al paciente con su limitación física y compone y asigna una cápsula.
3. El sistema presenta la cápsula vigente a la persona mayor.
4. La persona ejecuta cada ejercicio frente a la cámara, y el sistema evalúa, guía por voz y corrige.
5. Mientras queden ejercicios, el ciclo se repite (compuerta «¿quedan ejercicios?»).
6. Al terminar, el sistema registra la sesión.
7. El kinesiólogo revisa la evolución y observa. Si requiere ajuste, vuelve a modificar la cápsula.

Cada tarea indica el caso de uso que la respalda. Los bordes sólidos marcan lo que ya existe en el sistema.

<!-- pagebreak -->

## 12. Prototipo y secuencia de interfaces

### 12.1 Pantallas reales

El sistema ya tiene interfaz para Administrador y Kinesiólogo. Las capturas se tomaron el 30/09/2026 levantando la aplicación en un contenedor Docker sobre Supabase local, con los datos de prueba del repositorio, en el orden del flujo del kinesiólogo.

| N.º | Pantalla | Captura | Qué muestra | Requisito |
|---|---|---|---|---|
| 1 | Inicio de sesión | ![](capturas/01-login.jpg) | Ingreso con usuario y contraseña. | RF-01 |
| 2 | Menú principal del kinesiólogo | ![](capturas/02-menu-kinesiologo.jpg) | Bienvenida y accesos a pacientes y cámara. | RF-01 |
| 3 | Pacientes | ![](capturas/03-pacientes.jpg) | Alta de paciente y listado con acciones. | RF-02 |
| 4 | Ficha del paciente | ![](capturas/04-ficha-paciente.jpg) | Datos personales del paciente. | RF-02 |
| 5 | Rutinas | ![](capturas/05-rutinas.jpg) | Creación de rutina; no permite asociar ejercicios. | RF-05 |
| 6 | Sesiones | ![](capturas/07-sesiones.jpg) | Registro manual de sesiones, distinto del registro automático que pide RF-10. | RF-10 |
| 7 | Evaluación por cámara | ![](capturas/06-evaluacion-camara.jpg) | Selector de ejercicio y cámara, suavizado OneEuro, dibujo en el navegador y guía por voz. | RF-07, RF-09, RF-15 |
| 8 | Ejercicios (Administrador) | ![](capturas/08-ejercicios-admin.jpg) | Alta y listado de ejercicios. | RF-04 |

**Observaciones de las capturas:**

- **Marca SENAMA.** La interfaz muestra en todas sus pantallas el logo y los textos de SENAMA, que ya no es el cliente.
- **Rutinas sin ejercicios.** La pantalla de rutinas no permite asociar ejercicios, como se describió en la sección 2.3.
- **Datos de prueba.** La ficha del paciente incluye contenido de relleno («XX sesiones… bla bla»).
- **No se capturó la sesión con la cámara encendida.** La captura de la evaluación muestra el selector y el video tutorial. La sesión en vivo requiere una persona frente a la cámara y no se automatizó.

### 12.2 Mockups de pantallas que aún no existen

Las cuatro pantallas siguientes se diseñaron como mockups HTML coherentes con los requisitos y están **marcadas como mockup** en cada imagen. Los datos son ilustrativos.

| N.º | Mockup | Imagen | Requisitos |
|---|---|---|---|
| M1 | Acceso de la persona mayor: una sola acción por pantalla. | ![](mockups/m1-acceso-persona-mayor.png) | RF-18, RNF-09 |
| M2 | Ejecución autoguiada: conteo grande, felicitación, una corrección a la vez y botón de detener. | ![](mockups/m2-ejecucion-autoguiada.png) | RF-19, RF-20, RF-21, RF-09 |
| M3 | Composición de cápsula con biblioteca, series, repeticiones, descanso y advertencia de aptitud. | ![](mockups/m3-componer-capsula.png) | RF-04, RF-14, RF-16, RF-17 |
| M4 | Evolución del paciente con observaciones y reporte. | ![](mockups/m4-evolucion-paciente.png) | RF-11, RF-12, RF-22 |

**Secuencia de interfaces del flujo completo (TO-BE).**

1. Login (pantalla 1).
2. Menú del kinesiólogo (pantalla 2).
3. Paciente (pantallas 3 y 4).
4. Composición y asignación de cápsula (M3).
5. Acceso de la persona mayor (M1).
6. Ejecución autoguiada (M2).
7. Evolución del paciente (M4).

`[PENDIENTE: validar los mockups con el cliente y con al menos una persona mayor (HU-16, HU-34).]`

<!-- pagebreak -->

## 13. Herramientas a utilizar

Todas las herramientas siguientes son las del stack real del repositorio, salvo las marcadas como pendientes.

| Herramienta | Versión | Para qué se usa | Por qué se eligió |
|---|---|---|---|
| Python | 3.12.13 (imagen `python:3.12-slim` fijada por digest) | Lenguaje del backend y del motor de visión. | Ya venía del proyecto; 3.12 evita la «guerra de wheels» que se dio con 3.14. |
| Flask | 3.1.3 | Servidor web y rutas de la aplicación. | Viene del proyecto heredado; se modernizó sin cambiar de framework. |
| Flask-SocketIO | 5.6.1 | Canal WebSocket para enviar cuadros y recibir resultados. | Necesario para transmitir cuadro a cuadro sin recargar la página. |
| Flask-Login, Flask-WTF | 0.6.3, 1.3.0 | Sesiones de usuario y validación de formularios. | Ya son dependencias; Flask-WTF se usará para validar los formularios nuevos. |
| MediaPipe (Tasks API), modelo `pose_landmarker_lite` | 0.10.35 | Detección de 33 puntos anatómicos del cuerpo (BlazePose). | La API antigua fue retirada; la Tasks API es la única con soporte activo. Se verifica el modelo por SHA-256. |
| OpenCV | 5.0.0.93 | Cálculos geométricos sobre cuadros. | Estándar de visión por computador; venía del proyecto. |
| NumPy | 2.5.1 | Cálculo numérico. | Dependencia del motor. |
| Filtro OneEuro (implementación propia) | — | Suavizado temporal de los puntos anatómicos. | Reduce el jitter 33 % a 50 % medido; se implementó propio (~90 líneas) verificado contra el artículo original. |
| JavaScript (`camara.js`) y Socket.IO cliente | — | Captura de cámara en el navegador y dibujo del esqueleto. | Permite que el contenedor corra igual en Linux, Windows y macOS, sin pasar la cámara al contenedor. |
| API `speechSynthesis` del navegador | — | Guía por voz. | No agrega dependencia de red ni costo; funciona sin conexión una vez cargada la página. |
| Supabase local (PostgreSQL 17), Supabase CLI | 2.109.0 | Base de datos y servicios. | El proyecto de 2023 dejó de existir; se recreó localmente con migraciones versionadas. |
| Docker y docker-compose | 29.7.2 | Empaquetado y despliegue del backend. | Reproducibilidad y portabilidad (RNF-04 y RNF-05). |
| Git y GitHub (`dujuu/adult-trainer`) | — | Control de versiones. | Exigencia de la pauta (proyecto en GitHub). |
| Jira | — | Backlog Scrum (44 historias, 174 puntos). | Gestión del backlog y de los sprints. |
| Redmine (UTA) | 3.x | Carta Gantt oficial del ramo. | Es la herramienta de seguimiento que usa la universidad; no tiene API REST, por lo que se cargó por importación CSV. |
| Skill `diagram-design` | — | Todos los diagramas de este informe. | Pedido explícito del equipo; genera HTML y SVG uniformes. |
| python-docx | — | Generación de este informe en formato Word. | `pandoc` no está instalado en la máquina. |
| Segundo factor TOTP (RFC 6238) | — | Cuentas clínicas (RNF-02). | Funciona con cualquier aplicación autenticadora y no exige contratar SMS. `[PENDIENTE: elegir la biblioteca.]` |
| Cifrado de contraseñas | — | RNF-01. | `[PENDIENTE: elegir el algoritmo de resumen.]` |
| Integración continua | — | HT-04 (Sprint 1). | `[PENDIENTE: elegir la herramienta.]` |
| Certificado HTTPS y dominio | — | Uso fuera del equipo local (HU-31). | Requerido por el navegador para habilitar la cámara. `[PENDIENTE: decidir el alojamiento.]` |

<!-- pagebreak -->

## 14. Validación con el cliente

### 14.1 Estado real

- **Firma del cliente.** El cliente **firmó** los requisitos. El equipo lo declara así; el documento firmado no está en el repositorio. `[PENDIENTE: adjuntar copia del Acta firmada y fecha de la firma.]`
- **Versión del Acta.** La versión del Acta que existe en el repositorio (`paper/Acta_Acuerdo_AdultTrainer.pdf`) lleva en su portada la leyenda «documento enviado para revisión previa a la reunión de firma». Corresponde a la versión previa a la firma. Debe reemplazarse por la firmada.
- **Modificaciones posteriores.** El documento de requisitos (`Documento_Requisitos_AdultTrainer.docx`) tiene cambios locales sin confirmar en git, del 23/09/2026. `[PENDIENTE: confirmar si el cliente firmó la versión anterior o la actual.]`
- **Validaciones aún no realizadas.** Los mockups, el proceso AS-IS, la prioridad de los requisitos y los estados de la cápsula no han pasado por el cliente.

### 14.2 Plantilla de acta de validación

> **Acta de validación de entregable — Adult-Trainer**
>
> **Proyecto:** Adult-Trainer — Trainer for Senior Citizens (3rd Age)
> **Cliente:** Hogar de Cristo · Programa Más Adultos Mayores Autovalentes
> **Contraparte:** Rodrigo Romo, kinesiólogo
> **Equipo:** Juan Meneses Muñoz, Andrea Navia
> **Fecha de la reunión:** ____ / ____ / 2026
> **Entregable validado:** ☐ Requisitos ☐ Mockups ☐ Sprint ___ ☐ Presentación final ☐ Otro: ________
>
> | Ítem revisado | Aprobado | Aprobado con observaciones | Rechazado | Observaciones |
> |---|---|---|---|---|
> | | ☐ | ☐ | ☐ | |
> | | ☐ | ☐ | ☐ | |
>
> **Compromisos y plazos acordados:** ______________________________
>
> **Firma del cliente:** ____________________ **Firma del equipo:** ____________________

<!-- pagebreak -->

## 15. Conclusiones

### 15.1 Descubrimientos del análisis

1. **El problema no es la visión computacional, es el ciclo.** El motor de evaluación está cerrado y medido; lo que impide que el sistema sea una herramienta clínica es que el resultado no se guarda, que el ejercicio no viene de la rutina y que la persona mayor no puede usarlo sola.
2. **La guía por voz ya existe en forma básica.** La revisión del código mostró que `camara.js` implementa desde el 29/07/2026 una guía por `speechSynthesis`, con un interruptor en la pantalla de cámara. Sin embargo, el diagnóstico de julio, el documento de contexto y el Acta la dan por no implementada. RF-09 se consigna como «parcial» y la historia HU-18 debe acotarse a sincronizarla con el conteo y a una cola con prioridad, no a construirla desde cero. Conviene informar al cliente de esta diferencia con lo firmado.
3. **Quedan rastros del cliente anterior.** La interfaz conserva la marca SENAMA, la rama del código se llama `proyecto4-senama` y `docs/contexto_equipo_proyecto4.md` habla de cliente SENAMA y de «4 meses». Ninguno es cliente ni plazo. Conviene limpiarlos antes de mostrar el sistema.
4. **La cámara condiciona el despliegue.** El navegador solo habilita la cámara en contexto seguro. Funciona en el computador local sin certificado, pero el uso domiciliario exige HTTPS, que requiere dominio y certificado y toma tiempo de calendario. Esto se debe iniciar antes de que lo requiera el Sprint 5.
5. **La evidencia de calidad del motor no incluye al público objetivo.** Todo se verificó con video grabado o puntos sintéticos. La prueba con personas mayores reales queda para el Sprint 6; se recomienda adelantar una versión reducida al cierre del Sprint 3.
6. **Trazabilidad completa.** Cada requisito está cubierto por una historia o por el sistema existente, y ninguna historia queda sin requisito. Esto lo comprueba `paper/verificar_coherencia.py`.
7. **Los datos de salud hoy no están protegidos.** Las contraseñas se almacenan en texto plano y el esquema no aplica seguridad por fila. Es un impedimento para operar con datos reales de pacientes.

### 15.2 Riesgos identificados

- **Disponibilidad del cliente y de personas mayores** para las pruebas de noviembre y diciembre.
- **Alojamiento sin decidir**, que condiciona RNF-10.
- **Plazo ajustado:** 174 puntos en 6 sprints, con dos integrantes.
- **Divergencia entre lo firmado y lo implementado** (hallazgo 2), que puede generar expectativas distintas en la validación.

### 15.3 Aspectos futuros a desarrollar

- **Validar las alertas de calidad y asimetría** con repeticiones deliberadamente mal ejecutadas, y calibrar los umbrales de sentarse y pararse y de extensión de rodilla con video propio (HU-33; `docs/trabajo_futuro.md`).
- **Evaluación de equilibrio y riesgo de caída (sway).** Diseño pensado (punto medio de las caderas, métricas de posturografía) pero sin datos para calibrar un umbral. Requiere grabar un conjunto de videos de referencia.
- **Más posturas del Programa Otago**, sobre la misma arquitectura del motor.
- **Alojamiento remoto**, canal cifrado y operación sobre conexión residencial, una vez decidida la infraestructura.
- **Seguridad a nivel de base de datos** (políticas por fila) y revisión de la custodia de datos de salud según lo que exija Hogar de Cristo.
- **Renombrar la rama** `proyecto4-senama` y retirar la marca SENAMA de la interfaz.

<!-- pagebreak -->

## Anexo A. Equivalencia de identificadores de requisitos

Este informe usa `RF-01…RF-22` y `RNF-01…RNF-10`, según la pauta. El Acta de Acuerdo, Jira y Redmine usan `RF-1…RF-22` y `RFN-1…RFN-10`. La equivalencia es directa: `RF-n` es `RF-0n` (o `RF-nn`) y `RFN-n` es `RNF-0n` (o `RNF-nn`). Los diagramas usan la grafía de este informe.

## Anexo B. Pendientes

| N.º | Pendiente | Sección |
|---|---|---|
| 1 | Datos institucionales del cliente y del programa (sede, cobertura, número de usuarios, fuente citable). | 1.2 |
| 2 | Roles Scrum (Product Owner y Scrum Master) y revisiones intermedias con el cliente. | 5.1, 5.3 |
| 3 | Fecha real de la firma del cliente y copia del Acta firmada; confirmar si se firmó la versión vigente del documento de requisitos. | 5.3, 14 |
| 4 | Validación del proceso AS-IS con Rodrigo Romo. | 11.1 |
| 5 | Alojamiento del sistema para uso fuera del equipo local, y proveedor del certificado. | 4.2, 10.5, 13 |
| 6 | Validación de la prioridad de los requisitos y de los estados de la cápsula con el cliente. | 7.2, 10.4 |
| 7 | Validación de los mockups con el cliente y con una persona mayor. | 12.2 |
| 8 | Elección de la biblioteca TOTP, del algoritmo de cifrado de contraseñas y de la herramienta de integración continua. | 13 |
| 9 | Confirmar con el cliente la exclusión de la validación clínica formal del alcance. | 4.2 |
