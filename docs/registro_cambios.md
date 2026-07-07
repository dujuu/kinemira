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
