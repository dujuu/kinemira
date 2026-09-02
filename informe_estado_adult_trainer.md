# Informe de diagnóstico técnico — Adult-Trainer (GerontoApp-Modular)

**Autor de la revisión:** Juan Meneses
**Fecha:** Julio 2026
**Proyecto base:** "Sistema Integral de Información y Retroalimentación para Mejorar la Ejercitación en Adultos Mayores — Adult Trainer" (R. Carvajal, M. Sandoval; Universidad de Tarapacá / SENAMA, diciembre 2023)

## 1. Objetivo de este informe

Evaluar el estado real del código entregado en 2023 contrastándolo con lo
comprometido en el informe final del proyecto, para identificar y justificar
las mejoras a desarrollar en la presente etapa.

## 2. Metodología de revisión

Se realizó inspección estática del código fuente (`app.py`, `config.py`,
`app/controllers.py`, `app/functions.py`, `app/models.py`, plantillas Jinja2)
y se contrastó contra la sección 4 ("Alcance del producto") del informe final,
que compromete cuatro funcionalidades principales: medición de ángulos,
contador de repeticiones, retroalimentación en tiempo real y ayuda de voz.

## 3. Estado de las funcionalidades

### 3.1. Funcionalidades operativas

| # | Funcionalidad | Evidencia en el código | Observaciones |
|---|---|---|---|
| F1 | Autenticación con roles (Administrador / Kinesiólogo) | `controllers.py` ruta `/login`; `models.py` clase `Usuario` con Flask-Login | Funciona, pero con deficiencias de seguridad (ver 3.4) |
| F2 | CRUD de ejercicios (admin) | `controllers.py` rutas `listar_ejercicios`, `editar_ejercicio`, `eliminar_ejercicio` | Completo: crear, listar, editar, eliminar contra Supabase |
| F3 | CRUD de pacientes (kinesiólogo) | `controllers.py` rutas `listar_pacientes`, `info_paciente`, `editar_paciente`, `eliminar_paciente` | Operativo; `editar_paciente` tiene un redirect defectuoso (ver 3.4) |
| F4 | CRUD de sesiones por paciente | `controllers.py` rutas `listar_sesiones`, `editar_sesion`, `eliminar_sesion` | Completo |
| F5 | Creación/eliminación de rutinas | `controllers.py` rutas `crear_rutina`, `eliminar_rutina` | Crear y eliminar funcionan; editar está comentado (código muerto) |
| F6 | Detección de pose con MediaPipe (33 landmarks) | `functions.py`: `dibujar_articulaciones`, `squat`, `pushup` | Núcleo de visión computacional operativo |
| F7 | Medición de ángulos articulares | `functions.py`: ley de cosenos sobre tríos de joints (cadera-rodilla-tobillo; hombro-codo-muñeca) | Comprometido en el informe (sección 4) y cumplido |
| F8 | Contador de repeticiones (sentadilla y flexión) | `functions.py`: máquina de estados `up`/`down`/`count` con umbrales angulares | Funciona, sensible a ruido de detección (ver 3.3) |
| F9 | Streaming de video con overlay al navegador | `controllers.py` `/video_feed` (MJPEG); dibujo con OpenCV | Funciona; retroalimentación visual con esqueleto, ángulos, flechas y semáforo de color |

### 3.2. Funcionalidades comprometidas y NO implementadas

| # | Funcionalidad comprometida | Dónde debía estar | Estado real |
|---|---|---|---|
| N1 | **Ayuda de voz** durante el ejercicio (informe, sección 4: "Integración de un sistema de voz…") | No existe en el código | Solo quedó la dependencia `sounddevice` en requirements; ninguna función la usa |
| N2 | **Seguimiento de progreso** / registro de resultados por sesión | Tabla `Registros` (modelo definido en `models.py`: series, repeticiones, peso, esfuerzo percibido, evaluación) | El modelo existe pero **ninguna ruta escribe ni lee esa tabla**: las repeticiones contadas en cámara se pierden al cerrar el stream |
| N3 | **Selección del ejercicio a evaluar** desde la rutina del paciente | `/video_feed` en `controllers.py` | El ejercicio está **hardcodeado** (`ejercicio = ejercicios[1]`, siempre flexiones); la vista de cámara no recibe ningún parámetro de la rutina ni del paciente |
| N4 | Asociar ejercicios a una rutina | `seleccionar_ejercicio` en `controllers.py` | Solo lista los ejercicios; no existe la inserción en la tabla intermedia rutina-ejercicio |
| N5 | Adaptación a **limitaciones físicas** del paciente (silla de ruedas, sin brazos) | Tabla `Limitaciones` + campo `fk_id_limitacion` | Los datos existen en la BD, pero el módulo de visión no los considera: solo hay ejercicios de pie (sentadilla) y de brazos en el suelo (flexión), ninguno adaptado |
| N6 | Edición de rutinas | `editar_rutina` en `controllers.py` | Implementada pero **comentada** (deshabilitada) |
| N7 | Listado de usuarios (admin) | `listar_usuarios` en `controllers.py` | Placeholder: la ruta devuelve un string de prueba (`'dasdasd'`) |

### 3.3. Limitaciones técnicas del módulo de visión computacional

| # | Limitación | Consecuencia |
|---|---|---|
| L1 | Sin suavizado temporal de landmarks (los keypoints de MediaPipe fluctúan frame a frame) | El contador con umbrales duros produce falsos positivos/negativos de repetición |
| L2 | Solo se cuenta cantidad, no **calidad** de la repetición | Un adulto mayor puede hacer repeticiones incompletas o riesgosas y el sistema las cuenta igual; no hay detección de errores de ejecución (espalda curvada, asimetría izquierda/derecha, velocidad excesiva) |
| L3 | Los ángulos izquierdo y derecho se calculan pero solo se promedian | Se pierde la información de asimetría, clínicamente relevante en rehabilitación |
| L4 | El estado del contador vive en el scope de la función generadora | Se reinicia en cada recarga de la página; imposible acumular resultados de una sesión |
| L5 | Sin manejo del caso "persona no detectada" o múltiples personas en cámara | `results.pose_landmarks` nulo se maneja parcialmente; comportamiento indefinido con varias personas |
| L6 | Sin validación de que el usuario esté en la posición inicial correcta antes de contar | El conteo puede comenzar en cualquier postura |

### 3.4. Defectos de ingeniería y portabilidad

| # | Defecto | Ubicación | Impacto |
|---|---|---|---|
| D1 | Backend de cámara exclusivo de Windows (`cv.VideoCapture(0, cv.CAP_MSMF)`) | `controllers.py`, rutas `/video_feed` y `/dibujar_articulacion` | El sistema **no funciona en Linux/macOS** |
| D2 | `requirements.txt` corrupto (codificación UTF-16 con caracteres intercalados) | raíz del proyecto | `pip install -r requirements.txt` falla; instalación no reproducible |
| D3 | Contraseñas almacenadas y comparadas **en texto plano** | `controllers.py` `/login`; tabla `Usuarios` | Vulnerabilidad grave para un sistema con datos de pacientes |
| D4 | Credenciales de Supabase (URL + key) hardcodeadas en el código | `app/__init__.py` | Exposición de credenciales si el repositorio se publica |
| D5 | `redirect(url_for('listar_pacientes'))` sin el argumento requerido `id_kinesiologo` | `controllers.py`, `editar_paciente` (rama POST) | Error 500 al guardar la edición de un paciente |
| D6 | Ruta duplicada `/dibujar_articulacion` casi idéntica a `/video_feed` | `controllers.py` | Código duplicado; la cámara puede quedar tomada por dos streams |
| D7 | `cap.release()` inalcanzable (después del `return`) | `controllers.py`, ambas rutas de video | La cámara no se libera nunca explícitamente |
| D8 | SECRET_KEY hardcodeada y duplicada (en `config.py` y `app/__init__.py`) | ambos archivos | Mala práctica de configuración |
| D9 | Contenido estático hardcodeado en la vista de cámara (título "Push ups", video demo fijo, botón "Example button") | `templates/views/kine/cam.html` | La interfaz no refleja el ejercicio real de la rutina |

## 4. Justificación del trabajo a desarrollar

Del diagnóstico anterior se desprende que el sistema entregado en 2023 es un
**prototipo demostrativo**: el módulo de visión computacional funciona de
forma aislada, pero el ciclo clínico completo (rutina → ejercicio evaluado por
cámara → registro de resultados → seguimiento del progreso) **no está
cerrado** (N2, N3, N4), y dos de las cuatro funcionalidades comprometidas en
el informe original no fueron implementadas (N1, N2).

En consecuencia, el aporte de esta etapa se concentra en:

1. **Cerrar el ciclo clínico** (resuelve N2, N3, N4): parametrizar
   `/video_feed` con el ejercicio real de la rutina del paciente y persistir
   automáticamente las repeticiones y métricas en la tabla `Registros`.
2. **Robustecer el motor de visión computacional** (resuelve L1–L3, L6):
   suavizado temporal de keypoints (filtro OneEuro), evaluación de **calidad**
   de la repetición (rango de movimiento, simetría izquierda/derecha,
   velocidad) y detección de errores de ejecución con retroalimentación
   correctiva.
3. **Implementar la ayuda de voz comprometida** (resuelve N1):
   retroalimentación auditiva sincronizada con la visual, especialmente
   relevante para el público objetivo (adultos mayores).
4. **Sanear la base técnica** (resuelve D1–D5): portabilidad multiplataforma,
   dependencias reproducibles, hash de contraseñas y credenciales en
   variables de entorno — prerequisito para todo lo anterior.

---

*Las referencias a archivos corresponden al código en
`GerontoApp-Modular/GerontoApp-Modular/` del entregable original.*
