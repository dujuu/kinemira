# Registro de cambios — Kinemira

Bitácora de cada mejora implementada sobre el código original (rama
`main`, commit `01e7b5a`), para sustentar el informe de esta etapa del
proyecto. Cada entrada indica: qué problema del diagnóstico resuelve
(ver `informe_estado_kinemira.md`), qué se cambió, en qué archivos,
y cómo se verificó.

Formato de cada entrada:

```
## [fecha] Título del cambio
- Problema que resuelve: código(s) del diagnóstico (ej. D1, N2, L1...)
- Cambio realizado: descripción técnica
- Archivos afectados: rutas
- Verificación: cómo se comprobó que funciona
```

---

## [2026-07-06] Control de versiones del proyecto
- Problema que resuelve: no existía ningún repositorio git; imposible rastrear cambios o volver al estado original.
- Cambio realizado: se inicializó git en `GerontoApp-Modular/GerontoApp-Modular/`, se hizo un commit único con el estado exacto entregado en diciembre de 2023 (rama `main`), y se creó la rama de trabajo `feature/mejoras-cv-y-registro` donde se realizan todas las mejoras de esta etapa.
- Archivos afectados: `.gitignore` (nuevo).
- Verificación: `git log` muestra el commit base; `git branch` muestra ambas ramas.

## [2026-07-06] Corrección de requirements.txt (D2)
- Problema que resuelve: D2 del diagnóstico — el archivo estaba guardado en codificación UTF-16 con saltos de línea CRLF, por lo que `pip install -r requirements.txt` fallaba de inmediato en cualquier sistema.
- Cambio realizado: se reconvirtió el archivo a UTF-8 plano sin BOM, con saltos de línea Unix.
- Archivos afectados: `requirements.txt`.
- Verificación: `file requirements.txt` reporta `ASCII text`; el archivo se pudo instalar con `pip install -r`.

## [2026-07-06] Portabilidad de la apertura de cámara entre sistemas operativos (D1)
- Problema que resuelve: D1 del diagnóstico — `cv.VideoCapture(0, cv.CAP_MSMF)` forzaba el backend de Windows (Media Foundation) y la aplicación no abría la cámara en ningún otro sistema operativo.
- Cambio realizado: se creó `app/camera_utils.py` con la función `open_camera()`, que detecta el sistema operativo (`platform.system()`) y selecciona el backend nativo correspondiente: `CAP_DSHOW` en Windows, `CAP_V4L2` en Linux (Manjaro, CachyOS, y distribuciones similares), `CAP_AVFOUNDATION` en macOS, con reintento automático en `CAP_ANY` si el backend específico no abre el dispositivo. Windows sigue usando su backend nativo (DirectShow), por lo que no se afecta ni se degrada el comportamiento en ese sistema operativo.
- Archivos afectados: `app/camera_utils.py` (nuevo), `app/controllers.py` (rutas `/video_feed` y `/dibujar_articulacion`, que ahora llaman a `open_camera(0)` en vez de instanciar `cv.VideoCapture` directamente).
- Verificación: la app importa y arranca sin errores en Manjaro; pendiente probar la apertura real de cámara con hardware conectado.

## [2026-07-06] Migración de la detección de pose a la Tasks API de MediaPipe
- Problema que resuelve: bloqueo no listado originalmente en el diagnóstico, descubierto durante el trabajo de portabilidad — mediapipe retiró por completo la API legacy `mp.solutions.pose` de sus paquetes recientes (necesarios para instalar en Python 3.14, la versión que trae Manjaro/CachyOS por defecto). Sin este cambio, la detección de pose no podía ejecutarse en ningún sistema operativo con un Python moderno.
- Cambio realizado: se reescribió `app/functions.py` para usar `mp.tasks.vision.PoseLandmarker` (la API vigente y con soporte activo de Google) en modo `RunningMode.VIDEO`, que procesa cuadro a cuadro con timestamp creciente de forma equivalente al `with mp_pose.Pose(...) as pose:` original. Se descargó el modelo oficial `pose_landmarker_lite.task` (mismo modelo BlazePose de 33 puntos). La lógica de cálculo de ángulos (ley de cosenos) y de conteo de repeticiones de `squat` y `pushup` se mantuvo exactamente igual; solo cambió la forma de obtener los landmarks (`landmarks[i].x` en vez de `results.pose_landmarks.landmark[i].x`). El dibujo del esqueleto en `dibujar_articulaciones` (que antes usaba `mp_drawing.draw_landmarks`, también retirado) se reimplementó manualmente con `cv.line`/`cv.circle` usando la misma tabla de conexiones (`POSE_CONNECTIONS`) que exponía la API anterior.
- Archivos afectados: `app/functions.py` (reescrito), `app/models/pose_landmarker_lite.task` (nuevo, no versionado en git por tamaño; se descarga con `app/models/descargar_modelo.sh`), `.gitignore` (excluye `*.task`), `requirements.txt` (`mediapipe>=0.10.30`).
- Verificación: la nueva API se probó de forma aislada con un frame sintético antes de integrarla; los imports de `functions.py` cargan sin error y el servidor Flask arranca correctamente con el módulo importado.

## [2026-07-06] Actualización del stack de Supabase y Flask para Python moderno
- Problema que resuelve: bloqueo descubierto durante la instalación — las versiones exactas fijadas en 2023 (`supabase==1.2.0`, `gotrue==1.2.0`, `postgrest==0.11.0`, `httpx==0.24.1`, `Flask==2.3.0`, `Werkzeug==2.3.0`, etc.) dependen internamente de código que ya no es compatible con Python 3.14 (`httpcore` viejo falla con los objetos `typing.Union` nuevos; `Werkzeug` 2.3.0 usa `ast.Str`, eliminado del módulo `ast`).
- Cambio realizado: se actualizaron a versiones modernas todo el stack de Supabase (`supabase`, `gotrue`, `postgrest`, `storage3`, `supafunc`, `realtime`, `httpx`, `httpcore`) y de Flask (`Flask`, `Flask-Login`, `Flask-WTF`, `Werkzeug`, `WTForms`, `Jinja2`, `MarkupSafe`, `itsdangerous`, `click`, `blinker`). Se verificó primero, antes de tocar nada, que el patrón de desempaquetado usado en 3 lugares del código original (`data, count = supabase.table(...).execute()` seguido de `data[1]`) sigue funcionando de forma idéntica con la librería moderna, porque el objeto de respuesta (`APIResponse`, un modelo pydantic con campos `data` y `count`) es iterable en pares `(nombre_campo, valor)` en el mismo orden — por lo tanto **no fue necesario modificar ninguna línea de lógica de negocio** en `controllers.py` ni `models.py`.
- Archivos afectados: `requirements.txt` (pines relajados a mínimas versiones compatibles con wheels modernos, en vez de versiones exactas de 2023).
- Verificación: se probó explícitamente en una consola Python que `data, count = APIResponse(...)` seguido de `data[1]` produce el mismo resultado que con la librería antigua, antes de aplicar el cambio. Luego se confirmó con `from app import app` (sin errores) y arrancando el servidor (`python app.py`), con `curl` respondiendo `HTTP 200` en `/login` y `HTTP 302` en `/`.

## [2026-07-06] Corrección de posible fallo si la cámara devuelve un frame vacío
- Problema que resuelve: hallazgo menor durante la migración — el bucle original de `squat`, `pushup` y `dibujar_articulaciones` accedía a `frame.shape` inmediatamente después de `cap.read()` sin comprobar si `ret` era `True`, lo que provoca una excepción si la cámara entrega un frame vacío (algo más frecuente justo al abrir el dispositivo, especialmente con el backend V4L2 en Linux).
- Cambio realizado: se agregó `if not ret: continue` antes de acceder a `frame.shape` en las tres funciones.
- Archivos afectados: `app/functions.py`.
- Verificación: revisión de código; pendiente de probar con cámara física conectada.

## [2026-07-07] Investigación previa: Docker vs. passthrough de webcam
- Contexto: antes de dockerizar, se investigó si pasar la cámara física al contenedor (`--device /dev/video0`) era la mejor opción, para no repetir el problema de compatibilidad entre sistemas operativos ya resuelto.
- Hallazgo 1: en Linux, el passthrough de dispositivos (`--device`) a un contenedor es estándar y funciona bien.
- Hallazgo 2: en **Windows, Docker Desktop no soportó passthrough USB hasta la versión 4.35 (fines de 2025)**, y el propio proveedor lo describe como una función "de los primeros días, con muchas salvedades". Dockerizar la captura de cámara server-side habría solucionado la reproducibilidad de dependencias en Linux, pero **reintroducido** el problema de portabilidad a Windows que se acababa de resolver.
- Decisión: en vez de intentar el passthrough, se adoptó el patrón usado por aplicaciones de visión computacional en navegador (confirmado en la documentación oficial de MediaPipe Web y en los tutoriales de referencia de Miguel Grinberg, autor de Flask, sobre streaming de video): la cámara se captura en el **navegador** del cliente con `getUserMedia()` (API estándar, igual en cualquier sistema operativo) y los frames se envían al backend por WebSocket. El contenedor Docker nunca necesita tocar hardware de cámara.
- Fuentes consultadas: blog.golioth.io (USB passthrough en Docker Desktop), github.com/docker/for-win issue #3926, ai.google.dev/edge/mediapipe (Pose Landmarker para Web), blog.miguelgrinberg.com (streaming de video con Flask).

## [2026-07-07] Migración de la captura de cámara del servidor al navegador (arquitectura para Docker)
- Problema que resuelve: preparar el sistema para poder dockerizarse sin heredar el problema de passthrough de cámara en Windows (ver entrada anterior), y de paso dejar de depender de que el proceso de Flask tenga acceso directo a un dispositivo `/dev/video*`.
- Cambio realizado:
  - Se agregó **Flask-SocketIO** para abrir un canal WebSocket (`app/socket_events.py`).
  - `app/functions.py` se refactorizó: las funciones `squat`, `pushup` y `dibujar_articulaciones` (que antes eran generadores con su propio `while True: cap.read()`) se convirtieron en funciones puras que procesan **un frame a la vez**, y se agregó la clase `EjercicioSession`, que mantiene el `PoseLandmarker` y el estado de conteo (`up`/`down`/`count`) de cada cliente conectado.
  - Se agregó `app/static/js/camara.js`: captura el video con `getUserMedia()`, dibuja cada frame en un `<canvas>` oculto, lo codifica a JPEG en base64 y lo envía por WebSocket; recibe de vuelta el frame ya anotado (esqueleto, ángulos, contador) y lo muestra.
  - `app/templates/views/kine/cam.html` se reescribió para usar este flujo, agregando además un selector de ejercicio (sentadilla/flexión/debug) que el kinesiólogo puede elegir antes de iniciar — de paso soluciona el hallazgo N3 del diagnóstico original (el ejercicio evaluado estaba hardcodeado).
  - Se eliminaron las rutas `/video_feed` y `/dibujar_articulacion` (`app/controllers.py`), que abrían la cámara del lado del servidor con `cv.VideoCapture`; y por consiguiente `app/camera_utils.py` (creado en una entrada anterior de este registro para portar esa apertura de cámara entre sistemas operativos) quedó sin uso y se eliminó — superado por esta arquitectura, que no necesita abrir cámara en el servidor bajo ningún sistema operativo.
  - Se vendorizó localmente el cliente de Socket.IO (`app/static/js/socket.io.min.js`) en vez de depender de un CDN, para que la app siga funcionando sin conexión a internet durante una sesión con un paciente.
- Archivos afectados: `app/__init__.py`, `app/socket_events.py` (nuevo), `app/functions.py` (reescrito), `app/controllers.py`, `app/templates/views/kine/cam.html`, `app/static/js/camara.js` (nuevo), `app/static/js/socket.io.min.js` (nuevo), `app.py` (usa `socketio.run()` en vez de `app.run()`), `requirements.txt` (agrega `Flask-SocketIO`); se eliminó `app/camera_utils.py`.
- Verificación: se probó el pipeline de principio a fin dentro del contenedor Docker (ver siguiente entrada) con un cliente WebSocket real (`python-socketio`), confirmando que el servidor rechaza correctamente una sesión sin autenticar (`error_sesion: "No autenticado"`) y que `EjercicioSession.procesar()` corre la inferencia de MediaPipe sobre un frame sintético sin errores. Pendiente: prueba con navegador real + webcam física + usuario autenticado.

## [2026-07-07] Restaurados el video tutorial y el botón toggle que se habían quitado de cam.html
- Contexto: al reescribir `cam.html` para el nuevo flujo de cámara (entrada anterior), se eliminaron sin necesidad el video tutorial embebido, el botón que alternaba entre tutorial y cámara en vivo, y el título fijo del ejercicio. Como este es un proyecto heredado con un cliente real (SENAMA), esos elementos correspondían a requisitos originales del informe de alcance ("Instrucciones Detalladas... videos demostrativos para una comprensión visual completa", sección 4 del informe final) y no debían quitarse solo por conveniencia de la reescritura.
- Cambio realizado: se restauraron ambos elementos en `cam.html`, adaptados a la arquitectura nueva:
  - El botón toggle ("Ver retroalimentación en vivo" / "Ver video tutorial") vuelve a alternar entre la sección de video tutorial y la de cámara en vivo, igual que en el original.
  - El video tutorial ya no apunta a la URL del Supabase Storage de 2023 (que dejó de existir junto con el resto del proyecto original — ver entrada de este registro sobre la base de datos), sino a los archivos de video que ya estaban incluidos en el repositorio sin usarse (`app/static/videos/squat2.mp4`, `push1.mp4`, `abs3.mp4`) y coinciden con los nombres que el código original ya esperaba.
  - El video tutorial ahora cambia según el ejercicio elegido en el selector (agregado en la reescritura anterior), en vez de mostrar siempre un único video fijo sin relación con el ejercicio real (el original mostraba el video de abdominales `abs3.mp4` con el título fijo "Push ups:" — una inconsistencia que ya traía el proyecto original).
- Archivos afectados: `app/templates/views/kine/cam.html`.
- Verificación: se autenticó una sesión real contra el servidor (`kine`/`kine123`) y se pidió `/video_template`: la respuesta HTML contiene el selector, el botón toggle y las tres referencias de video; los tres archivos de video responden `HTTP 200` en `/static/videos/`.

## [2026-07-07] Dockerización de la aplicación
- Problema que resuelve: evitar que la resolución de dependencias (Python 3.14, mediapipe, Supabase, Flask — ver entradas anteriores) tenga que resolverse de nuevo en cada máquina nueva (Manjaro, CachyOS, Windows, etc.).
- Cambio realizado: se creó `Dockerfile` (basado en `python:3.12-slim`, con `libgl1`, `libglib2.0-0`, `libgles2` y `libegl1` como dependencias nativas de OpenCV/MediaPipe) y `docker-compose.yml`. Se fija Python 3.12 dentro de la imagen — de haber dockerizado desde el principio, se habría evitado por completo la incompatibilidad con Python 3.14 documentada en las entradas anteriores de este registro, ya que el contenedor no depende de qué Python tenga instalado el sistema anfitrión. El modelo de MediaPipe (`pose_landmarker_lite.task`) se descarga durante el build de la imagen (`app/models/descargar_modelo.sh`), no se versiona en git. Gracias a la migración de la cámara al navegador (entrada anterior), el contenedor no necesita `--device` ni modo `privileged`: solo expone el puerto 5000.
- Archivos afectados: `Dockerfile` (nuevo), `docker-compose.yml` (nuevo), `.dockerignore` (nuevo).
- Verificación: `docker build` completa sin errores; el contenedor responde `HTTP 200` en `/login`; el endpoint de Socket.IO responde correctamente al *handshake* (`GET /socket.io/?EIO=4&transport=polling`); `EjercicioSession.procesar()` se probó exitosamente `docker exec`-ando dentro del contenedor ya corriendo. Primera build falló por faltar `libGLESv2.so.2` (dependencia nativa de MediaPipe no documentada en los tutoriales genéricos de OpenCV+Docker consultados); se agregó `libgles2`/`libegl1` y quedó resuelto.

## [2026-07-07] El proyecto de Supabase original (2023) dejó de existir
- Hallazgo: al verificar si la base de datos original seguía activa, `iwzzyjvqvbgmkaybieeh.supabase.co` **no resuelve en DNS** (`getent hosts` no encuentra el host), mientras que `supabase.com` sí responde — confirma que es el proyecto específico el que fue eliminado o pausado por inactividad, no un problema de red local. Esto significa que, aunque el resto de la aplicación funcione, el login y todo el CRUD fallarían por no haber backend de base de datos al otro lado.
- Decisión: en vez de crear un proyecto nuevo en Supabase Cloud (mismo riesgo de pausa/eliminación futura por inactividad, y depende de una cuenta), se optó por correr **Supabase localmente con Docker** (`supabase start`, CLI oficial de Supabase), coherente con la arquitectura ya dockerizada del backend y sin depender de ningún servicio externo para desarrollar o presentar el proyecto.

## [2026-07-07] Recreación de la base de datos con Supabase local (Docker)
- Problema que resuelve: reemplazar la base de datos de 2023 que dejó de existir, sin reintroducir el riesgo de depender de un proyecto en la nube que puede pausarse.
- Cambio realizado:
  - Se instaló la CLI oficial de Supabase (`supabase` v2.109.0) y se inicializó el proyecto (`supabase init`), generando `supabase/config.toml`.
  - Se reconstruyó el esquema de tablas (`supabase/migrations/20260707000000_init_schema.sql`) a partir de los campos que ya usaban `app/models.py` y `app/controllers.py`: `Usuarios`, `Pacientes`, `Limitaciones`, `Ejercicios`, `Sesiones`, `Rutinas`, `Registros` (esta última no tenía rutas que la usaran — hallazgo N2 del diagnóstico original — pero se crea la tabla para cuando se implemente el seguimiento de progreso).
  - RLS deshabilitado y permisos abiertos al rol `anon` (`grant ... to anon`), para reproducir el mismo comportamiento del proyecto original (usaba la anon key directamente sin autenticación a nivel de Postgres). Deshabilitar RLS por sí solo no bastó: Postgres seguía negando el acceso hasta agregar los `GRANT` explícitos — quedó documentado en el propio SQL para quien continúe el proyecto.
  - Se agregaron datos de prueba (`supabase/seed.sql`): un usuario Administrador, un Kinesiólogo, dos ejercicios y un paciente, para poder loguearse y probar el CRUD sin partir de una base vacía.
  - Se sacaron del código las credenciales hardcodeadas (D4 y D8 del diagnóstico): `app/__init__.py` ahora lee `FLASK_SECRET_KEY`, `SUPABASE_URL` y `SUPABASE_KEY` desde variables de entorno (`python-dotenv` + archivo `.env`, no versionado; `.env.example` sí se versiona como plantilla).
  - `docker-compose.yml` se actualizó para que el contenedor de la app alcance el Supabase local (que corre en el host, fuera del compose) vía `host.docker.internal`, con `extra_hosts: host-gateway` para que funcione igual en Linux (donde ese hostname no existe por defecto) que en Docker Desktop de Windows/Mac (donde sí).
- Archivos afectados: `supabase/config.toml`, `supabase/migrations/20260707000000_init_schema.sql` (nuevos), `supabase/seed.sql` (nuevo), `app/__init__.py`, `docker-compose.yml`, `.env.example` (nuevo), `requirements.txt` (agrega `python-dotenv`).
- Verificación: `supabase start` levanta Postgres + API REST + Auth en contenedores Docker sin errores; `curl` contra `http://127.0.0.1:54321/rest/v1/Usuarios` devuelve los usuarios sembrados; login real (`POST /login` con `nombreUsuario=kine&password=kine123`, extrayendo el token CSRF de la página) responde `HTTP 302` a `/kinesiologo_main`; una sesión autenticada puede listar pacientes reales (`GET /listar_pacientes/2` devuelve "Paciente de Prueba"). Se repitió la misma prueba de login **corriendo la app dentro de `docker compose up`** (no solo con el venv local) contra el Supabase local, confirmando que el contenedor alcanza la base de datos vía `host.docker.internal` — también con `HTTP 302` exitoso.

## [2026-07-09] Suavizado temporal de landmarks con filtro OneEuro (L1)
- Problema que resuelve: L1 del diagnóstico — los landmarks de MediaPipe fluctúan frame a frame (jitter) incluso con la persona quieta, porque cada frame se procesa de forma independiente. Ese ruido se propaga a los ángulos (ley de cosenos) y de ahí a los umbrales duros del contador de repeticiones, produciendo falsos positivos/negativos. Este es el primer aporte de visión computacional del ramo sobre el proyecto heredado (no un fix de infraestructura).
- Cambio realizado: se implementó el filtro **OneEuro** (Casiez, Roussel & Vogel, CHI 2012), un pasa-bajos exponencial con cutoff adaptativo a la velocidad de la señal: suaviza fuerte cuando el punto está casi quieto (elimina jitter) y suaviza poco cuando se mueve rápido (evita lag perceptible). Se implementó `OneEuroFilter` (filtra una señal escalar 1D) y `LandmarkSmoother` (banco de 33×2 filtros, uno por coordenada x/y de cada landmark BlazePose), con reinicio automático del estado del filtro si hay un hueco de tracking mayor a 500 ms (persona sale de cuadro y vuelve, o se atrasa la red) para no arrastrar un "barrido" fantasma desde la última posición conocida. `EjercicioSession` aplica el suavizado sobre los landmarks crudos **antes** de pasarlos a `_procesar_squat`/`_procesar_pushup`/`_procesar_dibujar_articulaciones`, que no fueron modificados: heredan el suavizado sin cambios en su lógica de ángulos ni de conteo. Se agregó además un toggle (`set_filtro()`) para activar/desactivar el filtro en caliente, pensado para hacer un estudio de ablación (comparar el conteo con/sin filtro) en el informe.
- Archivos afectados: `app/vision_filters.py` (nuevo), `app/functions.py` (`EjercicioSession` ahora instancia y aplica `LandmarkSmoother`).
- Verificación: revisión de código y de la fórmula contra el paper original; pendiente cuantificar la mejora con un estudio de ablación (grabar una sesión con y sin filtro sobre el mismo video y comparar varianza de los ángulos calculados y conteo de repeticiones).

## [2026-07-09] Exposición de asimetría izquierda/derecha (L3)
- Problema que resuelve: L3 del diagnóstico — `_procesar_squat` y `_procesar_pushup` ya calculaban el ángulo de cada lado del cuerpo por separado (cadera izquierda/derecha en sentadilla, codo izquierdo/derecho en flexión), pero solo usaban el promedio (`angleHip`, `angleElbow`) para dibujar y contar repeticiones, descartando la información de asimetría — clínicamente relevante en rehabilitación de adultos mayores (puede indicar compensación de un lado más fuerte, dolor o lesión no diagnosticada en el otro).
- Cambio realizado: se agregó una constante `ASIMETRIA_UMBRAL_GRADOS = 15.0` (umbral heurístico de este proyecto, no tomado de una guía clínica específica) en `app/functions.py`. `_procesar_squat` y `_procesar_pushup` ahora calculan la diferencia absoluta entre el ángulo izquierdo y derecho ya existentes y la exponen en el `info` dict que vuelve por WebSocket (`angulo_cadera_izq`/`angulo_cadera_der`/`asimetria_cadera`/`alerta_asimetria` en sentadilla; `angulo_codo_izq`/`angulo_codo_der`/`asimetria_codo`/`alerta_asimetria` en flexión). Cuando la asimetría supera el umbral, se dibuja además un texto de alerta sobre el frame. La lógica heredada de conteo de repeticiones (máquina de estados `up`/`down`/`count` sobre el ángulo promedio) **no se modificó**: sigue funcionando exactamente igual que antes, igual que se hizo con L1 sobre `EjercicioSession`.
- Archivos afectados: `app/functions.py` (`_procesar_squat`, `_procesar_pushup`).
- Verificación: `ast.parse` confirma que el archivo compila; `from app import app` importa sin errores. Pendiente (se deja para el final del proyecto, junto con el resto de las pruebas end-to-end): probar con landmarks reales que la asimetría calculada y la alerta visual se vean correctamente durante un ejercicio real, y decidir si el umbral de 15° es adecuado con datos reales.

## [2026-07-09] Calidad de repetición: rango de movimiento y velocidad angular (L2)
- Problema que resuelve: L2 del diagnóstico — el contador original mide únicamente CANTIDAD de repeticiones (máquina de estados `up`/`down`/`count` sobre un ángulo promedio), sin evaluar CALIDAD: un adulto mayor puede hacer una repetición incompleta (rango de movimiento insuficiente) o un movimiento demasiado brusco, y el sistema los cuenta exactamente igual que una repetición completa y controlada.
- Cambio realizado: se agregaron a `app/functions.py` dos funciones auxiliares independientes del ejercicio, `_actualizar_calidad()` (calcula velocidad angular entre frames y mantiene el mínimo/máximo del ángulo principal desde la última repetición contada) y `_finalizar_repeticion_calidad()` (cierra la ventana de rango de movimiento justo cuando el contador incrementa, y arranca una ventana nueva). Se llaman desde `_procesar_squat` (sobre `angleHip`) y `_procesar_pushup` (sobre `angleElbow`), en el mismo punto donde ya se calculaba el ángulo promedio, sin modificar la máquina de estados heredada de conteo. Se agregaron tres constantes heurísticas (`RANGO_MINIMO_CADERA_GRADOS=30`, `RANGO_MINIMO_CODO_GRADOS=40`, `VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG=300`), documentadas explícitamente como valores de partida propios de este proyecto y no de una guía clínica — deben revisarse con datos reales antes de darlas por definitivas. El `info` dict que vuelve por WebSocket ahora incluye `velocidad_angular`, `movimiento_brusco`, `rango_movimiento` y `repeticion_incompleta` (de la última repetición contada) en ambos ejercicios; en el frame se dibuja un aviso "Movimiento brusco" cuando corresponde. Para poder calcular la velocidad, `EjercicioSession.procesar()` ahora pasa `timestamp_ms` a los procesadores de ejercicio (antes solo lo usaba `_detectar`); se agregó el parámetro también a `_procesar_dibujar_articulaciones` para mantener la misma interfaz en `_PROCESADORES`, aunque esa función no lo usa.
- Archivos afectados: `app/functions.py` (`_actualizar_calidad`, `_finalizar_repeticion_calidad` nuevas; `_procesar_squat`, `_procesar_pushup`, `_procesar_dibujar_articulaciones`, `EjercicioSession.procesar` modificadas).
- Verificación: `ast.parse` confirma que el archivo compila; `from app import app` importa sin errores. Pendiente (agrupado con el resto de las pruebas end-to-end para el final del proyecto): probar con landmarks reales que el rango de movimiento y la velocidad angular se calculen correctamente durante un ejercicio real, y decidir si los tres umbrales heurísticos son adecuados con datos reales.

## [2026-07-09] Máquina de estados de sesión: validación de postura inicial y robustez de detección (L6 + L5)
- Problema que resuelve: L6 y L5 del diagnóstico, que a diferencia de L1/L2/L3 (aditivos) son de CONTROL del conteo y están acoplados entre sí, por lo que se resolvieron con una sola pieza. L6: el conteo empezaba en cualquier postura, sin verificar que el paciente estuviera en la posición inicial correcta (podía arrancar contando repeticiones inválidas). L5: no había manejo explícito de "sin persona" (solo se devolvía `detectado: False`, sin feedback al usuario) ni de "múltiples personas" (con `num_poses=1`, MediaPipe elegía una pose sin criterio; problemático si el kinesiólogo entra a cuadro a asistir al paciente); además el estado up/down y las ventanas de calidad de L2 no se reiniciaban si la persona salía y volvía, quedando inconsistentes.
- Cambio realizado: se agregó a `EjercicioSession` (`app/functions.py`) una **máquina de estados de sesión** que gobierna el ciclo de vida de un seguimiento válido, con cuatro estados: `SIN_PERSONA` → `VALIDANDO_POSTURA` → `CONTANDO` → `PERSONA_PERDIDA` (y de vuelta a validación al reaparecer). El conteo solo corre en `CONTANDO`. Los procesadores `_procesar_squat`/`_procesar_pushup` recibieron un parámetro `contar: bool` que envuelve **únicamente** el bloque de máquina de estados up/down + incremento en un `if contar:`; el cálculo de ángulos, el dibujo del esqueleto y las métricas de calidad (L1/L2/L3) no se gatean y siguen dando feedback siempre. Detalle por punto del diagnóstico:
  - **L6 (validación de postura, decisiones):** la postura inicial se considera válida cuando el ángulo principal (cadera en sentadilla, codo en flexión) supera un mínimo de "postura de partida" (`POSTURA_INICIAL_SQUAT_MIN_GRADOS`/`POSTURA_INICIAL_PUSHUP_MIN_GRADOS = 150°`, heurísticos, a revisar con datos reales) **y** los landmarks clave del ejercicio son visibles (`visibility >= VISIBILIDAD_MINIMA = 0.5`, cubre oclusión). Debe sostenerse `POSTURA_FRAMES_ESTABLES = 8` frames (~0.3 s) seguidos antes de armar el conteo, para no armar en una postura pasajera.
  - **L5 (detección robusta, decisiones):** se subió `num_poses` de 1 a 2 en el PoseLandmarker; `_detectar_personas()` devuelve la lista de personas y `_seleccionar_persona()` elige de forma determinista a la más cercana a la cámara (bounding box de mayor área = el paciente), mostrando un aviso en pantalla cuando hay más de una persona ("se evalúa a la más cercana"). El conteo continúa sobre el target seleccionado (decisión acordada: no interrumpir la sesión si el kinesiólogo entra a corregir). Al perder el seguimiento se pasa a `PERSONA_PERDIDA` con un margen de gracia (`PERSONA_PERDIDA_FRAMES_GRACIA = 15` frames, ~0.5 s) antes de dar la sesión por caída; al reaparecer la persona se **re-valida la postura** antes de seguir contando, se descarta la repetición a medias y se preservan el contador acumulado. Un nuevo `_reset_transiente()` reinicia limpio el estado up/down, las ventanas de calidad de L2 y el filtro OneEuro de L1 en cada corte/re-validación (corrige de paso la inconsistencia de estado que quedaba tras un hueco de tracking).
  - El `info` dict que vuelve por WebSocket ahora incluye `estado_sesion`, `multiples_personas` y `mensaje` (texto para la UI: "Colócate en la posición inicial", "No se detecta a nadie en cuadro", etc.), dándole por fin feedback al kinesiólogo sobre por qué el sistema cuenta o no. El modo de depuración (`dibujar_articulaciones`) no pasa por la máquina de estados (no cuenta repeticiones).
- Archivos afectados: `app/functions.py` (`EjercicioSession` reescrita con la máquina de estados y métodos `_reset_transiente`, `_postura_valida`, `_on_sin_persona`, `_avanzar_estado_sesion`, `_dibujar_estado`; `_crear_landmarker` con `num_poses=2`; `_detectar` reemplazada por `_detectar_personas` + nuevas `_area_bounding_box`, `_seleccionar_persona`; `_procesar_squat`/`_procesar_pushup`/`_procesar_dibujar_articulaciones` con parámetro `contar`; constantes y config de L5/L6).
- Verificación: `ast.parse` y `from app import app` sin errores. Se probó la máquina de estados de forma **determinista** con landmarks sintéticos (sin depender de MediaPipe): transiciones SIN_PERSONA→VALIDANDO→CONTANDO con postura estable; que la oclusión (visibilidad baja) impide armar; que al perder la persona se conserva el contador y tras la gracia se cae a SIN_PERSONA; y que `_seleccionar_persona` elige el bounding box mayor. También se verificó el flujo `procesar()` con frame sin persona para squat y modo depuración. Pendiente (agrupado para el final del proyecto): probar con una persona real que la validación de postura, la selección del target y las alertas se comporten bien en vivo, y ajustar los umbrales heurísticos (150°, 8 frames, 0.5 de visibilidad, 15 frames de gracia) con datos reales.

## [2026-07-09] Estudio de ablación del filtro OneEuro — verificación cuantitativa de L1
- Problema que resuelve: hasta ahora L1 (filtro OneEuro) estaba verificado solo por revisión de código y de la fórmula; faltaba cuantificar la mejora con datos, como pide un ramo de visión computacional.
- Cambio realizado: se agregó `scripts/ablacion_filtro.py`, un harness offline que reprocesa un video fijo por `EjercicioSession` dos veces (filtro OFF vs ON) de forma **determinista y repetible** — usa timestamps derivados del propio video (frame/fps) en vez del reloj de pared, para lo cual `EjercicioSession.procesar()` acepta ahora un parámetro opcional `timestamp_ms` (el streaming en vivo sigue usando el reloj de pared, sin cambios). Para aislar el efecto de L1, el harness fuerza el estado CONTANDO (saltea el gating de postura/persona de L5+L6, ortogonal al experimento). Mide el jitter del ángulo principal (desviación de la diferencia frame a frame) y el conteo de repeticiones. Resultados completos y CSV por frame en `docs/ablacion/` (`resultados.md`, `*_sin_filtro.csv`, `*_con_filtro.csv`).
- Archivos afectados: `scripts/ablacion_filtro.py` (nuevo), `docs/ablacion/resultados.md` + CSVs (nuevos), `app/functions.py` (`procesar()` acepta `timestamp_ms` opcional).
- Verificación / resultados: sobre `squat2.mp4` (395 frames) el jitter del ángulo baja 19-33 % con el filtro y el conteo se mantiene (8 = 8, no introduce artefactos); sobre `push1.mp4` (1016 frames) el jitter baja 38-50 % y el conteo pasa de 14 (sin filtro, con falsos positivos por ruido cruzando los umbrales) a 4 (con filtro). La reducción de jitter es un resultado sólido y cuantificado.

## [2026-07-09] Verificación de ground truth del conteo (cierre de la ablación de L1)
- Problema que resuelve: confirmar que la caída de conteo 14→4 con el filtro en `push1.mp4` se debe a eliminar falsos positivos y no a sobre-suavizar y perder repeticiones reales.
- Cambio realizado: se agregó `scripts/verificar_conteo.py`, que sobre los CSV ya generados (a) hace un conteo robusto independiente sobre la señal suavizada con barrido de umbrales, (b) extrae los frames de los fondos de flexión detectados en un montaje para verificación visual, y (c) grafica el ángulo crudo vs filtrado en el tiempo.
- Archivos afectados: `scripts/verificar_conteo.py` (nuevo); `docs/ablacion/push1_fondos.png`, `docs/ablacion/push1_crudo_vs_filtrado.png` (nuevos); `docs/ablacion/resultados.md` (actualizado con el ground truth cerrado).
- Verificación / resultados: el conteo robusto sobre la señal **filtrada** es estable (5 en down_th 80-90), contra 14-16 e inestable sobre la **cruda** → el filtro estabiliza el conteo. La inspección visual del montaje muestra que de los 5 fondos detectados, 4 son flexiones reales (#240, #614, #874, #933) y el 5º (#101) es la fase de preparación (persona arrodillada), que en la app real **L6 excluiría** (aquí se contó solo porque el harness fuerza CONTANDO para aislar L1). **Conclusión: el número real es 4 flexiones; el filtro OneEuro recupera el conteo correcto eliminando ~10-12 falsos positivos por jitter.** L1 queda verificado cuantitativamente de punta a punta. Se hizo la misma verificación sobre `squat2.mp4` (caso control): conteo 8 estable en todos los umbrales, crudo y filtrado por igual, con 8 sentadillas reales confirmadas en el montaje — el filtro no introduce artefactos en un caso ya limpio. Los dos videos se complementan: el filtro corrige lo ruidoso (flexión) sin dañar lo limpio (sentadilla).

## [2026-07-10] Corrección de la validación de postura (L6): visibilidad por pares para vista de perfil
- Problema que resuelve: bug de L6 detectado al calibrar el Aporte A con datos reales. La validación de postura exigía que **todos** los landmarks clave (ambos lados del cuerpo) superaran el umbral de visibilidad. Pero los ejercicios se filman de **perfil** (para medir los ángulos sagitales), y en esa vista el lado más lejano del cuerpo queda ocluido: sobre `squat2.mp4`, la rodilla izquierda (lm26) es visible en solo el 1 % de los frames y el tobillo izquierdo (lm28) en el 32 %. Consecuencia: la sesión **nunca armaba** para la sentadilla (0 frames en estado CONTANDO), es decir, en la app real la sentadilla no habría contado nunca.
- Cambio realizado: `_LANDMARKS_REQUERIDOS` pasó de una lista plana de índices a una lista de **pares izquierda/derecha**; el nuevo helper `_pares_visibles()` exige que al menos UN lado de cada par sea visible (hombro izq o der, cadera izq o der, etc.), apropiado para vista de perfil. Se aplica en `_postura_valida` (L6) y en los chequeos de forma del Aporte A.
- Archivos afectados: `app/functions.py` (`_LANDMARKS_REQUERIDOS`, `_pares_visibles` nuevo en reemplazo de `_landmarks_visibles`, `_postura_valida`).
- Verificación: tras el cambio, sobre `squat2.mp4` la sesión arma en el frame 8 y cuenta con 387 frames armados (antes 0); sobre `push1.mp4`, 874 frames armados (arma en el frame 142, después de la fase de preparación). Test unitario del helper con un solo lado visible.

## [2026-07-10] Detección de errores de forma / seguridad (Aporte A de CV)
- Problema que resuelve: nuevo aporte de visión computacional más allá de L1-L6: detectar ejecuciones potencialmente riesgosas para el adulto mayor y avisar, no solo contar (L1) y medir calidad (L2/L3). Elegido junto con equilibrio/sway como los dos aportes nuevos.
- Cambio realizado: se agregó a `app/functions.py` una capa de detección de errores de forma con diseño de piezas puras y testeables (mismo criterio que la máquina de estados L5/L6): cada error es una función pura `(landmarks, width, height) -> {nombre, valor, alerta, mensaje}` o `None` si no es confiable (baja visibilidad); un registro `_ERRORES_FORMA` por ejercicio; un evaluador `_evaluar_errores_forma`. La integración es a nivel `EjercicioSession` (no se tocan los procesadores): se evalúa **solo cuando la sesión está armada** (`contar`), porque la calidad de forma es sobre la ejecución del ejercicio y durante la preparación la métrica no tiene sentido (verificado al calibrar). Se dibujan las alertas activas y se agregan `errores_forma` y `alerta_forma` al `info` dict. Reglas de esta primera tanda (robustas en vista lateral): **squat → inclinación de tronco** (línea hombros-caderas vs vertical) y **pushup → alineación del cuerpo** (desviación del ángulo hombro-cadera-tobillo respecto a 180°, cadera hundida/elevada). Valgo de rodilla (vista frontal) y rodilla-sobre-punta (sagital estricta) se dejan como extensión futura por depender del plano de cámara. Los ángulos se calculan en píxeles (no en coords normalizadas) para no distorsionar por el aspect ratio, con clamp de acos y guarda contra vectores nulos.
- Umbrales calibrados con datos: se midió la distribución de cada métrica sobre los videos de reps correctas (solo frames armados) y se puso el umbral por encima del máximo observado en ejecución correcta: inclinación de tronco máx correcta 35.9° -> umbral **50°**; desviación de alineación máx correcta 34.6° (p95 18.3°) -> umbral **40°** (el valor inicial tentativo de 25° habría dado falsas alarmas, quedó descartado por la calibración). Heurísticos de un solo sujeto, a re-validar con más datos.
- Archivos afectados: `app/functions.py` (constantes de umbral, helpers `_punto_medio_px`, `_pares_visibles`, chequeos `_error_inclinacion_tronco` / `_error_alineacion_cuerpo`, registro `_ERRORES_FORMA`, evaluador `_evaluar_errores_forma`; `EjercicioSession._dibujar_errores_forma` y la integración en `procesar`; import de `atan2`).
- Verificación: tests unitarios de cada chequeo con landmarks sintéticos de geometría conocida (tronco vertical 0°, inclinado 45°, colapso 64.7°>umbral; cuerpo recto 0°, cadera hundida 61.9°>umbral; gate de visibilidad por pares). Sobre los videos de reps correctas: **cero frames con falsa alerta de forma** (squat 387 armados, push1 874 armados), es decir el sistema no marca como error una ejecución correcta. Pendiente (agrupado con las pruebas del final): probar con reps deliberadamente mal ejecutadas (video con defectos) que las alertas disparan cuando deben, y re-validar los umbrales con varios sujetos.

## [2026-07-10] Cierre de alcance de esta etapa: trabajo futuro documentado (validación con reps defectuosas + Aporte B equilibrio)
- Decisión: se cierra esta etapa de visión computacional con L1-L6 (implementados y verificados) + Aporte A (detección de errores de forma, implementado y calibrado con los videos existentes del repo). Se evaluó continuar con el Aporte B (equilibrio/riesgo de caída, sway) y con la validación de L2/L3 contra repeticiones defectuosas, y ambos quedan como trabajo futuro en vez de implementarse ahora.
- Justificación (validación L2/L3): requiere grabar un video nuevo con repeticiones deliberadamente mal ejecutadas; se decidió agrupar toda grabación nueva para el próximo curso en vez de esta entrega.
- Justificación (Aporte B, más profunda — por qué no se implementa ni se define un umbral de riesgo): (1) el sway se mide sobre una serie temporal, un dataset de imágenes estáticas no serviría, y no existe ningún video de prueba de equilibrio en el repo para siquiera un caso de verificación (n=1), a diferencia de L1-L3 que sí tenían videos reales disponibles; (2) los datasets públicos de riesgo de caída (SisFall, UP-FALL, etc.) fueron capturados con su propia cámara y pipeline de detección — sus umbrales publicados no son transferibles a esta implementación sin reprocesar su video crudo con este mismo pipeline, y la mayoría no distribuye el video crudo por privacidad de los pacientes; (3) un umbral de "riesgo de caída" con n=1 o pocas personas sanas no tiene validez clínica — requiere una muestra con variabilidad real y, idealmente, contraste contra un gold standard (plataforma de fuerza); publicar un número inventado sería irresponsable en un tema de seguridad de adultos mayores.
- La arquitectura del Aporte B quedó diseñada (no implementada) para no partir de cero en el próximo curso: clase dedicada `PruebaEquilibrioSession` (ciclo de vida propio, distinto de `EjercicioSession` por ser una tarea estática de duración fija, no un conteo de repeticiones), centro de masa aproximado como punto medio de caderas, normalización de métricas por ancho de hombros, métricas análogas a posturografía clínica (longitud de trayectoria, dispersión RMS, área de elipse de balanceo, velocidad media), sin clasificación de riesgo.
- Archivos afectados: `docs/trabajo_futuro.md` (nuevo, detalle completo de ambos puntos pendientes y su justificación).

## [2026-07-10] Revisión de frontend: fuga de temporizador en reconexión y texto de estado inconsistente
- Problema que resuelve: revisión pedida por Juan del frontend de la vista de cámara (`cam.html`/`camara.js`) por errores y fluidez. Dos problemas reales encontrados:
  1. **Fuga de `setInterval` en reconexiones.** Socket.IO reconecta automáticamente ante un corte de red breve (típico en wifi doméstico o de una consulta), lo que vuelve a disparar el evento `connect` → el cliente reemite `iniciar_sesion` → el servidor responde `sesion_lista` de nuevo → el handler de `sesion_lista` creaba un `setInterval` **nuevo sin limpiar el anterior**. Cada corte de conexión dejaba un temporizador extra enviando frames en paralelo (a 10 fps cada uno), degradando progresivamente la fluidez con cada reconexión — el problema opuesto a lo que se pidió revisar.
  2. **Texto de estado desactualizado.** El backend ya arma un `mensaje` legible según el estado de la máquina de sesión (L5/L6: "Colócate en la posición inicial...", "No se detecta a nadie...", "Más de una persona...") y lo dibuja sobre el frame de video, pero el texto de estado debajo del video (`estadoTexto`) lo ignoraba por completo y siempre mostraba "Persona detectada" genérico mientras hubiera alguien en cuadro — contradiciendo lo que el propio video mostraba quemado en la imagen.
- Cambio realizado: en `app/static/js/camara.js`, el handler de `sesion_lista` ahora limpia el intervalo anterior (`if (intervaloEnvio) clearInterval(intervaloEnvio)`) antes de crear uno nuevo; el handler de `disconnect` también lo limpia. El handler de `frame_procesado` ahora usa `data.mensaje` (con un texto por defecto de respaldo) en vez del texto fijo "Persona detectada" / "No se detecta a la persona en cámara", así el texto de estado coincide siempre con lo que la máquina de sesión (L5/L6) está comunicando. Se agregó además un handler de `reconnect_attempt` para mostrar "Conexión perdida, reconectando..." en vez de dejar la última imagen congelada sin explicación.
- Archivos afectados: `app/static/js/camara.js`.
- Verificación: `node --check` confirma sintaxis válida. Se simuló el flujo real por WebSocket (login autenticado como `kine`, `iniciar_sesion`, `frame`, y una **reconexión simulada** reemitiendo `iniciar_sesion` sobre el mismo socket, como haría el navegador al reconectar) contra el servidor corriendo: el backend responde `mensaje`/`estado_sesion` consistentemente en cada frame y no se rompe nada con la doble inicialización de sesión.
- Revisión adicional del resto del frontend (`cam.html`, plantillas restantes, `socket.io.min.js`): sin errores de sintaxis (`node --check` en todo el JS), sin referencias colgantes a las rutas `/video_feed`/`/dibujar_articulacion` eliminadas en una etapa anterior, sin URLs rotas al Supabase Storage de 2023, versión del cliente Socket.IO (4.7.5) compatible con el servidor (`python-socketio` 5.16.3 / `python-engineio` 4.13.3), y el link de navegación a `/video_template` intacto.

## [2026-07-10] Mejora visual: texto del video movido a HTML/CSS, pantalla más grande, panel de alertas
- Problema que resuelve: pedido de Juan de mejorar la fluidez/estética del frontend para adultos mayores. Diagnóstico: (1) todo el texto sobre el video (contador, ángulos, mensajes de estado, alertas de asimetría/calidad/forma) se dibujaba con `cv.putText` de OpenCV — fuente bitmap sin antialiasing, además "cocinada" dentro de la compresión JPEG — se ve mal a cualquier tamaño y peor al agrandar; (2) el video ocupaba poco espacio en pantalla.
- Decisión de alcance (conversada con Juan): se evaluaron dos opciones — mover TODO el dibujo al navegador (esqueleto, flechas, halos, semáforo de codo, reimplementados en Canvas) vs. un híbrido que solo saca el TEXTO del servidor y deja el dibujo heredado (líneas, círculos, flechas, halos, semáforo) intacto en el servidor. Se descartó la opción completa por el riesgo/esfuerzo de reimplementar en JS decoraciones del código heredado (mayor probabilidad de bugs visuales para un beneficio mayormente cosmético) y se optó por el híbrido, de bajo riesgo.
- Cambio realizado:
  - `app/functions.py`: se eliminaron todas las llamadas a `cv.putText`/`cv.rectangle` en `_procesar_squat`, `_procesar_pushup` y `_procesar_dibujar_articulaciones` (contador, ángulo principal, ángulos de rodilla/codo por lado, alertas de asimetría y movimiento brusco) — toda esa información ya viajaba o se agregó al `info` dict que vuelve por WebSocket. Se eliminaron los métodos `_dibujar_estado` y `_dibujar_errores_forma` de `EjercicioSession` (código propio de esta etapa, no heredado) y sus llamadas en `procesar()`, ya que solo dibujaban texto (mensaje de estado, aviso de múltiples personas, alertas de forma) que también viaja en el `info` dict. El dibujo heredado que no es texto (círculos de articulaciones, líneas del esqueleto, flechas de dirección de repetición, halos/elipses de color, semáforo de círculos del codo) **no se tocó**.
  - `app/static/js/camara.js`: nueva función `actualizarAlertas(data)` que arma un panel de badges de Bootstrap (asimetría, movimiento brusco, repetición incompleta, errores de forma del Aporte A, aviso de múltiples personas) a partir de los campos ya presentes en `frame_procesado`; se llama en cada frame recibido y se limpia al detener la sesión.
  - `app/templates/views/kine/cam.html`: columna del video ampliada (`col-md-8`/`col-md-4` → `col-lg-9`/`col-lg-3`), tamaño máximo de la imagen subido a 960px, tamaños de fuente y botones aumentados para legibilidad (`fs-3`/`fs-4`, `btn-lg`), nuevo contenedor `#alertasContenedor` para el panel de badges.
  - Se decidió explícitamente **no** subir la resolución de captura de cámara (sigue en 640x480): agrandar con CSS implica una imagen algo menos nítida al estirarse, pero se prefirió ese compromiso a subir el consumo de red/CPU, dado el requisito de que la app corra en equipos modestos.
- Archivos afectados: `app/functions.py`, `app/static/js/camara.js`, `app/templates/views/kine/cam.html`.
- Verificación: `ast.parse`/`node --check` sin errores; render real de la plantilla vía `Flask test_client` con login autenticado confirma que todos los elementos HTML nuevos están presentes; `actualizarAlertas()` probado en aislamiento con campos ausentes (sin persona) y con las 5 alertas activas a la vez, sin errores; se repitieron los tests unitarios de la máquina de estados L5/L6 y del Aporte A (sin cambios); **se corrió de nuevo el harness de ablación completo (`scripts/ablacion_filtro.py`) y dio números idénticos a la corrida anterior a este cambio** (jitter, conteo 8=8 en squat y 14→4 en pushup) — confirma que remover el dibujo de texto no afectó en nada la lógica de detección/conteo/filtrado. Servidor reiniciado desde cero y probado de punta a punta (`/login` 200, login autenticado 302, `/video_template` 200, handshake de socket.io 200).

## [2026-07-21] Calibración de L2/L3 con datos reales (cierre del bloque de pruebas, sin video de defectos)
- Problema que resuelve: el PPT de avance (10-14 jul) dejó "calibrar umbrales con datos reales" como pendiente para el final del proyecto. No se grabó video con reps deliberadamente defectuosas (esa recolección de datos queda para el próximo curso, ver `docs/trabajo_futuro.md`), pero sí se podía validar los umbrales de L2 (rango, velocidad) y L3 (asimetría) contra las reps reales ya disponibles en `squat2.mp4`/`push1.mp4`, reutilizando los CSV de la ablación de L1 (filtro ON, modo real de la app).
- Cambio realizado: nuevo script `scripts/analizar_l2_l3.py` que segmenta los CSV existentes por repetición real (transición de `count`) y calcula rango de movimiento, velocidad angular máxima y asimetría máxima por repetición, comparándolas contra los umbrales heurísticos actuales. Resultados en `docs/ablacion/analisis_l2_l3.md`.
- Hallazgos: squat — 0 falsas alarmas en 8 reps reales, umbrales con margen amplio (incluso conservadores). Pushup — rango OK, velocidad al límite (270-320°/s contra umbral 300°/s, esperable en rep 1 por la fase de armado del movimiento), y **asimetría mal calibrada para este video**: las 4 reps correctas disparan la alerta (28°-130° contra umbral 15°), muy probablemente porque `push1.mp4` no está grabado en ángulo frontal estricto y MediaPipe ve los codos a distancia de cámara distinta (artefacto de perspectiva, no asimetría real). No se subió el umbral a ciegas para no sobreajustarlo a un solo video; queda documentado como limitación conocida a resolver con más sujetos y vista frontal controlada.
- Archivos afectados: `scripts/analizar_l2_l3.py` (nuevo), `docs/ablacion/analisis_l2_l3.md` (nuevo).
- Verificación: script corre sobre los CSV ya generados (deterministas, sin necesidad de reprocesar video); resultados cruzados a mano contra los umbrales de `app/functions.py`.
- Pendiente (no alcanzado en esta etapa, sigue igual que antes): Fases 1-2 (pruebas en vivo con navegador+webcam) y Fase 4 (robustez en vivo: oclusión, desconexión, múltiples personas) del plan de pruebas — requieren sesión con Juan frente a la cámara, no se pueden hacer solo con los videos existentes del repo.

## [2026-07-28] Selector de cámara (detección de todas las cámaras conectadas)
- Problema que resuelve: la captura vive en el navegador (`getUserMedia`), que hasta ahora siempre pedía la cámara por defecto del sistema operativo sin dejar elegir. Con un equipo que tiene más de una cámara conectada (p. ej. la webcam integrada del notebook + una Obsbot USB recién conectada), no había forma de elegir cuál usar desde la UI; el sistema operativo decidía.
- Cambio realizado: nuevo selector `#selectorCamara` en `cam.html`, junto al de ejercicio, con botón "Detectar cámaras". En `camara.js`: `listarCamaras()` usa `navigator.mediaDevices.enumerateDevices()` para poblar el selector con todas las cámaras (`kind === "videoinput"`), usando `label` cuando está disponible o "Cámara N" de respaldo; `detectarCamaras()` (enganchado al botón) pide permiso de cámara una vez y corta el stream de inmediato, solo para que el navegador revele los nombres reales de los dispositivos (por diseño de la Web API, `enumerateDevices()` no entrega `label` sin permiso previo concedido); `iniciar()` ahora arma las constraints de `getUserMedia` con `deviceId: {exact: ...}` si hay una cámara elegida en el selector (si no, usa la cámara por defecto, comportamiento idéntico al anterior). Se agregó también un listener de `devicechange` para refrescar la lista sola si se conecta/desconecta una cámara con la página abierta, y se llama a `listarCamaras()` apenas se obtiene el stream en `iniciar()` como respaldo si el usuario no apretó "Detectar cámaras" antes. El selector y el botón se deshabilitan mientras hay una sesión activa, igual que el selector de ejercicio.
- Archivos afectados: `app/templates/views/kine/cam.html`, `app/static/js/camara.js`.
- Verificación: `node --check` sobre `camara.js` sin errores. Pendiente probar en vivo con Juan (elegir la Obsbot desde el selector y confirmar que el stream efectivamente viene de ella y no de la webcam integrada) — se agrupa con el resto de las pruebas en vivo pendientes (Fases 1-2).

## [2026-07-28] Optimización de fluidez (fps bajos, sensación "no fluida") — cualquier cámara
- Problema que resuelve: tras conectar la Obsbot, Juan reportó que el video se sentía "meh", poco fluido, con fps bajos. Se diagnosticó con un benchmark real (`EjercicioSession.procesar` sobre un frame con una persona real, no ruido sintético — el ruido sintético subestima el costo real porque MediaPipe descarta rápido un frame sin candidato de pose) antes de optimizar a ciegas.
- Diagnóstico (medido en este equipo, CPU, sin GPU delegate):
  1. **El techo real era el propio backend, no la red ni el frontend.** El frontend tenía un `setInterval` fijo a 10 fps pase lo que pase, sin adaptarse a lo rápido o lento que respondiera el backend.
  2. **`num_poses=2` (L5) casi duplica el costo de inferencia de MediaPipe** aunque solo haya una persona real en cuadro: 93.5ms/frame (10.7 fps) contra 53.5ms/frame (18.7 fps) con `num_poses=1`, mismo frame, mismo modelo (`pose_landmarker_lite`). Confirmado que con 1 persona real en cuadro, `num_poses=2` igual detecta solo 1 pose (no hay 2 personas reales) — el costo extra es puro overhead de presupuestar una segunda pose candidata que nunca se usa.
  3. La resolución de captura importa menos de lo esperado para la *detección* (MediaPipe reescala internamente para el modelo), pero sí importa mucho para *codificar y transmitir* el frame de vuelta: un frame real a 1280x720 pesa ~3x más en JPEG que a 640x480 (medido: ~213KB vs ~96KB en base64 a calidad 80). Como distintas cámaras (Obsbot incluida) pueden negociar con el navegador una resolución más alta que la pedida, esto varía según la cámara — de ahí el pedido de "que cualquier cámara se vea bien".
- Decisión de Juan (con trade-off explícito, no autónoma): bajar `num_poses` de 2 a 1 para priorizar fluidez, aceptando perder el aviso de L5 "más de una persona en cámara" (`multiples_personas` queda siempre en `False`; la selección de la persona más cercana sigue funcionando igual, solo que ahora nunca hay una segunda pose que comparar). Documentado como limitación conocida, no como bug.
- Cambios realizados:
  - `app/functions.py`: `_crear_landmarker()` — `num_poses=2` → `num_poses=1`, comentario actualizado con la medición y la decisión; docstring de `_detectar_personas` actualizado.
  - `app/socket_events.py`: `_decodificar_frame` ahora reduce cualquier frame entrante a un ancho máximo de 640px (`_ANCHO_MAX_PROCESAMIENTO`) antes de procesarlo — bounding defensivo para que el costo de detección/dibujo no dependa de qué resolución negoció la cámara del cliente con el navegador. `_codificar_frame` ahora usa calidad JPEG 80 explícita en vez del default de OpenCV (95) para el frame de salida — ~2x menos peso sin diferencia visible perceptible en un video con overlay de esqueleto.
  - `app/static/js/camara.js`: se reemplazó el `setInterval` fijo a `FPS_ENVIO=10` por un envío autoadaptativo — el siguiente frame se agenda apenas llega la respuesta del anterior (`programarSiguienteFrame`), respetando solo un piso mínimo (techo `FPS_MAX_ENVIO=24`, no una tasa fija), así la cadencia real se ajusta sola a lo que el backend/red puedan sostener en cada momento en vez de quedar fija en 10 fps aunque hubiera margen. Las constraints de `getUserMedia` pasaron de valores fijos (`width: 640, height: 480`, interpretados como "ideal" mudo) a `{ ideal: ... }` explícito más `frameRate: { ideal: 30 }`, para guiar a cualquier cámara (sobre todo USB con varios modos, como la Obsbot) hacia un modo rápido en vez de dejar que elija su resolución máxima por defecto (que suele venir con menos fps).
- Archivos afectados: `app/functions.py`, `app/socket_events.py`, `app/static/js/camara.js`.
- Verificación: benchmarks con `EjercicioSession.procesar` sobre frames reales (no sintéticos) del propio repo, antes/después de cada cambio (ver arriba). Reprocesado completo de `squat2.mp4` con `num_poses=1`: **8/8 sentadillas contadas**, igual que el ground truth ya verificado en la ablación de L1 — el cambio no rompe el conteo ni la máquina de estados L5/L6. `ast.parse`/`node --check` sin errores. Servidor reconstruido (`docker compose up -d --build`) y respondiendo (`/login` 200). **Pendiente**: confirmar en vivo con Juan que se siente fluido con la Obsbot conectada (fps real depende del hardware donde corra el contenedor, no solo de este equipo de desarrollo).

## [2026-07-28] Diagnóstico de fps en pantalla (cámara predeterminada seguía sintiéndose lenta tras la optimización)
- Problema que resuelve: tras la optimización de fluidez, la Obsbot quedó fluida pero la cámara predeterminada (webcam integrada) seguía con pocos fps. Sin instrumentación no hay forma de saber si el techo está en la cámara/driver (p. ej. una webcam barata que alarga el tiempo de exposición con poca luz y baja el fps sola, algo que ninguna constraint de `getUserMedia` puede forzar a cambiar) o si sigue siendo el pipeline — así que en vez de seguir optimizando a ciegas se agregó visibilidad.
- Cambio realizado: nuevo texto `#diagnosticoCamaraTexto` bajo el estado de la sesión en `cam.html`. En `camara.js`, al iniciar se lee `stream.getVideoTracks()[0].getSettings()` para mostrar la resolución/fps que la cámara **realmente negoció** con el navegador (nominal, según su driver — puede diferir de lo pedido con `ideal`), y en cada `frame_procesado` se actualiza además el **fps real medido** de punta a punta (captura + red + backend), calculado con una ventana deslizante de 2s sobre los timestamps de llegada de respuestas.
- Cómo se interpreta: si el fps nominal ya es bajo (p. ej. <20), el techo está en la cámara/driver/luz, no en el software de la app — no hay optimización de backend que lo arregle. Si el nominal es alto pero el medido es mucho más bajo, el cuello de botella sigue en el pipeline (red/backend) para esa cámara en particular.
- Archivos afectados: `app/templates/views/kine/cam.html`, `app/static/js/camara.js`.
- Verificación: `node --check` sin errores; servidor reconstruido y respondiendo. **Pendiente**: que Juan lea los números en pantalla con la webcam integrada para confirmar la causa antes de decidir el siguiente paso (no se puede seguir optimizando el backend sin saber si el límite está ahí).

## [2026-07-28] Diagnóstico con la webcam integrada + transporte binario (fin del bloque de optimización de fluidez)
- Problema que resuelve: con la webcam predeterminada el diagnóstico mostró "640x480 @ 30 fps (nominal) — 11.2 fps reales" — la cámara negocia bien (no es un problema de resolución/driver), pero el fps real de punta a punta seguía bajo. Se agregó a `frame_procesado` el campo `tiempo_backend_ms` (tiempo exacto de ese frame dentro del backend) para que el frontend pueda restarlo del tiempo total medido y aislar cuánto es backend vs. captura/red del lado del navegador.
- Hallazgo con el desglose (una muestra real de Juan): **captura navegador 22ms, backend 77ms, red/otros 17ms** — el backend seguía siendo el tramo más grande (~66%), pero captura+red sumaban ~1/3 del tiempo total, y ese tramo tenía una causa concreta y arreglable: los frames viajaban como texto base64 en ambas direcciones (payload ~33% más pesado que en binario) y el navegador los codificaba con `canvas.toDataURL()`, una llamada **síncrona** que bloquea el hilo principal mientras comprime a JPEG.
- Cambio realizado — transporte binario de punta a punta, sin más base64:
  - `app/socket_events.py`: `_decodificar_frame` ahora recibe `bytes` JPEG crudos directamente (ya no un data URL, se eliminó `base64.b64decode`); `_codificar_frame` devuelve `bytes` crudos (`buffer.tobytes()`) en vez de un data URL en base64. `on_frame` recibe el payload binario directo (`datos_jpeg: bytes`, ya no un dict `{"image": ...}"`) y emite `{"image": bytes, "tiempo_backend_ms": ..., **info}` — Flask-SocketIO empaqueta automáticamente los `bytes` como adjunto binario del evento, sin necesidad de codificar a texto.
  - `app/static/js/camara.js`: `enviarFrame()` cambió de `canvasEntrada.toDataURL()` (síncrono) a `canvasEntrada.toBlob()` (asíncrono, no bloquea el hilo principal mientras comprime), y el `Blob` resultante se manda directo por el socket (`socket.emit("frame", blob)`), no envuelto en un objeto con base64. El handler de `frame_procesado` arma un blob URL (`URL.createObjectURL`) para el `<img>` a partir del binario recibido y **revoca la URL anterior** en cada frame para no acumular una fuga de memoria de objetos URL en una sesión larga. El diagnóstico en pantalla ahora muestra el desglose de tres tramos (captura navegador / backend / red-otros) usando `tiempo_backend_ms`.
- Archivos afectados: `app/socket_events.py`, `app/static/js/camara.js`.
- Verificación: **prueba end-to-end real por WebSocket** (no simulada) — login autenticado como `kine` vía `requests` + CSRF token, cliente `python-socketio` conectado con la cookie de sesión, `iniciar_sesion` con `dibujar_articulaciones`, y un frame real de `squat2.mp4` codificado a JPEG y mandado como `bytes` crudos (igual que haría `camara.js` con `toBlob`): el servidor respondió `frame_procesado` con `image` como `bytes` (148KB), que decodifica como JPEG válido, más `tiempo_backend_ms` (114.8ms en esa corrida) y el resto de los campos esperados (`count`, `detectado`, `angulo_codo`). Confirma que el empaquetado binario automático de Flask-SocketIO funciona igual que antes con base64, de punta a punta. `node --check`/`ast.parse` sin errores. Servidor reconstruido y respondiendo.
## [2026-07-28] Bug: tras "Detener" e "Iniciar" de nuevo, la sesión quedaba congelada en el último frame
- Problema que resuelve: bug reportado por Juan en las pruebas en vivo — al detener la retroalimentación y volver a iniciarla, la imagen quedaba "pegada" con el último frame de la sesión anterior y no volvía a actualizarse nunca. Se encontraron **tres defectos acumulados** en el ciclo de vida de la sesión del lado del cliente (el backend maneja el ciclo correctamente, ver verificación):
  1. **Causa raíz de la congelación:** `detener()` nunca reiniciaba la bandera `enviandoFrame`. Como se envía un frame cada ~90ms, detener casi siempre ocurre con un frame en vuelo, dejando `enviandoFrame = true` de forma permanente; al reiniciar, `enviarFrame()` cortaba en su primera línea (`if (enviandoFrame ...) return`) en cada intento y **no se enviaba ni un solo frame**, así que la imagen mostrada nunca se actualizaba.
  2. **Handlers duplicados por sesión:** `iniciar()` hacía `socket = io()`, pero Socket.IO cachea el Manager por URL y devuelve **el mismo objeto Socket** en cada llamada; los `socket.on(...)` se apilaban sobre los de las sesiones anteriores. Tras N ciclos Detener/Iniciar, cada `frame_procesado` se procesaba N veces (N blob URLs creadas por frame) y `iniciar_sesion` se emitía N veces al conectar — degradación progresiva.
  3. **Referencias muertas no anuladas:** `detener()` paraba los tracks y desconectaba el socket pero no anulaba `stream` ni `socket`, y revocaba el blob URL del `<img>` sin quitar el `src` — el último frame seguía visible, que es lo que hacía percibir el bug como "se quedó pegado en esa imagen".
- Cambio realizado (`app/static/js/camara.js`):
  - `detener()`: reinicia `enviandoFrame` y `cicloInicioMs`, anula `socket` y `stream`, llama `socket.off()` antes de `disconnect()` (si no, el handler de "disconnect" de la sesión que se cierra pisa el texto "Detenido" con "Desconectado"), limpia el temporizador y quita el `src` de la imagen.
  - `iniciar()`: guarda de reentrada (`if (stream || socket) return`) más deshabilitar el botón **al principio** en vez de al final — sin eso, un doble clic durante el `await` del permiso de cámara abría dos streams y dos sockets; reinicia el estado de transporte al arrancar; rehabilita el botón en la rama de error de permiso denegado.
  - `socket = io({ forceNew: true })` para garantizar un Socket nuevo por sesión y eliminar la acumulación de handlers.
  - Robustez extra de cámara: se escucha `ended` en el track de video, de modo que desenchufar la cámara en caliente (p. ej. la Obsbot en plena sesión) corta la sesión de forma ordenada y avisa en pantalla, en vez de dejar la imagen congelada sin explicación.
  - `app/templates/views/kine/cam.html`: el `<img>` recibe `min-height:360px` + fondo oscuro, porque al quitarle el `src` un `<img>` vacío colapsa a 0px de alto y saltaba todo el layout de la página.
- Archivos afectados: `app/static/js/camara.js`, `app/templates/views/kine/cam.html`.
- Verificación: `node --check` sin errores. **Prueba end-to-end real del ciclo contra el servidor corriendo** (`scripts` de sesión con login autenticado + CSRF, cliente `python-socketio`): tres ciclos consecutivos Iniciar → 3 frames binarios → Detener, cada uno con un socket nuevo (equivalente a `forceNew`), verificando que los tres reciban `sesion_lista` sin error y procesen los 3 frames devolviendo imágenes JPEG válidas — **los 3 ciclos OK, sin degradación entre ciclos**. Esto confirma además que el backend siempre manejó bien el ciclo (crea una `EjercicioSession` nueva por `sid`): el defecto era exclusivamente del cliente. **Pendiente**: que Juan confirme en el navegador que Detener/Iniciar ya no congela la imagen.

- **Balance del bloque completo de optimización de fluidez** (todas las entradas de este día): backend `num_poses=2→1` (~2x fps de detección, decisión de Juan con trade-off de perder el aviso de L5), resize defensivo a 640px + calidad JPEG 80 en la salida (cualquier cámara, no solo la que se probó), envío autoadaptativo en vez de techo fijo de 10fps, transporte binario en vez de base64 con `toBlob` asíncrono. Diagnóstico en pantalla (`diagnosticoCamaraTexto`) y en logs del contenedor (`[diagnostico-fps]`) quedan permanentes para poder medir en cualquier máquina/cámara futura sin volver a instrumentar. **Pendiente**: que Juan confirme el nuevo desglose con la webcam integrada tras este último cambio.

## [2026-07-29] Auditoría del flujo de cámara/conteo/postura: 3 bugs encontrados y corregidos
- Problema que resuelve: a pedido de Juan, revisión completa del flujo de cámara (captura, cambio de cámara, postura, conteo, feedback de forma) buscando errores antes de seguir con las pruebas en vivo. Se encontraron y corrigieron tres defectos, ninguno relacionado con el selector de cámara en sí (que quedó bien en su implementación del 2026-07-28) sino con la interpretación de esos datos ya del lado de la máquina de estados y del overlay.
- **Bug 1 (el más serio) — flecha de dirección "sube/baja" invertida o ausente en el overlay del navegador.** Al mover el dibujo de la flecha de OpenCV (backend) al canvas del navegador se perdió la semántica de los flags heredados `estado["up"]`/`estado["down"]`: en sentadilla `down=True` marca "arriba, confirmado, toca bajar", pero en flexión ese mismo significado lo marca `up=True` (nombres invertidos entre ejercicios en el código de 2023, nunca antes expuestos al frontend). `camara.js` asumía un significado único para ambos ejercicios, así que en sentadilla mostraba la flecha roja "sube" durante la fase en que había que bajar (instrucción literalmente al revés), y en ambos ejercicios no mostraba ninguna flecha durante toda la fase de regreso a la posición inicial (combinación `up && down` simultáneos, que el `if/else if` no contemplaba).
  - Fix: nueva función `_direccion_sugerida(top_confirmado, abajo_confirmado)` en `app/functions.py`, llamada desde `_procesar_squat`/`_procesar_pushup` con sus propios flags ya traducidos a ese significado común; el resultado (`"bajar"` / `"subir"` / `None`) viaja en `info["direccion_sugerida"]`. Se eliminaron los campos ambiguos `fase_up`/`fase_down` que antes recibía `camara.js`. `camara.js` ahora solo lee ese string, sin tener que conocer la semántica interna de cada ejercicio.
- **Bug 2 — el semáforo de estado nunca se ponía amarillo en "persona perdida".** `claseSemaforo()` en `camara.js` cortaba en `if (!data.detectado) return "rojo"` antes de llegar a revisar `estado_sesion`; como el backend siempre manda `detectado: false` durante los ~15 frames de gracia de L5 (persona perdida), la rama `"persona_perdida" → amarillo` era código muerto — el semáforo quedaba rojo sólido, indistinguible de "nunca se detectó a nadie", perdiendo la señal de que el conteo sigue ahí esperando que la persona reaparezca.
  - Fix: `claseSemaforo()` reescrita para decidir primero por `estado_sesion` (contando=verde, validando_postura/persona_perdida=amarillo, sin_persona=rojo) y usar `detectado` solo como respaldo en el modo debug (`dibujar_articulaciones`, que no tiene máquina de estados de sesión).
- **Bug 3 — excepción no capturada en el cálculo de ángulos podía congelar la sesión en silencio.** La ley de cosenos heredada en `_procesar_squat`/`_procesar_pushup` no protegía contra lados de longitud ~0 (landmarks casi coincidentes tras truncarlos a píxel entero, más probable con el downscale a 640px de `socket_events.py`) ni contra el coseno saliéndose de `[-1, 1]` por precisión de punto flotante — cualquiera de los dos casos lanza `ZeroDivisionError`/`ValueError` sin capturar en `on_frame` (`socket_events.py`), que entonces nunca emite `frame_procesado`; como `enviandoFrame` en `camara.js` solo se resetea en ese evento, el envío de frames quedaba congelado para siempre sin ningún aviso en pantalla.
  - Fix: nueva función `_angulo_ley_cosenos(lado_a, lado_b, lado_opuesto)` en `app/functions.py` con guarda de denominador y clamp del coseno (verificado numéricamente idéntica a la fórmula original en 200k casos aleatorios válidos — no cambia ningún resultado previo, solo blinda los casos degenerados). Además, `on_frame` en `socket_events.py` ahora envuelve `sesion.procesar(frame)` en try/except: descarta el frame problemático, loguea el traceback y emite un evento nuevo `error_frame` (distinto de `error_sesion`, que sigue siendo para errores fatales de sesión). `camara.js` agrega un handler de `error_frame` que resetea `enviandoFrame` y reprograma el siguiente envío, para que la sesión se recupere sola en vez de quedar pegada.
- Archivos afectados: `app/functions.py`, `app/static/js/camara.js`, `app/socket_events.py`.
- Verificación: `ast.parse`/`node --check` sin errores. Tests dirigidos con `venv/bin/python`: `_direccion_sugerida` contra las tres combinaciones de flags posibles en cada ejercicio (incluida la transición completa de una repetición), `_angulo_ley_cosenos` contra un triángulo 3-4-5 (ángulo recto exacto) y contra denominador ~0; comparación numérica de `_angulo_ley_cosenos` contra la fórmula original sin clamp en 200 000 triángulos aleatorios válidos → **diferencia máxima 0.0** (el refactor no altera ningún resultado previamente correcto). Se corrió de nuevo el harness completo de ablación (`scripts/ablacion_filtro.py`): **squat2 sigue en 8/8** (mismo ground truth de siempre, confirma que el fix de ángulos y el de dirección no tocaron la lógica de conteo). `push1` dio 15→6 (antes 14→4 en el registro del 2026-07-09); la diferencia es anterior a este cambio — no se había vuelto a correr `push1` desde que `num_poses` bajó de 2 a 1 el 2026-07-28 (esa entrada solo reverificó `squat2`), así que queda como pendiente separado, no causado por este fix.
- **Pendiente**: los tres fixes son de lógica pura (verificados por código y por harness offline); falta la confirmación visual en vivo con cámara real — que la flecha ahora apunte para el lado correcto durante una sentadilla/flexión real, y que el semáforo se vea amarillo al taparse brevemente frente a la cámara — agrupada con el resto de las pruebas en vivo Fases 1-2. También queda pendiente revalidar el conteo de `push1.mp4` contra el nuevo ground truth visual (15→6), separado de este fix.

## [2026-07-29] Nueva postura terapéutica: sentarse y pararse (sit-to-stand)
- Problema que resuelve: pedido explícito de Juan de agregar otra postura terapéutica reusando lo ya implementado (no un mecanismo nuevo), previa investigación de respaldo bibliográfico — no una postura inventada.
- Respaldo bibliográfico (por qué esta postura y no otra):
  - Es uno de los ejercicios de fuerza/equilibrio del **Programa de Ejercicios Otago** (Otago Exercise Programme), el protocolo de prevención de caídas en adultos mayores que **SENAMA promueve activamente en Chile** (junto con Vivifrail) — mismo público objetivo que Kinemira.
  - Es también el movimiento del **"30-second chair stand test"**, parte del Short Physical Performance Battery / Senior Fitness Test (Rikli & Jones), la prueba clínica estándar de fuerza funcional de tren inferior en geriatría: se cuentan ciclos completos sentado→de pie→sentado en 30 segundos.
  - La estimación de pose 2D para este movimiento específico en adultos mayores ya está validada en la literatura reciente: **Hwang et al., "Sit-to-Stand Power From 2D Pose Estimation as an Indicator of Muscle Strength in Older Adults", Journal of Cachexia, Sarcopenia and Muscle (2026), DOI 10.1002/jcsm.70208** — ICC de 0.83-0.89 en los ángulos articulares (cadera/rodilla/tobillo) y 0.94 en la potencia pico, contra una referencia clínica, en adultos mayores reales.
- Por qué esta postura en particular encaja con "lo que ya tenemos": usa exactamente los mismos landmarks y el mismo ángulo de cadera (ley de cosenos sobre hombro-cadera-rodilla-tobillo) que ya calcula `_procesar_squat` — es el mismo movimiento articular, solo que el ciclo arranca sentado (cadera muy flexionada) en vez de de pie, así que se pudo reusar toda la arquitectura existente (L1 filtro, L2 calidad, L3 asimetría, L5/L6 máquina de estados, `_direccion_sugerida`) sin construir nada nuevo.
- Cambio realizado (`app/functions.py`):
  - `EJERCICIOS_VALIDOS` incluye `"sit_to_stand"`.
  - Nueva función `_procesar_sit_to_stand`, geometría idéntica a `_procesar_squat` (mismos 8 landmarks, mismo `_angulo_ley_cosenos`), con la máquina de conteo invertida: registra `estado["sentado"]` cuando la cadera está muy flexionada (≤100°, `POSTURA_INICIAL_SIT_TO_STAND_MAX_GRADOS`) y `estado["de_pie"]` cuando se extiende (≥160°, `SIT_TO_STAND_DE_PIE_GRADOS`); cuenta al volver a sentado. Deliberadamente **no reusa los nombres `up`/`down`** (usa `sentado`/`de_pie` explícitos) para no repetir la confusión de nombres que causó el Bug 1 de la entrada anterior.
  - `_direccion_sugerida()` generalizada: ahora recibe las palabras de cue (`cue_hacia_llegada`/`cue_hacia_partida`) en vez de asumir siempre "bajar"/"subir" fijo — para sentadilla/flexión los defaults reproducen el comportamiento anterior sin cambios; sit-to-stand la llama con `("subir", "bajar")` porque el punto de partida ahí es "sentado", no "arriba". No hizo falta tocar `camara.js`: literalmente son las mismas dos palabras.
  - L6 (postura inicial) generalizado: `_POSTURA_MIN_GRADOS` (un mínimo fijo) se reemplazó por `_POSTURA_VALIDA_FN` (una función comparadora por ejercicio), porque sit-to-stand necesita validar un **máximo** (sentado) en vez de un mínimo (de pie). `_postura_valida()` ahora llama `_POSTURA_VALIDA_FN[self.tipo](angulo)`.
  - `_reset_transiente()` ahora también limpia `sentado`/`de_pie` además de `up`/`down` (si no, quedarían pegados de una sesión anterior tras perder a la persona — mismo tipo de bug que L5/L6 ya previene para squat/pushup).
  - L2 (calidad): nueva constante `RANGO_MINIMO_SIT_TO_STAND_GRADOS = 50.0`, reusa `_actualizar_calidad`/`_finalizar_repeticion_calidad` sin cambios y el `VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG` genérico ya existente. L3 (asimetría): reusa `ASIMETRIA_UMBRAL_GRADOS` sin cambios (misma pareja de ángulos cadera izq/der).
  - Aporte A (errores de forma) **deliberadamente NO habilitado** para sit_to_stand todavía: `_error_inclinacion_tronco` está calibrado sobre el rango de inclinación normal de una sentadilla, pero en sit-to-stand inclinarse hacia adelante es una estrategia biomecánica NORMAL y necesaria para pararse (desplaza el centro de masa sobre los pies) — aplicar el mismo umbral de 50° probablemente daría falsos positivos constantes. Sin video propio de este ejercicio para calibrar un umbral específico (a diferencia de squat2.mp4/push1.mp4), se prefirió dejarlo fuera antes que adivinar un número. Queda como trabajo futuro.
  - Todos los umbrales nuevos (100°/160°/50°) son heurísticos de partida, sin video propio para calibrar — mismo criterio de honestidad que el resto del proyecto (ver umbrales de L2/L3/Aporte A).
- Cambios realizados (frontend):
  - `app/templates/views/kine/cam.html`: nueva opción "Sentarse y pararse (sit-to-stand)" en `#selectorEjercicio`; como no hay video tutorial propio grabado para esta postura (a diferencia de squat2.mp4/push1.mp4), se agregó un aviso `#videoTutorialAviso` ("Video tutorial pendiente de grabar...") que reemplaza al `<video>` en vez de mostrar uno equivocado o un `<source>` roto — `actualizarVideoTutorial()` alterna entre ambos según si `VIDEO_POR_EJERCICIO[tipo]` existe.
  - `app/static/js/camara.js`: `sit_to_stand` agregado a `JOINTS_DESTACADOS`/`SEGMENTOS_PRINCIPALES`/`ARCOS_ANGULO` reusando exactamente los mismos landmarks que sentadilla (cadera/rodilla/hombro) — el resto del overlay (esqueleto, semáforo de estado, panel de alertas, guía por voz) funciona sin cambios porque ya lee los campos genéricos del `info` dict (`angulo_cadera`, `asimetria_cadera`, `direccion_sugerida`, etc.) que `_procesar_sit_to_stand` también produce.
- Archivos afectados: `app/functions.py`, `app/static/js/camara.js`, `app/templates/views/kine/cam.html`.
- Verificación: `ast.parse`/`node --check` sin errores. Test dirigido de `_procesar_sit_to_stand` en aislamiento (landmarks sintéticos sentado/de pie): ángulo sentado ≈90° valida como postura inicial, ángulo de pie ≈180° supera el umbral de conteo, un ciclo sentado→de_pie→sentado cuenta exactamente 1 repetición con los cues `direccion_sugerida` correctos en cada fase (`"subir"` sentado, `"bajar"` de pie). **Test de integración completo contra `EjercicioSession('sit_to_stand')`** (con `_detectar_personas` interceptado para inyectar landmarks sintéticos, igual técnica que las pruebas L5/L6 previas): sin persona → `sin_persona`; persona **de pie** (postura inválida para este ejercicio) → se queda esperando en `validando_postura` indefinidamente, **nunca arma** (confirma que el chequeo de postura invertido funciona: rechaza correctamente un inicio que no es "sentado"); persona se sienta y sostiene → arma (`contando`); ciclo completo → cuenta 1; persona desaparece → `persona_perdida` con el conteo preservado. Regresión: se corrió de nuevo `scripts/ablacion_filtro.py` completo tras tocar código compartido (`_direccion_sugerida`, `_reset_transiente`, `_postura_valida`) — **squat2 sigue 8/8, push1 sigue 15/6** (idéntico a la corrida de la entrada anterior), confirma que sentadilla y flexión no se vieron afectadas.
- **Pendiente**: no hay video propio de sit-to-stand para calibrar Aporte A ni para validar visualmente el conteo contra ground truth real (como sí existe para squat2.mp4/push1.mp4) — grabar uno queda para el bloque de pruebas en vivo. El contenedor Docker corre desde una imagen construida antes de este cambio (`docker-compose.yml` sin bind mount de código); hace falta `docker compose up -d --build` para que la postura nueva aparezca en la app real.

## [2026-07-29] Segunda postura terapéutica: extensión de rodilla sentado
- Problema que resuelve: continuación del pedido de Juan de sumar posturas de Otago reusando la arquitectura existente. Se confirmó primero que el paper de sit-to-stand (Hwang et al. 2026) es monotemático — no cubre otro ejercicio con visión por computador, las demás mediciones del estudio (fuerza de agarre, marcha, TUG, SPPB, masa muscular) son solo validadores clínicos, no ejercicios rastreados con cámara — así que para la segunda postura se evaluaron las otras opciones de Otago por viabilidad técnica con la cámara única en vista lateral que ya usa la app: abducción de cadera y elevación de talones se descartaron (movimiento frontal/rango muy chico, mal servidos por una sola cámara lateral 2D), equilibrio en un pie se descartó por ser una prueba de tiempo sostenido, no de repeticiones (ya identificado como Aporte B / trabajo futuro en una entrada anterior). **Extensión de rodilla sentado** sí encaja: mismo patrón de ángulo que sube y baja, vista lateral, landmarks ya usados.
- Encaje con lo existente, incluso más directo que sit-to-stand: `_procesar_squat` YA calculaba el ángulo de rodilla (ley de cosenos sobre cadera-rodilla-tobillo, variables `angle1`/`angle2`) pero lo descartaba — solo se usaba para dibujar los óvalos decorativos, nunca viajaba en el `info` dict. Extensión de rodilla reutiliza ese mismo cálculo como métrica principal.
- **Decisión de diseño importante**: a diferencia de sentadilla/sit-to-stand (bilaterales, donde ambos lados deberían moverse juntos), la extensión de rodilla de Otago es **unilateral** (una pierna a la vez) — extender una sola rodilla mientras la otra sigue flexionada es la ejecución CORRECTA, no una asimetría a alertar. Por eso `_procesar_knee_extension` (a propósito) NO calcula `alerta_asimetria`/`asimetria_cadera` como sí hacen squat/pushup/sit_to_stand, y sigue el ángulo de la rodilla MÁS extendida en cada frame (`max` de ambos lados) en vez de un promedio, para no necesitar que el kinesiólogo indique de antemano qué pierna está trabajando la persona (promediar habría mezclado una rodilla extendida con una flexionada y dado un número que no representa a ninguna de las dos).
- Cambio realizado (`app/functions.py`):
  - `EJERCICIOS_VALIDOS` incluye `"knee_extension"`.
  - Nueva función `_procesar_knee_extension`: mismos landmarks cadera-rodilla-tobillo que sentadilla, sin necesitar hombros. Máquina de conteo con el mismo patrón que sit-to-stand (arranca en ángulo bajo/flexionada, cuenta al volver tras pasar por extendida) pero con nombres de flag propios (`estado["flexionada"]`/`estado["extendida"]`) — ni `up`/`down` ni `sentado`/`de_pie`, para que cada ejercicio tenga su propio vocabulario sin ambigüedad.
  - `POSTURA_INICIAL_KNEE_EXTENSION_MAX_GRADOS = 110.0` (L6, rodilla flexionada de partida) y `KNEE_EXTENSION_EXTENDIDA_GRADOS = 160.0` (cuenta la repetición); `RANGO_MINIMO_KNEE_EXTENSION_GRADOS = 40.0` (L2). Heurísticos de partida, sin video propio para calibrar, mismo criterio del resto del proyecto.
  - `_ANGULO_PRINCIPAL_KEY`, `_POSTURA_VALIDA_FN`, `_LANDMARKS_REQUERIDOS` extendidos con la entrada `"knee_extension"` (landmarks requeridos: solo caderas/rodillas/tobillos, sin hombros).
  - `_reset_transiente()` ahora también limpia `flexionada`/`extendida`.
  - `_direccion_sugerida()` se reusa sin cambios (llamada con las mismas palabras `"subir"`/`"bajar"` que sit-to-stand, ya generalizada en la entrada anterior).
- Cambios realizados (frontend):
  - `app/templates/views/kine/cam.html`: opción "Extensión de rodilla sentado" en el selector; sin video propio, usa el mismo aviso "pendiente de grabar" ya construido para sit-to-stand.
  - `app/static/js/camara.js`: `knee_extension` agregado a `JOINTS_DESTACADOS`/`SEGMENTOS_PRINCIPALES`/`ARCOS_ANGULO` (cadera-rodilla-tobillo, sin hombros; el arco reusa exactamente la misma geometría que ya tenía sentadilla para la rodilla). **Bug encontrado y corregido de paso**: `actualizarPanel()` armaba el ángulo mostrado en el medidor con `data.angulo_cadera ?? data.angulo_codo`, sin contemplar `angulo_rodilla` — con este ejercicio el medidor se habría quedado siempre en "-". Fix: `data.angulo_cadera ?? data.angulo_codo ?? data.angulo_rodilla`.
- Archivos afectados: `app/functions.py`, `app/static/js/camara.js`, `app/templates/views/kine/cam.html`.
- Verificación: `ast.parse`/`node --check` sin errores. Test dirigido de `_procesar_knee_extension` en aislamiento: ángulo flexionado ≈90° valida como postura inicial, ángulo extendido ≈180° supera el umbral de conteo, ciclo bilateral (ambas rodillas juntas) cuenta 1, **ciclo unilateral (solo una rodilla se extiende, la otra se queda flexionada — la ejecución correcta real de Otago) también cuenta 1 y no aparece ningún campo de asimetría en el `info` dict**. Test de integración completo contra `EjercicioSession('knee_extension')` (con `_detectar_personas` interceptado): rechaza un inicio con rodillas ya extendidas (postura inválida para este ejercicio, se queda esperando en `validando_postura`), arma solo con rodillas flexionadas sostenido, cuenta bien el ciclo unilateral, preserva el conteo al perder a la persona. Regresión: se corrió de nuevo `scripts/ablacion_filtro.py` completo (tocó `_reset_transiente`, compartido) y se re-verificó `sit_to_stand` con un ciclo completo tras el cambio — **squat2 sigue 8/8, push1 sigue 15/6, sit_to_stand sigue contando 1 por ciclo**, sin regresión en ninguna de las posturas anteriores.
- **Pendiente**: mismo que sit-to-stand — no hay video propio de extensión de rodilla para calibrar umbrales ni validar contra ground truth visual real; el contenedor Docker necesita `docker compose up -d --build` para que ambas posturas nuevas aparezcan en la app real.

---

## [2026-09-08] Congelar la cadena de visión: versiones, imagen base y modelo de pose

- Problema que resuelve: **reproducibilidad del motor de evaluación** (frente
  F0 del estándar de ingeniería del equipo). No estaba en el diagnóstico
  original porque no es un defecto de comportamiento: es un riesgo de que el
  comportamiento cambie solo.

  El proyecto declaraba `mediapipe>=0.10.30`, `opencv-python>=4.8.1.78` y
  `numpy>=1.26.0`, y el `Dockerfile` partía de la etiqueta móvil
  `python:3.12-slim`. Peor: `app/models/descargar_modelo.sh` descargaba el
  modelo de pose desde la ruta **`/latest/`** del repositorio de Google, es
  decir, cada `docker build` traía el modelo publicado ese día.

  Los umbrales clínicos de `app/functions.py` (`RANGO_MINIMO_*`,
  `VELOCIDAD_ANGULAR_MAXIMA_GRADOS_SEG`, `ASIMETRIA_UMBRAL_GRADOS`,
  `POSTURA_INICIAL_*`) están calibrados contra un detector concreto. Con la
  cadena abierta de punta a punta, el detector podía cambiar —modelo, versión
  de MediaPipe o de OpenCV— e invalidar en silencio toda la calibración de la
  etapa de Visión Computacional, sin que nadie modificara una línea de código.
  De hecho ya había pasado: lo instalado era **OpenCV 5.0.0.93 y NumPy 2.5.1**,
  saltos de versión mayor respecto de los mínimos declarados.

- Cambios realizados:
  - `requirements.txt`: las 54 dependencias directas pasan de `>=` a `==`, con
    las versiones verificadas funcionando en la imagen del contenedor.
    Cabecera que explica la política y por qué no es una decisión de estilo.
  - `requirements.lock.txt` (nuevo): las 70 dependencias resueltas, incluidas
    las transitivas, generadas con `pip freeze` dentro del contenedor. Permite
    reconstruir el entorno exacto.
  - `Dockerfile`: la imagen base se fija por digest
    (`python:3.12-slim@sha256:423ed6ab…`) en vez de por etiqueta móvil, que
    Docker reapunta en cada actualización de Debian o de Python.
  - `app/models/descargar_modelo.sh`: la URL del modelo pasa de `/latest/` a la
    versión explícita `/1/`, y se **verifica el checksum SHA-256** del archivo
    descargado contra el del modelo validado
    (`59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a`). Si no
    coincide, el build **falla** con un mensaje que explica qué revalidar antes
    de aceptar el modelo nuevo, en vez de continuar en silencio con un detector
    distinto al calibrado.

- Archivos afectados: `requirements.txt`, `requirements.lock.txt` (nuevo),
  `Dockerfile`, `app/models/descargar_modelo.sh`.

- Verificación: se comprobó primero que la URL versionada `/1/` entrega el
  mismo modelo que `/latest/` (mismo SHA-256), para que fijarla no cambiara
  nada. Reconstrucción completa de la imagen desde cero con
  `docker build -t kinemira:pinned .` → exit 0. Dentro de la imagen
  resultante: Python 3.12.13, mediapipe 0.10.35, OpenCV 5.0.0, NumPy 2.5.1 y
  el modelo con el checksum esperado — idénticos a los del entorno local y a
  los de la imagen previa, o sea que congelar no alteró el comportamiento
  actual, solo lo dejó fijo.

- **Pendiente**: la batería de pruebas automatizadas del motor (habilitador
  HT-03, Sprint 5) es lo que convertirá esta congelación en una garantía
  verificable: hoy protege de cambios accidentales, pero todavía no hay una
  prueba que falle automáticamente si el conteo cambia.

## 2026-10-15 — HT-05: separación en capas (blueprints, formularios, servicios)

`app/controllers.py` (1270 líneas, todo mezclado) se dividió en módulos con una
responsabilidad cada uno. Comportamiento y URLs sin cambios; **412 pruebas
pasan** (390 previas adaptadas + 22 nuevas).

- `app/__init__.py`: fábrica `create_app()`; las extensiones viven en `app/extensions.py`.
- `app/blueprints/`: `auth`, `perfil`, `admin`, `usuarios`, `ejercicios`, `kine`,
  `pacientes`, `sesiones`, `rutinas`, `vision`, `errores`, `legacy` (redirecciones
  de rutas 2023). Los endpoints ahora llevan prefijo (`usuarios.listar`).
- `app/forms/`: validación con **WTForms** (ya instalado vía Flask-WTF) en lugar de
  los `_validar_*` escritos a mano.
- `app/services/usuarios.py`: filtrado, orden y paginación sin Flask.
- `app/utils/formato.py`: fechas y números con **Babel** + `python-dateutil`
  (`relativedelta` para la edad) en lugar de tablas de meses propias.
- `app/repositories.py`: escritura de sesiones, rutinas y ejercicios (antes
  ejercicios usaba el cliente de Supabase directo desde la vista).
- Cambios de comportamiento intencionales: el autor de un ejercicio es el usuario
  en sesión (antes se confiaba en el formulario); editar un ejercicio inexistente
  da 404 (antes 500); se eliminó un `print` de depuración.
- Dependencias: `Babel==2.18.0` (runtime); `pytest-cov` y `ruff` (solo desarrollo).

## 2026-10-21 — Seguridad: base de datos cerrada, servidor y WebSocket endurecidos

Hallazgo: RLS deshabilitado en las 7 tablas y la app usaba la anon key (pública),
así que cualquiera con esa clave leía y escribía pacientes y sesiones por
PostgREST sin pasar por la aplicación. Verificado: antes `anon` recibía 200 con
datos; ahora 401.

- `supabase/migrations/20261021000000_seguridad_rls.sql`: RLS activo sin
  políticas, permisos de `anon`/`authenticated` revocados, permisos para
  `service_role`. Idempotente.
- La app usa `SUPABASE_SERVICE_ROLE_KEY` (solo servidor; reemplaza a
  `SUPABASE_KEY`). Actualizar el `.env` de cada equipo: `supabase status`.
- `app.py`: sin depurador de Werkzeug ni bind a `0.0.0.0` por defecto
  (`FLASK_DEBUG=true`, `APP_HOST`). Se eliminó `config.py` (clave secreta en el código).
- Contenedor servido con gunicorn (`gthread`, 1 worker: las sesiones de cámara
  viven en memoria) y puerto publicado solo en 127.0.0.1.
- Socket.IO acepta solo el mismo origen (`ALLOWED_ORIGINS` para ampliar).
  Verificado: origen ajeno → 400.
- `tests/test_seguridad.py`: 11 pruebas; las de integración se saltan si no hay
  Supabase local (`SUPABASE_ANON_KEY` en el entorno).

## 2026-10-21 — Seguridad (2): límite de intentos, cabeceras y configuración validada

Bibliotecas existentes, sin código propio para lo que ya resuelven:

- **Flask-Limiter 4.1.1**: `/login` limita por IP (5/min, 30/h) y por nombre de
  usuario (20/h, frena el ataque repartido en varias IP sin bloquear la cuenta
  tras pocos errores); cambio de contraseña 10/h; global 300/min; estáticos
  exentos. Responde 429 con `Retry-After` y página propia. Almacenamiento en
  memoria (1 worker); con más de uno, `RATELIMIT_STORAGE_URI=redis://…`.
- **Flask-Talisman 1.1.0**: CSP (scripts solo de `self`, jsDelivr, kit de Font
  Awesome o con nonce; sin `unsafe-inline` en scripts; `object-src 'none'`,
  `frame-ancestors 'none'`), X-Frame-Options, Referrer-Policy y
  Permissions-Policy (cámara solo propia). (`style-src` conservó `'unsafe-inline'`
  hasta la entrada «CSP estricta» de más abajo.)
  `FORZAR_HTTPS=true` activa redirección, HSTS y cookies Secure.
- Cookies de sesión HttpOnly + SameSite=Lax; `session_protection="strong"`;
  sesión de 8 h; páginas con sesión con `Cache-Control: no-store`.
- **pydantic-settings 2.16.1** (`app/settings.py`): configuración tipada que
  valida al arrancar (clave secreta ≥ 32 caracteres, claves obligatorias,
  secretos como `SecretStr`). Los tests fijan su propia configuración en
  `conftest.py` y ya no leen el `.env`.
- Verificado en navegador real (Chrome, app con gunicorn): login, Bootstrap, Font
  Awesome, página de cámara y WebSocket sin violaciones de CSP; un `<script>`
  inyectado fue bloqueado; el 5.º intento de login recibió 429.
- Tests: 432 pasan (+7 que requieren Supabase local).
- Aviso: `seed.sql` trae `admin/admin123` y `kine/kine123`; no usar fuera de desarrollo.
- Pendiente: nada de este bloque (la auditoría de accesos se hizo; ver la entrada siguiente).

## 2026-10-21 — HT-03 (pruebas del motor de visión) y HT-04 (integración continua)

**HT-03.** `tests/vision/` (pytest, marcador `vision` para lo lento):
- Filtro OneEuro y suavizado de landmarks, ley de cosenos (incluidos los casos que
  antes rompían `on_frame`), calidad de repetición (L2), selección de persona (L5),
  y la máquina de estados de sesión con detector simulado: 36 pruebas rápidas.
- Conteo sobre los videos reales, en la misma ruta que la app (frames a 640 px,
  timestamps de video, estados de sesión activos): `squat2.mp4` debe dar 8 exactas.
- **Hallazgo, `push1.mp4`:** el conteo varía con el entorno (4 en la ablación
  documentada, 6 en el equipo de desarrollo y en Docker, 7 en el runner de CI) porque
  varias flexiones bajan justo cerca del umbral de 90°. *(La primera versión de esta
  entrada lo llamaba «defecto de sobreconteo»; era un diagnóstico equivocado, corregido
  en la entrada «push1.mp4: la referencia de 4 repeticiones no era válida».)*
- **Hallazgo, sentadilla sin filtro:** da 7, no 8. Sin OneEuro el ángulo de cadera
  oscila, la postura inicial se valida en el frame ~49 y la primera repetición
  (frame ~42) ya pasó. Con filtro se arma en el frame ~8. Está cubierto por un test.

**HT-04.** `.github/workflows/ci.yml` (Python 3.12, como la imagen Docker), 4 jobs:
`calidad` (ruff, bandit severidad media+, pip-audit), `pruebas` (cobertura; 69 %),
`vision` (videos reales) y `base-de-datos` (Supabase local: la anon key no debe
leer ni escribir). Permisos mínimos (`contents: read`). `ruff.toml` selecciona solo
reglas de corrección. Se validó la sintaxis, se simuló cada paso sin `.env` y el
workflow ya corre y pasa en GitHub.
- **pip-audit encontró vulnerabilidades en las versiones fijadas** y se actualizaron:
  Werkzeug 3.1.9, PyJWT 2.15.0, Pillow 13.0.0, cryptography 50.0.0, idna 3.15,
  certifi 2026.10.19, anyio 4.14.2, h2 4.4.1, multidict 6.9.1. Sin tocar OpenCV,
  MediaPipe ni NumPy; se repitieron las pruebas de video con el resultado igual.
- Bandit: solo 6 avisos de severidad baja (falsos positivos por la palabra
  "contraseña" en mensajes), fuera del umbral del CI.

## 2026-10-21 — Marca: Hogar de Cristo como cliente de Proyecto 4

- La interfaz ya mostraba Hogar de Cristo (`BRAND_DEFAULT` en `app/context.py`:
  nombre, pie y enlace); se agregó `tests/test_marca.py` para que no vuelva a
  aparecer SENAMA en las páginas.
- `docs/contexto_equipo_proyecto4.md`: el cliente de esta etapa y el plazo (17
  semanas, 17/08–14/12/2026) quedaron corregidos, con una nota en la sección 4
  porque el plan de 4 meses que describe está superado. SENAMA se conserva donde
  es históricamente correcto: cliente del proyecto de 2023 y promotor del
  Programa Otago en Chile.
- `app/functions.py`: un comentario ("mismo público SENAMA" → "público objetivo").
  Solo comentario; el motor no cambia.
- Pendiente del cliente: logo y favicon (`brand.logo`/`brand.favicon` en `None`
  hasta que los entregue). `TerminosYCondiciones.txt` nombra a SENAMA como parte
  de la exigencia de privacidad de 2023: es texto legal y no se modifica sin el
  cliente. `docs/Kinemira_Contexto_Equipo.pdf` es la versión PDF del documento
  de contexto y sigue con el texto anterior hasta regenerarla.

## 2026-10-21 — CSP estricta: sin estilos en línea ni recursos externos

Se pagó la deuda de los `style=`: `style-src` ya no admite `'unsafe-inline'` y
ninguna directiva admite orígenes externos (`default-src 'self'`).

- Los 10 atributos `style=` y el bloque `<style>` de `cam.html` pasaron a CSS
  (`static/css/camara.css`, clases `breadcrumb-flecha`, `selector-ancho`,
  `video-tutorial`). El mostrar/ocultar de la cámara usa el atributo estándar
  `hidden` en vez de `style.display`; el medidor de ángulo sigue con la API CSSOM
  (`el.style.width = …`), que la CSP permite.
- **Bootstrap 5.3.2 y Font Awesome Free 6.7.2 se sirven desde `static/vendor/`**
  (ver su `README.md`): el kit de Font Awesome inyecta `<style>` desde JS y
  obligaba a mantener `'unsafe-inline'`. Los archivos de Bootstrap se verificaron
  contra los hashes SRI que ya declaraba la plantilla. Efecto adicional: la app
  funciona sin internet, que importa para un despliegue local.
- Se eliminó la regla `.four_zero_four_bg` (imagen de dribbble.com, sin uso).
- Verificado en Chrome: 0 recursos externos, 0 atributos `style`, íconos y menús
  funcionan, el botón de alternar vistas y el selector de ejercicio también; el
  navegador bloquea un `style=` y un `<style>` inyectados y permite la API CSSOM.
- Tests: bloque «CSP estricta» en `tests/test_seguridad.py` (plantillas sin
  `style=`/`<style>`, JS sin escritura de estilos, sin URL externas en
  plantillas ni CSS, bibliotecas servidas localmente).
- Contrapartida: `pip-audit` no audita estas bibliotecas; actualizarlas a mano y
  revisar sus avisos de seguridad (queda anotado en `static/vendor/README.md`).

## 2026-10-21 — Auditoría de accesos

Permite responder «¿quién abrió la ficha de este paciente y cuándo?» y ver intentos
de acceso indebidos. No es una declaración de cumplimiento legal: es una herramienta
que ayuda a demostrarlo (datos de salud, Ley 19.628 y Ley 21.719).

- **Se registra en un solo punto** (`app/auditoria.py`, `before/after_request`): toda
  petición a los blueprints `auth`, `perfil`, `usuarios`, `pacientes`, `sesiones`,
  `rutinas`, `ejercicios` y `auditoria`. Una ruta nueva en esos blueprints queda
  auditada sin que nadie lo recuerde. Las sesiones y rutinas se asocian al paciente
  dueño (también cuando el acceso es denegado).
- **Qué guarda:** fecha, usuario (id, nombre y rol), acción, método, ruta **sin query**,
  paciente, código HTTP, resultado (`ok`, `fallido`, `denegado`, `bloqueado`, `error`),
  IP y agente. En un login fallido, el usuario que se intentó (nunca la contraseña).
- **Qué NO guarda:** contraseñas, cuerpos de formularios ni textos de búsqueda.
- **Tabla `Auditoria` de solo agregar** (`20261021120000_auditoria_accesos.sql`): RLS
  sin políticas; a `service_role` solo `select`/`insert`; trigger que rechaza
  `UPDATE`, `DELETE` y `TRUNCATE` aun para el superusuario. Verificado en Supabase local:
  `anon` 401, `UPDATE`/`DELETE` con la clave de servicio 403, `DELETE`/`TRUNCATE` como
  `postgres` bloqueados por el trigger.
- **Pantalla `/auditoria`** (solo Administrador, en el menú): filtros por usuario,
  paciente, resultado y fechas, paginada, del más reciente al más antiguo. Consultarla
  también queda auditado, y el intento de un kinesiólogo queda como `denegado`.
- Si escribir el registro falla, la petición del usuario no falla (queda en el log).
  Además cada evento sale por el logger `auditoria` a la salida estándar.
- Tests: `tests/test_auditoria.py` (26) y 3 de integración de la tabla en
  `tests/test_seguridad.py` (requieren `SUPABASE_TEST_SERVICE_KEY`, que el CI entrega).
  El test de CSRF ahora excluye la tabla `Auditoria`: un POST rechazado no cambia datos
  de negocio pero sí deja su registro.

**Límites y decisiones que quedan abiertas**
- **Retención:** la IP y el nombre de usuario son datos personales. Hay que definir con
  el cliente cuánto tiempo se conservan y quién purga; la aplicación no puede borrar.
  Purgar es una operación administrativa (deshabilitar el trigger).
- **No es a prueba de un administrador de base de datos:** quien tenga acceso de
  superusuario puede quitar el trigger. Para una garantía mayor hay que enviar el logger
  `auditoria` a un almacén externo de solo escritura.
- Registra la *acción* y su resultado HTTP, no el contenido de los cambios (qué campo
  cambió de qué a qué). Para eso haría falta guardar el valor anterior de la ficha.
- El `resultado` refleja la respuesta HTTP; un POST que vuelve a mostrar el formulario
  con errores de validación (200) figura como `ok`, salvo en el login.
- No audita el canal WebSocket de la cámara (no maneja datos de pacientes) ni las
  redirecciones de rutas antiguas.
- La escritura es síncrona (una inserción por petición auditada).
- La base local de desarrollo conserva dos filas de prueba que ya no se pueden borrar
  (efecto buscado de la tabla de solo agregar).

## 2026-10-21 — push1.mp4: la referencia de «4 repeticiones» no era válida

Se investigó el supuesto «sobreconteo de flexiones» del CI. **Resultó ser lo contrario:
el motor subcuenta, y el valor de referencia de 4 estaba mal.** No se modificó el motor.

- **Qué hay en el video** (hoja de contacto cada 0,5 s, `docs/ablacion/push1_hoja_de_contacto.jpg`):
  es un compilado de variantes (carteles «Narrow», «Staggered», «Archer», «Hand Release
  Push Ups»). Los primeros ~185 cuadros son la persona arrodillada hablando a cámara.
  Después hay **más de 14 flexiones** (fondos visibles en los cuadros ~210, 240, 270, 315,
  345, 390, 575, 615, 654, 696, 767, 870, 885, 930, 945, 975, 990, 1005).
- **Precisión del motor: ninguna repetición contada es falsa.** Cada uno de los 6 ciclos
  que cuenta contiene al menos un fondo real (13 en total). Los dos «extra» de este
  entorno (cuadros 654 y 696/767) son flexiones reales, de ~86° de codo.
- **El motor subcuenta por diseño:** cierra una repetición solo si el codo vuelve a
  ≥ 150° (extensión completa). La persona encadena flexiones sin extender del todo (picos
  de 117–147° entre una y otra), así que varias flexiones válidas quedan fuera: en los
  cuadros 190–403 hay ~6 flexiones y se cuenta 1; en 850–1010 hay ~8 y se cuentan 2.
- **Por qué la referencia de 4 era engañosa:** `scripts/verificar_conteo.py` arma el
  montaje solo con los fondos que el propio motor detectó, así que comprueba que lo
  detectado sea real (precisión), no que no falte nada (cobertura). «4 flexiones reales»
  nunca se contó sobre el video.
- **Lo que sigue siendo válido:** la reducción de jitter del filtro (19–50 %) y que sin
  filtro el conteo se infla con falsos positivos (14); y el 8 de `squat2.mp4`, que sí se
  verificó a mano (8 sentadillas profundas con extensión completa; `squat2_hoja_de_contacto.jpg`).
- **Decisión pendiente (clínica, no técnica):** ¿una flexión sin extensión completa del
  codo cuenta? Exigirla es defendible en rehabilitación (rango completo); aflojarla
  (p. ej. subir la tolerancia a ~120–130°) cuenta más flexiones pero acepta repeticiones
  parciales. Cualquiera de las dos exige calibrar con más sujetos y que el cliente la defina.
- Tests: se retiró el `xfail` que afirmaba un sobreconteo inexistente. Ahora se exige
  que el conteo quede entre 4 y 8, que no se cuente nada en la introducción arrodillado
  y que las flexiones de mayor recorrido sigan contándose.
- **Documentos que repiten la cifra y conviene revisar:** `docs/ablacion/resultados.md`,
  `docs/ablacion/analisis_l2_l3.md` (con nota de corrección) y, fuera de este repositorio,
  los generadores del paper y de las presentaciones de cierre en `proyectoVision/paper/`.

## 2026-10-21 — Deuda visual: ejercicios y cámara al sistema de diseño

`listarEjercicios.html`, `editarEjercicio.html` y `cam.html` seguían con el diseño
anterior (Bootstrap suelto, fondo animado, varios `h1`, alertas propias). Ahora usan
`layouts/base.html` y los componentes del sistema (`page_header`, `form_field`,
`data_table`, `confirm_modal`).

- **Ejercicios:** formulario compartido `_formEjercicio.html` (alta y edición); los
  errores salen junto al campo y conservan lo escrito (antes: aviso + redirección que
  perdía lo digitado); mensajes de éxito (antes «eliminado» salía como alerta roja).
  Tabla responsiva con tarjetas en móvil.
- **Dos errores reales corregidos en el camino:** (1) editar un ejercicio **reiniciaba
  su limitación a 1** porque el formulario la enviaba fija; ahora se conserva; (2) las
  listas «Elige una dificultad/tipo» enviaban ese texto como valor si no se elegía nada;
  ahora van vacías. Los valores antiguos fuera del catálogo («Fuerza», «Básico» del
  seed) se conservan como opción en vez de perderse al guardar. El formulario ya no
  envía el autor (el servidor lo ignoraba).
- **Cámara:** un solo `h1` (había tres), todos los controles con etiqueta (el selector de
  ejercicio y de cámara no la tenían), botón de pantalla completa con nombre accesible,
  estado y alertas en regiones `aria-live`. `camara.js` solo reescribe el estado y las
  alertas cuando cambian: antes lo hacía en cada frame y un lector de pantalla lo habría
  repetido sin parar. Los ids que usa el JS no cambiaron.
- **Limpieza:** se eliminaron `kineLayout`/`adminLayout` y la opción `auto_flash`, los
  tres CSS heredados (`styles.css`, `404.css`, `footer.css`; todos sus selectores estaban
  sin uso) y diez imágenes de `static/assets/` sin ninguna referencia (incluidos los
  logos de SENAMA). Siguen en el historial de git.
- **Barra de navegación:** al sumar «Auditoría» el administrador tenía 4 ítems y el menú
  de usuario desbordaba ~23 px a 774 px de ancho; en tablet ahora solo se muestra el
  avatar (el nombre sigue en el `aria-label`).
- Verificado en Chrome: las tres pantallas y el alternador de vistas; sin desborde
  horizontal a 360 px ni a 768 px (páginas de ejercicios, edición, cámara, auditoría,
  usuarios e inicio de administrador). **No se probó con una cámara real** (pide permiso
  del navegador): la parte en vivo solo se comprobó a nivel de estructura y ids.

## 2026-10-21 — Rama renombrada: `proyecto4-senama` → `proyecto4-hogar-de-cristo`

SENAMA fue el cliente del proyecto de 2023, no el de Proyecto 4 (Hogar de Cristo). Se
renombró con la función de GitHub (`branches/.../rename`), que conserva el historial y
redirige las URL de la rama vieja; el commit no cambió (`6da656a`). No había PR abiertos
ni protección de rama, y el CI (`proyecto4-*`) sigue disparándose con el nombre nuevo.
Quien tenga el repo clonado debe actualizar su copia:
`git fetch --prune && git branch -m proyecto4-senama proyecto4-hogar-de-cristo && git branch -u origin/proyecto4-hogar-de-cristo`.

## 2026-10-22 — HU-01: ejercicios dentro de una rutina

Antes las rutinas se creaban vacías (la pantalla solo listaba el catálogo). Ahora un
kinesiólogo arma la rutina: agrega, quita y reordena ejercicios de la biblioteca.

- **Datos** (`20261022100000_rutina_ejercicios.sql`): tabla `RutinaEjercicios` con `id`
  propio, `fk_id_rutina`, `fk_id_ejercicio` y `orden`. La clave no es (rutina, ejercicio):
  **el mismo ejercicio puede repetirse**. `orden` va en pasos de 10 y mover un ejercicio
  entre dos vecinos cambia **una sola fila** (p. ej. 15); solo se renumera la rutina
  cuando no queda hueco. Borrar la rutina o el paciente borra sus filas (cascada).
  Borrar un ejercicio de la biblioteca que esté en una rutina lo **rechaza la base**
  (`on delete restrict`) y la aplicación avisa antes («está en N rutinas»), para no
  vaciar en silencio las rutinas de los kinesiólogos. RLS activo, igual que el resto.
- **Código:** repositorio (`listar_ejercicios_de_rutina`, `agregar…`, `quitar…`,
  `fijar_orden…`, `renumerar…`, conteos), servicio puro `app/services/rutinas.py`
  (`plan_mover`, `orden_siguiente`), formularios WTForms (`app/forms/rutinas.py`) y tres
  rutas POST (`agregar_ejercicio`, `quitar_ejercicio`, `mover_ejercicio`).
- **Permisos:** solo el kinesiólogo dueño del paciente (403 para otro, 403 para el
  administrador); un ítem que no pertenece a la rutina de la URL da 404 aunque la
  rutina sea propia. Todo queda en la auditoría con el paciente.
- **Pantalla** `seleccionar_ejercicio`: «En esta rutina» (lista numerada con Subir,
  Bajar y Quitar, cuyos nombres accesibles incluyen el ejercicio y la posición) y la
  biblioteca con «Agregar». La ficha del paciente muestra «Ejercicios (N)» por rutina.
- **Pruebas:** `tests/test_rutina_ejercicios.py` (26, una o más por criterio de
  aceptación) y `tests/test_integracion_rutinas.py` (6, contra Postgres real: repetición,
  cascadas, restricción y el repositorio con el cliente real de Supabase).
- Pendiente de Jira: marcar HU-01 (el backlog vive en Jira; no se actualiza desde aquí).

## 2026-10-22 — HU-03: la cámara evalúa el ejercicio real de la rutina

Antes `cam.html` fijaba el ejercicio en el navegador y el servidor aceptaba el que dijera
el cliente. Ahora la evaluación nace de un ejercicio de la rutina y el servidor decide.

- **Catálogo → motor** (`20261022110000_ejercicio_evaluacion_camara.sql`): cada ejercicio
  de la biblioteca tiene `tipo_evaluacion` (`squat`, `pushup`, `sit_to_stand`,
  `knee_extension` o vacío) con `check` en la base. El administrador lo elige en el
  formulario de ejercicios; los dos del seed quedaron asociados. Un test comprueba que
  esa lista y `EJERCICIOS_VALIDOS` del motor no se desalineen.
- **Ruta** `/rutina/<id>/ejercicios/<id_item>/evaluar`: el `id_item` ya fija rutina,
  paciente y ejercicio, así que no hay parámetro que cambiar para evaluar otro (un ítem
  de otra rutina da 404; rutina ajena, 403). Si el ejercicio no tiene movimiento
  asociado, avisa y vuelve a la rutina. La rutina muestra «Evaluar» solo cuando se puede.
- **Token firmado** (`app/services/evaluacion.py`, `itsdangerous`, vigencia 6 h): ata
  usuario, paciente, rutina, ejercicio y tipo. El canal de tiempo real lo exige y toma
  el tipo **del token, no del navegador**; token inválido, vencido o de otro usuario
  → «La sesión de evaluación no es válida». El selector de ejercicio queda fijo.
  Es también lo que HU-04 necesita para guardar el resultado con el paciente correcto.
- **Modo libre** (`/video_template`, «Tiempo real»): se conserva para probar la cámara,
  con aviso de que no se asocia a ningún paciente ni se guarda.
- `app/functions.py` y `EjercicioSession` **no se tocaron**.
- Verificado en Chrome contra el servidor: con token válido y tipo falsificado en el
  mensaje, la sesión usó el del token; con el token alterado se rechazó.
- Pruebas: `tests/test_evaluacion_camara.py` (36; los cuatro movimientos, permisos,
  token, formulario del administrador y el canal con un cliente Socket.IO de prueba) y
  2 de integración contra Postgres real.
- No probado: el flujo con una cámara real (pide permiso del navegador).

## [2026-10-22] HU-04: guardar el resultado de una evaluación con cámara
- **Qué:** cada sesión de cámara ligada a una rutina deja una fila en `Registros` con
  paciente, rutina, ejercicio, repeticiones, duración, repeticiones incompletas,
  movimientos bruscos y alertas de asimetría (contados como *episodios*, no como cuadros,
  para no depender de los fps), rango medio, asimetría máxima y motivo de fin
  (`finalizada` con el botón Detener; `desconexion` al cerrar la pestaña o cortarse la red,
  que guarda lo realizado hasta ese punto).
- **Idempotencia:** `sesion_camara` (uuid por sesión) con índice único parcial; finalizar y
  desconectar, o un reintento, no duplican. Si la base falla se reintenta al desconectar.
  Una sesión sin persona a la vista no se guarda; el modo libre tampoco.
- **Dónde:** migración `20261022120000_registros_evaluacion.sql`; `app/services/resumen_sesion.py`
  y `registros.py`; `app/repositories.py`; `app/socket_events.py` (evento `finalizar_sesion`
  con acuse); `app/static/js/camara.js` (Detener espera el acuse hasta 2 s); auditoría
  `evaluacion.guardada`. `functions.py` no se tocó.
- **Limitación conocida:** una reconexión automática de Socket.IO crea otra sesión, así que
  guarda la parcial anterior y abre un registro nuevo (dos filas).
- **Pruebas:** `tests/test_registro_evaluacion.py` (15) y `tests/test_integracion_registros.py`
  (3, Postgres real: unicidad, check de motivo, cascada). Suite: 583 pasan, ruff limpio.
  Verificado de punta a punta contra Supabase local (token real, 4 cuadros, finalizar):
  1 registro y 1 evento de auditoría.
- **No probado:** el botón Detener en un navegador con cámara real (solo validado la sintaxis de `camara.js`).
- No se construye vista de resultados (historias de evolución).

## [2026-10-22] HT-04: construcción de la imagen en el CI y estado visible
- **Imagen:** nuevo job «Imagen del contenedor» (`docker/build-push-action`, caché de GitHub
  Actions, sin publicar). Prueba de humo: el motor de visión carga dentro de la imagen (modelo y
  librerías nativas) y la app arranca y responde `GET /login` 200.
- **Brecha corregida:** el job de base de datos no corría `tests/test_integracion_registros.py`
  (HU-04); ahora toma `tests/test_integracion_*.py` por patrón.
- **Reproducibilidad:** `ubuntu-24.04` fijo (ubuntu-latest migra a 26 y cambia los paquetes del
  sistema); CLI de Supabase fijada en 2.109.0, la misma de desarrollo; acciones actualizadas a sus
  versiones con Node 24 (checkout v7, setup-python v7, upload-artifact v7, setup-cli v3).
- **Imagen más liviana:** `.dockerignore` deja fuera pruebas, documentos, migraciones, scripts,
  configuración del CI y cachés (no se usan al ejecutar).
- **Portada:** indicadores del CI de `main` y de la rama de desarrollo en el README.
- Verificado en local: `docker build` y las dos pruebas de humo (el `curl` necesita
  `--retry-all-errors`: mientras gunicorn arranca, Docker acepta y corta la conexión).
- **Pendiente:** proteger `main` (ver la entrada del cierre del sprint).

## [2026-10-22] HT-03: pruebas del motor con poses sintéticas
- **Generador** `tests/vision/sintetico.py`: arma los 33 puntos con el ángulo articular pedido
  (en píxeles de 640x480, error < 0,5°) y reemplaza solo la detección de MediaPipe; el resto del
  motor es el real. No necesita modelo ni video: corre en ~3 s dentro de la batería normal.
- **Pruebas** `tests/vision/test_motor_sintetico.py` (56): conteo de los 4 ejercicios (con y sin
  filtro OneEuro), recorrido que no llega al umbral, nada antes de validar la postura, una prueba
  dedicada por alerta (movimiento brusco, asimetría, repetición incompleta, errores de forma) y
  la máquina de estados completa. Con `hypothesis` (determinista): profundidad, ritmo y pausas al
  azar, el conteo es siempre el número de ciclos.
- **Se verificó que las pruebas detectan cambios:** al alterar en memoria cada umbral del motor
  (asimetría, velocidad, rango mínimo, inclinación de tronco, cuadros para armar, gracia al
  perder a la persona) falla al menos una prueba.
- **HALLAZGO:** la alerta de «repetición incompleta» no puede activarse en flexión, sit-to-stand
  ni extensión de rodilla: para contar, el motor exige cruzar dos umbrales cuya distancia ya
  supera el rango mínimo (150-90=60>40, 160-100=60>50, 160-110=50>40). En sentadilla solo se
  activa si la persona no se vuelve a estirar entre repeticiones. Una repetición poco profunda no
  se cuenta ni se marca. Queda escrito como `xfail` estricto contra el criterio del backlog;
  `app/functions.py` no se tocó. Es una decisión clínica pendiente (consecuencia: la columna
  `repeticiones_incompletas` de HU-04 queda casi siempre en 0).
- **Tiempo:** la batería completa del motor (videos + sintéticas + unitarias) tarda 51 s en local;
  los videos, 43 s en el CI.

## [2026-10-22] HU-04 (cierre): verificación en navegador real
- **Cerrar la pestaña** (`beforeunload`) ya no intenta esperar el acuse: corta la conexión y el
  servidor guarda como `desconexion`, siempre igual.
- **Arnés de punta a punta** `tests/e2e/` (Playwright con el Chrome instalado, sin descargar
  navegadores): cámara falsa que reproduce `squat2.mp4` (escalado a 640x480 sin deformar), la
  app real con gunicorn y la base local. Se activa con `E2E=1 pytest tests/e2e`; dependencias en
  `requirements-e2e.txt`; no corre en el CI.
- **Resultado (Chrome 154):** Detener muestra «Resultado guardado (N repeticiones)» y deja un
  registro `finalizada` con las mismas N repeticiones; cerrar la pestaña tras contar deja un
  registro `desconexion`. Quedan además cubiertos el token, el canal y la base reales.
- Hallazgo del arnés: la política de seguridad de la app prohíbe evaluar texto como código, así
  que las esperas se hacen desde Python (no con `wait_for_function`).
- Suite: 635 pasan (4 `xfail` del hallazgo de HT-03), ruff limpio.

## [2026-10-22] HT-27: medir el caudal real de una sesión
- **Instrumentación:** el cliente, con `?medir=1`, registra por cuadro bytes enviados, tiempos de
  captura/ciclo/backend (solo números; se descarga como JSON al detener). El servidor cuenta
  bytes por conexión y deja una línea de resumen al cerrarla.
- **Registro de eventos (resto de HT-05):** `app/logs.py` + `LOG_NIVEL`; el `print` de
  diagnóstico de fps pasó a `logging`. Antes los registros de auditoría con nivel INFO no se veían.
- **Medición:** `tests/e2e/test_caudal.py` (Chrome real + cámara falsa + Toxiproxy en Docker
  para emular subida y latencia, también en WebSocket) y `scripts/analizar_caudal.py`;
  resultados en `docs/caudal/`. `scripts/estimar_alternativas_caudal.py` estima las tres
  alternativas con el motor real.
- **Conclusiones (detalle en `docs/medicion_caudal.md`):** el envío es parar-y-esperar, así que
  la latencia limita más que el ancho de banda (fibra con 20 ms: 14 fps; ADSL 3 Mbps: 4 fps; 1 Mbps:
  2 fps). Video comprimido reduce ~35× y mantiene el conteo; el recorte ahorra poco o pierde
  repeticiones. **Hallazgo:** el motor arma el conteo por *cuadros*, no por tiempo
  (`POSTURA_FRAMES_ESTABLES = 8`): con la mitad de los cuadros no llega a armar ni una vez.
- **Pendiente:** contrastar con una conexión domiciliaria real (criterio de HT-27).

## [2026-10-22] Cambio de nombre: Adult-Trainer pasa a llamarse Kinemira
- Se reemplazó el nombre en el código, la configuración (Docker, CI, compose), el README, los
  comentarios y estos documentos; el repositorio de GitHub pasó a `dujuu/kinemira` (GitHub
  redirige los enlaces antiguos). Las entradas anteriores de esta bitácora se reescribieron con
  el nombre nuevo, aunque en su fecha el proyecto aún se llamaba Adult-Trainer.
- Se conserva «GerontoApp-Modular», que es el nombre de la carpeta y del código original de 2023.

# Sprint 2

## [2026-10-23] HT-06: modelo de datos con trazabilidad e integridad
- **Migración** `20261023100000_modelo_datos_ht06.sql`: `creado_en` y `modificado_en` en las tablas
  clínicas (la modificación la mantiene la extensión estándar `moddatetime`); `creado_por` en
  pacientes, rutinas y sesiones (el alta guarda quién la hizo); **borrado lógico** de pacientes
  (`activo`, `inactivado_en`, `inactivado_por`); índices del historial y la evolución.
- **Integridad:** un usuario con pacientes ya no se puede borrar (antes la cascada borraba sus
  pacientes); un ejercicio con resultados guardados tampoco (la pantalla lo avisa).
- **Comportamiento:** «Eliminar paciente» marca la ficha como inactiva y conserva su historial
  (la ficha clínica se conserva; Ley 20.584). Una ficha dada de baja ya no se lista ni se abre (404).
  La aplicación dejó de hacer `DELETE` sobre pacientes.
- **Pruebas:** 4 contra Postgres real (marcas de fecha, check de baja, restricciones) y las de
  pacientes ajustadas al borrado lógico.

## [2026-10-23] HU-06: limitación física del paciente desde un catálogo
- **Migración** `20261023110000_catalogo_limitaciones.sql`: `Limitaciones` pasa de dos casillas
  (silla de ruedas, sin brazos) a un catálogo con `nombre` único (sin distinguir mayúsculas),
  `descripcion` y `activa`. Los datos existentes se traspasan por nombre y los ids no cambian;
  todo paciente exige una limitación (`not null`; los sin dato quedan como «Ninguna»). Ampliar
  el catálogo es un `INSERT`, sin tocar el esquema.
- **Formulario:** alta y edición del paciente piden la limitación con un `SelectField` de WTForms
  cuyas opciones salen del catálogo vigente (una inexistente, inactiva o vacía se rechaza). Deja de
  guardarse el valor fijo `1`. La ficha muestra la limitación.
- **Redirección rota:** guardar la edición de un paciente redirige a su ficha (ya estaba corregido;
  ahora hay una prueba que lo fija).
- **Pruebas:** 6 de la aplicación y 2 contra Postgres real (catálogo ampliable y nombre único;
  limitación obligatoria).

## [2026-10-23] HU-37, HU-07 y HU-02: biblioteca de Otago, búsqueda y edición de rutinas
- **Biblioteca del Programa de Ejercicios de Otago** (migración `20261023120000_catalogo_otago.sql`):
  los 22 ejercicios del programa (5 de flexibilidad/calentamiento, 5 de fortalecimiento, 12 de
  equilibrio) más el plan de caminata, con instrucciones en español y su fuente. Fuentes: manual
  original (Campbell y Robertson, ACC/Universidad de Otago, 2007; Tablas 3 y 4) y el folleto en español
  de la Universidad de Carolina del Norte (v2, 2024). La **Tabla 4** (dosis por nivel A-D) queda como
  datos en `EjercicioNiveles` (30 filas). Cada ejercicio declara su unidad (repeticiones, segundos,
  pasos, minutos, vueltas), si se hace por lado y si usa pesa de tobillo. Dos son evaluables por cámara
  (frente de la rodilla → extensión de rodilla; sentarse y pararse). Los ejercicios de ejemplo del seed
  (sentadilla y flexión de brazos) no son de Otago y salieron del seed.
- **Categorías** (`tipo`): flexibilidad, fortalecimiento, equilibrio y caminata, con restricción en la base.
- **HU-37, alta de ejercicios:** categoría e instrucciones obligatorias, unidad, cantidad habitual y
  casillas «por lado» y «con pesa»; mensajes de error por campo; el ejercicio sin movimiento del motor
  queda marcado «No evaluable por cámara». Se quitó el valor fijo de limitación y el campo «dificultad»
  (la dificultad la dan los niveles de Otago). El alta de pacientes ya guardaba autor y fecha (HT-06).
- **HU-07, búsqueda** (`20261023130000_busqueda_ejercicios.sql`): columna generada `busqueda` (nombre +
  grupo muscular, sin tildes ni mayúsculas) con índice de trigramas (`pg_trgm`, `unaccent`); la app
  normaliza el texto igual. Filtros por categoría y texto combinables, en la biblioteca del administrador
  y al armar una rutina. Categoría inválida se ignora.
- **HU-02, editar rutina:** `/rutina/<id>/editar` (la ruta estaba comentada desde el prototipo) sobre
  el repositorio nuevo; el formulario se comparte con el de creación. Editar no toca los ejercicios de la
  rutina ni los resultados ya registrados; la rutina no cambia de paciente. Queda auditado.
- Además, el texto del aviso al eliminar un paciente ahora dice la verdad: la ficha se da de baja y su
  historial se conserva.
- **Pruebas:** 30 nuevas de aplicación (alta, validación, filtros, edición) y 4 contra Postgres real
  (biblioteca completa, Tabla 4, búsqueda sin tildes con el índice, categorías válidas).

## [2026-10-23] HU-05: historial de evaluaciones en la ficha del paciente
- **Pestaña «Historial»** en la ficha: lista los resultados que guarda HU-04, del más reciente al más
  antiguo, con fecha y hora, ejercicio (y su categoría), repeticiones, duración y calidad (repeticiones
  incompletas, movimientos bruscos y avisos de asimetría, o «Sin alertas»). Un paciente sin
  evaluaciones muestra un mensaje que explica cómo generarlas, no una tabla vacía.
- **Consulta:** una sola por página, con la unión al ejercicio hecha por PostgREST
  (`Ejercicios(nombre, tipo)`) y el índice `(paciente, ejercicio, fecha)` de HT-06; paginada de a 10.
- **Reutilización:** la paginación quedó en `services/paginacion.py` y en el componente
  `components/paginacion.html`; la auditoría pasó a usarlos (antes tenía su propia copia). El formato
  de cada fila vive en `services/historial.py` (puro, sin Flask).
- **Pruebas:** 16 nuevas (formato, plural de alertas, paginación incluida la página fuera de rango,
  aislamiento entre pacientes, permisos) y 1 contra Postgres real (la unión y el conteo en una consulta).

## [2026-10-23] HU-08, HU-09 y HU-10 (en curso): base de datos y reglas de las cápsulas
- **Migración** `20261023140000_capsulas_y_asignaciones.sql`: tablas `Capsulas` (privadas de su autor),
  `CapsulaEjercicios` (dosis: series, cantidad, descanso, nivel A-D, apoyo, pesa de tobillera) y
  `AsignacionesCapsula` (vigencia y frecuencia semanal). **Guardar y duplicar son funciones SQL**
  (`guardar_capsula`, `duplicar_capsula`, llamadas con `rpc`): una sola transacción, así una cápsula
  se guarda completa o no se guarda. **No solapamiento** por restricción de exclusión (`btree_gist`).
  Una cápsula asignada no se puede borrar. Solo `service_role` ejecuta las funciones.
- **Reglas puras** `services/capsulas.py`: duración estimada con los tiempos del manual de Otago
  (fuerza: 2-3 s subir + 4-5 s bajar; segundos y minutos exactos) y marcadores `[PENDIENTE: validar
  con el kinesiólogo]` para pasos, vueltas y repeticiones de equilibrio/flexibilidad (la estimación se
  muestra «aproximada» mientras use alguno); dosis propuesta desde la Tabla 4; mover y quitar; validación
  contra el catálogo. Formularios en `forms/capsulas.py`.
- **Pruebas:** 22 contra Postgres real (atomicidad, edición fallida, permisos entre usuarios, copia
  profunda, solapamiento, restricciones, funciones cerradas al anónimo).
- **Falta:** repositorio y pantallas (compositor, lista, duplicar, asignar), pruebas de aplicación.

## [2026-10-23] HU-08, HU-10 y HU-09: cápsulas de entrenamiento y su asignación
- **Cápsulas (HU-08):** menú «Cápsulas» para el kinesiólogo; cada una es **privada de su autor** (otro kinesiólogo
  recibe 403; el administrador no entra). El **compositor no usa JavaScript propio**: cada botón (agregar,
  quitar, subir, bajar) envía el formulario con `accion` y el servidor vuelve a pintar lo recibido; nada se guarda
  hasta «Guardar cápsula», que persiste la secuencia final en **una sola operación** (función SQL `guardar_capsula`,
  transacción). Al agregar un ejercicio con nivel A-D la dosis sale de la **Tabla 4 de Otago**. La **duración
  estimada se calcula** (no se pide) con los tiempos del manual; mientras use pasos, vueltas o repeticiones de
  equilibrio se muestra «aproximada» (`[PENDIENTE: validar con el kinesiólogo]`).
- **htmx 2.0.10** (única biblioteca nueva, `static/vendor/htmx/`, licencia Zero-Clause BSD, archivo idéntico al del
  paquete npm) solo evita recargar la página; la política de seguridad no cambia (sin `eval`, sin scripts en línea,
  `selfRequestsOnly`). Sin JavaScript todo funciona igual.
- **Duplicar (HU-10):** copia profunda y atómica (`duplicar_capsula`); la copia nace sin asignar y editarla no toca
  la original. **Eliminar:** no se puede si la cápsula está o estuvo asignada.
- **Asignar (HU-09):** pestaña «Programa» en la ficha: cápsula vigente (la única que «ve» el paciente), formulario
  con inicio, término y frecuencia (3 por semana por defecto, como pide Otago), historial de asignaciones, «Terminar
  hoy» y «Quitar» (solo si aún no empieza). **Una cápsula vigente por paciente:** el servicio avisa con un mensaje
  claro y la base lo garantiza con una restricción de exclusión; si dos asignaciones llegan a la vez, se interpreta
  el error `23P01`. Solo se asignan cápsulas propias.
- **Auditoría:** todas las rutas nuevas quedan registradas con el paciente cuando corresponde.
- **Pruebas:** 56 de aplicación (reglas puras, pantallas, permisos, validación fila por fila, falla de la base,
  htmx), 23 contra Postgres real y 3 en Chrome real (componer con htmx sin recarga y sin violaciones de la
  política de seguridad, reordenar, guardar, duplicar, asignar y terminar).

## [2026-10-23] Seguridad del código: gitleaks, semgrep y matriz de controles
- **CI:** dos jobs nuevos. **gitleaks** revisa todo el historial (43 commits) y **semgrep** (reglas Flask, Python y
  OWASP Top 10) revisa el código: 0 hallazgos de semgrep al incorporarlo. Ya existían ruff, bandit y pip-audit.
- **Hallazgo de gitleaks:** la historia conserva una clave `anon` de Supabase del proyecto original de 2023 (commit
  `01e7b5a1`, `app/__init__.py`). El código actual ya no la contiene y ese proyecto dejó de existir; queda registrada en
  `.gitleaksignore` con su justificación, y se recomienda rotarla si el proyecto antiguo siguiera activo. La clave falsa
  de las pruebas se exceptúa en `.gitleaks.toml`.
- **`docs/seguridad_controles.md`:** matriz de controles (qué hace el código, dónde y con qué prueba) alineada con ISO/IEC
  27001:2022 (Anexo A) y verificada contra OWASP ASVS 5.0, con el estado de cada uno y lo que queda abierto. No es una
  certificación.

# Sprint 3

## [2026-10-23] Transporte de la cámara compartido (base de HU-15 y HU-17)
- **`static/js/nucleo/transporte.js`:** la captura de la cámara, la conexión por WebSocket y el bucle de envío de
  cuadros salieron de `camara.js` (944 líneas pensadas para el kinesiólogo) a un módulo propio que también usará la
  pantalla de la persona mayor. No dibuja nada: avisa con funciones (`onFrame`, `onSesionLista`, `onCamaraPerdida`...)
  y cada pantalla decide qué mostrar. Nuevo: `iniciarSesion()` (la serie siguiente por la misma conexión, con los
  cuadros pausados hasta que el servidor confirma) y `finalizarSesion()` (espera el acuse del guardado).
- **Sin cambio de comportamiento, comprobado:** las pruebas en Chrome de HU-04 (Detener con acuse y cerrar la
  pestaña) pasan igual, y la medición de caudal da lo mismo que antes (19,3 fps y 34,5 KB por cuadro, sin límite de
  red). `camara.js` quedó en lo suyo: overlay, panel y voz.
- **Pruebas de JavaScript sin dependencias:** `node --test tests/js` (el ejecutor que trae Node), con un socket, un
  canvas y un video falsos: 10 pruebas (un cuadro a la vez, pausa entre series, acuse del guardado, errores de cuadro,
  cierre limpio, reinicio). `tests/test_javascript.py` las incluye en la batería de pytest.

## [2026-10-24] HU-12: acceso de la persona mayor (rol «Paciente»)
- **Cuenta y rol:** nueva migración `20261024100000`: el rol `Paciente` vinculado a su ficha (`fk_id_paciente`, única;
  rol y ficha se exigen mutuamente) y la tabla `AccesosPaciente`. La cuenta la crea el kinesiólogo desde la ficha
  (pestaña Programa → «Generar acceso»); el administrador no la ve ni la gestiona; su contraseña es azar que nadie conoce
  y por `/login` responde igual que una clave mala.
- **Código personal en vez de usuario y contraseña** (sin segundo factor, por decisión del documento de requisitos,
  RFN-2): 10 caracteres de un alfabeto de 31 sin letras ambiguas (~49,5 bits, `secrets`), que se escribe o llega como
  enlace. De cada código **solo se guarda su huella** (HMAC-SHA256 con una clave derivada del secreto del servidor):
  un volcado de la base no permite calcularlos. Se muestra **una sola vez** (modal de resultado, sin caché), caduca a
  los 180 días, se deja sin efecto o se regenera (el nuevo anula el anterior), y hay uno activo por paciente.
- **Ingreso** (`/ingreso`, `/ingreso/<código>`): el enlace saluda («Hola, María») con **un solo botón**; recién al pulsarlo
  se inicia la sesión (abrir un enlace, p. ej. la vista previa de un mensaje, no entra). Un único mensaje de error para
  código inexistente, caducado, revocado, ficha dada de baja o cuenta inactiva; límite de 10 intentos por minuto y 60 por
  hora por IP (`LIMITE_INGRESO_IP`); nunca se registra el código. Dar de baja la ficha cierra también su sesión.
- **Sesión pensada para una casa:** `session.permanent` más la cookie «recordarme» de 30 días; así el modo estricto de
  Flask-Login no cierra la sesión cuando cambia la IP o el navegador (las cuentas clínicas siguen en modo estricto).
- **Alcance, comprobado por barrido:** las rutas de la persona mayor (`/mi/...`) no llevan ningún id de paciente en la URL;
  una prueba abre **todas** las rutas del sistema (GET y POST) con su sesión y exige que ninguna responda con éxito.
  El barrido encontró dos rutas abiertas a cualquier sesión (`/perfil` y el modo libre de la cámara), ya restringidas.
- **Pantallas base (HU-16):** layout propio sin Bootstrap (`layouts/paciente.html`, `paciente-app.css`) con tokens
  `--px-*` en `tokens.css`: texto de 24 px, botones de 72 px, contraste mínimo calculado de 7:1.
- **Pruebas:** 38 de aplicación y 7 contra Postgres real (rol y ficha, una sola cuenta, un solo código activo, huella
  única, caducidad, cascada y tablas cerradas al anónimo).

## [2026-10-24] HU-13, HU-14, HU-15 y HU-17: el recorrido de la cápsula
- **Inicio de la persona mayor (HU-13):** «Ejercicio 2 de 6» como dato principal (número sobre total, sin barras ni
  porcentajes), la secuencia completa con el ejercicio actual marcado, y un mensaje claro si no hay cápsula vigente o si ya
  terminó por hoy. El avance sale de lo que ya hizo hoy (series completas guardadas).
- **Tres tipos de paso** (hallazgo: el motor solo cuenta 2 de los 22 ejercicios de Otago): con **cámara** (el motor cuenta
  y el paso termina al llegar al objetivo), de **tiempo** (cuenta regresiva) y **declarado** («Terminé»). Cada serie se guarda
  con su `medicion` (`camara`, `tiempo` o `declarada`): lo medido por el sistema nunca se mezcla con lo que dijo la persona.
  Si la cámara no se puede usar, el ejercicio sigue como declarado con un aviso en lenguaje simple. En los ejercicios «por
  lado» la cámara cuenta ambos lados juntos (el objetivo es el total) y los demás se hacen un lado y luego el otro.
- **Máquina de estados del recorrido (HU-15),** aparte de la del motor (`static/js/capsula/maquina.js`): presentando,
  ejecutando, descansando, terminada y detenida. Es **pura** (recibe el instante en cada llamada): el descanso y la cuenta
  regresiva se calculan por **marca de tiempo**, así siguen correctos aunque la ventana pierda el foco (un solo `tick`
  tardío basta). El descanso se puede extender (+30 s, hasta 3 veces, sumado a lo que falta) y se puede detener en
  cualquier momento sin perder lo realizado (la serie con cámara en curso se guarda como en HU-04).
- **Ejecutor** (`capsula/ejecutor.js`): une la máquina, el transporte de la cámara y el servidor; lo usan igual la persona
  mayor y el kinesiólogo. Cada serie pide al servidor un **token firmado** (ata paciente, cápsula, ejercicio, serie y modo; el
  navegador no elige qué se mide); las series sin cámara se guardan con otro llamado que **no acepta ningún valor del
  navegador** (se guarda lo pedido) y, en las de tiempo, exige que haya pasado al menos el 80 % del tiempo desde que el
  servidor emitió el token.
- **Video (HU-14):** si el ejercicio tiene uno propio (`static/videos`) se muestra antes, sin sonido y con «Saltar el video»;
  si no tiene, o el archivo no existe, o es una dirección externa (la política de seguridad no la deja reproducir), el
  recorrido sigue sin error. Hoy ningún ejercicio de Otago trae video: **[PENDIENTE: que el cliente los entregue,
  con subtítulos]**.
- **Sesión supervisada (HU-17):** `/paciente/<id>/supervisada` conduce la misma cápsula con el mismo ejecutor, con los
  controles en manos del kinesiólogo (comenzar, terminó, más tiempo, saltar ejercicio, detener) y el detalle técnico que a
  la persona no se le muestra (ángulo, estado de la detección, alertas). Se guarda igual, marcado `supervisado`; lo saltado
  no se guarda.
- **Base de datos:** migración `20261024110000`: los resultados llevan cápsula, ejercicio de la cápsula, asignación, `modo`,
  `medicion` y repeticiones objetivo (`on delete set null`: borrar o editar la cápsula no borra el historial).
- **Pruebas:** 55 de aplicación, 32 de JavaScript sin navegador (máquina y ejecutor con transporte, servidor y reloj
  falsos) y 14 contra Postgres real; en Chrome real (cámara falsa con el video de sentadillas): el flujo completo de la
  persona mayor, detener a mitad de una serie con cámara y la sesión supervisada.

## [2026-10-24] HT-07 y HU-16: criterio de accesibilidad verificable
- **Estándar:** WCAG 2.2 AA en todo el recorrido de la persona mayor, con contraste mejorado de 7:1, texto base de 24 px,
  objetivos de 72 px y como máximo dos acciones por pantalla (`docs/accesibilidad.md`); criterio de aceptación de HU-12 a HU-17.
- **Verificación automática:** `tests/test_accesibilidad_paciente.py` (calcula contraste y tamaños sobre los tokens y sobre cada
  regla del CSS, cuenta acciones por pantalla, revisa etiquetas y busca vocabulario técnico en HTML, JavaScript y mensajes) y
  **axe-core en Chrome real** en cada pantalla (`axe-playwright-python`, solo de pruebas). Nuevo job del CI «Pruebas de
  navegador» (Chromium, Supabase y cámara falsa): también corre las pruebas de HU-04 y de las cápsulas.
- **Hallazgo de axe:** el texto atenuado sobre el fondo azul del ejercicio actual no cumplía el contraste; corregido.
- **Prueba con una persona mayor real:** pauta en `docs/pauta_prueba_persona_mayor.md`. **[PENDIENTE: realizarla.]**

## [2026-10-25] Sprint 4 — seguridad: HU-29, HT-09 y HU-30 (HU-36 descartada)
- **HU-29, contraseñas derivadas:** el ingreso ya no acepta texto plano. El costo de scrypt es configurable
  (`PASSWORD_SCRYPT_N/R/P`; por defecto el mínimo de OWASP: N=2^17, r=8, p=1, 128 MiB y ~0,3 s por verificación) y un valor
  guardado con otro costo se actualiza solo al ingresar. `flask --app app migrar-contrasenas [--simular]` deriva las claves
  heredadas del prototipo y obliga a cambiarlas en el próximo ingreso (no hay que inventar ni comunicar contraseñas nuevas;
  no imprime ninguna clave). La base lo exige: restricción `usuarios_password_derivada` (creada `NOT VALID` hasta migrar las
  existentes; después `alter table "Usuarios" validate constraint usuarios_password_derivada`). El `seed.sql` trae hashes.
- **HT-09, canal de cámara:** el visitante anónimo ni logra conectarse; con `URL_PUBLICA` el canal acepta solo ese dominio
  (más los de `ALLOWED_ORIGINS`); un mensaje que no son bytes o pasa de 2 MiB se descarta y cada conexión tiene un tope de
  cuadros por segundo (`LIMITE_CUADROS`, por defecto 60; el navegador manda ~20) con la biblioteca `limits`, la misma de
  Flask-Limiter. Prueba con el apretón de manos real de Engine.IO (origen ajeno rechazado). Los límites de ingreso por
  usuario y por IP ya existían; gitleaks revisa el historial (los dos valores de relleno de prueba que marcó quedaron
  registrados en `.gitleaksignore` y ya no tienen forma de secreto).
- **HU-30, acceso por fila:** el servidor firma por petición un JWT de 2 minutos con la identidad (`uid`, `rol`, `pid`) y
  PostgREST aplica las políticas de `20261025110000_rls_por_rol.sql`: la persona mayor solo ve su ficha, su historial y su
  cápsula asignada; el kinesiólogo, sus pacientes y sus cápsulas (privadas); el administrador, las cuentas, la biblioteca,
  la auditoría y la ficha de todo paciente, pero no las cápsulas. **Nadie con identidad de usuario puede leer la
  contraseña** (permiso por columna). Sin identidad la consulta va como `anon`, sin ningún permiso. La clave de servicio
  queda solo para el ingreso, el código de la persona mayor, la auditoría, las decisiones de acceso (para que un paciente
  ajeno siga respondiendo 403) y lo que el servidor guarda tras verificar un token firmado: está a la vista con
  `como_servicio()` en `grep`. Configuración nueva obligatoria: `SUPABASE_ANON_KEY` y `SUPABASE_JWT_SECRET`.
- **Pruebas:** 36 de aislamiento contra Postgres real con JWT firmados como los firma el servidor (cada rol contra cada
  tabla, JWT vencido o con otra clave, la contraseña ilegible, las funciones de cápsula), 5 recorridos de la aplicación
  REAL bajo esas políticas y el recorrido completo en Chrome. Hallazgo al escribirlas: con `INSERT ... RETURNING` una
  política que consulta la propia tabla no ve la fila recién creada; las de Pacientes y Cápsulas se evalúan por columnas.
- **HU-36, segundo factor: descartada por decisión de Juan (22/10/2026).** RFN-2 del documento de requisitos pedía segundo
  factor para las cuentas clínicas; queda como riesgo aceptado, compensado con scrypt, límites de intentos, sesión de 8 h,
  auditoría y ahora políticas de fila. **[PENDIENTE: avisar al cliente y reflejarlo en el documento de requisitos.]**

## [2026-10-25] Sprint 4 — guía de la sesión: HU-18, HU-19, HU-20, HU-21 y HU-22
- **Arquitectura (sin bibliotecas nuevas; la voz es la nativa del navegador):** `nucleo/voz.js` (cola con prioridad: el número
  de la repetición corta lo que se esté diciendo, cada mensaje caduca, uno nuevo de su clase reemplaza al viejo y se
  descarta lo que llegó tarde; voz en español de Chile y si no latinoamericana; velocidad 0,9; si no hay voz, nada falla),
  `guia/interprete.js` (puro: convierte lo que el motor informa en ~20 cuadros por segundo en pocos eventos) y `guia/guia.js`
  (frases + voz + pantalla). Las frases viven en `app/static/datos/frases_guia.json`, una sola fuente para el servidor y
  el navegador. El motor de visión no se tocó.
- **HU-18/HU-20:** anuncia la repetición y el cambio de dirección una vez; una sola corrección a la vez, la más importante
  (movimiento brusco, tronco, alineación, simetría), que solo aparece si la falla se sostiene 0,5 s, se mantiene 3 s antes de
  cambiar o borrarse y no parpadea cuando el valor oscila alrededor del umbral. Todo lo que se dice también queda escrito.
- **HU-19:** una repetición sin ninguna alerta del motor merece refuerzo, una de cada tres seguidas y con frases que rotan; con
  alertas no se felicita. Al terminar un ejercicio el servidor compara con el último día anterior en que lo hizo y
  devuelve la frase en la misma respuesta que confirma que guardó (`services/progreso.py`). Nunca dice «menos que la vez
  pasada»: bajar un día es normal; entonces reconoce que cumplió. Solo compara cosas medidas igual (repeticiones con cámara
  o segundos); lo declarado no tiene número.
- **HU-21:** `/mi/resumen`, página completa del servidor sin script: ejercicios hechos, cuánto de cada uno, comparación simple
  con la vez anterior y mensaje de cierre; sin ángulos ni palabras técnicas, pensada para que la entienda un familiar.
- **HU-22:** la voz se activa por paciente en su ficha (`Pacientes.guia_por_voz`, migración `20261025120000`); en la sesión
  supervisada hay un interruptor que cambia en vivo, sin reiniciar ni perder el contador, y queda guardado. La cámara libre
  recuerda la preferencia en el navegador del box. La persona mayor no tiene botón de silencio (regla de dos acciones).
- **Pruebas:** 77 de JavaScript sin navegador (cola de voz, intérprete con oscilaciones y destellos, guía, ejecutor), pruebas
  de servidor del progreso, el resumen y la preferencia, y en Chrome real con una voz falsa que anota lo dicho: dice el 1 y
  el 2 sin encimarse, el resumen pasa axe-core, el interruptor guarda y la cámara libre lo recuerda.
- **[PENDIENTE: validar las frases con el kinesiólogo y probar la voz en el equipo real de una casa (necesita una voz en
  español instalada).]**

## [2026-10-26] Sprint 5 — seguimiento clínico: HU-23, HU-25 y HU-11
- **HU-23, evolución:** pestaña «Evolución» de la ficha, una serie por ejercicio **y forma de medir** (repeticiones con cámara o
  segundos; lo declarado no tiene número y solo se cuenta en cuántos días se hizo). Por sesión: repeticiones y proporción de
  repeticiones sin alertas (`1 − alertas/repeticiones` sobre los episodios que registra la cámara). Con **menos de tres sesiones solo se
  muestran los datos, sin tendencia**; desde tres se compara el último día con la mediana de los anteriores (±10 % en el valor,
  ±10 puntos en la calidad) y se dice «mejoró», «bajó» o «se mantiene». Gráfico SVG hecho en el servidor, sin script, con su tabla.
- **HU-25, observaciones y ajuste del plan:** observaciones fechadas (hoy, por el servidor) que no se editan ni se borran, solo
  visibles para el kinesiólogo del paciente. **Ajustar el plan** copia la cápsula vigente, cierra la asignación vieja hoy y asigna la copia
  desde mañana (mínimo una semana) en **una transacción** (`ajustar_plan`): el plan anterior y lo que la persona hizo bajo él
  quedan intactos; el kinesiólogo edita la copia. Migración `20261026100000` con sus políticas de fila.
- **HU-11, ejercicio no apto:** tabla `EjercicioIncompatibilidades` que **nace vacía**: la define el cliente y la carga el administrador
  desde el ejercicio (función atómica que solo ejecuta el administrador). Al agregar un ejercicio a una rutina o asignar una cápsula,
  el kinesiólogo recibe el aviso y lo guardado queda guardado; la pestaña Programa mantiene el aviso de la cápsula vigente.
  **[PENDIENTE: que el cliente entregue qué ejercicios no son aptos para cada limitación.]**
- **Pruebas:** reglas puras de la evolución (18), pantallas, políticas y funciones contra Postgres real con JWT firmados (observaciones,
  ajuste atómico y que una lista inválida no deja nada a medias, incompatibilidades), la aplicación real bajo RLS y Chrome con axe.

## [2026-10-26] Sprint 5 — HU-28: funcionar con la conexión del domicilio
- **Implementado** (la opción 2 de la recomendación de HT-27, sin tocar el motor): hasta 3 cuadros en vuelo, calidad JPEG y tamaño de imagen
  que bajan por pasos con la conexión medida en vivo y se recuperan tras 6 s buenos, **sin reducir nunca los cuadros por segundo**; aviso en
  simple a la persona mayor si ya no hay más que hacer. En el servidor los cuadros de cada conexión se serializan (candado por conexión)
  y se descarta lo acumulado. Resultado medido (Toxiproxy): ADSL 4,3 → 16,5 fps y rural 2,0 → 11,5 fps; **el conteo se mantiene hasta
  el perfil «cable» y no en ADSL ni rural** por el re-armado por cuadros del motor: decisión abierta (`docs/medicion_caudal.md`).
  **[PENDIENTE: medición en 2–3 domicilios reales y decidir si el re-armado pasa a tiempo.]**

## [2026-10-26] Sprint 5 — HU-31, HU-33 y HT-08
- **HU-31, publicar con certificado:** `deploy/Caddyfile` y `deploy/docker-compose.prod.yml` (Caddy: certificado automático y renovación
  solos, el canal de la cámara por el mismo dominio, la app sin puertos publicados) y `docs/despliegue.md` con los pasos y cómo comprobar
  cada criterio. Se comprueba la configuración y el comportamiento detrás del proxy (HTTPS forzado, HSTS, cookies `Secure`, sin bucle).
  **[PENDIENTE, no depende del código: el dominio, el servidor con los puertos 80 y 443, la base de producción y la prueba de la cámara
  desde fuera de la red del box.]**
- **HU-33, alertas con repeticiones mal hechas:** `scripts/validar_alertas.py` (reproduce cada video con el motor, cuenta los episodios de
  cada alerta y compara con un manifiesto), `docs/validacion_alertas.md` (qué grabar y cómo) y pruebas. Medido hoy: el **control** `squat2.mp4`
  no dispara ninguna alerta. **[PENDIENTE: grabar los 8 videos; sin ellos no se puede decir que cada alerta dispara cuando corresponde.]**
- **HT-08, documentación técnica:** portada con la puesta en marcha reproducible, `docs/canal_tiempo_real.md` (cada evento, probado contra el
  código), `docs/decisiones_arquitectura.md` (empezando por no modificar el motor, con su porqué) y pruebas que impiden que se desfasen.

## [2026-10-28] Sprint 6 — HU-24, HU-26 y HU-32
- **HU-24, adherencia:** en la pestaña «Evolución» (esperadas contra hechas por semana, de lunes a domingo, recortadas a la vigencia de la cápsula;
  una semana a medias espera una parte proporcional) y en la lista de pacientes (una marca por paciente con texto e icono, no solo color).
  Una **sesión** es un día en que se guardó al menos un ejercicio. La semana en curso se muestra pero no entra al porcentaje, y hacer más de lo
  asignado no pasa del 100 %. Quien nunca entrenó se mide desde que empezó su plan; la actividad anterior a un plan nuevo no lo marca de entrada.
  La lista usa dos consultas para todos los pacientes (función `ultima_actividad_de`, con los permisos de quien pregunta), no una por fila.
  **El umbral de «sin actividad reciente» lo define el cliente:** hoy es configurable (`ADHERENCIA_DIAS_SIN_ACTIVIDAD`) y parte en 7 días.
  **[PENDIENTE: que el cliente confirme cuántos días sin actividad se consideran abandono.]**
- **HU-26, reporte de progreso:** PDF (reportlab) con la identificación del paciente, el profesional a cargo, la fecha de generación, el plan,
  la adherencia, la evolución por ejercicio, el historial de sesiones por día y las observaciones. Solo el kinesiólogo a cargo lo descarga
  (403 para otro kinesiólogo, el administrador y la persona mayor); cada página lleva a quién pertenece y que es confidencial; se entrega como
  adjunto sin caché, con el nombre de archivo sin el nombre de la persona, con tope por hora, y queda en la auditoría. Con menos de tres
  sesiones no inventa tendencia; lo que falta lo dice. Se probó leyendo el PDF generado (`pypdf`, solo en pruebas).
- **HU-32, gestión de cuentas:** ya estaba hecha en el Sprint 1 (alta, listado con filtros, desactivar y reactivar, restablecer contraseña,
  rol asignable, solo administrador; el listado de prueba se reemplazó); queda trazada a la historia con sus pruebas (`test_usuarios.py`,
  `test_integracion_app_rls.py`). No se escribió código nuevo.
- **Pruebas:** reglas puras de la adherencia (24 con las pantallas), el reporte (19), la función SQL y la app real bajo las políticas de fila.

## [2026-10-28] Sprint 6 — rediseño de las pantallas de la persona mayor
- **Qué cambió:** papel cálido en lugar de blanco, tarjetas con relieve, un icono grande por pantalla, puntos de avance, cuenta regresiva en círculo
  y la fuente Atkinson Hyperlegible (diseñada para baja visión), alojada en `app/static/fonts/atkinson/` con su licencia. La pantalla con cámara dibuja
  un esqueleto simple sobre la imagen (`js/paciente/esqueleto.js`), verde, ámbar o azul según el estado, sin ángulos ni alertas técnicas.
  Todo con tokens `--px-*`; el contraste de 7:1 sigue verificado por las pruebas y axe-core en Chrome real.
- **Arreglo:** «Cerrar sesión» y «Mi perfil» de la barra apuntaban a rutas inexistentes (`safe_url('logout')`, `safe_url('perfil')`) y caían en `#`.
  Ahora usan `auth.logout` y `perfil.ver`; una prueba de regresión recorre la barra del kinesiólogo y del administrador.

## [2026-10-28] Sprint 6 — HU-34 y HU-35: pruebas con usuarios y manuales
- **HU-35, manuales:** `docs/manual/manual_persona_mayor.md` (para la persona y su acompañante, en lenguaje simple) y `manual_kinesiologo.md`
  (con un anexo para el administrador). Las capturas salen de la aplicación real con datos de ejemplo que se borran
  (`scripts/capturar_manual.py`): si una pantalla cambia, se vuelve a correr y el manual no queda con una imagen vieja. Se regeneraron
  después del rediseño. **[PENDIENTE: nombre y teléfono del kinesiólogo, los entrega el Hogar de Cristo.]**
- **HU-34, pruebas con usuarios:** `docs/pruebas_usuarios/` con el protocolo, el consentimiento (borrador), la pauta del kinesiólogo y las planillas
  `resultados.csv` y `hallazgos.csv` **vacías a propósito**. `scripts/resumir_pruebas.py` aplica los criterios C1–C5 sin interpretar y dice
  «No evaluable» si faltan datos. **El supuesto de que el refuerzo positivo sostiene la adherencia no se puede evaluar con una sola sesión**: pide
  un piloto de dos semanas. **[PENDIENTE: agendar a ≥ 3 personas mayores y al kinesiólogo, y firmar los consentimientos; nada de esto se probó aún con personas.]**

## [2026-11-02] Cierre del código del Sprint 6
- **Pruebas que dependían de la hora:** tres pruebas de adherencia y del reporte fallaban si corrían entre las 00:00 y la 01:00 (hora de Chile),
  porque fechaban la actividad como «ahora − N días − 1 h», que cae el día anterior. Ahora la fechan a mediodía. No era un defecto de la aplicación.
- **Verificación final** (contra Postgres local con las 20 migraciones): 1250 pruebas de la aplicación pasan, 1 se omite y 4 son fallos conocidos
  marcados `xfail`; 97 de JavaScript pasan; 15 del motor de visión sobre videos reales pasan; `ruff` limpio. Las 16 pruebas de navegador
  (`E2E=1`) no se repitieron hoy.

## [2026-11-02] Los ejercicios de Otago medibles con cámara, con sus parámetros, listos para calibrar
- **Qué había:** de los 23 ejercicios de Otago de la biblioteca solo 2 tenían movimiento en el motor (sentarse y pararse, y el frente de la rodilla); cada uno
  necesitó un procesador de ~130 líneas.
- **Qué se hizo:** `app/vision_perfiles.py` describe un ejercicio como una fila de datos (qué se mide, cómo se combinan los dos lados, desde dónde graba la
  cámara, valor de reposo, de llegada y recorrido mínimo) y un solo procesador genérico (`functions._crear_procesador_perfil`) cuenta las repeticiones de
  todos. Se agregaron **6 perfiles**: movimientos del tobillo, flexión de rodilla de pie, elevaciones de talón, levantar las puntillas, flexión de rodillas y
  elevación lateral de la pierna. **Los 4 procesadores anteriores no se tocaron** y las 15 pruebas del motor con videos reales dan lo mismo.
- **Qué NO se mide con cámara, y por qué:** 15 de los 23 (movimientos de cabeza, cuello, espalda y tronco; las posturas que se sostienen; las caminatas, los
  escalones y el plan de caminata). El motivo de cada uno está en `SIN_MEDICION_POR_CAMARA` y en `docs/calibracion_otago.md`; una prueba comprueba que cada uno
  de los 23 esté medido o explicado.
- **Los umbrales están SIN CALIBRAR:** son una heurística de partida sacada de la geometría del movimiento, no de personas ni de literatura. La pantalla del
  administrador lo dice («Evaluable por cámara · sin calibrar») y el motor lo informa en cada cuadro (`calibrado: false`).
- **Para calibrar:** `scripts/calibrar_ejercicio.py` reproduce un video con el motor, compara con las repeticiones contadas a mano, muestra la distribución del
  valor y sugiere umbrales (que una persona revisa); `docs/calibracion_otago.md` trae el protocolo, la tabla de parámetros y los criterios propuestos.
- **Base:** migración `20261029100000_otago_camara.sql` (amplía la restricción de `tipo_evaluacion` y asocia cada ejercicio con su movimiento).
- **Pantallas:** el selector y el dibujo de la cámara del kinesiólogo, el esqueleto de la persona mayor y cinco frases nuevas de la guía (`PENDIENTE_VALIDAR`).
- **Pruebas:** 100 nuevas. Poses sintéticas por perfil (n ciclos dan n repeticiones; un recorrido a medias no cuenta; no cuenta antes de armar la postura;
  funciona con un solo lado a la vista y al perder a la persona; con el filtro OneEuro), la tabla y el catálogo sin desfases, el script, y la restricción de la
  columna contra Postgres real. Se comprobó que fallan cuando se rompe un umbral a propósito.
- **Límites:** los perfiles de talón y punta (`heel_raise`, `toe_raise`) y el tobillo son los más sensibles al ruido del modelo «lite»; el conteo no distingue qué
  pierna trabaja en los ejercicios de un lado a la vez; no se definió detección de errores de forma ni asimetría para estos ejercicios. **No se probó con personas.**

## [2026-11-02] Framework de front: pantallas de sesión y de evaluación en Vue 3 + Vite
- **Qué:** `front/` (Vue 3.5.44, Vite 6.4.5, versiones exactas y `package-lock.json`) compila tres entradas a `app/static/dist/` (`sesion.js`, `supervision.js`,
  `evaluacion.js` más un fragmento compartido de Vue; 61 kB + 9, 12 y 20 kB, ~24 kB comprimido el compartido). Se cargan con `<script type="module">`.
  - `SesionPaciente.vue` (persona mayor) reemplaza a `paciente/vista.js` y al arranque `paciente/sesion.js`.
  - `SupervisionKine.vue` (sesión supervisada) reemplaza a `capsula/supervision.js` y al HTML de `sesionSupervisada.html`.
  - `EvaluacionKine.vue` + `evaluacion.js` + `overlay.js` (evaluación en tiempo real) reemplazan a `camara.js` (797 líneas) y al HTML de `cam.html`; el código de dibujo del
    esqueleto se movió **sin cambios** a `overlay.js`, y desaparece el último script en línea de la aplicación (ya no hace falta el nonce en esa página).
  - Las plantillas de Flask solo entregan el punto de montaje y los datos (`data-*`). Mismas clases CSS, `id`, `data-*` y roles ARIA. El ejecutor, la máquina, el
    transporte, la guía, la voz y el esqueleto de la persona mayor **no se tocaron**.
- **Montaje:** Dockerfile con una etapa de Node fijada por digest (la imagen final sigue siendo Python y sin Node); el CI instala y compila el front antes de las pruebas
  de navegador y corre `npm audit --audit-level=high` (0 vulnerabilidades).
- **Pruebas:** 1065 de la aplicación, 97 de JavaScript (sin cambios) y **11 de navegador** pasan (recorrido completo de la persona mayor con axe-core y revisión de la CSP, sesión
  supervisada, evaluación con cámara falsa). Hubo que cambiar las pruebas del servidor que leían estas pantallas desde el HTML de la respuesta: ahora leen el componente
  (`test_accesibilidad_paciente`, `test_guia_servidor`, `test_recorrido`, `test_ejercicios`, `test_evaluacion_camara`, `test_otago_camara_front`, `test_seguridad`).
- **Hallazgos:** (1) en modo biblioteca Vite no reemplaza `process.env.NODE_ENV` y la página fallaba con «process is not defined»; (2) con las versiones que se conocían,
  `npm audit` marcaba 3 altas y 1 moderada (Vue ≤ 3.5.41 y esbuild ≤ 0.24.2): se subió a versiones corregidas.
- **No se probó:** cámara y voz con una persona real en un navegador de uso diario (solo la cámara falsa del CI); la medición de caudal (`CAUDAL=1`, requiere Docker) no se repitió con la
  pantalla nueva.

## [2026-11-02] Todas las pantallas en Vue 3: Flask entrega los datos y el navegador las dibuja
- **Qué:** las 25 pantallas de la aplicación (acceso, errores, perfil, inicio y listados del administrador y del kinesiólogo, la ficha del paciente con sus 6
  pestañas, cápsulas y su compositor, rutinas, sesiones, la sesión de la persona mayor, la supervisada y la evaluación en tiempo real) son componentes de
  `front/src/paginas/`. Los macros de Jinja (campo de formulario, tabla, modales, chips, paginación, avisos, barra, pie...) son componentes de `front/src/componentes/`.
  `app/templates/` quedó con un solo archivo, el cascarón `layouts/pagina.html`. Las rutas llaman `pagina("Componente", "Título", **datos)` (`app/pagina.py`).
- **Seguridad de los datos:** cada ruta entrega solo lo que su pantalla muestra (el perfil ya no recibe la fila de la base con el hash de la contraseña); el mapa de rutas
  que recibe el navegador se filtra por rol (`roles_required` lo anota), así que un kinesiólogo no recibe las rutas del administrador. La CSP no cambia.
- **El compositor de cápsulas** (agregar, quitar, subir y bajar sin guardar) ya no usa htmx: la pantalla manda el formulario con `fetch` y se actualiza con la respuesta; si
  la sesión caducó o el servidor contesta otra pantalla, hace un envío normal. Se retiró htmx.
- **Fallas que aparecieron al recorrer el flujo en el navegador (y se corrigieron):** (1) al salir y volver «atrás», la persona mayor caía en el acceso del personal
  («Inicia sesión para continuar»): ahora va a la pantalla de su código; (2) Vite pedía los fragmentos de las pantallas en `/chunks/` (404) en vez de `/static/dist/chunks/`;
  (3) con la sesión caducada, el compositor reintentaba sin fin; (4) faltaba cargar `paciente.css` en varias pantallas (las pestañas de la ficha salían como lista con viñetas);
  (5) el contenedor de las pantallas rompía el pie de página fijo al final; (6) fechas y números: una cadena vacía daba «0» y una fecha de nacimiento futura daba edad negativa.
- **Pruebas:** 1184 del servidor (con la base real y RLS) y 97 de JavaScript pasan; **29 de navegador**, de ellas 18 nuevas en `tests/e2e/test_flujos.py` (cada pantalla de cada
  rol con axe-core; «Atrás» tras entrar y tras cerrar sesión; enlaces compartidos sin sesión, con otro rol y con otro kinesiólogo; recargar; sesión caducada; JavaScript apagado;
  teléfono; modales). `tests/ssr.py` dibuja las pantallas con Node para las pruebas del servidor; `tests/test_formato_js.py` compara el formato de fechas, números y avatares del
  navegador con el del servidor. La prueba de caudal (`CAUDAL=1`) pasa con la pantalla nueva.
- **No se probó:** cámara y voz con una persona real en un navegador de uso diario (solo la cámara falsa del CI); lectores de pantalla reales (solo axe-core).


## [2026-11-12] Los 23 ejercicios de Otago con medición por cámara (15 perfiles nuevos, sin calibrar)
- **Qué:** se agregaron los 15 ejercicios que no tenían cámara (movimientos de cabeza, cuello, espalda y tronco; las dos posturas que se sostienen; las
  caminatas, el ocho, los escalones y el plan de caminata). Con los 6 perfiles anteriores y los 2 procesadores propios, los 23 de la biblioteca tienen `tipo_evaluacion`
  (migración `20261112100000_otago_camara_completo.sql`).
- **Cómo:** `app/vision_perfiles.py` suma ocho medidas de cuerpo entero (en grados o en % del ancho de hombros, del tronco o de la pierna) y tres modos además de las
  repeticiones: `sostenida` (segundos en la postura), `alternancia` (pasos; dos cambios de orientación = una vuelta) y `actividad` (minutos con pasos). El procesador genérico
  de `app/functions.py` los cuenta; los cuatro procesadores propios no se tocaron (las 16 pruebas con video real dan lo mismo). La cuenta sale en la unidad en que la biblioteca
  dosifica el ejercicio, y el recorrido de la persona mayor usa la cámara solo si esa unidad coincide (`services/recorrido.tipo_de_paso`).
- **Pantallas:** el selector y el contador de la evaluación del kinesiólogo (muestra seg, pasos, vueltas o min), el dibujo del esqueleto, la sesión supervisada, la evolución
  y el reporte PDF (lo medido en segundos va a la columna de segundos); 14 frases nuevas de la guía, **pendientes de validar** como las demás.
- **Calibración:** `scripts/calibrar_ejercicio.py` informa en la unidad del ejercicio y, si la sesión no se arma, muestra el valor observado en todos los cuadros.
  `docs/calibracion_otago.md` trae la tabla de parámetros, el supuesto de cada número y la lista de videos por pedir.
- **Hallazgo con video real:** de perfil el tobillo del lado lejano tiene visibilidad 0,3-0,45 (bajo el mínimo de 0,5): los perfiles de pasos solo medían 14 de 395
  cuadros de `squat2.mp4`. Se acepta ese tobillo desde 0,2 si el otro se ve bien (395 de 395). El mismo video, que no tiene pasos, da 0 pasos y 0 segundos de postura de
  talón a punta; en cambio daba 14 s de «apoyo en una pierna» (es un video de perfil y ese perfil es de frente): se subió su umbral de 8 % a 12 %.
- **Pruebas:** poses sintéticas para cada perfil nuevo (`tests/vision/test_perfiles_continuos.py` y las de `test_perfiles_otago.py` ampliadas). La cápsula de las pruebas de
  navegador quita el movimiento a dos ejercicios mientras dura, para seguir cubriendo los pasos declarados y por tiempo.
- **No se probó:** **ningún perfil nuevo con un video real de su ejercicio** (no existen todavía); todos los umbrales son heurísticos y `calibrado=False`. Las caminatas cuentan
  pasos sin comprobar su forma ni su sentido; `walking_plan` mide minutos frente a la cámara, no la caminata al aire libre del manual. Limitaciones completas en la sección 5 de
  `docs/calibracion_otago.md`. Los manuales (`docs/manual/`) y sus capturas aún describen esos ejercicios como declarados o por tiempo.

## [2026-11-12] Rediseño visual del profesional y movimiento sobrio en la pantalla de la persona mayor
- **Qué:** identidad «mocap» y «encuadre de cámara» sobre Bootstrap (se descartó Tailwind: obligaba a reescribir las 25 pantallas): escenario oscuro con cuadrícula en la barra, los
  encabezados, el inicio y el pie; mesa clara de papel de gráfico; figura de esqueleto animada en el inicio (`FiguraPose.vue`); títulos en Bricolage Grotesque (fuente alojada en el
  repo, licencia OFL); carga orquestada, esquinas de visor en las tarjetas, estados vacíos con llamada a la acción, aviso con barra de tiempo, campo inválido que se sacude. Estilos en
  `diseno.css` y la sección de efectos de `tokens.css`; comportamiento en `efectos.js`; el inicio de kinesiólogo y administrador y el acceso se rediseñaron.
- **Persona mayor:** solo un bloque de movimiento en `paciente-app.css` (desplazamiento y escala, nunca opacidad, un solo gesto lento y corto, nada en bucle); sus tokens `--px-*`,
  tamaños y contraste no se tocaron.
- **Reglas que lo mantienen accesible:** todo movimiento bajo `prefers-reduced-motion: no-preference`; el fondo que sostiene texto va en `background-color` real del elemento (axe no ve
  pseudo-elementos); sin `backdrop-filter` ni capas enmascaradas a pantalla completa (bajaban los fps y el modal ignoraba el Cancelar). Los recorridos de navegador esperan a que
  terminen las animaciones antes de medir con axe (`tests/e2e/ayudas.py`).
- **Pruebas:** 29 de navegador (cada pantalla de cada rol con axe-core) y las del servidor pasan; `test_seguimiento` cuenta los círculos solo dentro del gráfico (el logo de la barra
  trae círculos).
- **No se probó:** nada de esto con una persona real ni con un lector de pantalla real; el rendimiento solo se midió en el equipo de desarrollo.

## [2026-11-13] Panel de rendimiento: por persona, de todos los pacientes, sugerencias de progresión y Excel
- **Por qué:** el profesor pidió hacer algo con los datos de las personas; lo básico es ver el rendimiento de cada una en cada ejercicio y en general, y lo que se ve debe poder sacarse del sistema.
- **Rendimiento general (pestaña Evolución):** `services/panel.py`. Semana a semana (lunes a domingo, ocho semanas, las vacías incluidas) y en total: días con actividad, series, repeticiones,
  segundos y calidad (repeticiones sin alertas). Tendencia solo desde tres semanas **cerradas** con actividad; la semana en curso se muestra pero no entra. Gráfico de barras (`GraficoBarras.vue`) y
  de calidad, siempre con la tabla de las mismas semanas. La calidad se calcula solo sobre las series contadas en repeticiones.
- **Panel del kinesiólogo (`/panel`):** `services/panel_kine.py`, `blueprints/panel.py`, `PanelKine.vue`. Todos sus pacientes ordenados por a quién mirar primero (`atencion`, `revisar`, `al_dia`,
  `sin_datos`), con el motivo de cada uno. El nivel ordena; no diagnostica. Tres consultas en vez de una por paciente (`listar_registros_recientes_de`).
- **Sugerencias de progresión:** `services/progresion.py`, regla del protocolo SENAMA 2016 (protocolo 15, pág. 209-210): 15 repeticiones por serie → el peso es muy liviano; menos de 8 → es demasiado.
  Solo ejercicios de `fortalecimiento`, con cámara y en repeticiones; dos sesiones seguidas; una serie cortada por desconexión no cuenta; lo que la cápsula pedía manda sobre el umbral; con muchas alertas
  se sugiere revisar la técnica antes de subir. **Solo sugiere: decide el kinesiólogo.** Los números 8 y 15 son del protocolo; cuántas sesiones seguidas (2), la calidad mínima (0,7) y los criterios del panel
  son **heurísticas propias, `PENDIENTE_VALIDAR` por el kinesiólogo del cliente**.
- **Excel:** `utils/xlsx_reporte.py` (`openpyxl==3.1.5`, nueva dependencia). Por paciente: Resumen, Por semana, Por ejercicio, Series (una fila por serie guardada), Sugerencias, Observaciones. Del grupo: Resumen,
  Pacientes, Por semana, Sugerencias. Números como números, fechas como fechas, filtros y primera fila fija. **El texto de la base se escribe como texto, nunca como fórmula** (control en `seguridad_controles.md`).
- **PDF:** el reporte suma el rendimiento semana a semana (gráfico y tabla) y las sugerencias.
- **Defecto encontrado y corregido:** la base entrega a lo más 1000 filas por respuesta (`max_rows` de `supabase/config.toml`) y `listar_registros_para_evolucion` pedía 2000 ordenando de la más antigua a la
  más reciente: un paciente con más de 1000 series perdía, sin error, las **más recientes**. Ahora se lee por páginas (`_todas`). **Verificado contra la base real** (`tests/test_integracion_panel.py`: una consulta de `limit=2000` sobre 1050 series devuelve exactamente 1000; la lectura por páginas trae las 1050 en orden). Aún no ocurría con los datos actuales; habría ocurrido con el uso.
- **Pruebas:** 81 nuevas del servidor (`test_panel.py`, `test_xlsx.py`, `test_panel_rutas.py`, y 4 en `test_reporte.py`) y 2 de navegador (`tests/e2e/test_panel_navegador.py`: axe-core en escritorio y celular, descarga de ambos
  Excel). Dos pruebas existentes se ajustaron porque la página ahora trae un segundo gráfico (`test_seguimiento.py` y `test_evolucion_navegador.py` apuntan a la tarjeta del ejercicio).
- **No se probó:** nada con datos reales de personas (solo los de demostración y los de prueba); el panel con muchos pacientes (decenas) ni con más de 20 000 series; los Excel en Excel de escritorio
  (se leyeron con `openpyxl` y se revisó que no hubiera fórmulas); los umbrales con el kinesiólogo.

## [2026-11-13] Perfil sensorial: ayudas para quien no ve, ve poco, no oye o oye con dificultad
- **Por qué:** la pantalla de la persona mayor supone que ve la cámara y oye la voz. Ya era cierto que «lo que se dice también se ve», lo que cubría bien a quien no oye; faltaba quien no ve
  (la guía de encuadre, la lectura del ejercicio, empezar sin buscar el botón), quien ve poco y quien no oye ni ve.
- **Qué:** `Pacientes.vision` y `Pacientes.audicion` (`normal` | `reducida` | `ausente`, por defecto `normal`; migración `20261113120000`). El kinesiólogo los fija en el alta o la edición. Las reglas están en
  `services/perfil_sensorial.py` y **con visión y audición normales no cambia nada**: las ayudas solo se añaden.
  - **No ve:** al presentar cada ejercicio se lee entero (número, nombre, dosis, pasos y cómo empezar); el video se salta solo; Enter, espacio o un toque fuera de un botón empiezan, y Escape detiene; antes de que
    empiece el conteo, la guía de encuadre le dice hacia dónde moverse (`guia/encuadre.js`). Todo depende de la voz: si el kinesiólogo la apagó, **se respeta** y se le avisa (apagarla es correcto si la persona usa un lector de pantalla: no se oyen dos voces).
  - **Ve poco:** los tamaños de texto de la sesión suben un escalón.
  - **No oye:** la voz no se usa; la corrección, el refuerzo, el número y el estado de la cámara se muestran más grandes y con borde grueso. **Oye con dificultad:** la voz sigue, más lenta, y con los mismos avisos grandes.
  - **No ve ni oye:** el sistema no promete autonomía. Avisa a la persona que acompaña y al kinesiólogo, y recomienda la «Sesión supervisada» que ya existía.
  - **Avisos al kinesiólogo (pestaña Programa):** persona que no ve con equilibrio o caminata en su plan; voz apagada; sordoceguera. Informan; **no bloquean** (regla 8).
- **Decisiones de diseño:** sin destellos ni parpadeos (un parpadeo puede dañar a quien tiene epilepsia fotosensible; las ayudas son cambios fijos); el kinesiólogo decide la voz; la voz nunca es el único canal.
- **Izquierda y derecha:** el video que se muestra va espejado (CSS) pero el cuadro que se envía al motor **no**. En el cuadro crudo el lado derecho de la persona queda hacia la izquierda de la imagen, así que un cuerpo corrido
  hacia la izquierda de la imagen está a *su* derecha y debe moverse hacia *su* izquierda (derivado en el encabezado de `encuadre.js` y probado con puntos sintéticos).
- **Pruebas:** 18 + 19 del servidor (`test_perfil_sensorial.py`, `test_perfil_sensorial_rutas.py`), 25 de Node (`encuadre`, `lectura`, y las ampliadas de `voz` y `guia`) y 6 de navegador
  (`tests/e2e/test_perfil_sensorial_navegador.py`: qué dice la voz falsa y cuándo, teclado, tamaños de letra, sin scroll horizontal en celular y axe-core). Se ajustó un caso de `test_guia_servidor.py` (las frases del navegador ahora incluyen `encuadre` y `lectura`).
- **No se probó, y no se puede probar desde este equipo:**
  - **Nada con una persona real**, ni ciega, ni sorda, ni con baja visión. Ninguna ayuda se ha usado con quien la necesita.
  - **Cómo suena** la voz (el navegador de pruebas no habla: se anota lo que *diría*), ni que se entienda a esa velocidad.
  - **Que el navegador deje hablar sin un gesto previo.** Si no, el primer toque habilita la voz y repite la lectura en vez de empezar; está probado con un sintetizador falso, no con audio real.
  - **El lado izquierdo/derecho del encuadre con una persona real frente a una cámara real.** Hay que hacerlo antes de usarlo: un lado cambiado sería peor que no avisar.
  - **Los umbrales del encuadre** (cuánto desvío, cuánto alto) y **la lista de ejercicios que se advierten** para quien no ve son heurísticas `PENDIENTE_VALIDAR` por el kinesiólogo del cliente.
  - La compatibilidad con **lectores de pantalla reales** (TalkBack, VoiceOver, NVDA): solo axe-core.
  - La vibración del teléfono para la sordoceguera (idea descartada por ahora: no funciona en iPhone y exige llevar el teléfono puesto).
- **Aparte:** `docs/cruce_senama_otago.md` cruza el protocolo del cliente con la biblioteca de Otago (propuesta sin validar; no se modificó la biblioteca).

## [2026-11-13] En casa o presencial: separar lo que la persona hace sola de lo que hace con el kinesiólogo
- **Por qué:** la adherencia cuenta cualquier día con actividad. Una persona que solo entrena cuando viene al centro se veía igual de «al día» que una que entrena sola en casa; el kinesiólogo
  quería poder verificar justamente eso.
- **Cómo se decide (`services/lugar.py`):** se **deduce** de `Registros.modo`, sin migración ni dato supuesto guardado: `autoguiado` (la persona sola desde su pantalla) → **en casa**; `supervisado`,
  `rutina` y lo anterior a las cápsulas (sin `modo`, siempre lo hacía el kinesiólogo) → **presencial**. Un valor desconocido cuenta como presencial: la duda nunca infla lo que hizo sola.
- **Qué se ve:** en la pestaña Evolución, días en casa y presenciales por semana (gráfico de barras apiladas con rayado para «presencial», que no depende del color, y dos columnas en la tabla), una
  frase en el resumen y un aviso «Solo entrena cuando viene al centro»; en el historial, la columna «Dónde» por serie; en el panel del kinesiólogo, la columna «Casa · Presencial» (últimas 4 semanas)
  y el motivo en la fila; en el Excel (por paciente y del grupo) y en el PDF, las mismas columnas.
- **El aviso:** al menos 2 días presenciales y **ninguno** en casa en las últimas 4 semanas (`panel.lugares`). Lleva a la persona a «revisar», no a «atención»: puede que su plan sea presencial, y el
  texto lo dice («es para preguntarle»). El umbral de 2 días y la ventana de 4 semanas son heurísticas `PENDIENTE_VALIDAR` por el kinesiólogo.
- **Cambio de comportamiento del panel:** antes, una persona en «atención» no mostraba los motivos de «revisar»; ahora se muestran todos y el nivel sigue siendo el del más grave.
- **Pruebas:** 29 nuevas del servidor (`test_lugar.py`, y ampliaciones de `test_panel_rutas.py`, `test_xlsx.py`, `test_reporte.py`, `test_historial.py`) y 1 de navegador nueva más las del panel ampliadas (axe-core con el gráfico
  rayado, el aviso y la columna nueva del historial). Los datos de prueba neutros pasaron a representar a alguien que entrena sola, para que lo que no habla del lugar no dispare el aviso.
- **No se probó / límites:** **«en casa» significa «sola, desde su propia pantalla»**. Una persona que use una pantalla del centro SIN el kinesiólogo también se cuenta «en casa», y una sesión supervisada hecha
  a distancia se contaría «presencial». Si eso pasa en la práctica, el siguiente paso es que el kinesiólogo marque el acceso de la persona como «en el centro» (no está hecho). Tampoco se midió con
  datos reales de personas: solo los de demostración y de prueba.


## [2026-11-25] Figuras de demostración de los 23 ejercicios de Otago
- **Problema:** ningún ejercicio tenía una imagen que mostrara cómo se hace; solo había 4 videos genéricos de gimnasio.
- **Cambio:** figuras de palitos en SVG, una por cada ejercicio que mide el motor (`front/src/lib/figuras.json` con las poses, `figura.js` con el motor de dibujo, `FiguraEjercicio.vue`, `app/static/css/figura.css`). Se mueven en bucle entre la pose de inicio y la de llegada; con «reducir movimiento» se muestran las dos poses quietas. Llevan silla, escalón o flecha de dirección cuando el ejercicio los pide, y se dibujan desde la misma vista (perfil o frente) que usa el motor de visión.
- **Dónde se ve:** pantalla «presentando» de la persona mayor, miniaturas en la biblioteca de ejercicios y una tarjeta «Demostración» al editar un ejercicio.
- **Arreglo de paso:** `recorrido.para_el_cliente` no enviaba `tipo_evaluacion` al navegador; ahora sí (la figura lo necesita y el ejecutor ya lo leía para el socket).
- **Pruebas:** `tests/js/figura.test.js` (8: huesos de largo constante, pies sobre el suelo, todo dentro del lienzo, ancla del pie) y `tests/test_figuras_ejercicios.py` (3: cobertura de los 23 y vista igual a la del perfil). Suite: 1540 pasan; `-m vision`: 16 pasan. Probado en Chromium con una cámara simulada (video real): 16,9 fps reales, backend 27 ms, esqueleto dibujado.
- **No se probó / límites:** las poses son ángulos razonables del movimiento, **no están validadas por el kinesiólogo** (como los umbrales de calibración). Los de pie sobre una pierna, giro de cabeza y retracción del cuello son los más esquemáticos. Los e2e de Chrome (`E2E=1`) no se corrieron: en este PC no está instalado Google Chrome.


## [2026-11-27] Figuras en tiempo real y «Ver ejemplo» con pausa
- **Problema:** la figura de demostración (entrada del 2026-11-25) solo se veía en la pantalla de presentación: una vez que empezaba el ejercicio, con la cámara o la cuenta regresiva en marcha, la persona no tenía cómo volver a ver cómo se hace. En la evaluación del kinesiólogo el «Video tutorial» solo existía para 3 de los ejercicios con video genérico y, en el resto, un aviso de «pendiente de grabar».
- **Cambio:**
  - **Pausa del ejercicio en curso (cámara o tiempo), en tres capas.** La máquina del recorrido (`maquina.js`, sigue pura y con marcas de tiempo) recibe `pausar` y `reanudar`: la cuenta regresiva se congela (`pausadoDesde`), al seguir el fin se corre lo que duró la pausa y **el reloj nunca termina un ejercicio en pausa**, tampoco al volver de una pestaña en segundo plano. El transporte de la cámara (`transporte.js`) suma `pausarEnvio()` / `reanudarEnvio()`: no salen cuadros ni se acepta lo que venía en vuelo, y la sesión con el servidor sigue abierta. El ejecutor las une (`pausar()` / `reanudar()`, más `alPausar` / `alReanudar` para la guía: al pausar se corta la voz y al seguir la guía parte de cero).
  - **Persona mayor (`VistaSesion.vue`):** un botón «Ver ejemplo» junto a «Detener» pausa el ejercicio y muestra la figura grande; «Seguir con el ejercicio» lo retoma. En un paso declarado la figura se ve sin pulsar nada. Para no pasar de **dos acciones por pantalla (RFN-9)**, «Terminé», «Ver ejemplo» y «Seguir con el ejercicio» son **un solo botón** que cambia según el momento (`docs/accesibilidad.md`). Al pausar o seguir, el foco vuelve al título de la pantalla.
  - **Kinesiólogo:** la figura reemplaza al video en «Video tutorial» de Evaluar; en «Ver retroalimentación en vivo» hay una tarjeta «Demostración» junto a la cámara (desde 992 px; apilada debajo en pantallas menores) que cambia con el selector del modo libre; sentadilla, flexión de brazos y «solo articulaciones» siguen mostrando su video. En la sesión supervisada la tarjeta va arriba de «Detalle técnico».
- **Archivos:** `app/static/js/capsula/maquina.js`, `app/static/js/nucleo/transporte.js`, `app/static/js/capsula/ejecutor.js`, `front/src/componentes/VistaSesion.vue`, `front/src/componentes/VistaEvaluacion.vue`, `front/src/componentes/VistaSupervision.vue`, `front/src/conexiones/sesion.js`, `front/src/lib/tiene_figura.js` (nuevo), `app/static/css/figura.css`; pruebas en `tests/js/maquina.test.js`, `transporte.test.js`, `ejecutor.test.js` y `tests/test_accesibilidad_paciente.py`.
- **Verificación:**
  - `node --test tests/js/*.test.js`: 157 pasan. `pytest -m "not vision and not e2e"`: 1537 pasan y 4 fallan, **los mismos 4 que ya fallaban en `9c5f734`, antes de esta rama** (`test_recorrido.py` ×3 y `test_guia_servidor.py` ×1; causa sin investigar). `ruff check .`: limpio.
  - **En navegador** (Chromium 153 de Playwright, cámara simulada con el video de la sentadilla, 390×844 y 1100×900 la persona mayor, 1280×900 y 1000×800 el kinesiólogo; script y capturas fuera del repo, no se versionan): paso de tiempo, la cuenta se queda quieta 3 s en pausa y al seguir retoma y vuelve a bajar; paso con cámara, **cero cuadros enviados durante 3,5 s de pausa** (contados en el `emit` del socket y en los cuadros del WebSocket), vuelven 35 ms después de «Seguir», el conteo no se mueve en pausa ni retrocede ni salta en 4 ciclos de pausa y seguir, el `<video>` de la cámara sigue reproduciendo oculto y después, sin errores de consola; paso declarado, figura sin pulsar nada y 2 botones; al pausar y al seguir, el foco queda en el título. Kinesiólogo: una sola `figure.fe` montada a la vez, tarjeta junto a la cámara a 1280 px y apilada a 1000 px, el selector cambia la figura, la pantalla completa del escenario sigue funcionando, la sesión supervisada muestra la tarjeta arriba de «Detalle técnico».
- **Defecto encontrado en esa verificación, y corregido en la ronda de arreglos (misma rama):** en un teléfono, la pausa no cabía en la pantalla. La figura ampliada medía 312×481 px a 390 px de ancho; a 390×844 «Seguir con el ejercicio» quedaba cortado en el borde inferior (y 755–852 de 844) y «Detener» quedaba por completo debajo (872–944); a 390×664 y 360×640 ni siquiera «Seguir» se veía sin desplazarse. **Arreglo:** en pausa el título «Ejercicio en pausa» se ve (reemplaza al párrafo que lo repetía) y los puntos de avance se esconden; el dibujo de la figura (de la pausa y del paso declarado) no pide más alto que `100svh − --px-reserva-figura` (39rem en la pausa, 40rem en el declarado, más con texto grande; mínimo 7rem), con `svh` y no `dvh` para que la figura no cambie de tamaño cuando aparece o se esconde la barra del navegador; y, solo en pausa, los dos botones quedan pegados abajo (`position: sticky`) como red de seguridad. Al pausar o seguir la página vuelve arriba. **Medidas nuevas** (Chromium, `getBoundingClientRect`, scroll 0, sin desplazarse):
  - 390×844: figura 220 px de alto; «Seguir» 592–689 y «Detener» 712–784; la pantalla cabe entera sin necesitar la red (fin 796 de 844).
  - 430×932: figura 308 px; «Seguir» 705–777, «Detener» 800–872 (cabe entera).
  - 390×664: figura 112 px (el mínimo); «Seguir» 460–557, «Detener» 580–652. La pantalla mide 16 px más que la ventana: la **red sticky** sostiene los botones y no tapa nada.
  - 360×640: figura 112 px; «Seguir» 436–533, «Detener» 556–628, con la red sticky; esta tapa la mitad de la línea «Se ve de lado» (6 px), los botones se ven enteros.
  - 390×844 con «reducir movimiento»: las dos poses quietas de 222 px; «Seguir» 595–692, «Detener» 712–784.
  - 390×844 con texto grande: figura 112 px, «Seguir» 582–689, «Detener» 712–784.
  - Paso declarado a 390×844: figura 204 px; «Terminé» 667–739, «Detener» 762–834.
- **Otros arreglos de la misma ronda:**
  - **Guarda contra el doble toque:** al pausar o seguir, la pantalla cambia de forma y los botones se mueven; un doble toque con temblor podía reanudar y dejar caer el segundo toque sobre «Detener» (a 390 px las dos zonas se solapaban entre y 755 y 795). Durante **700 ms** después de cada cambio de pausa, los dos botones de la ejecución no hacen nada (`VistaSesion.vue`; no se aplica en los cambios de pantalla ni en el ejecutor, que también recibe las acciones del kinesiólogo). Verificado: dos clics a 100 ms en «Ver ejemplo» (1100 px) dejan la pausa activa; un doble clic en «Seguir» (390×844) deja el ejercicio en marcha y nunca llega a «detenida»; pasada la espera, «Detener» funciona.
  - **Leyenda estable:** los rótulos de la figura animada se dibujan todos en la misma celda y solo se ve el actual, así el pie no cambia de alto (con `tandem_stand` en el declarado a 390 px: 60 muestras en 3 s, alto constante de 141 px, «Terminé» siempre en la misma y).
  - **Figuras ocultas que ya no se animan:** la figura de «presentando» y la del declarado solo se montan en su pantalla. Con la cámara corriendo: 0 `figure.fe` en la página y 0 llamadas por segundo a `requestAnimationFrame` (antes, 60).
  - **Nada viejo al seguir:** al pausar se borran el esqueleto, el texto de la cámara y el color del borde; en el primer cuadro dibujado tras «Seguir» el esqueleto está vacío (0 píxeles) y no queda «Sigue así.».
  - **La pausa no cuenta como tiempo de ejercicio** (`app/services/resumen_sesion.py`): la `duracion` que se guarda con cada registro de cámara (y que el kinesiólogo ve en el historial) es la suma de los huecos entre cuadros, cada uno con un tope de 2 s; antes era «último cuadro − inicio», que incluía toda la pausa. Prueba: cuadros a 0/1/2 s, 60 s de pausa y cuadros a 62/63 s → 5,0 s (antes 63).
  - **`play()` defensivo:** al reanudar el envío, si el `<video>` de la cámara quedó detenido (Safari puede detener un video oculto y no retomarlo), se le pide seguir; si no, los cuadros quedarían congelados tras «Seguir» y no contaría nada, en silencio.
  - **Kinesiólogo:** el título dice «Demostración» y el botón «Ver demostración» cuando el ejercicio tiene figura; la tarjeta va junto a la cámara desde 992 px (antes 1200): a 1000×800 «Iniciar» y «Detener» quedan bajo la cámara (y 1129) y no bajo la tarjeta (a costa de una cámara algo más chica entre 992 y 1199 px; la pantalla completa sigue disponible).
  - El papel del botón compartido sale de una función pura (`front/src/lib/accion_ejecucion.js`, con sus pruebas); nuevas pruebas del ejecutor (segundos que quedan tras la pausa, perder la cámara en pausa), de la máquina (sin cámara no se pausa) y del transporte (descarte de lo que estaba en vuelo, `play()` al reanudar).
  - Verificación de la ronda: `node --test tests/js/*.test.js` 164 pasan; `pytest -m "not vision and not e2e"` 1542 pasan y 0 fallan (los 4 que fallaban antes de la rama pasaron en esta corrida, del 2026-11-28; no se investigó por qué); `ruff check .` limpio. En navegador, las medidas de arriba (mismo Chromium y cámara simulada; capturas fuera del repo).
- **Riesgos menores que siguen abiertos:**
  - **Costo de la figura viva del kinesiólogo:** 120 frente a 60 `requestAnimationFrame` por segundo y ~3,5 puntos más de hilo principal (34,6 % frente a 31,1 % con la figura quieta); los fps reales del análisis no cambian (17,0 con la figura animada, 17,2 quieta y 17,1 sin figura; 2 corridas de 12 s cada una).
- **No se probó / límites:** **los e2e de Chrome (`E2E=1`) no se corrieron**: en este PC no está instalado Google Chrome. **Safari de iPhone no se probó**: que un `<video>` oculto siga decodificando al pausar es un comportamiento del navegador (probado solo en Chromium). Tampoco se probó con una persona real, ni en un teléfono real (solo ventanas del tamaño de uno), ni con la cámara física: la cámara fue un video en bucle. 93 pruebas de integración con la base quedaron saltadas porque faltan `SUPABASE_ANON_KEY` y `SUPABASE_TEST_SERVICE_KEY` en el entorno de esta corrida (no tocan este cambio). Las figuras siguen sin estar validadas por el kinesiólogo (entrada del 2026-11-25).

## [2026-11-28] Umbrales de ocho perfiles de Otago ajustados con videos públicos, y arreglo del doble de pruebas
- **Problema:** los 23 ejercicios de Otago por cámara tenían umbrales sin probar con videos (`docs/calibracion_otago.md`). Se probaron con 1 a 4 videos públicos de demostración por ejercicio (conteo real anotado a mano mirando cuadros): coincidieron 4 de 23 con los umbrales anteriores (`back_extension`, `tandem_stand`, y con reservas `side_walk` y `figure_eight`), 3 casi (`sit_to_stand`, `knee_bend`, `one_leg_stand`) y 16 difirieron. Las causas repetidas: reposo mal puesto (la sesión no se armaba o se armaba tarde) y llegada demasiado exigente. Aparte, 4 pruebas fallaban según la hora del día.
- **Cambio:**
  - **`app/vision_perfiles.py`** (valor anterior → nuevo): `ankle_pump` reposo ≤100° → ≤117°, llegada ≥120° → ≥128°; `knee_flexion` llegada ≤100° → ≤120°; `heel_raise` ≤8°/≥20° (recorrido mín. 12°) → ≤2°/≥6° (5°); `hip_abduction` reposo ≤8° → ≤11°; `head_turn` ≤6 %/≥14 % → ≤9 %/≥12 %; `trunk_rotation` reposo ≥65 % → ≥58 %; `heel_walk` y `toe_walk` ≤±8 %/≥±15 % → ≤±6 %/≥±10 %. En cada `supuesto` quedó escrita la evidencia. `calibrado` sigue en `False` en todos. **No se cambiaron** `tandem_walk` (único fallo con cámara oblicua; subir el reposo rompe la regla de que quien ya camina no arma la sesión), `toe_raise` (un solo video), `neck_retraction` (ningún par de umbrales sirve; la salida es quitarle la medición por cámara desde Administrador → Ejercicios), ni `knee_extension` y `sit_to_stand` (sus umbrales están en `app/functions.py`, que no se modifica).
  - **Método:** se guardó la pose de cada video y se repitió solo el conteo del motor con cuadrículas de reposo × llegada; se eligió el centro de la meseta de valores que coinciden, no el mejor punto aislado. Resultado: de 26 videos comparables en los 10 ejercicios revisados, coinciden 8 antes y 21 después.
  - **Doble de pruebas (`tests/conftest.py`):** `FakeSupabase` comparaba los rangos de fecha (`gte`/`lte`/`lt`) como texto; mezclar `+00:00` con `-03:00` daba un resultado distinto al de Postgres (que compara instantes) entre ~21:00 y 24:00 de Chile, y por eso fallaban 4 pruebas (`test_recorrido.py` ×3, `test_guia_servidor.py` ×1) a esas horas. Ahora compara instantes cuando ambos valores traen hora y zona, y texto en los demás casos. No es un defecto de producción.
- **Archivos:** `app/vision_perfiles.py`; `tests/vision/sintetico_otago.py` (ciclos sintéticos de `ankle_pump` y `heel_raise`); `docs/calibracion_otago.md` (tabla regenerada, viñetas, sección 6 nueva); `tests/conftest.py`; `tests/test_doble_supabase.py` (nuevo, 4 pruebas).
- **Verificación:**
  - Con el motor real (`scripts/calibrar_ejercicio.py`, detección de pose desde cero) sobre un video por perfil ajustado, todos coinciden: `ankle_pump` 9/9, `knee_flexion` 6/6, `heel_raise` 4/4, `hip_abduction` 8/8, `head_turn` 2/2, `trunk_rotation` 3/3, `heel_walk` 8/8 y `toe_walk` 7/7.
  - Sobre videos de otros ejercicios (donde no debería contar) no hay conteos espurios en `knee_flexion`, `hip_abduction`, `head_turn` ni `trunk_rotation`; `heel_raise` y `ankle_pump` sí cuentan movimientos de la misma articulación hechos a propósito (levantar puntillas, flexionar la rodilla).
  - Doble de pruebas: con un reloj simulado a las 23:04 de Chile, sin el arreglo fallan los 4 tests y con él pasan.
- **Límites:** se ajustó y verificó con los mismos videos (no hay un conjunto aparte); demostradores en su mayoría jóvenes; `knee_flexion` queda en un borde sin meseta (con ≤122° ya cuenta de más), `heel_raise` y `ankle_pump` quedan con umbrales cercanos al ruido del modelo y `heel_walk` tiene un solo video comparable. Siguen sin calibrar y los valida el kinesiólogo.


## [2026-11-28] La evaluación en vivo se puede asignar a un paciente
- **Problema:** la pantalla «Tiempo real» del kinesiólogo era solo una prueba de la cámara: no guardaba nada. Una sesión hecha en la consulta, con el paciente al lado, no quedaba a su nombre salvo que se hubiera armado una rutina con ese ejercicio y se abriera desde ahí.
- **Cambio:**
  - **Pantalla:** nuevo selector **«Paciente (opcional)»** con los pacientes **activos del kinesiólogo** (solo id y nombre llegan al navegador, por orden alfabético). Con uno elegido se avisa **«Se guardará en la ficha de {nombre}. Quedará en su historial como sesión presencial.»** y al pulsar «Iniciar» se pide la sesión al servidor; sin paciente es **igual que antes** (modo libre, no se guarda nada). Si el servidor no da la sesión (por ejemplo, el movimiento no está en la biblioteca) la pantalla lo dice y **no arranca**: no cae en silencio al modo libre. Los selectores quedan bloqueados mientras la sesión arranca o corre.
  - **Ruta nueva `POST /evaluacion/en-vivo/sesion`** (`app/blueprints/vision.py`; login + CSRF + rol Kinesiologo; JSON `{id_paciente, tipo}`): comprueba con `puede_acceder_paciente` que la ficha es suya y está activa (otra ficha, una dada de baja o una inexistente → el mismo 404), busca en la biblioteca el **primer ejercicio (menor id) con `tipo_evaluacion == tipo`** (si no hay, 422 «Ese movimiento aún no está en la biblioteca de ejercicios»; no se inventa uno) y firma el token de siempre con `modo = 'presencial'` y la bandera de video de la ficha. Devuelve `{token, paciente: {id_paciente, nombre_completo}}`. El navegador no decide ejercicio, modo, rutina ni paciente más allá del id pedido.
  - **Lo demás no cambió:** el canal de tiempo real y `registros.guardar` son los de siempre. El resultado queda en `Registros` con `modo = 'presencial'`, sin rutina, cápsula ni asignación; una sesión sin actividad no se guarda; el mismo `sesion_camara` nunca da dos filas. Si se corta la conexión, lo hecho queda guardado **una vez** («desconexión»); al reconectar, la cuenta empieza de nuevo y lo que se haga después es **otra sesión** del mismo paciente (otra `sesion_camara`), no una copia.
  - **Migración `20261128110000_evaluacion_presencial.sql`:** `registros_modo_chk` admite también `'presencial'` (idempotente, no toca datos).
  - **Historial:** el registro presencial se muestra como **«Presencial»** (la columna «Dónde» ya deducía el lugar de `modo`; solo se dejó dicho en `services/lugar.py` y en el texto del estado vacío). **No cuenta para el plan del día:** no tiene cápsula ni asignación y `recorrido.con_progreso` solo cuenta `autoguiado` y `supervisado`; probado con la misma cápsula y el mismo ejercicio.
  - **Auditoría:** `vision.sesion_asignada` queda registrada con el `paciente_id` pedido, también los intentos rechazados (ficha ajena, 404; movimiento sin ejercicio, 422). Se agregó `ENDPOINTS_AUDITADOS` en `app/auditoria.py` para auditar solo esa ruta: el blueprint `vision` entero sigue sin auditarse (una prueba existente pide que abrir el modo libre no deje rastro).
  - **Video:** la evaluación presencial reutiliza lo del módulo 2: si el paciente autorizó el video, el token lleva la bandera y el canal da el ticket, así que la sesión se graba y el video queda en su historial.
- **Archivos:** `app/blueprints/vision.py`, `app/auditoria.py`, `app/repositories/ejercicios.py` (`get_ejercicio_de_movimiento`), `app/services/evaluacion.py` (`MODO_PRESENCIAL`), `app/services/lugar.py` (solo el texto), `supabase/migrations/20261128110000_evaluacion_presencial.sql`, `front/src/lib/evaluacion_presencial.js` (nuevo), `front/src/conexiones/evaluacion.js`, `front/src/paginas/EvaluacionKine.vue`, `front/src/componentes/VistaEvaluacion.vue`, `front/src/componentes/ficha/FichaHistorial.vue` (texto del estado vacío), `docs/manual/manual_kinesiologo.md`, `docs/seguridad_controles.md`, `docs/accesibilidad.md`; pruebas: `tests/test_evaluacion_presencial.py` (46), `tests/js/evaluacion_presencial.test.js` (6), `tests/test_csrf.py` (+1 caso), `tests/test_lugar.py` (+1), `tests/test_integracion_recorrido.py` (`presencial` entre los modos válidos; se salta sin base local), `tests/test_evaluacion_camara.py` (una prueba de texto sobre `evaluacion.js` se actualizó: el token ya no es solo el de la rutina).
- **Verificación:**
  - Cada prueba nueva muerde: se rompió a propósito la comprobación de la ficha propia, el modo, el orden «primer ejercicio», la marca de paciente en la auditoría, la ruta auditada, la bandera de video, el 422, el rol, el filtro del recorrido, la migración, la lista de pacientes y las dos guardas de idempotencia del guardado, y en cada caso falló la prueba esperada.
  - **En Chromium con cámara simulada** (app real, base y almacén en memoria, motor de visión reemplazado): sin paciente no se guarda nada; con María (no autoriza video) queda un registro `presencial` en su ficha y ningún video; con José (autoriza) queda el registro `presencial` en José, se muestra «Se está grabando este ejercicio» y se sube el video; con «Flexión de brazos» (que no está en la biblioteca) se muestra el 422 y la cámara ni se abre; el historial de cada uno muestra «Presencial» y solo lo suyo; la auditoría tiene `vision.sesion_asignada` con cada paciente.
  - La migración se probó en una transacción que se deshizo (`rollback`): admite `'presencial'`, sigue rechazando un modo inventado y se puede correr dos veces. **No se aplicó a la base local** (queda para quien integre la rama). Aviso: las dos filas de prueba de esa transacción consumieron dos números de la secuencia de `Registros` (quedan huecos de numeración, sin efecto).
- **No se probó / límites:** Safari no se probó (solo Chromium). Con la base real solo se comprobó la restricción de la migración; el recorrido completo contra Supabase local (con la migración aplicada) queda para la verificación del sistema. **La tabla `Ejercicios` no tiene una columna «activo»**: «el primero activo» es el primero por id; si dos ejercicios comparten movimiento, se usa siempre el de menor id. En la base local hay exactamente un ejercicio por cada uno de los 23 movimientos de Otago, pero **ninguno para `squat` ni `pushup`** (los dos originales): con un paciente elegido, «Sentadilla» y «Flexión de brazos» dan el 422 hasta que un administrador asocie ese movimiento a un ejercicio en «Ejercicios». **Ronda de arreglos 1:** con un paciente elegido, la pantalla recibe la lista de movimientos que sí tienen ejercicio (`movimientos_en_biblioteca`), marca los demás «(sin ejercicio en la biblioteca)», los deshabilita y no deja seleccionado uno que no sirve (pasa al primero disponible); sin paciente todo queda como siempre. El 422 ahora dice además «Pide a un administrador que lo asocie en Ejercicios.». La auditoría guarda la **petición** de la sesión, no el token.


## [2026-11-29] Ronda de arreglos tras la verificación de integridad del video y la evaluación presencial
- **Problema:** cuatro verificadores (V1 retención y borrado, V2 captura y subida, V3 acceso y seguridad por fila, V4 evaluación presencial) atacaron el trabajo «video de los ejercicios + evaluación en vivo asignada a un paciente» y dejaron cada defecto con una prueba `xfail(strict=True)`. Salieron **0 críticos, 2 importantes y varios menores**; esta ronda arregla los que se decidieron arreglar y documenta los límites que se aceptan.
- **Cambio:**
  - **F1, importante (V3): el administrador ya no puede cambiar la autorización de video con la API.** Migración `20261128120000_proteger_autorizacion_video.sql` (aplicada a la base local con `supabase migration up`): el disparador `pacientes_autorizacion_de_video` (función `kinemira.proteger_autorizacion_de_video()`) deja mover `autoriza_video` y `autoriza_video_en` a las identidades `anon` y `authenticated` solo si son el kinesiólogo dueño de la ficha (error `42501` si no); `service_role` y `postgres` pasan. Idempotente. El formulario del kinesiólogo sigue encendiendo y apagando la casilla y dando de alta pacientes autorizados (probado con la base real).
  - **F2, importante (V1): `flask --app app purgar-grabaciones`** sale con código 1 si hubo fallidas (un cron avisa), cuenta cada fila fallida una sola vez y las que fallan siempre no bloquean a las demás (`purgar(..., intentadas=)` y `listar_grabaciones_vencidas(..., excluir)`); tras 400 fallidas en una pasada se corta.
  - **F3 (V3 M-d): la casilla falla cerrada.** `CasillaEstricta` (`app/forms/__init__.py`): solo `y`, `on`, `true` o `1` (sin distinguir mayúsculas) autorizan; `0`, `off`, `no`, `null`, la ausencia y los valores contradictorios son «no».
  - **F4 (V2 M-1 / V1 D5): dos subidas del mismo ticket no se pisan.** `AlmacenVideo.subir` sube sin `upsert` y lanza `YaExiste` ante el 409 «Duplicate»; `guardar` responde «ya subida» (204) sin tocar el archivo. En vivo (6 envíos a la vez, 3 rondas): antes la fila y el archivo no coincidían en 3 de 3; ahora 1×200 + 5×204 y siempre coinciden.
  - **F5 (V2 M-8 / M-9): JS de la grabación.** El grabador avisa (`alCortar`) cuando se corta solo por `max_segundos` y el transporte apaga «Se está grabando este ejercicio» (lo grabado se sube al terminar la serie); `subirGrabacion` pide con `redirect: "manual"` y devuelve `false` ante un redirect (sesión caducada).
  - **F6 (V2 M-7):** sin sesión, el tope del cuerpo de `/grabaciones/subir` es de 64 KB (`TOPE_SIN_SESION`); con sesión sigue siendo `GRABACIONES_MAX_MB` más el margen.
  - **F7 (V4): ids grandes.** `POST /evaluacion/en-vivo/sesion` responde 404 a un `id_paciente` > 2^31−1 sin tocar la base; la auditoría (`construir_evento`) guarda cualquier evento con un id de paciente que no cabe en `Auditoria.paciente_id` sin el número (queda en el log) en vez de perder la fila. Las rutas de grabaciones no tienen el patrón (su `<int(max=…):id_grabacion>` es el id de la grabación; el paciente sale de la fila).
  - **F8 (V3 M-e):** una fila viva sin su archivo en el almacén responde 410 «Este video ya no está disponible» (`AlmacenVideo.bajar` lanza `ArchivoAusente` ante el 404 «Object not found»; un bucket inexistente o cualquier otra falla sigue siendo 503).
  - **F9: documentación.** `docs/seguridad_controles.md` (fila nueva y la sección «Límites conocidos del video de los ejercicios»), `docs/despliegue.md` (migraciones, cron, proxy, límites), `.env.example` y `app/settings.py`: el administrador llega a los videos restableciendo la clave de un kinesiólogo (mitigación: entregar la clave temporal por otro medio); `GRABACIONES_DIAS` solo afecta a los videos nuevos; una ficha borrada a mano deja archivos huérfanos (con la consulta que los detecta); la cuota es por archivo (~70 MB por «video por día» y paciente a 14 días); la última subida se pierde si se navega antes de que termine; las sesiones supervisadas no graban; no probado en Safari/iPhone ni Firefox; `caddy validate` OK y el proxy deja pasar 12 MB y corta 54 MB; pasos de despliegue (las tres migraciones, el cron y `docker compose` con la ruta `/grabaciones/subir`).
- **Archivos:** `supabase/migrations/20261128120000_proteger_autorizacion_video.sql` (nuevo); `app/cli.py`, `app/services/grabaciones.py`, `app/repositories/grabaciones.py`, `app/services/almacen_video.py`, `app/forms/__init__.py`, `app/forms/pacientes.py`, `app/seguridad.py`, `app/auditoria.py`, `app/blueprints/vision.py`, `app/blueprints/grabaciones.py`, `app/static/js/nucleo/grabador.js`, `app/static/js/nucleo/transporte.js`, `app/settings.py`, `.env.example`; `tests/conftest.py` (el doble entiende `not_.in_`, `FakeAlmacen` no pisa y distingue «archivo ausente»); las pruebas de integridad (`tests/test_integridad_*.py`, `tests/test_integracion_integridad_*.py`, `tests/js/grabador.test.js`, `tests/js/transporte.test.js`, `tests/test_grabaciones.py`, `tests/test_purga_grabaciones.py`); `docs/seguridad_controles.md`, `docs/despliegue.md`.
- **Verificación:**
  - Cada defecto se confirmó **en rojo por la razón correcta** antes de arreglarlo (`pytest --runxfail`, o la prueba con el arreglo quitado) y en verde después; se **quitaron 18 marcas `xfail`** de defectos arreglados (F1: 3; F2: 4; F3: 1 con 8 casos; F4: 2; F5: 2; F6: 2; F7: 2; F8: 1 con 2 casos; F9: 1, la de `GRABACIONES_DIAS`). Pruebas nuevas en cada tema (F2 con PostgREST real; F4 con el error real de `storage3`; F8 contra Storage de verdad).
  - Suite `-m "not vision and not e2e"`: **2425 pasan, 24 xfail** sin llaves de la base; **2783 pasan, 32 xfail** con la base y Storage locales (llaves de `supabase status`, no se guardaron); 0 XPASS. `node --test tests/js/*.test.js`: 219 pasan. `ruff check .` y `npm run build` limpios.
  - En Chromium con cámara simulada (guiones de V2): **S6** el aviso se oculta a los 9 s (el video dura 9,0 s y el ejercicio sigue); **S1** y **S4** siguen en verde (la subida con `redirect: "manual"` funciona y las fallas de red no se notan).
- **No se arregló (límites aceptados, siguen como `xfail` etiquetados):** archivo huérfano o fila sin archivo ante una falla ambigua del almacén o de la base (V2 M-2/M-3); el ticket no vuelve a comprobar al kinesiólogo (V2 M-4, V4 token de 6 h); sin cuota por paciente (V2 M-5); el CSRF vence a 1 h (V2 M-6); detalles de la auditoría (V3 M-a/M-b/M-c), `HEAD` sin auditar y cada `Range` baja el archivo completo; el tope de 1000 filas de PostgREST (V4); dos subidas simultáneas de la misma sesión con tipos distintos (V1 D4). Quedó fuera de la lista de esta ronda V1 D8 (el administrador que borra un ejercicio con un video vigente recibe un mensaje genérico; la base lo impide y no quedan huérfanos).

## 2026-12-03: despliegue con Docker Compose y GitHub Actions

- Stack completo en `docker-compose.yml` (app sin root, Caddy, Postgres de Supabase, PostgREST, Storage); se elimina `deploy/docker-compose.prod.yml`.
- `deploy/desplegar.sh` (respaldo, migraciones, comprobación y vuelta atrás), `restaurar.sh`, `generar-env.sh`, `crear-admin.sh`.
- `deploy.yml` despliega `main` con runner propio (apagado hasta `DEPLOY_ENABLED=true`). Guía: `DEPLOYMENT.md`.
- No probado: servidor de la UTA, runner, certificado real.

## [2026-12-28] Instalación con un solo comando y todo dentro de Docker
- **Problema:** para instalar en el servidor de la universidad había que clonar el repositorio, editar el `.env` a mano y programar dos tareas en `crontab`. No se podía usar un certificado entregado en archivos ni instalar sin internet.
- **Cambio:** `instalar.sh` (instala o actualiza; cuatro formas de HTTPS), servicios `tareas` (borra videos vencidos) y `respaldos` (respaldo diario) en `docker-compose.yml`, variable `PROXY_TLS` en el proxy, `deploy/empaquetar.sh` (paquete con las imágenes) y `deploy/probar-instalador.sh` (lo instala en un Docker limpio y sin red). Guía: `INSTALACION.md`.
- **No se probó:** el servidor de la universidad, un certificado real ni su proxy.

## [2026-12-28] Ensayo de instalación en un servidor virtual y arreglos
- **Ensayo:** Ubuntu Server 24.04 en máquina virtual (4 núcleos, 8 GB), Docker oficial y sin internet, siguiendo `INSTALACION.md`: alta de cuentas, ejercicio con cámara y video, corte de luz, actualización con datos, restauración y proxy nginx.
- **Arreglos:** `instalar.sh` revisa antes de empezar que el certificado, la clave y el dominio correspondan, que los puertos estén libres y que no falte el `.env` de una base existente. La migración `20261228110000_limitaciones_basicas.sql` agrega «Silla de ruedas» y «Sin brazos», que en un servidor nuevo no existían.
