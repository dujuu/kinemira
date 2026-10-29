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

Esta entrega es la segunda parte evaluable de Proyecto IV. La primera parte (Informe de Avance 2, del 14 de octubre) describió el problema, los requisitos, los casos de uso y el plan. Esta parte documenta cómo se **diseñó y se implementó** Kinemira: las herramientas elegidas, el alcance del producto con ese stack, las interacciones de cada caso de uso, el modelo de datos y cómo se refinó el sistema sprint a sprint.

Lo esencial, con cifras que salen del repositorio y de la base de datos y no de estimaciones:

- **Herramientas.** Python 3.12, Flask y Flask-SocketIO sobre un contenedor Docker; MediaPipe y OpenCV para la visión; PostgreSQL 17 con Supabase local y control de acceso por fila; todo en GitHub con integración continua de {{trabajos_ci}} trabajos (sección 2).
- **Interacciones.** {{secuencias}} diagramas de secuencia cubren los 12 casos de uso vigentes (CU-01 tiene dos, uno por cada forma de ingresar). Suman {{mensajes}} mensajes y {{alternativas}} rutas alternativas (errores, rechazos de seguridad y opciones). {{vinculos}} vínculos reúnen esos mensajes en cinco diagramas de comunicación, uno por subsistema, y se generan desde las mismas secuencias para que no se contradigan (sección 5).
- **Datos.** {{tablas}} tablas, {{columnas}} columnas, {{fks}} claves foráneas y {{politicas}} políticas de seguridad por fila, creadas por {{migraciones}} migraciones versionadas (sección 6).
- **Implementación.** Cinco sprints están en GitHub y el sexto está en una rama local sin subir. El detalle y la verificación están en la sección 7.
- **Lo que cambió respecto del informe del 14 de octubre.** El código avanzó más que ese documento: la mayoría de los casos de uso que allí figuran como «Planificado» ya existen, y el segundo factor de autenticación se descartó. La sección 8.4 lista las diferencias para que el informe anterior se corrija.
- Lo que no se puede afirmar con evidencia queda marcado `[PENDIENTE: …]` y se reúne en el Anexo B.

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
9. Conclusiones
- Anexo A. Trazabilidad entre casos de uso, interacciones, subsistemas y datos
- Anexo B. Pendientes
- Anexo C. Diccionario de datos

<!-- pagebreak -->

## 1. Alcance de esta entrega

La pauta de la segunda parte pide ocho cosas. La tabla dice dónde está cada una y en qué estado.

| Punto de la pauta | Dónde | Estado |
|---|---|---|
| Seleccionar las herramientas o framework de implementación | Sección 2 | Cubierto |
| El proyecto debe estar en GitHub | Sección 3 | Cubierto; la rama del Sprint 6 aún no se sube |
| Definir el alcance del producto según las herramientas | Sección 4 | Cubierto |
| Diagramas de interacción (uno por caso de uso o diagrama colaborativo de subsistemas) e identificar los criterios | Secciones 5.1 y 5.2 | Cubierto: uno por caso de uso y además uno colaborativo por subsistema |
| Modelar los datos y la herramienta de almacenamiento | Sección 6 | Cubierto |
| Implementación y refinamiento sucesivo | Sección 7 | Cubierto; la validación con usuarios reales está pendiente |
| Coherencia entre los diagramas colaborativos y los de interacción, con todas las rutas alternativas | Secciones 5.3 y 5.4 | Cubierto y verificado con un script |
| Descripción general del modelo de análisis, con decisiones y supuestos | Sección 8 | Cubierto |

### Cómo se elaboró

- **Todo dato sale del repositorio o de la base.** Las cifras de esquema las lee un script de las migraciones; las rutas citadas en los diagramas se comprueban contra el código; los diagramas de comunicación se derivan de las secuencias. Lo que no consta en esas fuentes se marca `[PENDIENTE]`.
- **Los diagramas** se hicieron con la skill `diagram-design`, en la variante minimal light, igual que en la primera parte. Los generadores están en `docs/avance2/_generadores/` y producen los archivos HTML y PNG de `docs/avance2/diagramas/`.
- **Repositorios.** El código está en `GerontoApp-Modular` y los documentos en la raíz del repositorio; ambos apuntan al mismo remoto en GitHub (sección 3).

<!-- pagebreak -->

## 2. Herramientas y framework seleccionados

### 2.1 El stack

Las versiones son las fijadas en `requirements.txt` y `requirements.lock.txt`; el motor de visión se mantiene congelado a propósito (sección 8.2, decisión 1).

| Capa | Herramienta | Versión | Para qué se usa |
|---|---|---|---|
| Lenguaje | Python | 3.12 (imagen `python:3.12-slim`) | Backend y motor de visión. |
| Servidor web | Flask | 3.1.3 | Rutas, plantillas y formularios. |
| Tiempo real | Flask-SocketIO | 5.6.1 | Canal por el que el navegador envía cuadros y recibe conteo y alertas. |
| Servidor de producción | gunicorn | 26.2.0 | Un proceso con 50 hilos (decisión 11). |
| Sesiones y formularios | Flask-Login, Flask-WTF, WTForms | 0.6.3, 1.3.0, 3.2.2 | Sesión por rol y validación de cada formulario. |
| Seguridad web | Flask-Limiter, Flask-Talisman | 4.1.1, 1.1.0 | Límite de intentos y cabeceras seguras (CSP estricta). |
| Contraseñas | scrypt de Werkzeug | 3.1.9 | Derivar las contraseñas; nunca se guardan en claro. |
| Identidad hacia la base | PyJWT | 2.15.0 | Token de 2 minutos con la identidad de cada petición. |
| Visión | MediaPipe (Tasks API, `pose_landmarker_lite`) | 0.10.35 | 33 puntos del cuerpo; el modelo se verifica por SHA-256. |
| Cálculo | OpenCV, NumPy | 5.0.0.93, 2.5.1 | Geometría sobre cuadros y cálculo numérico. |
| Base de datos | PostgreSQL con Supabase local (PostgREST) | 17 | Datos clínicos y de cuentas; migraciones versionadas. |
| Cliente de la base | supabase-py, postgrest | 2.31.0 | Acceso a PostgREST desde los repositorios. |
| Reporte | reportlab | 5.1.0 | PDF del reporte de progreso. |
| Interfaz | HTML, htmx, JavaScript sin compilación, Bootstrap | vendorizados | Pantallas del kinesiólogo y de la persona mayor; la cámara y la voz las da el navegador. |
| Empaquetado | Docker y docker-compose | — | Despliegue reproducible y portable. |
| Publicación | Caddy | 2.10 | Certificado HTTPS que se renueva solo; solo al publicar. |
| Pruebas | pytest, hypothesis, Playwright, axe-core, `node --test` | — | Unitarias, de propiedades, de navegador, de accesibilidad y de JavaScript. |
| Calidad y seguridad | ruff, bandit, pip-audit, gitleaks, semgrep | — | Análisis estático, dependencias y secretos en el CI. |
| Control de versiones e integración continua | Git, GitHub, GitHub Actions | — | Historial, ramas, PR y CI. |
| Gestión | Jira, Redmine (UTA) | — | Backlog Scrum y carta Gantt. |

{{figura:arquitectura}}

### 2.2 Criterios de selección

Los criterios salen de las decisiones de diseño documentadas en el repositorio (`docs/decisiones_arquitectura.md`):

1. **Continuidad con el sistema heredado.** Flask, Flask-Login y el esquema de Postgres venían del prototipo de 2023; se modernizaron sin cambiar de framework.
2. **Reproducibilidad.** Dependencias fijadas con `==`, imagen base fijada y modelo de pose verificado por SHA-256, porque los umbrales clínicos están calibrados contra una versión concreta de MediaPipe.
3. **Portabilidad.** Todo corre desde el navegador en Linux, macOS y Windows, sin hardware exclusivo (RNF-04, RNF-05).
4. **Seguridad de datos de salud.** Contraseñas derivadas, control de acceso por fila en la base, auditoría de solo agregar y CSP estricta.
5. **Bibliotecas existentes antes que código propio.** Voz con la API del navegador, `limits` para los topes, PyJWT, scrypt de Werkzeug, htmx, Caddy y axe-core; código propio solo donde el problema es del dominio.
6. **Verificabilidad.** Cada herramienta debe poder probarse en el CI sin intervención manual.

### 2.3 Alternativas descartadas

| Decisión | Alternativa | Por qué se descartó |
|---|---|---|
| Captura de cámara en el navegador | Capturar en el servidor | El contenedor no accede al hardware (en Windows no está bien soportado) y la cámara es la de cada casa. |
| MediaPipe Tasks API | API antigua de MediaPipe | La API antigua fue retirada; la nueva es la única con soporte activo. |
| Postgres local con Supabase | Proyecto de Supabase del prototipo | El proyecto de 2023 dejó de existir; se recreó con migraciones versionadas. |
| JavaScript sin compilación | Framework con paso de compilación | La CSP prohíbe scripts en línea y `eval`; el mismo archivo se prueba con `node --test` y se sirve tal cual. |
| Un proceso con hilos | Varios procesos | Las sesiones de cámara y los topes de intentos viven en memoria; con más procesos habría que externalizarlos. |
| Seguridad también en la base | Solo permisos en las rutas | Si una ruta olvidara un permiso, la base igual lo negaría. |

<!-- pagebreak -->

## 3. El proyecto en GitHub

El código está en `github.com/dujuu/adult-trainer`. El nombre del repositorio aún es el del prototipo; `[PENDIENTE: renombrar el repositorio a Kinemira; falta la decisión del equipo]`.

| Elemento | Estado |
|---|---|
| Ramas | `main` (estado original entregado en 2023), `proyecto4-hogar-de-cristo` (línea de trabajo de Proyecto IV) y `documentos-avance` (documentos). |
| Pull requests | #1 Sprint 1, #2 Sprint 2 y #3 Sprint 3, unidos a `proyecto4-hogar-de-cristo`. #4 (Sprints 4 y 5) está abierto: sus commits ya están en la rama del remoto, pero falta unirlo. |
| Sprint 6 | Está en la rama `sprint6`, con un commit (`9e3d842`) que **todavía no se sube**. Faltan el PR y la corrida del CI. |
| Protección de ramas | No hay; decisión del equipo. |
| Integración continua | Definida en `.github/workflows/ci.yml` con {{trabajos_ci}} trabajos: lint y seguridad, secretos (gitleaks), semgrep, pruebas sin videos, motor de visión con videos reales, migraciones y RLS contra Postgres real, imagen del contenedor y pruebas de navegador con axe-core. |

El historial conserva la línea original (`01e7b5a`, diciembre de 2023), los cambios de portabilidad de julio de 2026 y el trabajo de Proyecto IV. En los PR #1 a #4 todos los trabajos del CI terminaron con éxito.

<!-- pagebreak -->

## 4. Alcance del producto según las herramientas

### 4.1 Qué incluye el producto

El producto es una aplicación web local con tres perfiles de usuario y cinco subsistemas. La tabla actualiza el estado de los casos de uso del documento de requisitos con lo que hoy existe en el código. «Implementado» significa que hay código y pruebas automáticas; **ninguno cuenta aún con validación de usuarios reales**, que es la historia HU-34 (sección 7.5).

| Caso de uso | Subsistema | Estado | Evidencia (historia y commit) |
|---|---|---|---|
| CU-01 Autenticarse | SS-01 | Implementado, sin segundo factor | Ingreso del personal clínico con límite de intentos (Sprint 1, `04dddb8`); acceso por código de la persona mayor (HU-12, `7d06712`); contraseñas derivadas (HU-29, `67273ad`). |
| CU-02 Verificar segundo factor | SS-01 | **Descartado** | Decisión de Juan del 22 de octubre de 2026 (HU-36). Ver sección 8.4. |
| CU-03 Gestionar pacientes | SS-02 | Implementado | Catálogo de limitaciones (HU-06, `4a13711`); baja lógica (HT-06, `5714b74`). |
| CU-04 Gestionar ejercicios | SS-02 | Implementado | Biblioteca de Otago y búsqueda sin tildes (HU-37 y HU-07, `40ad370`); incompatibilidades (HU-11, `d66c201`). |
| CU-05 Componer cápsula | SS-02 | Implementado | Compositor, duplicar y eliminar (HU-08 y HU-10, `cc5eead`). |
| CU-06 Asignar cápsula | SS-02 | Implementado | Asignación con vigencia y frecuencia (HU-09, `9be5766`). |
| CU-07 Ejecutar cápsula autoguiada | SS-04 | Implementado | Recorrido, pantallas y sesión supervisada (HU-13 a HU-15 y HU-17, `eff2213`); voz, corrección, refuerzo y resumen (HU-18 a HU-22, `6bedaf4`). |
| CU-08 Evaluar ejercicio por cámara | SS-03 | Implementado | Motor de visión previo; el ejercicio sale del plan y no de un selector (HU-03, `1b854d0`). |
| CU-09 Registrar sesión | SS-05 | Implementado | Guardado en `Registros` (HU-04, `d705552`); cierre de pestaña como desconexión (`e33a9e3`). |
| CU-10 Consultar evolución | SS-05 | Implementado | Historial (HU-05, `068e030`); pestaña Evolución (HU-23, `7f79214`); adherencia (HU-24, `9e3d842`). |
| CU-11 Exportar reporte | SS-05 | Implementado en `sprint6`, sin subir | HU-26, `9e3d842`. |
| CU-12 Registrar observaciones y plan | SS-05 | Implementado | HU-25, `7f79214`. |
| CU-13 Gestionar cuentas | SS-01 | Implementado | La pantalla de usuarios viene del rediseño del Sprint 1 (`15c853a`); HU-32 solo la trazó (`9e3d842`). |

### 4.2 Qué queda fuera o pendiente

| Elemento | Situación |
|---|---|
| Segundo factor de autenticación (RNF-02, HU-36) | Descartado. El riesgo se acepta y lo compensan scrypt, límites de intentos por IP y por usuario, sesión de 8 horas, auditoría y políticas de fila. `[PENDIENTE: avisar al cliente de que el segundo factor se descartó y reflejarlo en el documento de requisitos]` |
| Uso desde el domicilio (RNF-10) | El código está listo (Caddy, HTTPS, adaptación a la conexión), pero faltan el dominio y el servidor. `[PENDIENTE: dominio y servidor para publicar Kinemira; el cliente aún no decide]` |
| Medición en domicilios reales | `[PENDIENTE: medir el caudal y la fluidez sobre conexión residencial]` |
| Matriz de ejercicios no aptos por limitación | La carga el administrador con lo que dicte el kinesiólogo; hoy nace vacía. |
| Tiempos por ejercicio y frases de la guía | Marcados `PENDIENTE_VALIDAR` hasta que el cliente los confirme. |
| Umbral de abandono | Provisional en 7 días sin actividad; lo define el cliente. |
| Validación de las alertas con repeticiones mal hechas | El script y el manifiesto existen (HU-33); `[PENDIENTE: grabar los 8 videos de repeticiones mal hechas para validar las alertas]`. |
| Conteo de flexiones en `push1.mp4` | El motor subcuenta; es una decisión clínica pendiente y el motor no se toca. |
| Pruebas con personas mayores y con el kinesiólogo (HU-34) | Protocolo y pautas preparados, sin ejecutar. |
| Equilibrio y riesgo de caída | No se implementa; `docs/trabajo_futuro.md` explica por qué. |

### 4.3 Límites que imponen las herramientas

- **La cámara exige contexto seguro.** El navegador solo habilita `getUserMedia` en `localhost` o con HTTPS. Para usar Kinemira desde otro equipo o desde casa hace falta un certificado (HU-31).
- **Un proceso con hilos.** Las sesiones de cámara viven en la memoria del proceso. Alcanza para el volumen del programa, pero un segundo servidor exigiría externalizar las sesiones y los topes (decisión 11).
- **Un cuadro por vez.** El motor arma la sesión por número de cuadros y no por tiempo; con menos de unos 20 cuadros por segundo puede perder repeticiones. Cambiarlo es una decisión sobre el motor, que queda abierta.
- **Despliegue local.** El cliente no tiene servidor: la instalación prevista es en su propio computador.

<!-- pagebreak -->

## 5. Modelo de análisis: diagramas de interacción

### 5.1 Criterios utilizados

Los diagramas se construyeron con estos criterios, que se aplicaron igual a todos para que sean comparables.

1. **Una interacción por caso de uso.** La pauta permite un diagrama de interacción por caso de uso o uno colaborativo por subsistema. Se hicieron los dos: {{secuencias}} secuencias y cinco diagramas de comunicación. CU-01 tiene dos secuencias porque sus dos formas de ingresar no comparten ni ruta ni componentes. CU-02 no tiene diagrama porque se descartó.
2. **Los participantes son las capas reales del sistema.** Actor, Navegador, Rutas Flask, Servicios (reglas puras sin Flask ni base), Repositorio + BD, Canal Socket.IO y Motor de visión. Repositorio y base se dibujan juntos porque el repositorio es el único que habla con la base; la diferencia entre ambos se ve en la sección 6.
3. **Los mensajes llevan los nombres del código.** Cada ruta (`POST /pacientes/nuevo`), evento (`iniciar_sesion`) y función (`guardar_capsula`) existe. El script de la sección 5.4 lo comprueba para las rutas.
4. **El flujo principal va sin marco; todo lo demás va en un marco.** `BREAK` es una ruta que interrumpe el flujo (un error o un rechazo), `OPT` es una opción que puede o no ocurrir, `ALT` son ramas que se excluyen y `LOOP` es una repetición. `REF` remite a otra interacción incluida por el caso de uso.
5. **Se dibuja cada rechazo que el código implementa,** no solo los que el documento de requisitos nombra. Por eso hay rutas como el límite de intentos o el 403 por paciente ajeno.
6. **Cada mensaje está numerado y esos números se reutilizan** en los diagramas de comunicación (sección 5.3) y en la matriz del Anexo A.
7. **Qué viaja y por dónde.** Las flechas azules son el canal en tiempo real, las punteadas son respuestas y la anaranjada marca el resultado que ve el usuario. Se usa una sola vez por diagrama.
8. **Una respuesta por llamada solo cuando importa.** No se dibuja el retorno de cada consulta a la base para no duplicar los mensajes; se dibuja cuando decide el flujo.

### 5.2 Un diagrama de interacción por caso de uso

{{incluir:secuencias}}

### 5.2.14 Cobertura de los flujos alternativos del documento de requisitos

Cada flujo alternativo que el documento de requisitos describe está en algún marco de las secuencias. Para CU-04, CU-09 y CU-11, que el documento no describe, los flujos se derivaron del código.

| Caso de uso | Flujo alternativo del documento | Dónde está |
|---|---|---|
| CU-01 | 2a. Credenciales inválidas | SEC-01a, ruta A3 |
| CU-01 | 2b. Cuenta dada de baja | SEC-01a, ruta A4 |
| CU-01 | 3a. Persona mayor con acceso simple | SEC-01b (secuencia completa) |
| CU-03 | 1a. Eliminar un paciente | SEC-03, marco `OPT` «da de baja al paciente» |
| CU-03 | 4a. Datos incompletos o inválidos | SEC-03, ruta A1 |
| CU-05 | 1a. Parte de una cápsula existente | SEC-05, marco `OPT` |
| CU-05 | 2a. Ejercicio no apto para la limitación | **Movido a CU-06**: la advertencia sale al asignar, porque una cápsula pertenece al kinesiólogo y solo se vincula a una limitación cuando se asigna a un paciente. Ver sección 8.4. |
| CU-06 | 2a. Fechas incoherentes | SEC-06, ruta A1 (también las solapadas y la cápsula ajena) |
| CU-07 | 2a. Sin cápsula vigente | SEC-07, ruta A1 |
| CU-07 | 3a. Sin cámara | SEC-07, rama «sin cámara: por tiempo o declarado», y SEC-08, ruta A1 |
| CU-07 | 4a. Sale de cuadro | SEC-08, rama «no hay persona en cuadro» (pausa con gracia de 15 cuadros) |
| CU-07 | 5a. Detiene la sesión | SEC-07, ruta «detiene la sesión»; lo realizado queda guardado por serie |
| CU-08 | 3a, 3b, 3c y 3d | SEC-08: sin persona, varias personas, cuadro que falla y postura inicial inválida |
| CU-10 | 2a. Sin sesiones registradas | SEC-10, rama alternativa de `ALT` |
| CU-10 | 3a. Exportar el reporte | SEC-10, marco `OPT` con `REF` a CU-11 |
| CU-12 | 3a. No requiere ajuste | SEC-12: el marco `OPT` «decide ajustar el plan» no se toma |
| CU-13 | 2a. Usuario ya existente | SEC-13, ruta A2 |
| CU-13 | 2b. Cuenta clínica con segundo factor | Descartado con CU-02 |

### 5.3 Diagramas colaborativos por subsistema

Un diagrama de comunicación muestra los mismos mensajes desde otro punto de vista: quién habla con quién, sin el orden en el tiempo. Cada vínculo lleva los casos de uso que lo recorren, con una flecha por sentido (`>` y `<`); un número entre paréntesis significa que el caso de uso lo recorre solo en una ruta alternativa. Una línea punteada indicaría un vínculo que solo existe en rutas alternativas; en este sistema no hay ninguno, porque toda ruta alternativa reutiliza vínculos del flujo principal.

{{incluir:colaboracion}}

### 5.4 Coherencia entre los diagramas

**Cómo se garantiza.** Los diagramas de comunicación no se dibujaron aparte: un script los deriva de las mismas {{secuencias}} secuencias. Un vínculo existe si y solo si al menos un mensaje de una secuencia del subsistema lo recorre, y cada mensaje entre dos componentes cae en algún vínculo. Eso deja las rutas alternativas dentro del diagrama colaborativo por construcción.

**Qué se verificó.**

| Comprobación | Resultado |
|---|---|
| Secuencias, mensajes y rutas alternativas | {{secuencias}} secuencias, {{mensajes}} mensajes y {{alternativas}} rutas alternativas |
| Vínculos en los cinco diagramas de comunicación | {{vinculos}} vínculos que reúnen los {{mensajes}} mensajes |
| Vínculos que existen solo en una ruta alternativa | {{solo_alt}} |
| Rutas HTTP citadas en los mensajes | {{rutas_citadas}} citadas; {{rutas_faltantes}} no existen en `app/blueprints/` |

**Relaciones entre interacciones.** Algunos casos de uso incluyen a otros; el diagrama de cada subsistema muestra solo sus propios mensajes, y estas relaciones los enlazan.

| Desde | Hacia | Relación |
|---|---|---|
| CU-07 (SS-04) | CU-08 (SS-03) | `REF`: cada serie medida con cámara incluye la evaluación. |
| CU-08 (SS-03) | CU-09 (SS-05) | `REF`: al detener la serie se registra el resultado. |
| CU-10 (SS-05) | CU-11 (SS-05) | `REF` opcional: el kinesiólogo pide el reporte. |
| CU-12 (SS-05) | CU-05 (SS-02) | `REF`: ajustar el plan termina editando la copia de la cápsula. |

**Qué no verifica el script.** Comprueba la coherencia interna y las rutas HTTP, pero no que cada texto de mensaje describa fielmente la función. Esa parte se revisó leyendo el código de cada ruta y evento (la columna «Fuente» de cada diagrama).

<!-- pagebreak -->

## 6. Modelo de datos y almacenamiento

### 6.1 La herramienta de almacenamiento

Los datos viven en **PostgreSQL 17**, servido por **Supabase local** (que expone la base como API REST con PostgREST). La aplicación la consulta con `supabase-py` desde los repositorios (`app/repositories/`, un módulo por tema). La base se crea y se cambia **solo con migraciones SQL versionadas** (`supabase/migrations/`), que el CI aplica contra un Postgres real y prueba.

Se eligió así por cuatro razones:

1. El prototipo ya usaba Postgres con Supabase; se recreó localmente cuando el proyecto de 2023 dejó de existir.
2. Postgres da lo que el modelo necesita y un almacén más simple no daría: restricciones de exclusión (que dos cápsulas de un paciente no se solapen), funciones transaccionales, políticas de seguridad por fila e índices de trigramas para buscar sin tildes.
3. Correr local cumple con que el cliente no tiene servidor.
4. Las migraciones dejan el esquema reproducible y revisable en Git.

### 6.2 El esquema real

El esquema que existe hoy, leído de las migraciones, tiene **{{tablas}} tablas, {{columnas}} columnas, {{fks}} claves foráneas, {{restricciones}} restricciones declaradas aparte, {{indices}} índices, {{funciones_n}} funciones y {{politicas}} políticas de seguridad por fila**. Las {{tablas}} tablas tienen la seguridad por fila activada. Es demasiado para un solo diagrama, por lo que se muestra en cuatro vistas con las columnas clave; el diccionario completo está en el Anexo C.

![Figura 20. Modelo de datos (1/4): cuentas, pacientes y acceso.](diagramas/er-1-cuentas-y-acceso.png)

La vista 1 reúne lo que identifica a las personas. `Usuarios.rol` admite Administrador, Kinesiólogo y Paciente, y una restricción obliga a que la columna `fk_id_paciente` esté llena si y solo si el rol es Paciente. De `AccesosPaciente` solo se guarda la huella del código (HMAC-SHA256), nunca el código. `Auditoria` no tiene claves foráneas a propósito, para que el registro sobreviva a la baja de un usuario o un paciente.

![Figura 21. Modelo de datos (2/4): biblioteca, cápsulas y asignaciones.](diagramas/er-2-prescripcion.png)

La vista 2 es la prescripción. Cada ejercicio tiene su dosis por nivel de Otago (`EjercicioNiveles`) y puede declararse no apto para ciertas limitaciones (`EjercicioIncompatibilidades`). Una cápsula agrupa ejercicios con su orden, series, repeticiones y descanso, y se asigna a un paciente por un período; la base garantiza que las asignaciones de un paciente no se solapen.

![Figura 22. Modelo de datos (3/4): registros de lo realizado y observaciones.](diagramas/er-3-seguimiento.png)

La vista 3 es el seguimiento. `Registros` guarda cada serie realizada y la enlaza con el paciente, el ejercicio y, si corresponde, la cápsula, su ejercicio y la asignación. Las columnas `modo` (rutina, autoguiado o supervisado) y `medicion` (cámara, tiempo o declarada) dicen cómo se hizo. Un índice único sobre `sesion_camara` impide guardar dos veces la misma sesión. `Observaciones` guarda las notas fechadas del kinesiólogo; su relación con `Usuarios` (quién la escribió) no se dibuja para no saturar la vista.

![Figura 23. Modelo de datos (4/4): estructura heredada del prototipo.](diagramas/er-4-heredado.png)

La vista 4 es lo que viene del prototipo de 2023 y que coexiste con las cápsulas: rutinas, sesiones y los ejercicios de una rutina. Sigue enlazado a `Registros`, de modo que lo evaluado antes de las cápsulas se conserva.

### 6.3 Decisiones de modelado

| Decisión | Por qué | Dónde |
|---|---|---|
| Baja lógica de pacientes (`activo`, `inactivado_en`, `inactivado_por`) | El historial clínico se conserva. | Migración 8 (HT-06) |
| Claves foráneas que restringen el borrado (`on delete restrict`) hacia usuarios, ejercicios y cápsulas | Los resultados guardados apuntan a ellos; borrarlos rompería la trazabilidad. | Migraciones 8 y 12 |
| Restricción de exclusión sobre `daterange(fecha_inicio, fecha_termino)` por paciente | La base tiene la última palabra sobre el solapamiento, aunque dos peticiones lleguen a la vez. | Migración 12 |
| Funciones SQL para lo que toca varias tablas (`guardar_capsula`, `duplicar_capsula`, `ajustar_plan`, `definir_incompatibilidades`) | Una sola transacción: o queda todo o no queda nada. | Migraciones 12, 18 y 19 |
| Ajustar el plan es copiar la cápsula, no editarla | Editar «en el lugar» rompería la trazabilidad de qué hizo la persona bajo qué plan. | Migración 18 |
| Cápsulas privadas de su autor | Reutilizar es duplicar; el kinesiólogo solo ve y asigna las suyas. | Migración 12 y RLS |
| Contraseñas derivadas con restricción en la base | La base rechaza guardar una contraseña que no esté derivada (formato scrypt o pbkdf2). | Migración 15 |
| Solo la huella del código de acceso | Un volcado de la base no permite calcular los códigos fuera de línea. | Migración 13 |
| `Auditoria` de solo agregar (disparadores que impiden modificar y truncar) | Un registro de accesos que se pudiera editar no sirve. | Migración 4 |
| Búsqueda sin tildes con una columna generada y un índice de trigramas | Buscar «sentadilla» y «Sentadílla» da lo mismo y es rápido. | Migración 11 |
| Restricciones `check` en los dominios cerrados (rol, nivel, modo, medición, unidad de dosis) | Un valor inválido no entra aunque falle la aplicación. | Varias |

### 6.4 Seguridad en la base

La migración 3 activó la seguridad por fila en todas las tablas y revocó los permisos de las claves públicas. Desde la migración 16, cada petición consulta con un token de 2 minutos firmado por el servidor, con tres datos (`uid`, `rol`, `pid`); las políticas lo leen con funciones del esquema `kinemira` (`kinemira.rol()`, `kinemira.usuario_id()`, `kinemira.puede_gestionar_paciente()` y otras). Con esas {{politicas}} políticas, un kinesiólogo solo alcanza a sus pacientes, la persona mayor solo a lo suyo y la contraseña no se puede leer con ninguna identidad de usuario. La clave de servicio, que omite las políticas, queda para el ingreso, la auditoría y lo que el servidor guarda tras verificar un token firmado.

### 6.5 Las migraciones

{{incluir:migraciones}}

### 6.6 Diferencias con el modelo objetivo de septiembre

El 9 de septiembre se elaboró un modelo entidad-relación **objetivo** de 17 tablas (`proyecto 4/modelo-datos/`). El esquema real lo sigue en lo esencial, pero decidió distinto en estos puntos:

| En el modelo objetivo | En el esquema real | Motivo |
|---|---|---|
| `Bitacora` | `Auditoria` | Registra accesos y acciones con resultado; es de solo agregar. |
| `Reportes` (guarda cada reporte generado) | No existe: el PDF se genera al pedirlo | Es un dato de salud derivado; no guardarlo evita una copia que se puede desfasar. La descarga queda en la auditoría. |
| `PacienteLimitacion` (varias limitaciones por paciente) | `Pacientes.fk_id_limitacion` (una) | Una sola limitación cubre los casos del catálogo actual. `[PENDIENTE: confirmar con el cliente si un paciente puede tener varias limitaciones]` |
| `EjercicioLimitacion` | `EjercicioIncompatibilidades` | La relación es de exclusión (no apto), no de pertenencia. |
| `Retroalimentaciones` | No existe | La guía, la corrección y el refuerzo se calculan con servicios y frases configurables; no se guardan. |
| `mfa_habilitado` y `mfa_secret` en `Usuarios` | No existen | Se descartó el segundo factor. |
| `Pacientes.fk_id_usuario` | `Usuarios.fk_id_paciente` | La relación se guarda del lado de la cuenta, con una restricción que la liga al rol. |

<!-- pagebreak -->

## 7. Implementación y refinamiento sucesivo

### 7.1 Cómo se trabajó

Se trabajó por sprints sobre ramas que salen de `proyecto4-hogar-de-cristo`, con un PR por sprint. Cada historia se cerró con su código, sus pruebas y, si tocaba la base, su migración. El CI corre en cada subida. Las historias salen del backlog de 44 historias y 174 puntos cargado en Jira. `[PENDIENTE: Jira no se actualizó con el avance; los puntos completados no se pueden informar desde Jira]`

### 7.2 Los sprints

| Sprint | Historias y trabajo | Commits y PR |
|---|---|---|
| 1 | Seguridad del servidor y de la base (RLS, CSP, límite de intentos), separación en capas, rediseño de la interfaz, auditoría de accesos, HU-01 ejercicios en rutina, HU-03 la cámara evalúa el ejercicio real, HU-04 guardar el resultado, HT-03 pruebas del motor, HT-04 integración continua, HT-27 medición de caudal. | `aae0053` a `29060fa`; PR #1, unido |
| 2 | Renombre a Kinemira, HT-06 modelo de datos, HU-06 limitaciones, HU-37, HU-07 y HU-02 biblioteca de Otago, HU-05 historial, HU-08, HU-09 y HU-10 cápsulas y asignaciones, gitleaks y semgrep en el CI. | `9d903c7` a `a6ba154`; PR #2, unido |
| 3 | HU-12 acceso con código, HU-13 a HU-15 y HU-17 recorrido autoguiado y supervisado, HT-07 accesibilidad verificable, transporte de cámara compartido. | `be83013` a `29b94b6`; PR #3, unido |
| 4 | HU-29 contraseñas derivadas, HT-09 canal de cámara protegido, HU-30 control de acceso por fila, HU-18 a HU-22 guía por voz, corrección, refuerzo y resumen. | `67273ad` a `fb1c7b0`; PR #4, abierto |
| 5 | HU-28 conexión adaptable, HU-23 y HU-25 evolución y observaciones, HU-11 advertencia de ejercicio no apto, HU-31 publicación con certificado, HU-33 validación de alertas, HT-08 documentación técnica. | `7870965` a `6970786`; PR #4, abierto |
| 6 | HU-24 adherencia, HU-26 reporte en PDF, HU-32 cuentas (ya existían, trazadas). HU-34 y HU-35 (manuales y protocolo de pruebas) están en el árbol de trabajo sin commit. | `9e3d842`; rama `sprint6`, sin subir |

### 7.3 Qué se refinó

El refinamiento sucesivo no fue solo agregar: varias decisiones se corrigieron al avanzar.

- **De rutinas a cápsulas.** El prototipo tenía rutinas vacías por paciente. El Sprint 1 les dio ejercicios (HU-01) y el Sprint 2 introdujo la cápsula, que es la unidad que pidió el cliente. Las rutinas siguen existiendo y enlazadas (vista 4 del modelo) para no perder lo evaluado.
- **De la seguridad en las rutas a la seguridad también en la base.** El Sprint 1 cerró el acceso público y dejó la base en «denegar todo» con la clave de servicio en el servidor. El Sprint 4 la reemplazó por políticas por rol, con la identidad de cada petición, y obligó a revisar cada uso de la clave de servicio.
- **De la clave al código para la persona mayor.** El diseño original daba por supuesto el login con contraseña. El Sprint 3 creó el rol Paciente con un código personal que se guarda solo como huella.
- **De la advertencia al componer a la advertencia al asignar** (HU-11): el documento la ubicaba en CU-05, pero una cápsula no tiene limitación hasta que se asigna.
- **De contraseñas en texto a contraseñas derivadas** (HU-29): se migraron las heredadas y la base ahora rechaza el texto plano.
- **Del segundo factor al riesgo aceptado** (HU-36): descartado.
- **De un transporte de cámara a otro adaptable** (HU-28): primero se midió el caudal (HT-27), luego se adaptó la calidad y el tamaño del cuadro a la conexión medida.

### 7.4 Verificación

| Prueba | Resultado |
|---|---|
| `pytest -m "not vision and not e2e"`, **sin** base de datos, ejecutado el 23 de octubre de 2026 sobre la rama `sprint6` | {{pytest_resultado}} |
| Pruebas de integración contra Postgres real (RLS, auditoría y recorridos) | De las {{pytest_omitidas}} omitidas arriba, la mayoría requiere Supabase local («Supabase local no disponible») y el resto son las pruebas de validación de alertas, que esperan videos por grabar. En el CI las de base corren en el trabajo «Migraciones y RLS». `[PENDIENTE: repetir el conteo completo con Supabase local para citarlo]` |
| Motor de visión con videos reales (`-m vision`) | Corre en su propio trabajo del CI sobre `squat2.mp4` y `push1.mp4`. |
| Pruebas de navegador (Chromium con cámara falsa y axe-core) | Corren en el trabajo «Navegador» del CI: recorridos de la persona mayor, cápsulas y evolución. |
| Pruebas de JavaScript | `node --test` sobre `tests/js/` (7 archivos). |
| Estado del CI | Todos los trabajos con éxito en los PR #1 a #4 (consultado en GitHub el 23 de octubre de 2026). El Sprint 6 aún no se corre porque no se subió. |

### 7.5 Lo que falta para cerrar

- Subir el Sprint 6, correr el CI y abrir su PR; unir antes el PR #4. `[PENDIENTE: subir la rama sprint6, correr el CI y abrir su PR]`
- **HU-34: probar con ≥3 personas mayores y con el kinesiólogo.** El protocolo, el consentimiento (borrador), la pauta y el resumen de resultados están en `docs/pruebas_usuarios/`. Sin esas pruebas, ninguna afirmación de usabilidad tiene evidencia. `[PENDIENTE: agendar las pruebas y firmar los consentimientos]`
- **HU-35: manuales e informe final.** Los manuales de la persona mayor y del kinesiólogo están redactados con capturas reales (`docs/manual/`), sin commit.
- La carta de aprobación del cliente. `[PENDIENTE: firma del cliente en la carta de aprobación]`

<!-- pagebreak -->

## 8. Descripción general del modelo de análisis: decisiones y supuestos

### 8.1 Visión general

El análisis de Kinemira se compone de tres modelos que se refuerzan entre sí:

- **El modelo de contexto y de casos de uso** (Informe de Avance 2, parte 1) dice **qué** hace el sistema: cinco subsistemas, tres actores y trece casos de uso, doce de ellos vigentes.
- **El modelo de interacción** (sección 5) dice **cómo colaboran los componentes** para cada caso de uso, incluidas las rutas alternativas, y lo reúne por subsistema.
- **El modelo de datos** (sección 6) dice **qué se conserva** y qué reglas protege la base.

La arquitectura es la misma en los tres: el navegador pide, una ruta Flask valida con un formulario, un servicio puro aplica las reglas, un repositorio habla con la base y la base se defiende sola con sus restricciones y sus políticas. La evaluación por cámara es la excepción: pasa por un canal en tiempo real y un motor que no se modifica.

### 8.2 Decisiones de diseño

Las decisiones están documentadas con su porqué y su costo en `docs/decisiones_arquitectura.md`; esta tabla las resume con las que afectan el análisis.

| N.º | Decisión | Por qué | Qué cuesta |
|---|---|---|---|
| 1 | El motor de visión no se modifica | Los umbrales clínicos están calibrados contra una versión concreta de MediaPipe y videos reales. | Un límite conocido: arma la sesión por cuadros y no por tiempo. |
| 2 | La cámara la captura el navegador y el servidor solo evalúa | El contenedor no necesita acceso a hardware. | Exige HTTPS fuera de `localhost` y consume subida de la casa. |
| 3 | Capas con reglas puras en el medio | Las reglas se prueban sin servidor ni base y se reutilizan entre pantallas. | Más archivos pequeños. |
| 4 | Seguridad en la base y no solo en las rutas | Son datos de salud: si una ruta olvidara un permiso, la base lo negaría. | Un secreto más que administrar y políticas que probar contra Postgres real. |
| 5 | Bibliotecas existentes antes que código propio | Menos superficie para errores. | Dependencia de terceros, mitigada con versiones fijas y `pip-audit`. |
| 6 | JavaScript sin bibliotecas ni compilación | La CSP prohíbe scripts en línea y `eval`. | Más código manual en la interfaz. |
| 7 | Pantalla de la persona mayor aparte de la del profesional | Otra persona con otras necesidades (RNF-06, RNF-09). | Dos layouts que mantener. |
| 8 | Cápsulas privadas; ajustar el plan es copiar | Conserva la trazabilidad de qué hizo la persona bajo qué plan. | Cápsulas duplicadas en el historial. |
| 9 | Lo clínico lo define el cliente | El equipo no es el clínico; las advertencias informan y no bloquean. | Datos clínicos que nacen vacíos o marcados por validar. |
| 10 | Sin segundo factor de autenticación | Decisión del equipo (HU-36). | Riesgo aceptado, compensado con otros controles. |
| 11 | Un solo proceso con hilos | Las sesiones de cámara y los topes viven en memoria. | Un servidor por despliegue. |
| 12 | La interacción se modela por caso de uso y por subsistema, generando lo segundo desde lo primero | Evita que los diagramas se contradigan. | Los diagramas de comunicación no se retocan a mano: se corrige la secuencia y se regenera. |

### 8.3 Supuestos

| Supuesto | Qué pasa si es falso | Cómo se valida |
|---|---|---|
| La persona mayor tiene un computador o teléfono con cámara y navegador moderno. | No puede usar el modo autoguiado; queda el modo supervisado. | `[PENDIENTE: prueba de campo con personas mayores (HU-34)]` |
| La conexión residencial alcanza para enviar unos 20 cuadros por segundo. | El motor puede perder repeticiones. | El sistema adapta calidad y tamaño según la conexión medida (HU-28); falta medirlo en domicilios. |
| Una persona mayor recuerda un código de 10 caracteres o usa su enlace personal. | No entra. | Pauta de HU-34; el kinesiólogo puede regenerar el código. |
| El código caduca a los 180 días y hay uno activo por paciente. | El kinesiólogo debe renovarlo. | Cliente: `[PENDIENTE: confirmar con el cliente la vigencia del código de acceso]` |
| Un paciente tiene una sola limitación física y una sola cápsula vigente a la vez. | Habría que permitir varias. | `[PENDIENTE: confirmar con el cliente que basta una limitación y una cápsula vigente por paciente]` |
| Un kinesiólogo solo ve a sus pacientes y sus cápsulas; el administrador no ve datos clínicos. | El kinesiólogo no podría cubrir a un colega. | Acta de requisitos firmada. |
| Siete días sin actividad marcan un posible abandono. | La marca da falsos positivos o negativos. | Es configurable; `[PENDIENTE: el cliente define el umbral de abandono]` |
| Las frases de la guía y los tiempos de cada ejercicio son razonables. | La guía dice algo clínicamente inadecuado. | Marcados `PENDIENTE_VALIDAR` hasta que el kinesiólogo los revise. |
| El servidor será el computador del cliente, sin acceso desde fuera. | Hace falta dominio, servidor y HTTPS. | `[PENDIENTE: decisión del cliente sobre el alojamiento]` |
| El volumen de uso cabe en un proceso. | Hay que externalizar sesiones y topes. | Decisión 11. |

### 8.4 Diferencias con el Informe de Avance 2 (parte 1)

El código avanzó después del 14 de octubre. Estas diferencias hay que corregir en ese informe y en el documento de requisitos antes de la entrega final. `[PENDIENTE: corregir el Informe de Avance 2 (parte 1) y el documento de requisitos con las diferencias de esta tabla]`

| Dónde | Lo que dice | Lo que hay hoy |
|---|---|---|
| §9.1, estado de los casos de uso | Casi todos «Planificado» | Implementados, salvo CU-02 (ver la sección 4.1). |
| §9.1 y §7.3, CU-02 y RNF-02 | Segundo factor planificado en el Sprint 4 | Descartado por decisión del 22 de octubre (HU-36). `[PENDIENTE: avisar al cliente de que el segundo factor se descartó y reflejarlo en el documento de requisitos]` |
| §7.1, SS-04 | «No implementada» | Implementada: recorrido, guía por voz, corrección y refuerzo. |
| §9.2, CU-05, flujo 2a | La advertencia de ejercicio no apto sale al componer la cápsula | Sale al asignarla (CU-06). |
| §9.2, CU-13, flujo 2b | La cuenta clínica incluye la inscripción del segundo factor | Se descartó con CU-02. |
| §13, herramientas | Sin reportlab, PyJWT, Flask-Limiter, Flask-Talisman, Playwright, axe-core, Caddy, gitleaks ni semgrep | Todas están en uso (sección 2). |
| Modelo de datos | MER objetivo de 17 tablas (septiembre) | Esquema real de 16 tablas (sección 6.6). |
| §10.1, mensaje 10 de la secuencia de evaluación | El registro «falta; planificado en HU-04» | Implementado: ver CU-09. |

<!-- pagebreak -->

## 9. Conclusiones

1. **El diseño se cumplió y se puede comprobar.** Cada caso de uso vigente tiene su interacción con sus rutas alternativas, cada subsistema su diagrama de comunicación, y ambos coinciden porque uno se deriva del otro. Las rutas de los diagramas existen en el código.
2. **El modelo de datos real es más simple que el objetivo y tiene más defensas.** Perdió tablas que se demostraron innecesarias (reportes guardados, retroalimentaciones, segundo factor) y ganó restricciones que mueven las reglas del código a la base: exclusión de fechas, baja lógica, auditoría de solo agregar y seguridad por fila.
3. **El refinamiento sucesivo corrigió decisiones propias.** La advertencia de ejercicio no apto, la seguridad y el acceso de la persona mayor cambiaron de lugar al verlos funcionar.
4. **Lo que falta es validación, no construcción.** Las funciones están, pero ninguna se probó con una persona mayor ni con el kinesiólogo. HU-34 es el siguiente paso.
5. **Riesgos.**

| Riesgo | Mitigación |
|---|---|
| Sin servidor ni dominio, la persona mayor no puede ejercitar desde su casa. | El código está listo; se necesita la decisión del cliente (RNF-10). |
| Sin segundo factor, una cuenta clínica robada da acceso a sus pacientes. | scrypt, límites de intentos, sesión de 8 horas, auditoría y políticas de fila; riesgo aceptado. |
| El motor subcuenta flexiones en `push1.mp4` y no se validaron las alertas con repeticiones mal hechas. | Documentado; las decisiones clínicas quedan al cliente. |
| Los parámetros clínicos (incompatibilidades, tiempos, frases, umbral de abandono) no los validó el kinesiólogo. | Nacen vacíos o marcados por validar. |
| El Sprint 6 existe solo en un equipo. | Subir la rama y abrir el PR. |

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
| CU-08 | SEC-08 | SS-03 | RF-06 a RF-08, RF-15, RNF-03 | Ninguna mientras evalúa; guarda al cerrar (CU-09) |
| CU-09 | SEC-09 | SS-05 | RF-10 | `Registros`, `Auditoria` |
| CU-10 | SEC-10 | SS-05 | RF-11 | `Registros`, `Observaciones`, `AsignacionesCapsula` |
| CU-11 | SEC-11 | SS-05 | RF-12 | Lee lo de CU-10; escribe `Auditoria` |
| CU-12 | SEC-12 | SS-05 | RF-22 | `Observaciones`, `Capsulas`, `CapsulaEjercicios`, `AsignacionesCapsula` |
| CU-13 | SEC-13 | SS-01 | RF-13, RNF-01 | `Usuarios` |

## Anexo B. Pendientes

{{incluir:pendientes}}

## Anexo C. Diccionario de datos

Las {{tablas}} tablas y {{columnas}} columnas, leídas de las migraciones. La columna «Nulo» dice si la columna admite valores nulos.

{{incluir:diccionario}}
