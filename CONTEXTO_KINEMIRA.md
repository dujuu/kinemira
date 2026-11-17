# Kinemira — contexto completo del proyecto (para dárselo a una IA)

> **Cómo usar este archivo.** Pégalo al inicio de la conversación con la IA y después di qué necesitas (por ejemplo: «redacta la sección de seguridad del informe», «prepara la
> presentación para el cliente», «responde las preguntas de la rúbrica»). Fue armado el **2 de noviembre de 2026** a partir del código, la documentación del repositorio y las
> notas del proyecto. Todo lo que no se sabe está marcado `[PENDIENTE]`. **No hay datos personales sensibles** (se omitieron RUT, teléfonos y claves a propósito).
>
> **Regla de oro para la IA que lo lea:** no inventes datos, cifras, resultados de pruebas ni fechas. Si algo no está aquí, escribe `[PENDIENTE: qué falta]` y pregunta.

---

## 1. Qué es Kinemira

Aplicación web para el **Programa Más Adultos Mayores Autovalentes** del **Hogar de Cristo** (prevención de caídas, dismovilidad y atrofia muscular en personas mayores).

- El **kinesiólogo** arma **cápsulas** de ejercicios (a partir de la biblioteca del **Programa de Ejercicios de Otago**), se las asigna a una persona mayor y ve su evolución.
- La **persona mayor** hace sus ejercicios **en su casa**, sola, con una pantalla pensada para ella: entra con un código personal, el recorrido avanza solo, una **guía por voz y por texto** la acompaña, la
  **cámara del navegador cuenta sus repeticiones** y recibe **refuerzo positivo**.
- El kinesiólogo ve la **evolución**, la **adherencia**, deja **observaciones**, **ajusta el plan** sin perder el historial y descarga un **reporte en PDF**.
- El **administrador** gestiona cuentas, la biblioteca de ejercicios y la auditoría.

Mandato textual del cliente (documento base): *«generar cápsulas de entrenamiento y seguimiento de ejercicio para la tercera edad, ya sea de entrenamiento o secuencias diagnosticadas a seguir y
corregir con el software. Indicando mejoramiento y felicitando el ejercicio bien realizado, registrando toda la información necesaria para el correcto seguimiento y plan de mejora del paciente.»*
Objetivo declarado: **«Ejercicios y control Kinesiológico»**.

**Nombre:** el proyecto se llamó *Adult-Trainer* y desde el 21/10/2026 se llama **Kinemira** (el repositorio de código se llama `kinemira`; la carpeta local sigue siendo `GerontoApp-Modular`).

## 2. Curso, personas y calendario

| Dato | Valor |
|---|---|
| Ramo | **Proyecto IV** (el nombre del ramo es «Proyecto 4»; **no** son 4 meses), Universidad de Tarapacá (UTA) |
| Profesor | Diego Aracena |
| Duración | **17 semanas: 17/08/2026 al 14/12/2026** (no 6 meses) |
| Cliente real | **Hogar de Cristo**, Programa Más Adultos Mayores Autovalentes. Contacto/guía clínico: **Rodrigo Romo, kinesiólogo** |
| SENAMA | Fue el cliente del proyecto original de **2023** (otro equipo UTA). **Ya NO es el cliente.** Si un documento dice SENAMA como cliente actual, es un error heredado. |
| Equipo | Juan Meneses y Andrea Navia |
| Roles en el backlog | Andrea: 24 historias · Juan: 18 · ambos: 2 |

**Hitos del ramo (planificación del profesor):**

| Semana | Fecha | Hito |
|---|---|---|
| 4 | 07/09 | Alcances, objetivos, carta Gantt → firma del cliente aceptando los requisitos |
| 6 | 28/09 | Informe plan de proyecto, **avance 1** |
| 9 | 19/10 | Implementación → **Informe avance 2** (+ rúbrica) |
| 12 | 09/11 | **Informe de avance 3** |
| 14 | 23/11 | Pruebas, análisis de resultados y presentación al cliente |
| 15 | 30/11 | **Entrega técnica + carta de aprobación del cliente** |
| 16 | 07/12 | **Informe final** |
| 17 | 14/12 | **Feria de proyecto** |

## 3. Historia del proyecto

1. **2023 — proyecto original** (encargado por SENAMA a otro equipo UTA): medía ejercicios con cámara en el box (MediaPipe + Flask), pero no guardaba resultados, tenía contraseñas en texto plano, rutinas vacías, y
   la «ayuda de voz» comprometida nunca se implementó.
2. **Ramo Visión Computacional (cerrado el 29/07/2026), a cargo de Juan:** se mejoró el motor de visión. Quedó: filtro **OneEuro** (L1), calidad de repetición (L2), asimetría (L3), manejo de varias personas/ninguna (L5),
   validación de postura inicial con máquina de estados (L6), **errores de forma** (Aporte A: inclinación del tronco en sentadilla, alineación en flexión) y dos posturas del Programa Otago (**sit-to-stand** y
   **extensión de rodilla sentado**). Se decidió **no** implementar el Aporte B (equilibrio/riesgo de caída) por falta de datos para calibrar un umbral clínico. Todo lo de esta etapa está en el repositorio como motor «congelado».
3. **Proyecto 4 (17/08 → 14/12/2026):** se construyó el sistema completo alrededor del motor (datos, cápsulas, persona mayor, voz, seguimiento, seguridad, despliegue), **sin modificar el motor**.

## 4. Arquitectura y stack

- **Backend:** Flask 3.1 + Flask-SocketIO, Python 3.12+ (se desarrolla en 3.14). **gunicorn** con un solo proceso y muchos hilos (las sesiones de cámara viven en memoria).
- **Base de datos:** Supabase (PostgreSQL + PostgREST), **local** en desarrollo (`supabase start`), 20 migraciones en `supabase/migrations`. Esquema real: 16 tablas, 34 llaves foráneas, 30 políticas RLS.
- **Motor de visión:** MediaPipe 0.10.35 (BlazePose lite, Tasks API) + OpenCV 5; filtro OneEuro propio. **Versiones fijadas a propósito:** actualizar una cambia el conteo sin que nadie lo note.
- **Cámara:** la captura el **navegador** (`getUserMedia`); manda cuadros JPEG binarios por Socket.IO; el servidor evalúa y responde coordenadas. Exige **HTTPS fuera de `localhost`**.
- **Capas:** ruta → formulario (WTForms) → **servicio puro** (sin Flask ni base) → repositorio → Postgres.
- **Seguridad en la base:** RLS por rol; cada petición consulta con un **JWT de 2 minutos** con la identidad de quien la hace. La clave de servicio (que omite RLS) se usa solo donde no hay identidad (ingreso, auditoría, etc.) y siempre vía `como_servicio()`.
- **Front:** plantillas Jinja + Bootstrap/Font Awesome servidos localmente, htmx vendorizado, **JavaScript sin bibliotecas ni compilación** (módulos que funcionan en el navegador y en Node, para probarlos con `node --test`). **CSP estricta** (sin scripts en línea ni `eval`).
- **Pantalla de la persona mayor** aparte de la del profesional (`layouts/paciente.html`, `paciente-app.css`, tokens `--px-*`), fuente Atkinson Hyperlegible alojada en el repo.
- **Despliegue previsto:** Docker + **Caddy** (certificado Let's Encrypt automático). **Aún no desplegado** (falta dominio, servidor y base de producción).
- **CI (GitHub Actions):** ruff, bandit, semgrep, gitleaks (todo el historial), pip-audit, pruebas de la app, del motor de visión, migraciones contra Postgres, construcción de la imagen y pruebas de navegador.

### Las 11 decisiones de arquitectura (resumen)
1. El motor de visión (`app/functions.py`) **no se modifica**. 2. El navegador captura, el servidor evalúa. 3. Capas con reglas puras. 4. Seguridad en la base y no solo en las rutas.
5. Bibliotecas existentes antes que código propio. 6. JS sin bibliotecas ni compilación. 7. Pantalla de la persona mayor aparte (WCAG 2.2 AA, contraste 7:1, texto 24 px, objetivos 72 px, máx. 2 acciones).
8. Cápsulas privadas; ajustar el plan = copiar la cápsula (conserva trazabilidad). 9. Lo clínico lo define el cliente (incompatibilidades, tiempos, frases quedan vacíos o `PENDIENTE_VALIDAR`).
10. **Sin segundo factor de autenticación** (HU-36 descartada). 11. Un solo proceso con hilos.

## 5. Repositorios, ramas y estado de git

Son **dos repositorios** que apuntan al mismo GitHub de la cuenta `dujuu`:

| Qué | Ruta local | Notas |
|---|---|---|
| **Documentos** (informes, Jira, Redmine, paper, diagramas) | `~/Escritorio/proyectoVision` | rama `maestro-test`; `docs/avance1/`, `docs/avance2/`, `jira/`, `redmine/`, `paper/`, `proyecto 4/` |
| **Código de la aplicación** | `~/Escritorio/proyectoVision/GerontoApp-Modular/GerontoApp-Modular` | remoto `github.com/dujuu/kinemira`; es un repo git propio (no es parte del repo de documentos) |

**Estado del código al 02/11/2026:**
- **Sprints 1–3: unidos a `main`** (PR #1, #2, #3 en GitHub, todos del 21–22/10).
- **Sprints 4–5:** PR **#4 abierto** (rama `proyecto4-hogar-de-cristo`), sin unir. **Sprint 6:** rama `sprint6` ya subida en `acbac2d`; el commit de cierre `f779819` es solo local.
- **Reparto front/back (hecho hoy, solo local, sin push):** ramas apiladas desde `origin/main`: `entrega/sprint4` → `entrega/sprint5` → `entrega/sprint6`, con **dos commits por sprint** (back primero, front encima).
  El árbol final es **idéntico** a `sprint6`. Etiqueta de respaldo: `respaldo-antes-del-reparto`. Motivo: el back lo sube Juan desde su cuenta y el front lo sube su compañera desde la suya, y quieren **subir los sprints de a poco**.
  - **Front** = `app/templates`, `app/static/{css,js,fonts,vendor}`, `tests/js`, `tests/e2e`, `docs/manual/img`, `tests/test_accesibilidad_paciente.py`. **Back** = todo lo demás (los datos que lee el servidor, como `frases_guia.json`, son back).
  - Los commits de back **solos** fallan algunas pruebas que renderizan pantallas (4 en S4, 9+ en S5, 8 en S6): cada par back+front se sube junto en un PR.
  - No se retrofecharon commits ni se cambió la autoría (todos a nombre de Juan).
- Los commits de este repo **no llevan** línea `Co-Authored-By`.
- **Pendiente de decidir:** qué hacer con el PR #4 y las ramas viejas ya subidas (`proyecto4-hogar-de-cristo`, `sprint6`).

## 6. Backlog: 44 historias, 174 puntos, 6 sprints

Seis sprints con las fechas reales del ramo: S1 21/09–04/10 · S2 05/10–18/10 · S3 19/10–01/11 · S4 02/11–15/11 · S5 16/11–29/11 · S6 30/11–14/12.
Siete épicas: E1 núcleo clínico de datos · E2 cápsulas · E3 ejecución autoguiada · E4 retroalimentación y refuerzo · E5 seguimiento y plan de mejora · E6 seguridad y despliegue domiciliario · E7 validación y cierre.
Jira (sitio `adult-treiner.atlassian.net`, proyecto `SCRUM`) y Redmine ya están cargados; el backlog fuente es `jira/backlog.json`. **No tocar Jira sin que Juan lo diga.**

| Sprint | Historias | Contenido |
|---|---|---|
| 1 | HU-01, HU-03, HU-04, HT-03, HT-04, HT-05, HT-27 | Ejercicios en rutinas, evaluación con cámara que guarda resultados, capas, CI, pruebas del motor, medición de caudal |
| 2 | HU-02, 05, 06, 07, 08, 09, 10, 37, HT-06 | Biblioteca de Otago, cápsulas privadas, asignaciones, historial, limitaciones, modelo de datos |
| 3 | HU-12 a HU-17, HT-07 | Persona mayor: acceso por código, recorrido que avanza solo, sesión supervisada, accesibilidad con axe-core |
| 4 | HU-18 a HU-22, HU-29, HU-30, HT-09, (HU-36) | Guía por voz, corrección en lenguaje corriente, refuerzo positivo, resumen; scrypt, acceso por fila, canal seguro. **HU-36 descartada** |
| 5 | HU-11, 23, 25, 28, 31, 33, HT-08 | Evolución, observaciones, ajuste del plan, ejercicio no apto, conexión del domicilio, publicación con certificado, validación de alertas, documentación técnica |
| 6 | HU-24, 26, 32, 34, 35 | Adherencia, reporte PDF, cuentas, manuales, pruebas con usuarios, informe final |

**Estado real:** 43 de 44 tienen su entregable; **HU-36 (segundo factor, 5 pts) se descartó** (decisión de Juan, 22/10/2026). **Cuatro están solo parcialmente cerradas** porque dependen de algo externo al código:
- **HU-31** (publicar con certificado): configuración y pasos listos; falta dominio, servidor y base de producción.
- **HU-33** (validar alertas): el control (video correcto) no dispara alertas; **no existen videos de repeticiones mal hechas**, así que no se probó que disparen cuando corresponde.
- **HU-28** (conexión del domicilio): implementado y medido con conexión **emulada**; el conteo falla en ADSL y rural; falta medir en domicilios reales.
- **HU-34** (pruebas con usuarios): protocolo y herramientas listos; **no se ha probado con ninguna persona mayor**.

## 7. Resultados verificables (corrida del 02/11/2026)

**Pruebas automáticas** (con Postgres local y las 20 migraciones): **1250 pasan**, 1 omitida, 4 `xfail` (defectos conocidos del motor, documentados) · **97** de JavaScript · **15** del motor de visión sobre videos reales · `ruff` limpio ·
16 pruebas de navegador (Chrome real con axe-core) no repetidas ese día. (Tres pruebas fallaban solo entre las 00:00 y la 01:00 por depender de la hora; era un defecto de las pruebas y se corrigió.)

**Filtro OneEuro** (ablación): reduce el jitter del ángulo entre 19 % y 50 % (sentadilla −33 %, flexión −50 %). Sentadilla cuenta 8 = 8; flexión pasa de 14 a 4 en ese entorno.
**Corrección importante:** `push1.mp4` **no tiene «4 repeticiones reales»**: es un compilado con más de 14 flexiones; el motor solo cuenta las de extensión completa (resultado 4, 6 o 7 según el entorno). Decisión clínica abierta: si se exige extensión completa.

**Conexión del domicilio** (Chrome real + Toxiproxy, **emulación**, video de 14 repeticiones, 30 s):

| Perfil | fps antes | fps después | Repeticiones contadas |
|---|---|---|---|
| Sin límite | 19,3 | 19,6 | 14 |
| Fibra 100 Mbps | 13,9 | 19,7 | 14 |
| Cable 20 Mbps | 8,3 | 17,0 | 14 |
| ADSL 3 Mbps | 4,3 | 16,5 | **6** |
| Rural 1 Mbps | 2,0 | 11,5 | **0** |

La conexión se sostiene sin cortes hasta el perfil rural, pero **el conteo es correcto solo hasta «cable»**: el motor arma la sesión tras 8 **cuadros** seguidos en la postura inicial (no por tiempo) y pierde repeticiones con menos de ~20 fps.
Decisión abierta que toca el motor: pasar el re-armado de «8 cuadros» a «0,3 s». Plan B: video comprimido (~0,6–1,2 Mbit/s, ~35× menos que JPEG).

**Alertas de calidad:** umbrales = **heurísticas propias** (incompleta: cadera 30°, codo 40°, sit-to-stand 50°, rodilla 40°; brusco: 300 °/s; asimetría: 15°, máximo observado en correctas 7,1°; tronco: 50°; alineación: 40°).

**Accesibilidad (persona mayor):** WCAG 2.2 AA + contraste 7:1, texto 24 px, objetivos 72 px, máx. 2 acciones por pantalla; comprobado con cálculos de contraste/tamaños y **axe-core en Chrome real**. **No hecho:** prueba con una persona mayor real, lector de pantalla (NVDA/VoiceOver/TalkBack), voz en un equipo de casa.

**Seguridad:** matriz alineada a **ISO/IEC 27001:2022 Anexo A** y verificada contra **OWASP ASVS 5.0** (`docs/seguridad_controles.md`). **No es una certificación.** Implementado: acceso por rol y por fila en la base, scrypt, sesión `HttpOnly`/`SameSite`/8 h, CSP estricta,
CSRF en todo POST, canal de cámara solo con sesión y atado al dominio, auditoría de solo agregar, borrado lógico, reporte PDF solo para el kinesiólogo a cargo, enlace de acceso con dirección pública configurada (hallazgo de semgrep corregido).
**Abierto:** HTTPS real, derechos del titular y conservación (Ley 21.719), respaldos, prueba dinámica (OWASP ZAP), monitoreo de la auditoría, rotación de una clave `anon` del proyecto de 2023 (ya inexistente) que sigue en la historia de git.

## 8. Qué debe definir el cliente (valores hoy provisionales y visibles)

Días sin actividad que cuentan como abandono (hoy **7**, `ADHERENCIA_DIAS_SIN_ACTIVIDAD`) · frases de la guía por voz · tiempos por ejercicio (`PENDIENTE_VALIDAR`) · qué ejercicios no son aptos para cada limitación (la tabla nace vacía) ·
nombre y teléfono del kinesiólogo para el manual · videos demostrativos y de alertas · si se exige extensión completa en flexiones.

## 9. Pendientes que no dependen del código

| Pendiente | Responsable |
|---|---|
| Agendar pruebas con ≥ 3 personas mayores y el kinesiólogo; firmar consentimientos (HU-34) | Equipo + Hogar de Cristo |
| Dominio, servidor (puertos 80/443) y base de producción (HU-31) | Hogar de Cristo / equipo |
| Grabar los 8 videos de repeticiones mal hechas, con consentimiento (HU-33) | Equipo + voluntario |
| Medir en 2–3 domicilios reales con `?medir=1` (HU-28) | Equipo |
| Decidir el motor: re-armado por tiempo; extensión completa | Equipo + cliente |
| Avisar al cliente del descarte de HU-36 y actualizar el Documento de Requisitos (RFN-2) | Equipo |
| Carta de aprobación **firmada** | Cliente |
| Logo definitivo (hoy es un sello dibujado con CSS) | Equipo / cliente |
| Subir los sprints (back por Juan, front por su compañera) y decidir sobre el PR #4 | Equipo |
| Pasar el informe final a docx con formato UTA (hoy es Markdown) | Juan (decidir) |

## 10. Entregables académicos y dónde están

| Entregable | Estado | Ubicación |
|---|---|---|
| Documento de Requisitos (firmado por el cliente) | Hecho | `proyecto 4/Documento_Requisitos_AdultTrainer*.docx/.pdf` |
| Planificación (Jira, Redmine, carta Gantt, Acta de Acuerdo) | Hecho | `jira/`, `redmine/`, `proyecto 4/` |
| Informe de Avance 1 (28/09) | Hecho | `docs/avance1/informe-avance1.md/.docx` |
| Informe de Avance 2, parte 1 (14/10) | Hecho | `Informe avance 2.docx` |
| **Informe de Avance 2, Parte 2 (28/10, 30 %)** — herramientas, GitHub, alcance, 13 diagramas de secuencia, 5 de comunicación, modelo de datos real (ER), implementación y refinamiento, decisiones y supuestos | Hecho (54 págs.), commiteado | `docs/avance2/informe-avance2.md/.docx` (se regenera con los scripts de `_generadores/`) |
| Informe de Avance 3 (09/11) | **Por hacer** | — |
| **Informe final** (borrador completo con `[PENDIENTE]`) | Borrador listo en Markdown | código: `docs/informe_final/informe_final.md` |
| Plantilla de carta de aprobación (sin firmar) | Lista | código: `docs/informe_final/carta_aprobacion.md` |
| Manuales (persona mayor, kinesiólogo + anexo administrador) con capturas regeneradas tras el rediseño | Hechos | código: `docs/manual/` |
| Protocolo de pruebas con usuarios (consentimiento borrador, pautas, planillas **vacías**, `resumir_pruebas.py` con criterios C1–C5) | Listo, **sin resultados** | código: `docs/pruebas_usuarios/` |
| Etapa de Visión Computacional: paper IEEE, deck, comparaciones | Cerrado | `paper/`, `Adult-Trainer-deck/`, `Adult-Trainer_Informe_Final.pptx` (el `.pptx` viejo `Adult-Trainer_Avance_2semanas.pptx` **no usar**) |

### Resumen del informe final (por si no se adjunta el archivo)
Secciones: 1 Resumen · 2 Contexto y problema (tabla de brechas heredadas vs. qué se hizo) · 3 Qué se construyó (por sprint y arquitectura) · 4 Resultados verificables (pruebas, motor, conexión, alertas, accesibilidad, seguridad) ·
5 **Pruebas con usuarios (todos los criterios C1–C5 y los supuestos S1 y S2 en `[PENDIENTE]`)** · 6 Manuales · 7 Decisiones que cambiaron el alcance · 8 Limitaciones · 9 Trabajo futuro · 10 Pendientes externos · Anexos (mapa de documentos y cómo reproducir las cifras).

**Supuestos del mapa de impacto a evaluar con personas:** **S1** «la pantalla accesible basta para que la persona mayor use el sistema sola» (tareas 1, 3 y 8 de la pauta); **S2** «el refuerzo positivo sostiene la adherencia» — **una sola sesión no alcanza para afirmarlo**, haría falta un piloto de dos semanas.
**Criterios:** C1 ≥ 3 personas completan la cápsula · C2 ≥ 80 % logra solo las tareas 1, 3 y 8 · C3 ninguna tarea necesita ayuda en más de una persona · C4 nadie dice que no puede leer un texto · C5 ningún hallazgo bloqueante abierto. Con menos de 3 personas el resumen dice «No evaluable».

## 11. Reglas de trabajo y estilo (importantes para cualquier IA que ayude)

1. **Sin inventar datos.** Todo dato sale del repositorio o de lo que Juan responde; lo que falta se escribe `[PENDIENTE: qué falta]`. Las alternativas de solución y el trabajo futuro sí son análisis y se pueden proponer.
2. Cuando algo choca con lo firmado o lo documentado, **no se oculta**: se deja como hallazgo y se avisa.
3. **Honestidad en los resultados:** no se afirma que algo «funciona con personas mayores» ni que «las alertas disparan» sin evidencia; no se retrofechan commits ni se falsea autoría.
4. **Tono** de los documentos al cliente y al profesor: neutro, sin autoría personal, sin defenderse, citando biblioteca/protocolo/paper en vez de reclamar mérito individual.
5. Diagramas con la skill `diagram-design` en una sola variante (minimal light); `.docx` con **python-docx** (no hay pandoc ni LaTeX; sí hay reportlab).
6. **No hacer commit ni push sin que lo pida.** Los commits del código van **sin** `Co-Authored-By`.
7. Idioma: **español de Chile**, claro y directo. Para la persona mayor: frases cortas, sin vocabulario técnico (nada de «token», «servidor», «ángulo», códigos de error).
8. Los umbrales clínicos son **heurísticas propias** y lo clínico lo decide el cliente: el sistema **advierte y nunca bloquea**.

## 12. Mapa del código (`GerontoApp-Modular/GerontoApp-Modular`)

| Ruta | Contenido |
|---|---|
| `app/functions.py` | **Motor de visión (congelado, no se modifica):** `EjercicioSession`, conteo, calidad, máquina de estados |
| `app/blueprints/` | Rutas por módulo: `auth`, `pacientes`, `capsulas`, `programa`, `seguimiento`, `ingreso` y `mi` (persona mayor), `usuarios`, `ejercicios`, `auditoria`, `vision`… |
| `app/services/` | Reglas puras: `adherencia`, `reporte`, `progreso`, `evolucion`, `acceso_paciente`, `sesion_capsula`, `frases_guia`… |
| `app/repositories/` | Acceso a datos por agregado; identidad por petición (`identidad.py`) |
| `app/socket_events.py` | Canal de cámara en tiempo real |
| `app/templates/`, `app/static/` | Front: plantillas, `css/`, `js/` (`nucleo/`, `guia/`, `capsula/`, `paciente/`), `fonts/`, `vendor/`; `datos/` y `videos/` los lee el servidor |
| `supabase/migrations/` | 20 migraciones (RLS, cápsulas, observaciones, incompatibilidades, adherencia…) |
| `deploy/` | Caddy + compose de producción |
| `scripts/` | `capturar_manual.py`, `resumir_pruebas.py`, `validar_alertas.py`, `analizar_caudal.py`, `ablacion_filtro.py` |
| `tests/` | `test_*.py` (app), `tests/js/` (Node), `tests/vision/` (motor sobre videos), `tests/e2e/` (Chrome real) |
| `docs/` | `registro_cambios.md` (bitácora de **cada** cambio con su verificación), `decisiones_arquitectura.md`, `seguridad_controles.md`, `accesibilidad.md`, `medicion_caudal.md`, `validacion_alertas.md`, `despliegue.md`, `canal_tiempo_real.md`, `trabajo_futuro.md`, `manual/`, `pruebas_usuarios/`, `informe_final/`, `ablacion/`, `caudal/` |

### Cómo levantarlo
```bash
cd GerontoApp-Modular/GerontoApp-Modular && . venv/bin/activate
supabase start                                  # base local (20 migraciones + seed)
FLASK_DEBUG=true APP_HOST=127.0.0.1 python app.py   # http://127.0.0.1:5000  (con FLASK_DEBUG=false que trae el .env, Werkzeug se niega a arrancar)
pytest -m "not vision and not e2e"              # con la base arriba y las variables SUPABASE_TEST_* (ver README); sin base se omiten las de integración
node --test tests/js/*.test.js                  # Node 26 no acepta la carpeta sola
pytest -m vision                                # motor sobre videos reales (~1 min)
E2E=1 pytest tests/e2e                          # Chrome real con cámara falsa (requiere ffmpeg)
```
Cuentas de **desarrollo** del seed (solo sirven en la base local; están en el README): un administrador y un kinesiólogo. La persona mayor **no tiene contraseña**: el kinesiólogo le genera un código (ficha → Programa → «Generar acceso»).
**Ojo:** el código del paciente en el mismo navegador pisa la sesión del kinesiólogo (una sola cookie por sitio); para probar los dos lados usa otro navegador o ventana privada, o la «Sesión supervisada».

## 13. Glosario

- **Cápsula:** secuencia ordenada de ejercicios con series, repeticiones y descansos; unidad de trabajo que pide el cliente. Es privada de su autor; reutilizar = duplicar.
- **Ajustar el plan:** copiar la cápsula vigente, cerrar la asignación vieja hoy y asignar la copia desde mañana (una transacción); conserva qué hizo la persona bajo qué plan.
- **Sesión (para adherencia):** un día en que se guardó al menos un ejercicio. Adherencia = sesiones hechas / esperadas por semana (lun–dom, recortada a la vigencia; la semana en curso no cuenta; tope 100 %).
- **Medición:** `camara` (repeticiones contadas por visión), `tiempo` (segundos) o `declarada` (la persona dice que lo hizo); se guardan distinguidas.
- **RLS:** *Row Level Security*, reglas de acceso por fila dentro de Postgres.
- **HU / HT:** historia de usuario / habilitador técnico. **RF / RFN:** requisito funcional / no funcional del Documento de Requisitos.
- **Programa de Otago:** protocolo de ejercicios de fuerza y equilibrio para prevenir caídas en personas mayores.
- **Motor:** `app/functions.py`; **L1–L6 / Aporte A:** las mejoras de visión de la etapa anterior.
