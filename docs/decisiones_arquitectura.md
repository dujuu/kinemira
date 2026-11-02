# Decisiones de arquitectura y su porqué

Formato: **Decisión** · **Por qué** · **Qué cuesta** · **Dónde se ve**. Las más importantes primero.

## 1. El motor de visión no se modifica
**Decisión.** `app/functions.py` (detección de pose, máquina de conteo, umbrales de calidad) se trata como congelado: todo lo demás
(transporte, voz, guía, adaptación a la conexión, evolución) se construye *alrededor* consumiendo sus señales.
**Por qué.** Los umbrales clínicos están calibrados contra una versión concreta de MediaPipe y de su modelo, y contra videos reales; un
cambio sin volver a validar invalida esa calibración sin que nadie lo note. Por eso las dependencias están fijadas con `==`, el
modelo se descarga con su SHA-256 verificado y hay pruebas que reproducen el conteo sobre videos reales (`pytest -m vision`).
**Qué cuesta.** Un límite conocido: el motor arma la sesión por **número de cuadros** (8 seguidos en la postura inicial), no por
tiempo, así que con menos de ~20 cuadros por segundo puede perder repeticiones. Cambiarlo es una decisión sobre el motor y queda
abierta (`docs/medicion_caudal.md`). **Dónde.** `requirements.txt`, `app/models/descargar_modelo.sh`, `tests/vision/`.

## 2. La cámara la captura el navegador, el servidor solo evalúa
**Decisión.** `getUserMedia` en el navegador, cuadros JPEG binarios por Socket.IO al servidor, que responde coordenadas.
**Por qué.** El servidor puede correr en un contenedor sin acceso a hardware (en Windows no está bien soportado) y la cámara es la
de cada casa. **Qué cuesta.** Exige HTTPS fuera de `localhost` (HU-31) y consume subida de la casa (HU-28). **Dónde.** `socket_events.py`,
`transporte.js`, `docs/canal_tiempo_real.md`.

## 3. Capas con reglas puras en el medio
**Decisión.** Ruta → formulario (WTForms) → **servicio puro** (sin Flask ni base) → repositorio → Postgres.
**Por qué.** Las reglas (progreso, evolución, compatibilidad, recorrido) se prueban sin servidor ni base, y se reutilizan entre
pantallas (la persona mayor, la sesión supervisada y el kinesiólogo comparten el mismo plan). **Qué cuesta.** Más archivos pequeños.
**Dónde.** `app/services/`, `app/repositories/` (un mixin por agregado), `tests/`.

## 4. Seguridad en la base y no solo en las rutas
**Decisión.** Políticas de fila (RLS) por rol; cada petición consulta con un JWT corto con la identidad de quien la hace. La clave
de servicio, que las omite, queda para el ingreso, la auditoría y lo que el servidor guarda tras verificar un token firmado, y todo
uso se marca con `como_servicio()`.
**Por qué.** Son datos de salud de personas mayores: si una ruta olvidara un permiso, la base igual lo negaría. La contraseña no
se puede leer con ninguna identidad de usuario. **Qué cuesta.** Un secreto más que administrar (`SUPABASE_JWT_SECRET`) y políticas
que probar contra Postgres real. **Dónde.** `repositories/identidad.py`, `20261025110000_rls_por_rol.sql`, `tests/test_integracion_rls.py`.

## 5. Bibliotecas existentes antes que código propio
**Decisión.** Voz con la API nativa del navegador, `limits` para topes, `PyJWT`, scrypt de werkzeug, `htmx` vendorizado, Caddy para
el certificado, axe-core para accesibilidad. Código propio solo donde el problema es del dominio (cuándo decir qué, cómo comparar
con la vez anterior, la máquina de la cápsula).
**Por qué.** Menos superficie para errores y menos que mantener; es la línea que pidió el equipo desde el Sprint 2.

## 6. JavaScript: el núcleo sin compilar y las pantallas como islas Vue
**Decisión.** La lógica (máquina de la cápsula, ejecutor, transporte, guía, voz) sigue en módulos que funcionan como script clásico y como
módulo de Node, sin bibliotecas ni compilación. Las **pantallas con estado** se escriben como componentes Vue 3 (`front/`, compilados con
Vite) y se montan como «islas» dentro de las páginas de Flask/Jinja; no es una aplicación de una sola página. Son tres:
la sesión de la persona mayor (`SesionPaciente.vue`), la sesión supervisada (`SupervisionKine.vue`) y la evaluación en tiempo real
(`EvaluacionKine.vue` + `evaluacion.js` + `overlay.js`, el dibujo del esqueleto). Reemplazan a `paciente/vista.js`, `capsula/supervision.js`
y `camara.js`. Las pantallas de alta, edición y listado se quedan en Jinja + htmx, y `ui.js` (ayudas de Bootstrap) no cambia.
**Cómo funciona.** Cada pantalla es una *entrada* de Vite que sale como `app/static/dist/<nombre>.js` y se carga con
`<script type="module">`; Vue va en un fragmento compartido (`dist/chunks/`). El componente solo muestra un estado reactivo y emite
eventos; el cableado con el ejecutor y el transporte vive en la entrada, igual que antes. Conservan las clases CSS, los `data-*`, los
`id` y los roles ARIA, de modo que `paciente-app.css`, `camara.css`, axe y las pruebas de navegador siguen valiendo.
**Por qué.** La política de seguridad (CSP) prohíbe scripts en línea y `eval`: se usa Vue **sin el compilador de plantillas en el
navegador** (las plantillas se compilan en el build), así que el resultado cumple `script-src 'self'`; incluso desaparece el último
script en línea (el de `cam.html`). El núcleo se queda sin compilar para seguir probándolo con `node --test`. Vue ordena el estado de
pantallas que antes eran más de mil líneas de manipulación del DOM.
**Costos asumidos.** Node solo en una etapa del Dockerfile (la imagen final sigue siendo Python), `front/package-lock.json`, `npm audit` en
el CI; `app/static/dist/` no se versiona (se genera en el build). Las pruebas del servidor que verificaban estas pantallas leyendo el HTML
de la respuesta ahora leen el componente (la plantilla de Jinja solo entrega el punto de montaje y los datos).
**Dónde.** `front/`, `app/static/js/`, `tests/js/`.

## 7. Pantalla de la persona mayor aparte de la del profesional
**Decisión.** Otro layout y otros estilos (`layouts/paciente.html`, `paciente-app.css`), WCAG 2.2 AA con contraste 7:1, texto de 24 px,
objetivos de 72 px y como máximo dos acciones por pantalla, verificado con axe-core en Chrome real.
**Por qué.** Es otra persona con otras necesidades (RFN-6, RFN-9). **Dónde.** `docs/accesibilidad.md`.

## 8. Cápsulas privadas, ajustar el plan es copiar
**Decisión.** Una cápsula es de su autor; reutilizarla es duplicarla. Ajustar el plan de un paciente copia la cápsula vigente, cierra
la asignación vieja hoy y asigna la copia desde mañana, en una transacción.
**Por qué.** Los resultados guardados apuntan a la cápsula y a sus ejercicios: editar «en el lugar» rompería la trazabilidad de qué
hizo la persona bajo qué plan. **Dónde.** `ajustar_plan` (migración `20261026100000`).

## 9. Lo clínico lo define el cliente
**Decisión.** Las incompatibilidades entre ejercicios y limitaciones nacen vacías y las carga el administrador con lo que dicte el
kinesiólogo; los tiempos por ejercicio están marcados `PENDIENTE_VALIDAR`; las frases de la guía también. La advertencia informa y
nunca bloquea. **Por qué.** El equipo no es el clínico. **Dónde.** `20261027100000_incompatibilidades.sql`, `frases_guia.json`.

## 10. Sin segundo factor de autenticación (HU-36 descartada)
**Decisión.** No se implementa el segundo factor que pedía RFN-2 para las cuentas clínicas (decisión de Juan, 22/10/2026).
**Qué cuesta.** Riesgo aceptado, compensado con scrypt, límites de intentos por IP y por usuario, sesión de 8 h, auditoría y
políticas de fila. **[PENDIENTE: avisar al cliente y reflejarlo en el documento de requisitos.]**

## 11. Un solo proceso con hilos
**Decisión.** `gunicorn --worker-class gthread --workers 1 --threads 50`. **Por qué.** Las sesiones de cámara viven en memoria del
proceso y los topes de intentos usan memoria; con más de un proceso habría que externalizar ambos (`RATELIMIT_STORAGE_URI=redis://…`
y un registro de sesiones compartido). **Qué cuesta.** Un servidor por despliegue; alcanza para el volumen del programa.
