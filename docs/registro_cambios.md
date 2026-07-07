# Registro de cambios — Adult-Trainer

Bitácora de cada mejora implementada sobre el código original (rama
`main`, commit `01e7b5a`), para sustentar el informe de esta etapa del
proyecto. Cada entrada indica: qué problema del diagnóstico resuelve
(ver `informe_estado_adult_trainer.md`), qué se cambió, en qué archivos,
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
