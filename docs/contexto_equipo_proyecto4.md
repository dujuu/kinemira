# Adult-Trainer — Contexto para el equipo (Proyecto 4)

> Documento de onboarding para quien se suma al proyecto. Resume qué es el
> sistema, qué se hizo durante el ramo de **Visión Computacional** (etapa
> cerrada), con qué tecnologías y por qué, y al final qué se está haciendo
> ahora mismo en **Proyecto 4**. Fecha: 2026-08-26.

## 1. Qué es el proyecto

**Adult-Trainer** (nombre del repo: `GerontoApp-Modular`) es un sistema de
apoyo a la rehabilitación física de adultos mayores mediante cámara: un
kinesiólogo pone al paciente frente a una webcam, elige un ejercicio, y la
app cuenta repeticiones y da retroalimentación en tiempo real usando visión
por computador (sin sensores, sin wearables — solo cámara + software).

El proyecto fue entregado originalmente en **diciembre de 2023** por otro
equipo de la Universidad de Tarapacá, encargado por **SENAMA** (Servicio
Nacional del Adulto Mayor de Chile). Juan lo retomó como base de curso:

- **Etapa 1 — ramo de Visión Computacional** (cerrada el 2026-07-29): aporte
  centrado en mejorar la parte de CV del sistema heredado. Es la etapa que
  se describe en la sección 2.
- **Etapa actual — Proyecto 4** (del 2026-08-17 al 2026-12-14, 17 semanas,
  mismo profesor, **cliente real: Hogar de Cristo**, Programa Más Adultos
  Mayores Autovalentes; SENAMA fue el cliente del proyecto de 2023, no el de
  esta etapa): alcance mucho más amplio — ya no
  solo CV, sino el sistema completo (backend, funcionalidades, UX). Es donde
  estamos parados ahora, ver sección 4.

**Ubicación del código:**
`GerontoApp-Modular/GerontoApp-Modular/` (repo git propio, independiente de
la carpeta raíz `proyectoVision/`, que no está bajo git). Rama actual:
`proyecto4-hogar-de-cristo` (antes `proyecto4-senama`; renombrada el 2026-10-21 porque
SENAMA ya no es el cliente. Creada desde `feature/mejoras-cv-y-registro`, que ya
incluye todo el cierre de CV). Historial real: un solo commit grande
(`c623dec`) junta todo el trabajo de CV — no se separó en commits finos
porque el diff ya estaba aplanado al comitear.

## 2. Qué está implementado (cierre del ramo de Visión Computacional)

Todo lo de esta sección estaba **hecho y verificado por código/tests antes
del 2026-07-29**. Es la base técnica sobre la que se construye Proyecto 4,
no trabajo pendiente.

### 2.1 Arquitectura de procesamiento

- La cámara se captura **en el navegador** (`getUserMedia`), no en el
  backend. Cada frame se manda por **WebSocket** (Flask-SocketIO) al
  servidor, que lo procesa con MediaPipe y devuelve la imagen anotada +
  datos del ejercicio (`frame_procesado`).
- Pieza central: `EjercicioSession` (`app/functions.py`) — una clase que
  mantiene el estado de una sesión de evaluación (contador, filtro,
  calidad, máquina de estados) y expone `procesar(frame)`.
- `EJERCICIOS_VALIDOS = ("squat", "pushup", "sit_to_stand",
  "knee_extension", "dibujar_articulaciones")` — 4 ejercicios reales +
  1 modo debug (dibuja articulaciones sin contar).

### 2.2 Las 6 limitaciones de CV del diagnóstico original (L1-L6), todas resueltas

| # | Qué resuelve | Cómo |
|---|---|---|
| L1 | Jitter / ruido en los landmarks | Filtro **OneEuro** (`app/vision_filters.py`), implementación propia (~90 líneas) verificada contra el paper original (Casiez, Roussel & Vogel, CHI 2012). Reduce el jitter 19-50 % medido con datos reales. |
| L2 | Calidad de repetición | Mide rango de movimiento y velocidad angular por repetición; avisa `repeticion_incompleta` / `movimiento_brusco`. |
| L3 | Asimetría izquierda/derecha | Compara ángulo cadera izq/der (sentadilla) o codo izq/der (flexión); alerta si supera un umbral. |
| L5 | Personas múltiples / sin persona | Si hay >1 persona, elige la más cercana (bbox mayor) y avisa; sin persona → pausa con gracia de 15 frames. |
| L6 | Validar postura inicial antes de contar | Máquina de estados `SIN_PERSONA → VALIDANDO_POSTURA → CONTANDO → PERSONA_PERDIDA`; solo cuenta en `CONTANDO`. |

L5 y L6 se resolvieron juntos porque son de *control* del conteo (no
aditivos como L1-L3) — una sola máquina de estados en `EjercicioSession`.

**Nota de rendimiento importante**: `num_poses` del landmarker de MediaPipe
está en `1`, no `2` — se probó que con `2` (para poder avisar "más de una
persona") el costo de inferencia casi se duplicaba (93.5ms→53.5ms/frame).
Decisión explícita de Juan: priorizar fluidez, así que el aviso de "más de
una persona" (parte de L5) queda **deshabilitado a propósito** (documentado
como limitación conocida, no bug).

### 2.3 Aportes propios más allá del diagnóstico

- **Aporte A — errores de forma/seguridad**: inclinación excesiva de tronco
  (sentadilla, umbral 50°) y pérdida de alineación hombro-cadera-tobillo
  (flexión, umbral 40°). **Umbrales calibrados con datos reales**, no
  inventados (medidos sobre repeticiones correctas, puestos por encima del
  máximo observado).
- **Dos posturas nuevas del Programa Otago** (protocolo de prevención de
  caídas que SENAMA promueve en Chile): **sit-to-stand** (sentarse/pararse,
  también el movimiento del *30-second chair stand test*, validado en
  literatura reciente — Hwang et al. 2026, ICC 0.83-0.94 de pose 2D contra
  referencia clínica) y **extensión de rodilla sentado** (unilateral por
  diseño — no calcula asimetría, sigue la rodilla más extendida). Ambas
  reusan la arquitectura de L1-L6 sin construir nada nuevo.
- **Aporte B — equilibrio/sway: decidido NO implementar** en esta etapa.
  Diseño ya pensado (CoM = punto medio de caderas, métricas tipo
  posturografía) pero sin datos ni gold standard para calibrar un umbral de
  riesgo.

### 2.4 Hardening (auditoría 2026-07-29)

Al revisar el flujo completo de cámara→conteo se encontraron y corrigieron
3 bugs reales: flecha de dirección "sube/baja" invertida en sentadilla,
semáforo de estado que nunca marcaba amarillo en "persona perdida", y una
excepción no capturada en el cálculo de ángulos que podía congelar la
sesión en silencio (ahora hay `try/except` + evento `error_frame`
recuperable).

### 2.5 Qué falta de la etapa de CV (agrupado como "trabajo futuro", no bloqueante)

Queda pendiente: validar L2/L3 con repeticiones mal ejecutadas (falta
grabar video propio), implementar Aporte B (equilibrio), calibrar los
umbrales nuevos de sit-to-stand/knee_extension con video propio, más
posturas de Otago.

## 3. Tecnologías usadas y por qué

| Tecnología | Para qué | Por qué esta y no otra |
|---|---|---|
| **MediaPipe (Tasks API, `mp.tasks.vision`)** | Detección de pose (landmarks del cuerpo), modelo BlazePose | La API legacy `mp.solutions.pose` fue retirada por Google en versiones recientes de MediaPipe (0.10.30+); la Tasks API es la única con soporte activo. Se migró el proyecto heredado (que usaba la legacy) a esta API. |
| **OpenCV** (`opencv-python`, `opencv-contrib-python`) | Cálculos geométricos sobre frames (antes también dibujo, ahora migrado parcialmente al canvas del navegador) | Estándar de facto para CV en Python; ya venía del proyecto heredado. |
| **Filtro OneEuro — implementación propia** (no el paquete pip `one-euro-filter`) | Suavizado temporal de landmarks (L1) | Decisión deliberada: en un proyecto de curso, implementar el filtro propio (~90 líneas, fórmula verificada contra el paper original) demuestra entendimiento en vez de solo importar una librería. |
| **Flask + Flask-SocketIO** | Backend web + comunicación en tiempo real (frames de cámara ↔ resultados) | Ya venía del proyecto heredado; se modernizó el stack pero se mantuvo Flask. WebSocket es necesario para mandar frame a frame sin recargar. |
| **Transporte binario (bytes JPEG crudos, no base64)** | Envío de frames por WebSocket | Se detectó que base64 + `toDataURL()` (síncrono, bloqueante) era un cuello de botella real (~1/3 del tiempo total). Se cambió a `toBlob()` (asíncrono) + bytes crudos de punta a punta — Flask-SocketIO empaqueta binario automáticamente. |
| **Supabase (self-hosted/local)** | Base de datos + auth | El proyecto de SENAMA original (2023) ya no existe/no es accesible; se recreó localmente con Supabase. Migración de credenciales hardcodeadas a variables de entorno. |
| **Docker / docker-compose** | Empaquetado y despliegue del backend | Dockerización del proyecto heredado para portabilidad — corre desde una imagen construida (**importante**: sin bind mount de código, hay que hacer `docker compose up -d --build` para que cambios de código aparezcan en el contenedor). |
| **`sounddevice`** | Dependencia presente pero **sin usar** | Vestigio del proyecto 2023: la ayuda de voz aparece en la demo original pero nunca quedó implementada en el código entregado — es justamente una de las brechas que se está resolviendo en Proyecto 4 (ver sección 4). |

**Decisión de rendimiento clave**: `num_poses=1` en vez de `2` en el
landmarker (ver 2.2) — trade-off explícito de fluidez sobre el aviso de
multi-persona.

## 4. Lo último que se pidió hacer (para saber qué se está moviendo en la otra rama)

> **Corrección (2026-10-21).** Esta sección recoge el plan inicial y quedó
> superada en dos puntos: (1) el cliente de Proyecto 4 es **Hogar de Cristo**,
> no SENAMA (SENAMA fue el cliente del proyecto de 2023); (2) el ramo dura
> **17 semanas** (2026-08-17 a 2026-12-14), no 4 meses, y el plan vigente es
> el backlog por sprints y el Documento de Requisitos firmado del repositorio
> de documentos. Donde abajo dice «SENAMA» como cliente de esta etapa o «plan
> de 4 meses», léase así. Se conserva el texto por su valor histórico.

Con la apertura de Proyecto 4 (2026-08-17, cliente real Hogar de Cristo,
17 semanas hasta el 2026-12-14, alcance ampliado a sistema completo), lo primero que se hizo fue una
**auditoría honesta** del sistema heredado contra lo que el informe de 2023
comprometió a SENAMA, y se generó un documento formal para la primera
reunión con el cliente:

Se redactó un documento formal (PDF, 4 páginas) con este contenido:

- **Tabla de estado de las 4 funcionalidades comprometidas en 2023**: 3
  operativas y ampliadas (ángulos articulares, contador de repeticiones,
  retroalimentación visual), **1 no implementada** (ayuda de voz).
- **6 brechas priorizadas por impacto clínico**, cada una redactada como
  "el informe comprometió X · al revisar falta X · se hace en el mes N"
  (sin defenderse, sin citar líneas de código, sin señalar al equipo de
  2023 — instrucción explícita de Juan sobre el tono):
  1. Las evaluaciones no se guardan (se pierden al cerrar la pantalla).
  2. Contraseñas sin cifrar, sin 2FA, sin pantalla de registro.
  3. Ayuda de voz — comprometida, no implementada.
  4. Las rutinas no se pueden asociar a ejercicios.
  5. La biblioteca de ejercicios está desconectada del módulo de cámara
     (usa una lista fija de 5 ejercicios en el código).
  6. Las limitaciones físicas del paciente nunca se guardan realmente.
- **Sección de avances ya incorporados** — resume en tono neutro (sin
  autoría personal) todo lo de la sección 2 de este documento.
- **Plan de 4 meses**, mes a mes, empezando por registro de datos (mes 1,
  porque nada de seguimiento funciona sin eso) hasta 2FA + pruebas de
  campo (mes 4):
  1. Registro de resultados de evaluación en la ficha del paciente, cifrado
     de contraseñas, creación de cuentas desde el sistema, corrección de
     pantallas que hoy no completan su operación.
  2. Composición de rutinas con ejercicios, conexión de la biblioteca de
     ejercicios al módulo de evaluación (categorías, instrucciones, videos,
     búsqueda) e implementación de la ayuda de voz.
  3. Seguimiento de progreso (historial por paciente, evolución de
     mediciones, reporte para el profesional), registro de limitaciones
     físicas y adaptación de rutinas, más posturas del Programa Otago según
     priorización de SENAMA.
  4. Autenticación de dos factores, pruebas de uso con profesionales y
     personas mayores, documentación y entrega final.
- **Insumos pedidos a SENAMA** (para resolver en el mes 1): decidir entre
  locución grabada por ellos o voz sintetizada para la ayuda de voz, videos
  demostrativos de cada ejercicio, y videos de ejecución real (incluidas
  ejecuciones deficientes) para calibrar los umbrales de L2/L3.

**Por qué importa para el trabajo de ahora**: el plan de 4 meses define el
orden real de las próximas tareas técnicas (mes 1 = persistencia de
evaluaciones + seguridad de cuentas es lo próximo, no CV nuevo). Si se
retoma la rama `proyecto4-hogar-de-cristo`, el criterio de tono para cualquier
documento dirigido a SENAMA o al profesor es el mismo que se usó acá: sin
autoría personal, sin defenderse, citando siempre biblioteca/protocolo/
paper en vez de reclamar mérito individual.

**Aún no hay** una pauta/brief formal del ramo Proyecto 4 ni requisitos
escritos definitivos de SENAMA más allá de lo extraído del informe 2023 —
pendiente que se aporten o se defina un roadmap conjunto (con la lista de
la sección 2.5 como punto de partida adicional: Aporte B equilibrio,
validación L2/L3, más posturas Otago).
