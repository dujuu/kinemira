::: portada
UNIVERSIDAD DE TARAPACÁ
FACULTAD DE INGENIERÍA
Departamento de Ingeniería en Computación e Informática
Ingeniería Civil en Computación e Informática
:::

# Kinemira: evaluación automática del ejercicio terapéutico

**Informe de Avance 2 · Parte 2: diseño e implementación**

| | |
|---|---|
| **Integrantes** | Juan Meneses · Andrea Navia |
| **Asignatura** | Proyecto IV |
| **Profesor** | Diego Aracena |
| **Cliente** | Hogar de Cristo |
| **Contraparte del cliente** | Rodrigo Romo, kinesiólogo |
| **Fecha de entrega** | 28 de octubre de 2026 |

Arica, Chile

<!-- pagebreak -->

## Resumen ejecutivo

Este informe es la segunda parte evaluable de Proyecto IV. La primera parte, entregada el 14 de octubre, describió el problema, los requisitos, los casos de uso y el plan. Aquí documentamos cómo diseñamos e implementamos Kinemira: las herramientas que elegimos, el alcance del producto con esas herramientas, las interacciones de cada caso de uso, el modelo de datos y la manera en que el sistema se fue refinando sprint a sprint.

Las cifras salen del repositorio, de las migraciones de la base y de las corridas de prueba. El estado descrito corresponde al repositorio al 6 de noviembre de 2026.

- **Herramientas.** Python 3.12 con Flask y Flask-SocketIO, MediaPipe y OpenCV para la visión, PostgreSQL 17 con Supabase local y control de acceso por fila. La interfaz se escribe con Vue 3 y Vite. El CI de GitHub tiene 8 trabajos.
- **Interacciones.** 13 diagramas de secuencia cubren los 12 casos de uso vigentes; CU-01 tiene dos, uno por cada forma de ingresar. Suman 157 mensajes y 53 rutas alternativas. Cinco diagramas de comunicación, uno por subsistema, se derivan de esas mismas secuencias.
- **Datos.** 16 tablas, 157 columnas, 34 claves foráneas y 30 políticas de seguridad por fila, creadas por 20 migraciones versionadas.
- **Implementación.** Los sprints 1 a 3 están unidos a `main`. Los sprints 4 y 5 esperan en el PR #4. El sprint 6 está subido a GitHub, sin PR todavía. La interfaz en Vue 3 está en una rama local que aún no se ha subido.
- **Cambios respecto de la primera parte.** La mayoría de los casos de uso que allí figuraban como planificados ya existen, y el segundo factor de autenticación se descartó. La sección 1.1 resume las mejoras y la sección 8.4 lista las diferencias para corregir el informe anterior.

Lo que todavía no está resuelto se detalla en la sección 7.5 y en el Anexo B. El punto más importante es la validación: ninguna función se ha probado todavía con personas mayores ni con el kinesiólogo.

<!-- pagebreak -->

## Índice de contenidos

1. Alcance de esta entrega
2. Herramientas y framework seleccionados
3. El proyecto en GitHub
4. Alcance del producto según las herramientas
5. Modelo de análisis: diagramas de interacción
6. Modelo de datos y almacenamiento
7. Implementación y refinamiento sucesivo
8. Descripción general del modelo de análisis: decisiones y supuestos
9. Conclusiones y trabajo futuro
- Anexo A. Trazabilidad entre casos de uso, interacciones, subsistemas y datos
- Anexo B. Pendientes
- Anexo C. Diccionario de datos

<!-- pagebreak -->

## 1. Alcance de esta entrega

La pauta de la segunda parte pide definir las herramientas, llevar el proyecto a GitHub, fijar el alcance, modelar las interacciones y los datos, implementar con refinamiento sucesivo, mantener coherentes los diagramas, y describir el modelo de análisis. La rúbrica de avance 2 agrega la mejora respecto del avance 1, el prototipo de la interfaz, el BPMN modificado y la arquitectura con su despliegue. La tabla indica dónde se responde cada punto y en qué estado está.

| Requisito | Peso en la rúbrica | Dónde | Estado |
|---|---|---|---|
| Mejora respecto del avance 1 y avance de los sprints | 10 % | Sección 1.1 y 8.4 | Cubierto |
| Selección de herramientas y framework, y alcance del producto | 10 % | Secciones 2 y 4 | Cubierto |
| Aspectos iniciales del front end (pantallazos del prototipo) | 20 % | Sección 4.5 | Cubierto con capturas del sprint 6 |
| Arquitectura del sistema y despliegue | 15 % | Sección 2.4 | Cubierto |
| BPMN modificado y mejorado | 15 % | Sección 4.4 | Cubierto |
| Modelado de datos y herramienta de almacenamiento | 10 % | Sección 6 | Cubierto |
| Diagramas de interacción por caso de uso o colaborativos por subsistema, con sus criterios | Pauta | Secciones 5.1 y 5.2 | Cubierto: uno por caso de uso y uno colaborativo por subsistema |
| Coherencia entre diagramas colaborativos e interacciones, con rutas alternativas | Pauta | Secciones 5.3 y 5.4 | Cubierto y comprobado con un script |
| Implementación y refinamiento sucesivo | Pauta | Sección 7 | Cubierto; la validación con usuarios reales está pendiente |
| Descripción general del modelo de análisis, con decisiones y supuestos | Pauta | Sección 8 | Cubierto |
| Conclusiones con descubrimientos y trabajo futuro | 10 % | Sección 9 | Cubierto |
| Presentación e informe | 10 % | Todo el documento | Cubierto en formato Word |

### 1.1 Mejoras respecto del avance 1

El avance 1 fue la primera descripción del problema y de la propuesta. Desde entonces el proyecto cambió en varios puntos, que se resumen en la tabla.

| Aspecto | En el avance 1 | En este avance |
|---|---|---|
| Estado de los casos de uso | Todos planificados | Implementados, salvo CU-02, que se descartó (sección 4.1) |
| Ingreso de la persona mayor | Planificado con acceso simple | Con código personal, sin contraseña, y entrada guiada por la pantalla (sección 4.4) |
| Proceso de negocio | Un solo camino, con evaluación por cámara | Ciclo por serie, con medición por cámara o por tiempo y declaración (sección 4.4) |
| Diagramas de interacción | Dos secuencias: cápsula y evaluación | 13 secuencias y 5 diagramas de comunicación (sección 5) |
| Interfaz | Cuatro mockups | Pantallas construidas, con capturas del prototipo (sección 4.5) |
| Herramientas | Propuesta preliminar | Stack fijado con sus versiones (sección 2.1) |
| Modelo de datos | Modelo objetivo de 17 tablas | Esquema real de 16 tablas y 20 migraciones (sección 6.6) |
| Advertencia de ejercicio no apto | En la composición de la cápsula | Al asignar la cápsula a un paciente, sin bloquear (sección 8.4) |

## 2. Herramientas y framework seleccionados

### 2.1 El stack

Las versiones son las que fijan `requirements.txt` y el archivo de bloqueo. El núcleo del motor de visión no se reescribió, porque sus umbrales están calibrados contra una versión concreta de MediaPipe (decisión 1 de la sección 8.2).

| Capa | Herramienta | Versión | Para qué se usa |
|---|---|---|---|
| Lenguaje | Python | 3.12 (imagen `python:3.12-slim`) | Backend y motor de visión. |
| Servidor web | Flask | 3.1.3 | Rutas y servicios. Entrega a la interfaz los datos de cada pantalla. |
| Tiempo real | Flask-SocketIO | 5.6.1 | Canal por el que el navegador envía cuadros y recibe el conteo y las alertas. |
| Servidor de producción | gunicorn | 26.2.0 | Un proceso con hilos (decisión 11). |
| Sesiones y formularios | Flask-Login, Flask-WTF, WTForms | 0.6.3, 1.3.0, 3.2.2 | Sesión según el rol y validación de cada formulario. |
| Seguridad web | Flask-Limiter, Flask-Talisman | 4.1.1, 1.1.0 | Límite de intentos y cabeceras de seguridad, con una CSP estricta. |
| Contraseñas | scrypt de Werkzeug | 3.1.9 | Las contraseñas se guardan derivadas, nunca en claro. |
| Identidad hacia la base | PyJWT | 2.15.0 | Token de 2 minutos con la identidad de cada petición. |
| Visión | MediaPipe (Tasks API, `pose_landmarker_lite`) | 0.10.35 | 33 puntos del cuerpo. El archivo del modelo se verifica con SHA-256. |
| Cálculo | OpenCV, NumPy | 5.0.0.93, 2.5.1 | Procesamiento de cuadros y cálculo de ángulos y distancias. |
| Base de datos | PostgreSQL 17 con Supabase local (PostgREST) | 17 | Datos clínicos y cuentas, con esquema versionado por migraciones. |
| Cliente de la base | supabase-py, postgrest | 2.31.0 | Acceso a la base desde los repositorios. |
| Reporte | reportlab | 5.1.0 | PDF del reporte de progreso. |
| Interfaz | Vue 3 con Vite | — | Cada pantalla es un componente. El servidor entrega los datos y el navegador dibuja la pantalla. La cámara y la voz las entrega el navegador. |
| Empaquetado | Docker y docker-compose | — | Despliegue en un contenedor que se instala igual en cualquier equipo. |
| Publicación | Caddy | 2.10 | HTTPS con renovación automática, cuando se publique en un servidor. |
| Pruebas | pytest, hypothesis, Playwright, axe-core, `node --test` | — | Pruebas unitarias, de propiedades, de navegador, de accesibilidad y de JavaScript. |
| Calidad y seguridad | ruff, bandit, pip-audit, gitleaks, semgrep | — | Revisión de estilo, de seguridad, de dependencias y de secretos en cada cambio. |
| Control de versiones | Git, GitHub, GitHub Actions | — | Historial, ramas, PR y CI. |
| Gestión | Jira, Redmine (UTA) | — | Backlog Scrum y carta Gantt. |

![Figura 1. Arquitectura de Kinemira y su despliegue.](diagramas/arquitectura.png)

### 2.2 Criterios de selección

Elegimos las herramientas con seis criterios, que salen de las decisiones documentadas en `docs/decisiones_arquitectura.md`.

1. **Continuidad con el sistema heredado.** Flask, Flask-Login y el esquema de Postgres venían del prototipo de 2023. Los modernizamos sin cambiar de framework de servidor.
2. **Reproducibilidad.** Las dependencias van fijadas con `==`, la imagen base está fijada y el modelo de pose se verifica con SHA-256. Los umbrales clínicos dependen de una versión concreta de MediaPipe, así que un cambio de versión alteraría los resultados sin aviso.
3. **Portabilidad.** Todo corre en el navegador de Linux, macOS o Windows, sin hardware especial (RNF-04 y RNF-05).
4. **Seguridad de datos de salud.** Contraseñas derivadas, control de acceso por fila en la base, auditoría de solo agregar y una CSP estricta.
5. **Bibliotecas existentes antes que código propio.** Usamos la API de voz del navegador, Flask-Limiter, PyJWT, scrypt, Vue, Caddy y axe-core. Escribimos código propio solo donde el problema es del dominio.
6. **Verificabilidad.** Cada herramienta tiene que poder probarse en el CI sin intervención manual.

### 2.3 Alternativas descartadas

| Decisión | Alternativa | Motivo |
|---|---|---|
| Captura de la cámara en el navegador | Captura en el servidor | El contenedor no tiene acceso a la cámara, que además no está bien soportada en Windows. La cámara es la de cada casa. |
| MediaPipe Tasks API | API antigua de MediaPipe | La API antigua está retirada. La nueva es la única con soporte activo. |
| Postgres local con Supabase | Proyecto de Supabase del prototipo | El proyecto de 2023 ya no existe. Lo recreamos con migraciones versionadas. |
| Interfaz en Vue 3 con Vite | Páginas del servidor con JavaScript sin compilar | Con Vue, todas las pantallas se escriben igual y los componentes se reutilizan. El paso de compilación corre en Node solo al construir, y la página final no ejecuta código en línea ni `eval`, así que la CSP se mantiene. |
| Un proceso con hilos | Varios procesos | Las sesiones de cámara y los topes de intentos viven en memoria. Con varios procesos habría que sacarlos a un almacén compartido. |
| Seguridad también en la base | Solo permisos en las rutas | Si una ruta olvidara un permiso, la base lo negaría igual. |

### 2.4 Arquitectura y despliegue

La figura de la sección 2 muestra cómo se reparten las piezas. En el equipo de la persona usuaria corre el navegador. Ahí se captura la cámara, se reproduce la voz y se dibuja la pantalla que el servidor entrega. El servidor es un contenedor Docker con Flask y Socket.IO. El motor de visión se llama dentro del mismo proceso, así que no hay una segunda red entre la aplicación y el motor. La base de datos corre en Supabase local, y PostgREST expone las tablas con las políticas de seguridad por fila.

En la publicación, Caddy recibe las peticiones por HTTPS y las reenvía al contenedor. GitHub Actions construye la imagen y ejecuta las pruebas en cada cambio. El despliegue previsto es en el computador del cliente. La publicación en un servidor propio tiene su configuración lista, pero todavía no se ha hecho, porque faltan el dominio y el servidor.

## 3. El proyecto en GitHub

El código está en `github.com/dujuu/kinemira`. La carpeta local conserva el nombre `GerontoApp-Modular`.

| Elemento | Estado al 6 de noviembre de 2026 |
|---|---|
| Ramas | `main` contiene los sprints 1 a 3. La línea original de 2023 queda en el historial. `proyecto4-hogar-de-cristo` es la línea de trabajo de Proyecto IV y origen del PR #4. `sprint6` tiene los cambios del sprint 6 hasta `acbac2d`. `piloto-vue` contiene la interfaz en Vue 3 y todavía es local. |
| Pull requests | #1, #2 y #3 (sprints 1 a 3) están unidos a `main`, el 22 de octubre. El #4 (sprints 4 y 5) está abierto, con el CI en verde. El sprint 6 no tiene PR. |
| Protección de ramas | No hay. Lo decide el equipo. |
| Integración continua | `.github/workflows/ci.yml` con 8 trabajos: lint y seguridad, secretos (gitleaks), semgrep, pruebas sin videos, motor de visión con videos reales, migraciones y RLS contra Postgres real, imagen del contenedor y pruebas de navegador con axe-core. |

El historial conserva la línea original (`01e7b5a`, diciembre de 2023), después los cambios de portabilidad de julio de 2026 y luego el trabajo de Proyecto IV.

La migración de la interfaz a Vue 3 se hizo sobre `piloto-vue`, después de los sprints 4 a 6. Esa rama todavía no está subida. La intención es subir cada sprint con su parte de back y su parte de front en el mismo PR, para que cada PR pase sus pruebas por separado.

## 4. Alcance del producto según las herramientas

### 4.1 Qué incluye el producto

El producto es una aplicación web que corre en la red local y tiene tres perfiles de usuario: el kinesiólogo, la persona mayor y el administrador. Se organiza en cinco subsistemas. La tabla muestra el estado de cada caso de uso del documento de requisitos según lo que existe hoy en el código. «Implementado» significa que hay código y pruebas automáticas. Ninguno de los casos de uso tiene todavía validación con personas reales (HU-34, sección 7.5).

| Caso de uso | Subsistema | Estado | Evidencia (historia y commit) |
|---|---|---|---|
| CU-01 Autenticarse | SS-01 | Implementado, sin segundo factor | Ingreso del personal clínico con límite de intentos (`04dddb8`); acceso por código de la persona mayor (HU-12, `7d06712`); contraseñas derivadas (HU-29, `67273ad`). |
| CU-02 Verificar segundo factor | SS-01 | **Descartado** | Decisión del 22 de octubre de 2026 (HU-36). Ver sección 8.4. |
| CU-03 Gestionar pacientes | SS-02 | Implementado | Catálogo de limitaciones (HU-06, `4a13711`); baja lógica (HT-06, `5714b74`). |
| CU-04 Gestionar ejercicios | SS-02 | Implementado | Biblioteca de Otago y búsqueda sin tildes (HU-37 y HU-07, `40ad370`); incompatibilidades (HU-11, `d66c201`). |
| CU-05 Componer cápsula | SS-02 | Implementado | Compositor, duplicar y eliminar (HU-08 y HU-10, `cc5eead`). |
| CU-06 Asignar cápsula | SS-02 | Implementado | Asignación con vigencia y frecuencia (HU-09, `9be5766`). |
| CU-07 Ejecutar cápsula autoguiada | SS-04 | Implementado | Recorrido, pantallas y sesión supervisada (HU-13 a HU-15 y HU-17, `eff2213`); voz, corrección, refuerzo y resumen (HU-18 a HU-22, `6bedaf4`). |
| CU-08 Evaluar ejercicio por cámara | SS-03 | Implementado | Motor de visión previo; el ejercicio sale del plan y no de un selector (HU-03, `1b854d0`). |
| CU-09 Registrar sesión | SS-05 | Implementado | Guardado en `Registros` (HU-04, `d705552`); el cierre de pestaña se guarda como desconexión (`e33a9e3`). |
| CU-10 Consultar evolución | SS-05 | Implementado | Historial (HU-05, `068e030`); pestaña Evolución (HU-23, `7f79214`); adherencia (HU-24, `9e3d842`). |
| CU-11 Exportar reporte | SS-05 | Implementado en la rama `sprint6`, sin PR | HU-26, `9e3d842`. |
| CU-12 Registrar observaciones y plan | SS-05 | Implementado | HU-25, `7f79214`. |
| CU-13 Gestionar cuentas | SS-01 | Implementado | La pantalla de usuarios viene del rediseño del sprint 1 (`15c853a`). HU-32 solo se trazó (`9e3d842`). |

### 4.2 Qué queda fuera o pendiente

| Elemento | Situación |
|---|---|
| Segundo factor de autenticación (RNF-02, HU-36) | Descartado. El riesgo se acepta y se compensa con scrypt, límites de intentos por IP y por usuario, sesión de 8 horas, auditoría y políticas de fila. Falta avisar al cliente y reflejar el cambio en el documento de requisitos. |
| Uso desde el domicilio (RNF-10) | El código está listo: Caddy, HTTPS y adaptación a la conexión. Faltan el dominio y el servidor, y el cliente todavía no decide dónde alojarlo. |
| Medición en domicilios reales | El caudal se midió con una conexión emulada. Falta medir en dos o tres domicilios reales. |
| Matriz de ejercicios no aptos por limitación | La carga el administrador con lo que indique el kinesiólogo. Hoy nace vacía. |
| Tiempos por ejercicio y frases de la guía | Quedan marcados como pendientes de validación en el sistema hasta que el kinesiólogo los confirme. |
| Umbral de abandono | Provisional en 7 días sin actividad. Lo define el cliente. |
| Validación de alertas con repeticiones mal hechas | El script y el manifiesto existen (HU-33). Faltan los 8 videos de repeticiones mal hechas para comprobar que las alertas disparan. |
| Conteo de flexiones en `push1.mp4` | El motor subcuenta. Es una decisión clínica abierta, y el motor no se modifica para resolverla. |
| Pruebas con personas mayores y con el kinesiólogo (HU-34) | El protocolo, el consentimiento en borrador y las pautas están listos. No se han ejecutado. |
| Equilibrio y riesgo de caída | No se implementa. `docs/trabajo_futuro.md` explica por qué. |

### 4.3 Límites que imponen las herramientas

- **La cámara exige contexto seguro.** El navegador solo da acceso a la cámara en `localhost` o con HTTPS. Para usar Kinemira desde otro equipo o desde casa hace falta un certificado (HU-31).
- **Un proceso con hilos.** Las sesiones de cámara viven en la memoria del proceso. Para el volumen previsto alcanza. Un segundo servidor obligaría a sacar las sesiones y los topes a un almacén compartido (decisión 11).
- **Un cuadro por vez.** El motor arma la sesión contando cuadros y no segundos. Con menos de unos 20 cuadros por segundo puede perder repeticiones. Cambiarlo es una decisión sobre el motor que todavía no se ha tomado.
- **Despliegue local.** El cliente no tiene servidor, así que la instalación prevista es en su propio computador.

### 4.4 Proceso de negocio revisado (BPMN)

El BPM del avance 1 describía el proceso de seguimiento entre sesiones con un solo camino: la persona mayor ejecutaba los ejercicios ante la cámara y después el sistema registraba la sesión. La figura muestra el proceso tal como quedó implementado. Tiene cuatro carriles, uno por actor, y recoge los puntos que cambiaron.

![Proceso de Kinemira revisado, con carriles por actor.](diagramas/bpm-tobe-avance2.png)

| Elemento | En el avance 1 | Ahora | Motivo |
|---|---|---|---|
| Ingreso de la persona mayor | El sistema presentaba la cápsula directamente | Entra con su código personal, sin contraseña | La persona mayor no debe recordar una clave (HU-12). |
| Biblioteca de ejercicios | No aparecía | El administrador la mantiene, y es el insumo para componer cápsulas | Biblioteca de Otago (HU-37 y HU-07). |
| Asignación | Componer y asignar | Igual, pero valida solapamientos y advierte ejercicios no aptos sin bloquear | Reglas en la base (HU-09) y decisión 9. |
| Ejecución | Una sola ruta: ejercicio ante la cámara | Ciclo por serie: el servidor elige el ejercicio, y la serie se mide por cámara, o por tiempo o declaración | Permite hacer el recorrido sin cámara (SEC-07, alternativa 2). |
| Registro | La sesión se registra al final | La sesión se guarda solo si hubo actividad. Un cierre de pestaña se guarda como desconexión | Evita guardar sesiones vacías (CU-09). |
| Ajuste del plan | Revisar y ajustar | Ajustar copia la cápsula y cierra la vigente, sin editarla | Conserva qué hizo la persona y bajo qué plan (decisión 8). |

El diagrama usa los símbolos básicos de BPMN: eventos de inicio y fin, actividades, una compuerta y flujos. No usa la notación completa.

### 4.5 Prototipo de la interfaz

Las pantallas se diseñaron a partir de cuatro mockups del avance 1: acceso de la persona mayor, ejecución autoguiada, composición de una cápsula y evolución del paciente. Lo construido sigue esas líneas, con dos decisiones que vienen de la población usuaria. La pantalla de la persona mayor usa texto de 24 px, objetivos táctiles de 72 px y no muestra más de dos acciones a la vez. El kinesiólogo llega a cada paciente desde su ficha.

Las capturas son de la versión del sprint 6, tomadas para el manual de usuario. La interfaz en Vue 3 conserva esas pantallas. Las capturas se volverán a tomar cuando la rama `piloto-vue` se suba.

![Inicio de la persona mayor: la cápsula del día.](capturas/p03_inicio.png)

![Ejercicio en curso, con la guía por voz y el texto.](capturas/p04_ejercicio.png)

![Resumen al terminar el recorrido.](capturas/p05_resumen.png)

![Listado de pacientes del kinesiólogo.](capturas/k03_pacientes.png)

![Evolución del paciente: adherencia e historial.](capturas/k07_evolucion.png)

![Composición de una cápsula de ejercicios.](capturas/k10_capsula_nueva.png)

<!-- pagebreak -->

## 5. Modelo de análisis: diagramas de interacción

### 5.1 Criterios utilizados

Los diagramas se construyeron con los mismos criterios para todos, de manera que sean comparables.

1. **Una interacción por caso de uso.** La pauta permite un diagrama por caso de uso o un diagrama colaborativo por subsistema. Hicimos los dos: 13 diagramas de secuencia y cinco de comunicación. CU-01 tiene dos secuencias porque sus dos formas de ingresar no comparten ruta ni componentes. CU-02 no tiene diagrama porque se descartó.
2. **Los participantes son las capas del código.** Actor, navegador, rutas Flask, servicios (reglas sin Flask ni base de datos), repositorio y base, canal Socket.IO y motor de visión. El repositorio y la base van juntos porque el repositorio es el único que habla con la base.
3. **Los mensajes usan los nombres del código.** Cada ruta (`POST /pacientes/nuevo`), evento (`iniciar_sesion`) o función (`guardar_capsula`) existe. El script de la sección 5.4 comprueba que las rutas existan.
4. **El flujo principal va sin marco.** Lo demás va dentro de un marco: `BREAK` para un error o rechazo que interrumpe el flujo, `OPT` para una opción que puede ocurrir o no, `ALT` para ramas excluyentes, `LOOP` para repeticiones y `REF` para una interacción que se incluye completa.
5. **Dibujamos cada rechazo que el código implementa,** no solo los que nombra el documento de requisitos. Por eso aparecen el límite de intentos y el 403 por paciente ajeno.
6. **Cada mensaje tiene un número,** y esos números se reutilizan en los diagramas de comunicación y en la matriz del Anexo A.
7. **Convenciones visuales.** Las llamadas van en trazo continuo y las respuestas en trazo punteado. El canal en tiempo real se dibuja en azul.
8. **Las respuestas solo cuando importan.** No dibujamos el retorno de cada consulta a la base, porque repetiría mensajes. Solo dibujamos la respuesta cuando decide el flujo.

### 5.2 Un diagrama de interacción por caso de uso

### 5.2.1 CU-01 · Autenticarse (personal clínico)

![Figura 2. Secuencia: ingreso del personal clínico.](diagramas/sec-01a-ingreso-clinico.png)

El kinesiólogo o el administrador inicia sesión con usuario y contraseña; se muestran los rechazos posibles antes de crear la sesión. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 12 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/auth.py · login()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-01a-A1 | BREAK | más intentos de los permitidos por IP o por usuario | 3 · 429 · demasiados intentos |
| SEC-01a-A2 | BREAK | usuario o contraseña vacíos | 4 · formulario con el error |
| SEC-01a-A3 | BREAK | no existe o la clave no coincide | 6 · mensaje genérico de credenciales |
| SEC-01a-A4 | BREAK | cuenta desactivada | 7 · aviso de cuenta desactivada |
| SEC-01a-A5 | BREAK | rol Paciente: su puerta es el código | 8 · el mismo mensaje genérico |
| SEC-01a-A6 | OPT | la clave está en un formato heredado | 9 · re-derivar y guardar la clave |
| SEC-01a-A7 | ALT | clave temporal: debe cambiarla | 12 · 302 a /perfil |


### 5.2.2 CU-01 · Autenticarse (persona mayor)

![Figura 3. Secuencia: ingreso de la persona mayor con su código.](diagramas/sec-01b-ingreso-persona-mayor.png)

La persona mayor entra con el enlace o código que le dio su kinesiólogo, sin contraseña, y confirma con un solo botón. Participan: Persona mayor, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 11 mensajes, 3 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/ingreso.py · enlace(), formulario()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-01b-A1 | BREAK | más intentos de los permitidos por IP | 3 · 429 · demasiados intentos |
| SEC-01b-A2 | BREAK | código inválido, vencido o revocado | 5 · 401 · «No reconocemos ese código» |
| SEC-01b-A3 | BREAK | falla técnica al validar | 6 · 500 · «Intenta de nuevo en un rato» |


### 5.2.3 CU-03 · Gestionar pacientes

![Figura 4. Secuencia: registrar y dar de baja un paciente.](diagramas/sec-03-gestionar-pacientes.png)

El kinesiólogo crea la ficha con la limitación elegida de un catálogo; puede dar de baja al paciente conservando su historial. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 14 mensajes, 6 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/pacientes.py · nuevo(), eliminar()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-03-A1 | BREAK | datos incompletos o inválidos | 7 · 400 · formulario con errores |
| SEC-03-A2 | BREAK | falla al guardar | 9 · 500 · aviso y conserva lo escrito |
| SEC-03-A3 | OPT | da de baja al paciente | 11 · Pulsa «Eliminar» y confirma; 12 · POST /paciente/‹id›/eliminar; 13 · inactivar_paciente (baja lógica); 14 · 302 al listado; el historial se conserva |


### 5.2.4 CU-04 · Gestionar ejercicios

![Figura 5. Secuencia: gestionar la biblioteca de ejercicios.](diagramas/sec-04-gestionar-ejercicios.png)

El administrador busca, crea y elimina ejercicios de la biblioteca; un ejercicio en uso no se puede eliminar. Participan: Administrador, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 14 mensajes, 10 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/ejercicios.py · listar(), eliminar()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-04-A1 | OPT | busca o filtra por categoría | 1 · Escribe el texto o elige la categoría; 2 · GET /listar_ejercicios?q=&tipo=; 3 · listar_ejercicios (búsqueda sin tildes) |
| SEC-04-A2 | BREAK | datos inválidos | 6 · formulario con errores |
| SEC-04-A3 | BREAK | falla al guardar | 8 · 500 · aviso y conserva lo escrito |
| SEC-04-A4 | OPT | elimina un ejercicio | 10 · POST /eliminar_ejercicio/‹id›; 11 · contar rutinas y registros que lo usan; 13 · eliminar_ejercicio; 14 · 302 al listado |
| SEC-04-A5 | BREAK | está en uso | 12 · aviso: no se puede eliminar |


### 5.2.5 CU-05 · Componer cápsula

![Figura 6. Secuencia: componer una cápsula de entrenamiento.](diagramas/sec-05-componer-capsula.png)

El kinesiólogo arma la secuencia de ejercicios de una cápsula, define series, repeticiones y descanso, y la guarda. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 12 mensajes, 4 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/capsulas.py · _compositor(), duplicar()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-05-A1 | OPT | parte de una cápsula existente | 1 · POST /capsulas/‹id›/duplicar; 2 · duplicar_capsula (función SQL) |
| SEC-05-A2 | BREAK | faltan datos o no calzan con el catálogo | 9 · 400 · errores por ejercicio |
| SEC-05-A3 | BREAK | falla al guardar | 11 · 500 · aviso y conserva lo escrito |


### 5.2.6 CU-06 · Asignar cápsula a paciente

![Figura 7. Secuencia: asignar una cápsula a un paciente.](diagramas/sec-06-asignar-capsula.png)

El kinesiólogo asigna una cápsula propia a un paciente con fechas y frecuencia; las fechas no pueden solaparse y se advierte, sin bloquear, si hay ejercicios no aptos. Participan: Kinesiólogo, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 10 mensajes, 3 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/programa.py · asignar()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-06-A1 | BREAK | cápsula ajena, fechas incoherentes o solapadas | 5 · 400 · errores en el formulario |
| SEC-06-A2 | BREAK | la base rechaza el solapamiento o falla | 7 · aviso y vuelve al formulario |
| SEC-06-A3 | ALT | hay ejercicios no aptos (RF-14) | 10 · 302 con aviso, ya guardado |


### 5.2.7 CU-07 · Ejecutar cápsula autoguiada

![Figura 8. Secuencia: ejecución autoguiada de una cápsula.](diagramas/sec-07-ejecutar-capsula.png)

La persona mayor recorre su cápsula de hoy: el servidor decide el ejercicio de cada serie con un token firmado, la evaluación por cámara se incluye y al final se muestra el resumen. Participan: Persona mayor, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 18 mensajes, 4 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/mi.py · inicio(), sesion(), token(), paso(), resumen()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-07-A1 | BREAK | no tiene cápsula vigente | 5 · aviso: hoy no tienes ejercicios |
| SEC-07-A2 | ALT | sin cámara: por tiempo o declarado | 13 · POST /mi/sesion/paso; 14 · registrar la serie sin cámara |
| SEC-07-A3 | BREAK | detiene la sesión | 15 · Pulsa «Salir»; lo hecho queda guardado |


### 5.2.8 CU-08 · Evaluar ejercicio por cámara

![Figura 9. Secuencia: evaluación del ejercicio por cámara.](diagramas/sec-08-evaluar-por-camara.png)

El navegador envía los cuadros por el canal en tiempo real y el motor devuelve conteo, esqueleto y alertas; se muestran los casos en que la sesión se rechaza, se pausa o se descarta un cuadro. Participan: Persona mayor, Navegador, Canal Socket.IO, Motor de visión, Repositorio + BD. El diagrama tiene 17 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/socket_events.py · iniciar_sesion, frame, finalizar_sesion, disconnect`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-08-A1 | BREAK | sin cámara o permiso denegado (RF-15) | 2 · aviso y permite elegir otra cámara |
| SEC-08-A2 | BREAK | sin sesión iniciada o token inválido o vencido | 4 · conexión rechazada o error_sesion |
| SEC-08-A3 | BREAK | cuadro inválido, sobre el tope o cola llena | 8 · error_frame: se descarta |
| SEC-08-A4 | BREAK | el motor falla con ese cuadro | 10 · error_frame: la sesión sigue |
| SEC-08-A5 | ALT | no hay persona en cuadro | 12 · pausa con gracia de 15 cuadros |
| SEC-08-A6 | ALT | hay varias personas | 13 · elige a la más cercana |
| SEC-08-A7 | ALT | postura inicial inválida | 14 · no cuenta las repeticiones |


### 5.2.9 CU-09 · Registrar sesión

![Figura 10. Secuencia: registrar el resultado de una sesión.](diagramas/sec-09-registrar-sesion.png)

Al terminar una serie, o si se corta la conexión, el servidor guarda el resultado una sola vez, lo audita y calcula la frase de logro; no guarda sesiones sin actividad. Participan: Navegador, Canal Socket.IO, Servicios, Repositorio + BD. El diagrama tiene 10 mensajes, 4 de ellos en rutas alternativas. Fuente en el código: `app/socket_events.py · _guardar_sesion(); app/services/registros.py`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-09-A1 | ALT | cierra la pestaña o se corta la conexión | 2 · disconnect (se guarda como «desconexión») |
| SEC-09-A2 | BREAK | la sesión no tuvo actividad | 4 · acuse: no se guardó nada |
| SEC-09-A3 | BREAK | la sesión ya estaba guardada | 6 · acuse: ya guardado, sin duplicar |
| SEC-09-A4 | BREAK | falla la base de datos | 7 · acuse: no se pudo guardar |


### 5.2.10 CU-10 · Consultar evolución

![Figura 11. Secuencia: consultar la evolución de un paciente.](diagramas/sec-10-consultar-evolucion.png)

El kinesiólogo abre la pestaña Evolución de su paciente y ve el historial, la adherencia y el cambio respecto de las sesiones anteriores. Participan: Kinesiólogo, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 7 mensajes, 2 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/pacientes.py · ficha(); app/blueprints/_ficha.py · _evolucion_de()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-10-A1 | BREAK | el paciente no es de este kinesiólogo | 3 · 403 o 404 |
| SEC-10-A2 | ALT | sin sesiones registradas | 7 · aviso: aún no hay sesiones |
| SEC-10-A3 | OPT | pide el reporte | REF · CU-11 exportar el reporte de progreso |


### 5.2.11 CU-11 · Exportar reporte de progreso

![Figura 12. Secuencia: exportar el reporte de progreso en PDF.](diagramas/sec-11-exportar-reporte.png)

Solo el kinesiólogo a cargo descarga el reporte; el archivo no se guarda en caché y la descarga queda en la auditoría. Participan: Kinesiólogo, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 9 mensajes, 3 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/seguimiento.py · reporte_pdf()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-11-A1 | BREAK | no es el kinesiólogo a cargo | 3 · 403 o 404 |
| SEC-11-A2 | BREAK | superó el límite de descargas | 4 · 429 · demasiadas descargas |
| SEC-11-A3 | BREAK | falla al armar o generar el PDF | 7 · aviso y vuelve a Evolución |


### 5.2.12 CU-12 · Registrar observaciones y plan

![Figura 13. Secuencia: registrar una observación y ajustar el plan.](diagramas/sec-12-observaciones-y-plan.png)

El kinesiólogo guarda una observación fechada y, si corresponde, ajusta el plan: la cápsula vigente se copia y la anterior queda en el historial. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 11 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/seguimiento.py · observar(), ajustar()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-12-A1 | BREAK | texto vacío o demasiado largo | 3 · 400 · formulario con errores |
| SEC-12-A2 | BREAK | falla al guardar | 5 · 500 · aviso y conserva el texto |
| SEC-12-A3 | OPT | decide ajustar el plan | 7 · POST /paciente/‹id›/programa/ajustar; 8 · asignación vigente de hoy; 10 · ajustar_plan (copia y cierra hoy); 11 · 302 al compositor de la copia; REF · CU-05 componer la cápsula (edita la copia) |
| SEC-12-A4 | BREAK | no hay cápsula vigente | 9 · aviso: no hay nada que ajustar |


### 5.2.13 CU-13 · Gestionar cuentas

![Figura 14. Secuencia: gestionar cuentas de usuario.](diagramas/sec-13-gestionar-cuentas.png)

El administrador crea una cuenta con su rol y una clave temporal que se muestra una sola vez, y puede desactivar cuentas con dos protecciones. Participan: Administrador, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 12 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/usuarios.py · nuevo(), desactivar()`.

**Rutas alternativas**
| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-13-A1 | BREAK | datos inválidos | 3 · 400 · formulario con errores |
| SEC-13-A2 | BREAK | el nombre de usuario ya existe | 5 · 400 · «Ese usuario ya existe» |
| SEC-13-A3 | BREAK | falla al guardar | 7 · 500 · aviso y conserva lo escrito |
| SEC-13-A4 | OPT | da de baja una cuenta | 9 · POST /usuarios/‹id›/desactivar; 11 · desactivar (activo = falso); 12 · 302 al listado |
| SEC-13-A5 | BREAK | es su propia cuenta o el único administrador | 10 · aviso: no se puede desactivar |



### 5.2.14 Cobertura de los flujos alternativos del documento de requisitos

El documento de requisitos describe flujos alternativos para cada caso de uso. La tabla indica en qué marco de las secuencias aparece cada uno. Para CU-04, CU-09 y CU-11, que el documento no describe, los flujos salen del código.

| Caso de uso | Flujo alternativo del documento | Dónde está |
|---|---|---|
| CU-01 | 2a. Credenciales inválidas | SEC-01a, ruta A3 |
| CU-01 | 2b. Cuenta dada de baja | SEC-01a, ruta A4 |
| CU-01 | 3a. Persona mayor con acceso simple | SEC-01b (secuencia completa) |
| CU-03 | 1a. Eliminar un paciente | SEC-03, marco `OPT` «da de baja al paciente» |
| CU-03 | 4a. Datos incompletos o inválidos | SEC-03, ruta A1 |
| CU-05 | 1a. Parte de una cápsula existente | SEC-05, marco `OPT` |
| CU-05 | 2a. Ejercicio no apto para la limitación | Pasa a CU-06: la advertencia sale al asignar, porque una cápsula pertenece al kinesiólogo y solo se vincula a una limitación cuando se asigna a un paciente. Ver sección 8.4. |
| CU-06 | 2a. Fechas incoherentes | SEC-06, ruta A1 (también las fechas solapadas y la cápsula ajena) |
| CU-07 | 2a. Sin cápsula vigente | SEC-07, ruta A1 |
| CU-07 | 3a. Sin cámara | SEC-07, rama «sin cámara: por tiempo o declarado», y SEC-08, ruta A1 |
| CU-07 | 4a. Sale de cuadro | SEC-08, rama «no hay persona en cuadro» (pausa con gracia de 15 cuadros) |
| CU-07 | 5a. Detiene la sesión | SEC-07, ruta «detiene la sesión». Lo realizado queda guardado por serie |
| CU-08 | 3a, 3b, 3c y 3d | SEC-08: sin persona, varias personas, cuadro que falla y postura inicial inválida |
| CU-10 | 2a. Sin sesiones registradas | SEC-10, rama alternativa de `ALT` |
| CU-10 | 3a. Exportar el reporte | SEC-10, marco `OPT` con `REF` a CU-11 |
| CU-12 | 3a. No requiere ajuste | SEC-12: el marco `OPT` «decide ajustar el plan» no se toma |
| CU-13 | 2a. Usuario ya existente | SEC-13, ruta A2 |
| CU-13 | 2b. Cuenta clínica con segundo factor | Descartado con CU-02 |

### 5.3 Diagramas colaborativos por subsistema

Un diagrama de comunicación muestra los mismos mensajes sin el orden en el tiempo: quién habla con quién. Cada vínculo lleva los casos de uso que lo recorren. Hay una flecha por sentido, `>` y `<`. Un número entre paréntesis indica que el caso de uso recorre ese vínculo solo en una ruta alternativa. Un vínculo que existiera solo en rutas alternativas se dibujaría punteado. En este sistema no hay ninguno, porque cada ruta alternativa reutiliza vínculos del flujo principal.

### 5.3.1 SS-01 · Cuentas y acceso

![Figura 15. Colaboración del subsistema SS-01: Cuentas y acceso.](diagramas/colab-ss-01.png)

Los dos modos de entrar (clave del personal clínico y código de la persona mayor) consultan la base con la identidad del servidor, porque cuando alguien ingresa todavía no hay una identidad con la que consultar. La gestión de cuentas (CU-13) sigue el patrón de formulario, ruta y repositorio del resto del sistema. El canal en tiempo real no participa. Interacciones que lo componen: SEC-01a, SEC-01b, SEC-13.

#### Vínculos de SS-01 · Cuentas y acceso

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Kinesiólogo → Navegador | 01a: 1 | principal |
| Navegador → Rutas Flask | 01a: 2 · 01b: 2 9 · 13: 2 (9) | principal |
| Rutas Flask → Navegador | 01a: 11 (3 4 6 7 8 12) · 01b: 7 11 (3 5 6) · 13: 8 (3 5 7 10 12) | principal |
| Rutas Flask → Repositorio + BD | 01a: 5 10 (9) · 01b: 4 10 · 13: 4 6 (11) | principal |
| Persona mayor → Navegador | 01b: 1 8 | principal |
| Administrador → Navegador | 13: 1 | principal |


### 5.3.2 SS-02 · Gestión clínica

![Figura 16. Colaboración del subsistema SS-02: Gestión clínica.](diagramas/colab-ss-02.png)

La gestión clínica es una cadena de formulario, ruta, reglas puras y repositorio. Las reglas de fechas y solapamiento viven en los servicios y la base las vuelve a garantizar con una restricción de exclusión; lo que toca varias tablas a la vez (guardar o duplicar una cápsula) es una función SQL que corre en una sola transacción. Interacciones que lo componen: SEC-03, SEC-04, SEC-05, SEC-06.

#### Vínculos de SS-02 · Gestión clínica

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Kinesiólogo → Navegador | 03: 1 5 (11) · 05: 3 7 · 06: 1 | principal |
| Navegador → Rutas Flask | 03: 2 6 (12) · 04: 5 (2 10) · 05: 4 8 (1) · 06: 2 | principal |
| Rutas Flask → Repositorio + BD | 03: 3 8 (13) · 04: 7 (3 11 13) · 05: 5 10 (2) · 06: 3 6 8 | principal |
| Rutas Flask → Navegador | 03: 4 10 (7 9 14) · 04: 9 (6 8 12 14) · 05: 6 12 (9 11) · 06: 9 (5 7 10) | principal |
| Administrador → Navegador | 04: 4 (1) | principal |
| Rutas Flask → Servicios | 06: 4 | principal |


### 5.3.3 SS-03 · Evaluación por visión

![Figura 17. Colaboración del subsistema SS-03: Evaluación por visión.](diagramas/colab-ss-03.png)

La evaluación por visión no pasa por las rutas Flask: el navegador habla directo con el canal Socket.IO y este con el motor, que corre en el mismo proceso. Mientras dura la evaluación el servidor no escribe nada en la base; el resultado se guarda al cerrar (CU-09). Interacciones que lo componen: SEC-08.

#### Vínculos de SS-03 · Evaluación por visión

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Persona mayor → Navegador | 08: 1 | principal |
| Navegador → Persona mayor | 08: 16 (2) | principal |
| Navegador → Canal Socket.IO | 08: 3 7 17 | principal |
| Canal Socket.IO → Navegador | 08: 6 15 (4 8 10) | principal |
| Canal Socket.IO → Motor de visión | 08: 5 9 | principal |
| Motor de visión → Canal Socket.IO | 08: 11 (12 13 14) | principal |


### 5.3.4 SS-04 · Acompañamiento en sesión

![Figura 18. Colaboración del subsistema SS-04: Acompañamiento en sesión.](diagramas/colab-ss-04.png)

El recorrido de la cápsula corre en el navegador, pero el servidor decide qué ejercicio se mide con un token firmado que sale de los servicios. Lo que se mide con cámara entra por CU-08 y CU-09; lo que no (tiempo o declarado) vuelve por `/mi/sesion/paso`. Interacciones que lo componen: SEC-07.

#### Vínculos de SS-04 · Acompañamiento en sesión

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Persona mayor → Navegador | 07: 1 7 (15) | principal |
| Navegador → Rutas Flask | 07: 2 8 10 16 (13) | principal |
| Rutas Flask → Repositorio + BD | 07: 3 17 (14) | principal |
| Rutas Flask → Servicios | 07: 4 11 | principal |
| Rutas Flask → Navegador | 07: 6 9 12 18 (5) | principal |


### 5.3.5 SS-05 · Seguimiento y reportes

![Figura 19. Colaboración del subsistema SS-05: Seguimiento y reportes.](diagramas/colab-ss-05.png)

El seguimiento tiene dos entradas: el canal en tiempo real, que guarda lo realizado (CU-09), y las rutas del kinesiólogo, que lo leen (CU-10 y CU-11) o lo anotan (CU-12). Los servicios calculan evolución, adherencia, logro y reporte; la base conserva todo. Interacciones que lo componen: SEC-09, SEC-10, SEC-11, SEC-12.

#### Vínculos de SS-05 · Seguimiento y reportes

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Navegador → Canal Socket.IO | 09: 1 (2) | principal |
| Canal Socket.IO → Servicios | 09: 3 9 | principal |
| Canal Socket.IO → Navegador | 09: 10 (4 6 7) | principal |
| Canal Socket.IO → Repositorio + BD | 09: 5 8 | principal |
| Kinesiólogo → Navegador | 10: 1 · 11: 1 · 12: 1 | principal |
| Navegador → Rutas Flask | 10: 2 · 11: 2 · 12: 2 (7) | principal |
| Rutas Flask → Navegador | 10: 6 (3 7) · 11: 9 (3 4 7) · 12: 6 (3 5 9 11) | principal |
| Rutas Flask → Repositorio + BD | 10: 4 · 11: 5 8 · 12: 4 (8 10) | principal |
| Rutas Flask → Servicios | 10: 5 · 11: 6 | principal |


### 5.4 Coherencia entre los diagramas

Los diagramas de comunicación no se dibujaron aparte. Un script los deriva de las mismas 13 secuencias. Un vínculo existe si al menos un mensaje de una secuencia del subsistema lo recorre, y cada mensaje entre dos componentes cae en algún vínculo. Así, las rutas alternativas quedan dentro del diagrama colaborativo por construcción. Si cambia una secuencia, se regeneran los demás; no se corrige nada a mano.

La tabla resume lo que el script comprueba.

| Comprobación | Resultado |
|---|---|
| Secuencias, mensajes y rutas alternativas | 13 secuencias, 157 mensajes y 53 rutas alternativas |
| Vínculos en los cinco diagramas de comunicación | 32 vínculos que reúnen los 157 mensajes |
| Vínculos que existen solo en rutas alternativas | 0 |
| Rutas HTTP citadas en los mensajes | 20 citadas; 0 no existen en `app/blueprints/` |

Algunos casos de uso incluyen a otros. Cada diagrama de subsistema muestra solo sus propios mensajes, y la tabla siguiente indica cómo se enlazan.

| Desde | Hacia | Relación |
|---|---|---|
| CU-07 (SS-04) | CU-08 (SS-03) | `REF`: cada serie medida con cámara incluye la evaluación. |
| CU-08 (SS-03) | CU-09 (SS-05) | `REF`: al detener la serie se registra el resultado. |
| CU-10 (SS-05) | CU-11 (SS-05) | `REF` opcional: el kinesiólogo pide el reporte. |
| CU-12 (SS-05) | CU-05 (SS-02) | `REF`: ajustar el plan termina editando la copia de la cápsula. |

El script comprueba la coherencia interna y las rutas HTTP. No comprueba que el texto de cada mensaje describa fielmente la función. Esa parte la revisamos leyendo cada ruta y cada evento, que es lo que indica la columna «Fuente» de cada diagrama.

<!-- pagebreak -->

## 6. Modelo de datos y almacenamiento

### 6.1 La herramienta de almacenamiento

Los datos viven en PostgreSQL 17, servido por Supabase local, que expone la base como API REST con PostgREST. La aplicación accede a ella con `supabase-py` desde los repositorios de `app/repositories/`, un módulo por tema. El esquema solo cambia mediante migraciones SQL versionadas en `supabase/migrations/`, que el CI aplica sobre un Postgres real y prueba.

Elegimos esta herramienta por cuatro razones:

1. El prototipo ya usaba Postgres con Supabase, y lo recreamos localmente cuando el proyecto de 2023 dejó de existir.
2. Un almacén más simple no daría lo que necesita el modelo: restricciones de exclusión (que dos cápsulas de un paciente no se solapen), funciones transaccionales, políticas de seguridad por fila e índices de trigramas para buscar sin tildes.
3. Correr la base en el mismo equipo se ajusta a que el cliente no tiene servidor.
4. Las migraciones dejan el esquema reproducible y revisable en Git.

### 6.2 El esquema real

El esquema de hoy, leído de las migraciones, tiene **16 tablas, 157 columnas, 34 claves foráneas, 21 restricciones declaradas aparte, 23 índices, 18 funciones y 30 políticas de seguridad por fila**. Todas las tablas tienen la seguridad por fila activada. Como es demasiado para un solo diagrama, lo mostramos en cuatro vistas con las columnas clave. El diccionario completo está en el Anexo C.

![Modelo de datos (1/4): cuentas, pacientes y acceso.](diagramas/er-1-cuentas-y-acceso.png)

La primera vista reúne lo que identifica a las personas. `Usuarios.rol` admite Administrador, Kinesiólogo y Paciente. Una restricción obliga a que `fk_id_paciente` esté lleno si y solo si el rol es Paciente. De `AccesosPaciente` solo se guarda la huella del código (HMAC-SHA256), nunca el código. `Auditoria` no tiene claves foráneas a propósito, para que el registro sobreviva a la baja de un usuario o de un paciente.

![Modelo de datos (2/4): biblioteca, cápsulas y asignaciones.](diagramas/er-2-prescripcion.png)

La segunda vista es la prescripción. Cada ejercicio tiene su dosis por nivel de Otago (`EjercicioNiveles`) y puede declararse no apto para ciertas limitaciones (`EjercicioIncompatibilidades`). Una cápsula agrupa ejercicios con su orden, sus series, repeticiones y descanso, y se asigna a un paciente por un período. La base garantiza que las asignaciones de un paciente no se solapen.

![Modelo de datos (3/4): registros de lo realizado y observaciones.](diagramas/er-3-seguimiento.png)

La tercera vista es el seguimiento. `Registros` guarda cada serie realizada y la enlaza con el paciente, el ejercicio y, si corresponde, la cápsula, su ejercicio y la asignación. Las columnas `modo` (rutina, autoguiado o supervisado) y `medicion` (cámara, tiempo o declarada) indican cómo se hizo. Un índice único sobre `sesion_camara` impide guardar dos veces la misma sesión. `Observaciones` guarda las notas fechadas del kinesiólogo. Su relación con `Usuarios`, que indica quién la escribió, no se dibuja para no saturar la vista.

![Modelo de datos (4/4): estructura heredada del prototipo.](diagramas/er-4-heredado.png)

La cuarta vista es lo que viene del prototipo de 2023 y convive con las cápsulas: rutinas, sesiones y los ejercicios de una rutina. Sigue enlazada a `Registros`, así que lo evaluado antes de las cápsulas se conserva.

### 6.3 Decisiones de modelado

| Decisión | Por qué | Dónde |
|---|---|---|
| Baja lógica de pacientes (`activo`, `inactivado_en`, `inactivado_por`) | El historial clínico se conserva. | Migración 8 (HT-06) |
| Claves foráneas con borrado restringido hacia usuarios, ejercicios y cápsulas (`on delete restrict`) | Los resultados guardados apuntan a ellos. Borrarlos rompería la trazabilidad. | Migraciones 8 y 12 |
| Restricción de exclusión sobre `daterange(fecha_inicio, fecha_termino)` por paciente | La base decide sobre el solapamiento, incluso si dos peticiones llegan a la vez. | Migración 12 |
| Funciones SQL para lo que toca varias tablas (`guardar_capsula`, `duplicar_capsula`, `ajustar_plan`, `definir_incompatibilidades`) | Una sola transacción: o queda todo o no queda nada. | Migraciones 12, 18 y 19 |
| Ajustar el plan es copiar la cápsula, no editarla | Editarla en el lugar rompería la trazabilidad de qué hizo la persona bajo qué plan. | Migración 18 |
| Cápsulas privadas de su autor | Reutilizar es duplicar. El kinesiólogo solo ve y asigna las suyas. | Migración 12 y RLS |
| Contraseñas derivadas con restricción en la base | La base rechaza guardar una contraseña que no esté derivada (formato scrypt o pbkdf2). | Migración 15 |
| Solo la huella del código de acceso | Un volcado de la base no permite calcular los códigos fuera de línea. | Migración 13 |
| `Auditoria` de solo agregar, con disparadores que impiden modificar y truncar | Un registro de accesos que se pudiera editar no sirve como registro. | Migración 4 |
| Búsqueda sin tildes con una columna generada y un índice de trigramas | Buscar «sentadilla» o «Sentadílla» da el mismo resultado, y es rápido. | Migración 11 |
| Restricciones `check` en los dominios cerrados (rol, nivel, modo, medición, unidad de dosis) | Un valor inválido no entra, aunque falle la aplicación. | Varias |

### 6.4 Seguridad en la base

La migración 3 activó la seguridad por fila en todas las tablas y revocó los permisos de las claves públicas. Desde la migración 16, cada petición consulta con un token de 2 minutos firmado por el servidor, con tres datos: `uid`, `rol` y `pid`. Las políticas leen esos datos con funciones del esquema `kinemira`, como `kinemira.rol()`, `kinemira.usuario_id()` y `kinemira.puede_gestionar_paciente()`. Con las 30 políticas, un kinesiólogo solo alcanza a sus pacientes y la persona mayor solo a lo suyo. Ninguna identidad de usuario puede leer la contraseña. La clave de servicio, que omite las políticas, se usa solo en el ingreso, en la auditoría y en lo que el servidor guarda después de verificar un token firmado.

### 6.5 Las migraciones

| # | Migración | Qué incorpora | Tablas nuevas | Políticas RLS |
|---|---|---|---|---|
| 1 | `20260707000000_init_schema` | Esquema inicial recreado con Supabase local (7 tablas del prototipo). | Limitaciones, Usuarios, Pacientes, Ejercicios, Sesiones, Rutinas, Registros | — |
| 2 | `20261003000000_usuarios_perfil` | Perfil de usuario: activo, creado_en, ultimo_acceso, debe_cambiar_password. | — | — |
| 3 | `20261021000000_seguridad_rls` | RLS activo y permisos de anon y authenticated revocados (Sprint 1). | — | — |
| 4 | `20261021120000_auditoria_accesos` | Auditoría de accesos de solo agregar (Sprint 1). | Auditoria | — |
| 5 | `20261022100000_rutina_ejercicios` | HU-01: los ejercicios de una rutina, con orden. | RutinaEjercicios | — |
| 6 | `20261022110000_ejercicio_evaluacion_camara` | HU-03: qué ejercicios evalúa la cámara (tipo_evaluacion). | — | — |
| 7 | `20261022120000_registros_evaluacion` | HU-04: guardar el resultado de la evaluación en Registros. | — | — |
| 8 | `20261023100000_modelo_datos_ht06` | HT-06: autoría, baja lógica, claves foráneas restrictivas e índices. | — | — |
| 9 | `20261023110000_catalogo_limitaciones` | HU-06: catálogo de limitaciones físicas. | — | — |
| 10 | `20261023120000_catalogo_otago` | HU-37 y HU-07: biblioteca de ejercicios con dosis por nivel (Otago). | EjercicioNiveles | — |
| 11 | `20261023130000_busqueda_ejercicios` | HU-07: búsqueda sin tildes (unaccent y trigramas). | — | — |
| 12 | `20261023140000_capsulas_y_asignaciones` | HU-08, HU-09 y HU-10: cápsulas, sus ejercicios y asignaciones sin solapamiento. | Capsulas, CapsulaEjercicios, AsignacionesCapsula | — |
| 13 | `20261024100000_acceso_persona_mayor` | HU-12: rol Paciente y acceso por código. | AccesosPaciente | — |
| 14 | `20261024110000_registros_de_capsula` | HU-13 a HU-15 y HU-17: Registros enlazado a cápsula, ejercicio, asignación, modo y medición. | — | — |
| 15 | `20261025100000_contrasenas_cifradas` | HU-29: restricción de contraseñas derivadas. | — | — |
| 16 | `20261025110000_rls_por_rol` | HU-30: políticas de fila por rol y funciones de identidad. | — | 27 |
| 17 | `20261025120000_guia_por_voz` | HU-22: voz activable por paciente. | — | — |
| 18 | `20261026100000_observaciones_y_ajuste_de_plan` | HU-25: observaciones fechadas y ajustar el plan. | Observaciones | 2 |
| 19 | `20261027100000_incompatibilidades` | HU-11: ejercicios no aptos por limitación. | EjercicioIncompatibilidades | 1 |
| 20 | `20261028100000_actividad_de_pacientes` | HU-24: última actividad por paciente (adherencia). | — | — |

### 6.6 Diferencias con el modelo objetivo de septiembre

El 9 de septiembre elaboramos un modelo entidad-relación objetivo de 17 tablas (`proyecto 4/modelo-datos/`). El esquema real sigue ese modelo en lo esencial, pero decidió distinto en estos puntos.

| En el modelo objetivo | En el esquema real | Motivo |
|---|---|---|
| `Bitacora` | `Auditoria` | Registra accesos y acciones con su resultado, y es de solo agregar. |
| `Reportes` (guarda cada reporte generado) | No existe: el PDF se genera al pedirlo | Es un dato de salud derivado. No guardarlo evita una copia que se puede desfasar. La descarga queda en la auditoría. |
| `PacienteLimitacion` (varias limitaciones por paciente) | `Pacientes.fk_id_limitacion` (una) | Una sola limitación cubre el catálogo actual. Falta confirmar con el cliente si un paciente puede tener varias. |
| `EjercicioLimitacion` | `EjercicioIncompatibilidades` | La relación es de exclusión (no apto), no de pertenencia. |
| `Retroalimentaciones` | No existe | La guía, la corrección y el refuerzo se calculan con servicios y frases configurables. No se guardan. |
| `mfa_habilitado` y `mfa_secret` en `Usuarios` | No existen | Se descartó el segundo factor. |
| `Pacientes.fk_id_usuario` | `Usuarios.fk_id_paciente` | La relación se guarda del lado de la cuenta, con una restricción que la liga al rol. |

<!-- pagebreak -->

## 7. Implementación y refinamiento sucesivo

### 7.1 Cómo se trabajó

Trabajamos por sprints. Los sprints 1 a 3 y los sprints 4 y 5 salieron de la línea `proyecto4-hogar-de-cristo`, y el sprint 6 de la rama `sprint6`. Hubo un PR por sprint. Cada historia se cerró con su código, sus pruebas y, si tocaba la base, su migración. El CI corre en cada subida. Las historias salen del backlog de 44 historias y 174 puntos, cargado en Jira y Redmine. Jira todavía no refleja el avance real, así que este informe toma el backlog del repositorio como referencia.

### 7.2 Los sprints

| Sprint | Historias y trabajo | Commits y PR |
|---|---|---|
| 1 | Seguridad del servidor y de la base (RLS, CSP, límite de intentos), separación en capas, rediseño de la interfaz, auditoría de accesos, HU-01 ejercicios en rutina, HU-03 la cámara evalúa el ejercicio real, HU-04 guardar el resultado, HT-03 pruebas del motor, HT-04 integración continua y HT-27 medición de caudal. | `aae0053` a `29060fa`. PR #1, unido. |
| 2 | Renombre a Kinemira, HT-06 modelo de datos, HU-06 limitaciones, HU-37, HU-07 y HU-02 biblioteca de Otago, HU-05 historial, HU-08, HU-09 y HU-10 cápsulas y asignaciones, gitleaks y semgrep en el CI. | `9d903c7` a `a6ba154`. PR #2, unido. |
| 3 | HU-12 acceso con código, HU-13 a HU-15 y HU-17 recorrido autoguiado y supervisado, HT-07 accesibilidad verificable y transporte de cámara compartido. | `be83013` a `29b94b6`. PR #3, unido. |
| 4 | HU-29 contraseñas derivadas, HT-09 canal de cámara protegido, HU-30 control de acceso por fila, HU-18 a HU-22 guía por voz, corrección, refuerzo y resumen. | `67273ad` a `fb1c7b0`. PR #4, abierto. |
| 5 | HU-28 conexión adaptable, HU-23 y HU-25 evolución y observaciones, HU-11 advertencia de ejercicio no apto, HU-31 publicación con certificado, HU-33 validación de alertas y HT-08 documentación técnica. | `7870965` a `6970786`. PR #4, abierto. |
| 6 | HU-24 adherencia, HU-26 reporte en PDF, HU-32 cuentas (ya existían y solo se trazaron), HU-34 y HU-35 (manuales y protocolo de pruebas) y rediseño de las pantallas de la persona mayor. | `9e3d842`, `1951e67` y `acbac2d`, subidos. El cierre `f779819` está en local. Sin PR. |

### 7.3 Qué se refinó

El refinamiento sucesivo no fue solo agregar. Varias decisiones cambiaron al avanzar.

- **De rutinas a cápsulas.** El prototipo tenía rutinas vacías por paciente. El sprint 1 les dio ejercicios (HU-01), y el sprint 2 introdujo la cápsula, que es la unidad que pidió el cliente. Las rutinas siguen existiendo y enlazadas (vista 4 del modelo), para no perder lo evaluado.
- **De la seguridad en las rutas a la seguridad también en la base.** El sprint 1 cerró el acceso público y dejó la base en «denegar todo», con la clave de servicio en el servidor. El sprint 4 la reemplazó por políticas por rol, con la identidad de cada petición, y obligó a revisar cada uso de la clave de servicio.
- **De la clave al código para la persona mayor.** El diseño original suponía un ingreso con contraseña. El sprint 3 creó el rol Paciente con un código personal que se guarda solo como huella.
- **De la advertencia al componer a la advertencia al asignar** (HU-11). El documento la ubicaba en CU-05, pero una cápsula no tiene limitación hasta que se asigna.
- **De contraseñas en texto a contraseñas derivadas** (HU-29). Migramos las heredadas, y la base ahora rechaza el texto plano.
- **Del segundo factor al riesgo aceptado** (HU-36). Se descartó.
- **De un transporte fijo a uno adaptable** (HU-28). Primero se midió el caudal (HT-27) y después se adaptó la calidad y el tamaño del cuadro a la conexión medida.
- **De JavaScript sin compilar a Vue 3 con Vite.** Al principio cada pantalla era una plantilla del servidor con su propio JavaScript. Migramos todas a componentes de Vue 3 con Vite, para escribirlas de la misma forma y reutilizar sus partes. Las rutas de Flask ahora entregan solo los datos que cada pantalla muestra. Por ejemplo, el perfil ya no recibe el hash de la contraseña. El núcleo de la sesión (máquina de estados, ejecutor, transporte, guía por voz y esqueleto) no se modificó.
- **De dos ejercicios medidos por cámara a ocho.** Antes, la cámara evaluaba dos ejercicios. La rama `piloto-vue` mide ocho de los 23 ejercicios de la biblioteca de Otago, mediante perfiles definidos por datos, sin reescribir los procesadores existentes. Los umbrales de los perfiles nuevos son heurísticas que todavía no se han calibrado con personas, y por eso se muestran como «sin calibrar».

### 7.4 Verificación

| Prueba | Resultado |
|---|---|
| Pruebas de Python con Postgres local y las 20 migraciones (rama `sprint6`, corrida del 2 de noviembre de 2026) | **1250 pasan**, 1 se omite y 4 fallan como se espera (`xfail`, hallazgos conocidos del motor) |
| Pruebas de Python en la rama `piloto-vue` (corrida del 2 de noviembre, con la base real y RLS) | 1184 pasan |
| Pruebas de JavaScript (`node --test` sobre `tests/js/`) | 97 pasan |
| Motor de visión con videos reales (`-m vision`) | 15 pruebas en `sprint6` y 16 en `piloto-vue` |
| Pruebas de navegador (Chromium con cámara falsa y axe-core) | 16 en `sprint6`, no repetidas el 2 de noviembre. 29 en `piloto-vue`, que pasaron en cuatro corridas normales. Incluyen cada pantalla de cada rol con axe, el botón Atrás, los enlaces compartidos, la sesión caducada y el uso en teléfono. |
| Estado del CI | Los PR #1 a #4 terminaron con éxito. El sprint 6 no tiene CI porque no tiene PR. |

### 7.5 Lo que falta para cerrar

- Subir el cierre del sprint 6 (`f779819`), correr el CI y abrir su PR. Antes hay que unir el PR #4.
- Subir la interfaz en Vue 3 (`piloto-vue`), con su parte de back y de front juntas en cada PR.
- Probar con al menos tres personas mayores y con el kinesiólogo (HU-34). El protocolo, el consentimiento en borrador, la pauta y el resumen de resultados están en `docs/pruebas_usuarios/`. Sin esas pruebas no hay evidencia de usabilidad. Falta agendarlas y firmar los consentimientos.
- Probar la cámara y la voz con una persona real y con un lector de pantalla.
- Revisar la corrida de navegador con la prueba de caudal activada (`CAUDAL=1`). Hoy falla de forma intermitente al final, aunque la corrida normal pasa todas las pruebas.
- Volver a tomar las capturas del manual con la interfaz en Vue 3, y redactar el informe final en el formato de la universidad.
- Obtener la firma del cliente en la carta de aprobación. La plantilla existe y está sin firmar.

<!-- pagebreak -->

## 8. Descripción general del modelo de análisis: decisiones y supuestos

### 8.1 Visión general

El análisis de Kinemira se compone de tres modelos que se complementan.

- **El modelo de contexto y de casos de uso** (informe de avance 2, primera parte) dice qué hace el sistema: cinco subsistemas, tres actores y trece casos de uso, doce de ellos vigentes.
- **El modelo de interacción** (sección 5) dice cómo colaboran los componentes en cada caso de uso, incluidas las rutas alternativas, y lo reúne por subsistema.
- **El modelo de datos** (sección 6) dice qué se conserva y qué reglas protege la base.

La arquitectura es la misma en los tres. El navegador pide, una ruta de Flask valida con un formulario, un servicio puro aplica las reglas, un repositorio habla con la base, y la base se protege con sus restricciones y políticas. La evaluación por cámara es la excepción: pasa por un canal en tiempo real y un motor que no se reescribe.

### 8.2 Decisiones de diseño

Las decisiones están documentadas con su motivo y su costo en `docs/decisiones_arquitectura.md`. La tabla resume las que afectan el análisis.

| N.º | Decisión | Motivo | Costo |
|---|---|---|---|
| 1 | El núcleo del motor de visión no se reescribe | Los umbrales clínicos están calibrados contra una versión concreta de MediaPipe y contra videos reales. | El motor arma la sesión por cuadros y no por tiempo. |
| 2 | La cámara la captura el navegador, y el servidor solo evalúa | El contenedor no necesita acceso al hardware. | Exige HTTPS fuera de `localhost` y consume la subida de la conexión de casa. |
| 3 | Capas con reglas puras en el medio | Las reglas se prueban sin servidor ni base de datos y se reutilizan entre pantallas. | Más archivos pequeños. |
| 4 | Seguridad en la base, no solo en las rutas | Son datos de salud: si una ruta olvidara un permiso, la base lo negaría. | Un secreto más que administrar, y políticas que probar contra Postgres real. |
| 5 | Bibliotecas existentes antes que código propio | Menos superficie para errores. | Dependencia de terceros, mitigada con versiones fijas y `pip-audit`. |
| 6 | Interfaz en Vue 3 con Vite, y la lógica de la sesión de cámara en módulos de JavaScript propio | Todas las pantallas se escriben igual, con componentes reutilizables. La CSP sigue prohibiendo scripts en línea y `eval`. | Un paso de compilación con Node y revisar las dependencias de npm. |
| 7 | Pantalla de la persona mayor aparte de la del profesional | Son usuarios con necesidades distintas (RNF-06 y RNF-09). | Dos layouts que mantener. |
| 8 | Cápsulas privadas, y ajustar el plan es copiar | Conserva la trazabilidad de qué hizo la persona bajo qué plan. | Cápsulas duplicadas en el historial. |
| 9 | Lo clínico lo define el cliente | El equipo no es el clínico. Las advertencias informan y no bloquean. | Datos clínicos que nacen vacíos o marcados para validar. |
| 10 | Sin segundo factor de autenticación | Decisión del equipo (HU-36). | Riesgo aceptado y compensado con otros controles. |
| 11 | Un solo proceso con hilos | Las sesiones de cámara y los topes viven en memoria. | Un servidor por despliegue. |
| 12 | La interacción se modela por caso de uso y por subsistema, y el segundo se genera desde el primero | Evita que los diagramas se contradigan. | Los diagramas de comunicación no se retocan a mano. Se corrige la secuencia y se regenera. |

### 8.3 Supuestos

| Supuesto | Qué pasa si es falso | Cómo se valida |
|---|---|---|
| La persona mayor tiene un computador o un teléfono con cámara y un navegador moderno. | No puede usar el modo autoguiado, y queda el modo supervisado. | Prueba con personas mayores (HU-34), que todavía no se ha hecho. |
| La conexión residencial alcanza para enviar unos 20 cuadros por segundo. | El motor puede perder repeticiones. | El sistema adapta calidad y tamaño a la conexión medida (HU-28). Falta medirlo en domicilios. |
| Una persona mayor recuerda un código de 10 caracteres o usa su enlace personal. | No puede entrar. | Pauta de HU-34. El kinesiólogo puede generar un código nuevo. |
| El código de acceso caduca a los 180 días y hay uno activo por paciente. | El kinesiólogo debe renovarlo. | Falta confirmar la vigencia con el cliente. |
| Un paciente tiene una sola limitación física y una sola cápsula vigente a la vez. | Habría que permitir varias. | Falta confirmar con el cliente. |
| Un kinesiólogo solo ve a sus pacientes y sus cápsulas. El administrador no ve datos clínicos. | Un kinesiólogo no podría cubrir a un colega. | Lo acordado en el documento de requisitos. |
| Siete días sin actividad marcan un posible abandono. | La marca puede dar falsos positivos o negativos. | Es configurable. El cliente define el valor final. |
| Las frases de la guía y los tiempos por ejercicio son razonables. | La guía podría decir algo clínicamente inadecuado. | El kinesiólogo los revisa antes de darlos por válidos. |
| El servidor será el computador del cliente, sin acceso desde fuera. | Hacen falta dominio, servidor y HTTPS. | Falta la decisión del cliente sobre el alojamiento. |
| El volumen de uso cabe en un proceso. | Habría que sacar sesiones y topes a un almacén compartido. | Decisión 11. |

### 8.4 Diferencias con el informe de avance 2 (primera parte)

El código avanzó después del 14 de octubre. Estas diferencias deben corregirse en el informe de la primera parte y en el documento de requisitos. Esa corrección está pendiente.

| Dónde | Lo que dice | Lo que hay hoy |
|---|---|---|
| §9.1, estado de los casos de uso | Casi todos planificados | Implementados, salvo CU-02 (ver la sección 4.1). |
| §9.1 y §7.3, CU-02 y RNF-02 | Segundo factor planificado para el sprint 4 | Descartado el 22 de octubre (HU-36). Falta avisar al cliente y reflejarlo en el documento de requisitos. |
| §7.1, SS-04 | No implementada | Implementada: recorrido, guía por voz, corrección y refuerzo. |
| §9.2, CU-05, flujo 2a | La advertencia de ejercicio no apto sale al componer la cápsula | Sale al asignarla (CU-06). |
| §9.2, CU-13, flujo 2b | La cuenta clínica incluye la inscripción del segundo factor | Se descartó junto con CU-02. |
| §13, herramientas | Sin reportlab, PyJWT, Flask-Limiter, Flask-Talisman, Playwright, axe-core, Caddy, gitleaks ni semgrep | Todas están en uso (sección 2). |
| Modelo de datos | Modelo objetivo de 17 tablas (septiembre) | Esquema real de 16 tablas (sección 6.6). |
| §10.1, mensaje 10 de la secuencia de evaluación | El registro figura como faltante, planificado en HU-04 | Implementado. Ver CU-09. |

<!-- pagebreak -->

## 9. Conclusiones y trabajo futuro

### 9.1 Descubrimientos

1. **El diseño se puede comprobar.** Cada caso de uso vigente tiene su interacción con las rutas alternativas, y cada subsistema tiene su diagrama de comunicación. Los dos coinciden porque uno se deriva del otro, y las rutas de los diagramas existen en el código.
2. **El modelo de datos real es más simple que el objetivo, y tiene más defensas.** Quitamos tablas que resultaron innecesarias (reportes guardados, retroalimentaciones y segundo factor). Pasamos a la base reglas que antes estaban en el código: exclusión de fechas, baja lógica, auditoría de solo agregar y seguridad por fila.
3. **El refinamiento corrigió decisiones propias.** La advertencia de ejercicio no apto, la seguridad y el acceso de la persona mayor cambiaron de lugar al verlos funcionar. La interfaz pasó a Vue 3 para escribir todas las pantallas de la misma forma.
4. **Lo que falta es validación, no construcción.** Las funciones están, pero ninguna se ha probado con una persona mayor ni con el kinesiólogo. La siguiente tarea es la HU-34.

### 9.2 Riesgos

| Riesgo | Mitigación |
|---|---|
| Sin servidor ni dominio, la persona mayor no puede ejercitarse desde su casa. | El código está listo. Falta la decisión del cliente (RNF-10). |
| Sin segundo factor, una cuenta clínica robada da acceso a sus pacientes. | scrypt, límites de intentos, sesión de 8 horas, auditoría y políticas de fila. Riesgo aceptado. |
| El motor subcuenta las flexiones de `push1.mp4`, y las alertas con repeticiones mal hechas no se han validado. | Está documentado. Las decisiones clínicas quedan en manos del cliente. |
| Los parámetros clínicos (incompatibilidades, tiempos, frases y umbral de abandono) no los ha validado el kinesiólogo. | Quedan vacíos o marcados para validación. |
| Los sprints 4 a 6 dependen de PR abiertos o de ramas sin subir. | Subir cada sprint con su parte de back y de front, y unirlos en orden. |

### 9.3 Trabajo futuro

- Validar el sistema con personas mayores y con el kinesiólogo (HU-34), con un piloto de dos semanas para evaluar si el refuerzo positivo sostiene la adherencia. Una sola sesión no basta para afirmarlo.
- Calibrar con voluntarios los umbrales de los ocho ejercicios que se miden por cámara, y decidir si las flexiones exigen extensión completa.
- Cambiar el armado de la sesión de «8 cuadros» a «0,3 segundos», que es la alternativa para conexiones lentas. El plan B es un video comprimido, que pesa unas 35 veces menos que la secuencia de JPEG.
- Medir en dos o tres domicilios reales.
- Publicar el sistema con dominio, servidor y HTTPS, cuando el cliente decida el alojamiento.
- Implementar el equilibrio y el riesgo de caída (Aporte B de la etapa de visión). Quedó fuera por falta de datos para calibrar un umbral clínico.
- Completar la protección de datos: derechos del titular, plazos de conservación según la Ley 21.719, respaldos y una prueba dinámica de seguridad.

<!-- pagebreak -->

## Anexo A. Trazabilidad entre casos de uso, interacciones, subsistemas y datos

| Caso de uso | Interacción | Subsistema | Requisitos | Tablas que toca |
|---|---|---|---|---|
| CU-01 | SEC-01a, SEC-01b | SS-01 | RF-01, RF-18, RNF-01 | `Usuarios`, `AccesosPaciente`, `Auditoria` |
| CU-03 | SEC-03 | SS-02 | RF-02, RF-03 | `Pacientes`, `Limitaciones` |
| CU-04 | SEC-04 | SS-02 | RF-04 | `Ejercicios`, `EjercicioNiveles`, `EjercicioIncompatibilidades` |
| CU-05 | SEC-05 | SS-02 | RF-05, RF-16 | `Capsulas`, `CapsulaEjercicios`, `Ejercicios`, `EjercicioNiveles` |
| CU-06 | SEC-06 | SS-02 | RF-14, RF-17 | `AsignacionesCapsula`, `Capsulas`, `EjercicioIncompatibilidades` |
| CU-07 | SEC-07 | SS-04 | RF-09, RF-18 a RF-21 | `AsignacionesCapsula`, `CapsulaEjercicios`, `Registros` |
| CU-08 | SEC-08 | SS-03 | RF-06 a RF-08, RF-15, RNF-03 | Ninguna mientras evalúa. Guarda al cerrar (CU-09). |
| CU-09 | SEC-09 | SS-05 | RF-10 | `Registros`, `Auditoria` |
| CU-10 | SEC-10 | SS-05 | RF-11 | `Registros`, `Observaciones`, `AsignacionesCapsula` |
| CU-11 | SEC-11 | SS-05 | RF-12 | Lee lo de CU-10 y escribe en `Auditoria` |
| CU-12 | SEC-12 | SS-05 | RF-22 | `Observaciones`, `Capsulas`, `CapsulaEjercicios`, `AsignacionesCapsula` |
| CU-13 | SEC-13 | SS-01 | RF-13, RNF-01 | `Usuarios` |

## Anexo B. Pendientes

| N.º | Pendiente | Responsable | Sección |
|---|---|---|---|
| 1 | Avisar al cliente del descarte del segundo factor y reflejarlo en el documento de requisitos | Equipo | 4.2 y 8.4 |
| 2 | Dominio, servidor y base de producción para publicar el sistema | Cliente y equipo | 4.2 y 8.3 |
| 3 | Medir el caudal en dos o tres domicilios reales | Equipo | 4.2 |
| 4 | Grabar los 8 videos de repeticiones mal hechas, con consentimiento | Equipo | 4.2 |
| 5 | Confirmar con el cliente si un paciente puede tener varias limitaciones | Cliente | 6.6 y 8.3 |
| 6 | Subir el cierre del sprint 6, correr el CI y abrir su PR. Unir antes el PR #4 | Equipo | 7.5 |
| 7 | Subir la interfaz en Vue 3, con su parte de back y de front en cada PR | Equipo | 3 y 7.5 |
| 8 | Agendar las pruebas con personas mayores y con el kinesiólogo, y firmar los consentimientos (HU-34) | Equipo y Hogar de Cristo | 7.5 y 8.3 |
| 9 | Confirmar la vigencia del código de acceso (180 días) | Cliente | 8.3 |
| 10 | Confirmar que basta una limitación y una cápsula vigente por paciente | Cliente | 8.3 |
| 11 | Definir el umbral de abandono (hoy, 7 días) | Cliente | 8.3 |
| 12 | Decidir el alojamiento del sistema | Cliente | 8.3 |
| 13 | Validar los tiempos y las frases de la guía | Kinesiólogo | 4.2 y 8.3 |
| 14 | Decidir si las flexiones exigen extensión completa | Equipo y cliente | 4.2 |
| 15 | Actualizar Jira con el avance real | Equipo | 7.1 |
| 16 | Obtener la firma del cliente en la carta de aprobación | Cliente | 7.5 |
| 17 | Corregir el informe de la primera parte y el documento de requisitos con las diferencias de la sección 8.4 | Equipo | 8.4 |

## Anexo C. Diccionario de datos

Las 16 tablas y 157 columnas, leídas de las migraciones. La columna «Nulo» indica si la columna admite valores nulos.

#### Limitaciones

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `nombre` | text |  | sí |  |
| `descripcion` | text |  | sí |  |
| `activa` | boolean |  | no |  |

#### Usuarios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `username` | text | UQ | no |  |
| `password` | text |  | no | Solo derivada con scrypt; nunca legible con una identidad de usuario. |
| `rol` | text |  | no | Administrador, Kinesiologo o Paciente. |
| `nombre_completo` | text |  | no |  |
| `activo` | boolean |  | no |  |
| `creado_en` | timestamptz |  | no |  |
| `ultimo_acceso` | timestamptz |  | sí |  |
| `debe_cambiar_password` | boolean |  | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | sí | Obligatoria si y solo si el rol es Paciente. |

#### Pacientes

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id_paciente` | bigint | PK | no |  |
| `fk_id_kinesiologo` | bigint | FK → Usuarios | no |  |
| `fk_id_limitacion` | bigint | FK → Limitaciones | sí |  |
| `fecha_nacimiento` | date |  | sí |  |
| `nombre_completo` | text |  | no |  |
| `genero` | text |  | sí |  |
| `peso` | numeric |  | sí |  |
| `estatura` | numeric |  | sí |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |
| `activo` | boolean |  | no | Baja lógica: el historial clínico se conserva. |
| `inactivado_en` | timestamptz |  | sí |  |
| `inactivado_por` | bigint | FK → Usuarios | sí |  |
| `guia_por_voz` | boolean |  | no | La voz se puede desactivar por paciente. |

#### Ejercicios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_usuario` | bigint | FK → Usuarios | sí |  |
| `fk_id_limitacion` | bigint | FK → Limitaciones | sí |  |
| `tipo` | text |  | sí |  |
| `dificultad` | text |  | sí |  |
| `equipamiento` | text |  | sí |  |
| `grupo_muscular` | text |  | sí |  |
| `descripcion` | text |  | sí |  |
| `link_video` | text |  | sí |  |
| `nombre` | text |  | no |  |
| `tipo_evaluacion` | text |  | sí |  |
| `unidad_dosis` | text |  | no |  |
| `por_lado` | boolean |  | no |  |
| `usa_tobillera` | boolean |  | no |  |
| `cantidad_base` | smallint |  | sí |  |
| `descanso_base_seg` | smallint |  | no |  |
| `fuente` | text |  | sí |  |
| `busqueda` | text |  | sí | Columna generada para la búsqueda sin tildes. |

#### Sesiones

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `fecha` | date |  | sí |  |
| `objetivo` | text |  | sí |  |
| `evaluacion` | text |  | sí |  |
| `comentarios` | text |  | sí |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |

#### Rutinas

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `titulo` | text |  | no |  |
| `objetivo` | text |  | sí |  |
| `duracion` | text |  | sí |  |
| `notas` | text |  | sí |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |

#### Registros

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_sesion` | bigint | FK → Sesiones | sí |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | sí |  |
| `serie` | integer |  | sí |  |
| `repeticiones` | integer |  | sí |  |
| `peso` | numeric |  | sí |  |
| `duracion` | numeric |  | sí |  |
| `comentarios` | text |  | sí |  |
| `esfuerzo_percibido` | integer |  | sí |  |
| `evaluacion` | text |  | sí |  |
| `fk_id_paciente` | bigint | FK → Pacientes | sí |  |
| `fk_id_rutina` | bigint | FK → Rutinas | sí |  |
| `sesion_camara` | uuid |  | sí | Índice único parcial: una sesión no se guarda dos veces. |
| `iniciado_en` | timestamptz |  | sí |  |
| `finalizado_en` | timestamptz |  | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `motivo_fin` | text |  | sí |  |
| `repeticiones_incompletas` | integer |  | no |  |
| `movimientos_bruscos` | integer |  | no |  |
| `alertas_asimetria` | integer |  | no |  |
| `rango_medio` | numeric |  | sí |  |
| `asimetria_maxima` | numeric |  | sí |  |
| `detalle` | jsonb |  | no | Tipo de ejercicio, cuadros y errores de forma. |
| `fk_id_capsula` | bigint | FK → Capsulas | sí |  |
| `fk_id_item_capsula` | bigint | FK → CapsulaEjercicios | sí |  |
| `fk_id_asignacion` | bigint | FK → AsignacionesCapsula | sí |  |
| `modo` | text |  | sí | rutina, autoguiado o supervisado. |
| `medicion` | text |  | sí | camara, tiempo o declarada. |
| `repeticiones_objetivo` | smallint |  | sí |  |

#### Auditoria

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `ocurrido_en` | timestamptz |  | no |  |
| `usuario_id` | integer |  | sí | Sin clave foránea a propósito: el registro sobrevive a la baja. |
| `username` | text |  | sí |  |
| `rol` | text |  | sí |  |
| `accion` | text |  | no |  |
| `metodo` | text |  | sí |  |
| `ruta` | text |  | sí |  |
| `paciente_id` | integer |  | sí | Sin clave foránea a propósito. |
| `estado_http` | smallint |  | sí |  |
| `resultado` | text |  | no |  |
| `ip` | text |  | sí |  |
| `agente` | text |  | sí |  |

#### RutinaEjercicios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_rutina` | bigint | FK → Rutinas | no |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `orden` | integer |  | no |  |

#### EjercicioNiveles

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `nivel` | char(1) |  | no | A, B, C o D (niveles de Otago). |
| `cantidad` | smallint |  | no |  |
| `series` | smallint |  | no |  |
| `apoyo` | text |  | sí |  |
| `nota` | text |  | sí |  |

#### Capsulas

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_usuario` | bigint | FK → Usuarios | no |  |
| `nombre` | text |  | no |  |
| `objetivo` | text |  | sí |  |
| `notas` | text |  | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `modificado_en` | timestamptz |  | no |  |

#### CapsulaEjercicios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_capsula` | bigint | FK → Capsulas | no |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `orden` | integer |  | no | Único dentro de la cápsula. |
| `series` | smallint |  | no |  |
| `cantidad` | smallint |  | no |  |
| `descanso_seg` | smallint |  | no |  |
| `nivel` | char(1) |  | sí |  |
| `apoyo` | text |  | sí |  |
| `tobillera_kg` | numeric(4, 1) |  | sí |  |

#### AsignacionesCapsula

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_capsula` | bigint | FK → Capsulas | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `fecha_inicio` | date |  | no |  |
| `fecha_termino` | date |  | no | Sin solapamiento por paciente (restricción de exclusión). |
| `frecuencia_semanal` | smallint |  | no |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `modificado_en` | timestamptz |  | no |  |

#### AccesosPaciente

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `huella` | text | UQ | no | HMAC-SHA256 del código; el código no se guarda. |
| `creado_por` | bigint | FK → Usuarios | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `expira_en` | timestamptz |  | no | El código caduca a los 180 días. |
| `revocado_en` | timestamptz |  | sí |  |
| `ultimo_uso` | timestamptz |  | sí |  |

#### Observaciones

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `fk_id_usuario` | bigint | FK → Usuarios | no |  |
| `fecha` | date |  | no |  |
| `texto` | text |  | no |  |
| `creado_en` | timestamptz |  | no |  |

#### EjercicioIncompatibilidades

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `fk_id_limitacion` | bigint | FK → Limitaciones | no |  |
| `motivo` | text |  | sí |  |
| `definido_por` | bigint | FK → Usuarios | sí |  |
| `creado_en` | timestamptz |  | no |  |

