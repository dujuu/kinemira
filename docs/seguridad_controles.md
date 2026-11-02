# Controles de seguridad de Kinemira

Qué protege el código, dónde está y con qué prueba se comprueba. Sirve para sustentar la sección de seguridad del
informe y para que quien revise el sistema encuentre cada control sin leer todo el código.

**Alcance y honestidad.** Kinemira maneja datos de salud de personas mayores. Este documento **alinea el código con**
los controles tecnológicos de **ISO/IEC 27001:2022 (Anexo A)** y lo **verifica contra la lista de comprobación de
OWASP ASVS 5.0**. **No es una certificación**: ISO 27001 certifica a una organización y su sistema de gestión, no un
programa. Los títulos de control se citan de memoria del Anexo A (2022); antes de entregarlos como referencia formal
conviene cotejarlos con ISO/IEC 27002:2022. De los capítulos de ASVS, los números V1, V2, V6 y V7 se verificaron en
fuentes públicas; el resto se cita por nombre y número de la versión 5.0.

Estado: ✅ implementado y probado · 🟡 parcial · ⬜ pendiente (con su historia del backlog).

## 1. Control de acceso y autenticación

| Control | Qué hace el código | Dónde | Prueba | Estado |
|---|---|---|---|---|
| ISO A.5.15 / A.8.3 · ASVS V8 *Authorization* | Cada ruta exige sesión y rol; un kinesiólogo solo ve **sus** pacientes (403 si es ajeno), sus rutinas y sus cápsulas (privadas). El administrador no entra a los datos clínicos de las cápsulas. | `app/auth.py` (`roles_required`, `owns_paciente`), `blueprints/capsulas.py` (`_capsula_propia`), `blueprints/programa.py` | `test_pacientes.py`, `test_capsulas.py`, `test_programa.py`, `test_seguridad.py` | ✅ |
| ISO A.8.2 | Rutas de administración separadas (usuarios, ejercicios, auditoría), solo rol Administrador. | `blueprints/usuarios.py`, `ejercicios.py`, `auditoria.py` | `test_usuarios.py`, `test_ejercicios.py` | ✅ |
| ISO A.5.17 / A.8.5 · ASVS V6 *Authentication* | Contraseñas **siempre derivadas con scrypt** (werkzeug) con costo configurable (por defecto N=2^17, r=8, p=1, el mínimo de OWASP) que se actualiza solo al ingresar; **ya no se acepta texto plano** (comando `migrar-contrasenas` para las heredadas) y la base rechaza todo valor sin derivar. Política de largo y composición, bloqueo de intentos por IP y por usuario, mensaje único «usuario o contraseña incorrectos», cuenta desactivable, contraseña temporal que obliga a cambiarla. | `app/auth.py`, `app/cli.py`, `services/migracion_contrasenas.py`, `blueprints/auth.py`, `seguridad.py`, migración `20261025100000` | `test_auth.py`, `test_contrasenas.py`, `test_integracion_contrasenas.py`, `test_seguridad.py` | ✅ |
| ASVS V7 *Session Management* | Cookie `HttpOnly`, `SameSite=Lax`, `Secure` con HTTPS, vigencia de 8 h, `session_protection="strong"`, la sesión se invalida al cerrar. | `app/seguridad.py` | `test_seguridad.py` | ✅ |
| Segundo factor (RFN-2) | **Descartado por decisión del equipo (Juan, 22/10/2026)**: HU-36 no se implementa. Riesgo aceptado para las cuentas clínicas; lo compensan scrypt, límites de intentos por IP y por usuario, sesión de 8 h, auditoría y las políticas de fila (HU-30). | — | — | ⬜ (aceptado; **[PENDIENTE: avisar al cliente y reflejarlo en el documento de requisitos]**) |
| ISO A.5.15 / A.8.3 · ASVS V8 · HU-30 *acceso por fila* | **La base aplica sus propias reglas por rol**: cada petición consulta con un JWT de 2 minutos firmado por el servidor (`uid`, `rol`, `pid`) y las políticas de `20261025110000_rls_por_rol.sql` limitan las filas (persona mayor: lo suyo; kinesiólogo: sus pacientes y cápsulas; administrador: cuentas, biblioteca, auditoría y fichas, no las cápsulas). Nadie con identidad de usuario lee la contraseña (permiso por columna). Sin identidad, la consulta va como `anon` (nada). Si una ruta olvidara un permiso, la base lo negaría. | `repositories/identidad.py`, `repositories/base.py`, migración `20261025110000` | `test_integracion_rls.py` (36, JWT firmados), `test_integracion_app_rls.py` (la app real bajo RLS), `test_identidad.py`, E2E | ✅ |
| Uso de la clave de servicio (omite RLS) | Solo donde no hay identidad todavía o es del sistema: ingreso y cargar la sesión, código de la persona mayor, auditoría, decisiones de acceso (403 y no «no existe»), altas y cambios de cuentas y todo lo que toca la contraseña, y lo que se guarda tras verificar un token firmado. Todo pasa por `como_servicio()`, visible con `grep`. | `repositories/base.py` y los puntos de llamada | `test_integracion_app_rls.py` | ✅ |

| ISO A.5.15 / A.8.5 · ASVS V6, V7, V8 · cuenta de la persona mayor | Entra con un **código personal** (10 caracteres, ~49,5 bits) o su enlace, sin segundo factor por decisión registrada (RFN-2); en la base solo queda su **huella HMAC-SHA256** con una clave derivada del secreto del servidor; caduca (180 días), se revoca y se regenera; un único mensaje de error; límite de intentos por IP; sesión de la persona mayor tolerante al cambio de IP, las clínicas siguen en modo estricto. Su cuenta **solo alcanza sus datos**: ninguna ruta lleva el id de un paciente y una prueba abre todas las rutas del sistema con su sesión. | `services/acceso_paciente.py`, `blueprints/ingreso.py`, `blueprints/mi.py` | `test_acceso_paciente.py`, `test_integracion_acceso.py` | ✅ |
| ASVS V13 · configuración | El **enlace de acceso** que se entrega a la persona mayor se arma con la dirección pública configurada (`URL_PUBLICA`), no con la cabecera `Host` de la petición (la manda quien la hace). Lo detectó semgrep (`flask-url-for-external-true`). En producción es obligatoria. | `blueprints/programa.py`, `.env.example` | `test_acceso_paciente.py` | ✅ |
| ASVS V8 · integridad de lo medido | Cada serie del recorrido pide un **token firmado**; el navegador no decide qué ejercicio ni qué paciente se mide, y las series sin cámara no aceptan ningún valor del navegador (la de tiempo exige el 80 % del tiempo transcurrido). Lo medido por cámara, por tiempo y lo declarado se guardan distinguidos. | `services/sesion_capsula.py`, `blueprints/_recorrido.py` | `test_recorrido.py` | ✅ |

## 2. Protección de los datos y de los registros

| Control | Qué hace el código | Dónde | Prueba | Estado |
|---|---|---|---|---|
| ISO A.5.33 · Ley 20.584 (ficha clínica) | **Borrado lógico**: dar de baja a un paciente lo marca inactivo y conserva su historial; un usuario con pacientes y un ejercicio con resultados no se pueden borrar (restricciones de la base). | migración `20261023100000`, `repositories/pacientes.py` | `test_pacientes.py`, `test_integracion_modelo.py` | ✅ |
| ISO A.8.3 · defensa en profundidad | Todas las tablas con **RLS activado y sin permisos para `anon`/`authenticated`**; solo el servidor (`service_role`) accede, y la clave de servicio vive en variables de entorno, nunca en el código ni en el navegador. Las funciones SQL de cápsulas solo las ejecuta `service_role`. | migraciones `20261021000000`, `20261023140000`, `app/settings.py` | `test_seguridad.py`, `test_integracion_capsulas.py` (anónimo rechazado) | ✅ |
| ISO A.5.34 · Leyes 19.628 y 21.719 | Se guarda solo lo necesario del paciente; el caudal medido (HT-27) no incluye imágenes ni datos personales; los resultados de cámara no guardan video. | `services/registros.py`, `static/js/camara.js` (`?medir=1`) | `test_registro_evaluacion.py` | 🟡 |
| ISO A.8.10 · Ley 21.719 (derechos del titular) | Falta definir plazos de conservación y el procedimiento para atender solicitudes de acceso, rectificación y eliminación. | — | — | ⬜ (E6) |
| ISO A.8.24 *Cryptography* · ASVS V11, V12 | HTTPS y HSTS se activan con `FORZAR_HTTPS=1` detrás de un proxy (`ProxyFix`); la cámara del navegador exige HTTPS fuera de `localhost`. **El despliegue con HTTPS real aún no existe.** | `app/seguridad.py` | `test_seguridad.py` | 🟡 (HU de despliegue, E6) |
| Copias de seguridad y restauración | No documentadas. | — | — | ⬜ |

## 3. Validación y desarrollo seguro

| Control | Qué hace el código | Dónde | Prueba | Estado |
|---|---|---|---|---|
| ISO A.8.28 *Secure coding* · ASVS V1, V2 | **Validación en el servidor** con WTForms en todos los formularios (rangos, listas cerradas, largo); las consultas pasan por el cliente de Supabase (parametrizadas), sin SQL armado a mano; la búsqueda limpia los caracteres especiales del filtro; las restricciones `check` de la base son la segunda barrera. Plantillas con autoescape de Jinja. | `app/forms/`, `repositories/base.py`, migraciones | `test_pacientes.py`, `test_ejercicios.py`, `test_capsulas.py`, `test_integracion_*.py` | ✅ |
| ASVS V3 *Web Frontend Security* | **CSP estricta** (`script-src 'self'`, sin inline ni `eval`), `X-Frame-Options`/`frame-ancestors none`, `Referrer-Policy`, `Permissions-Policy` (solo la cámara). Las pantallas son componentes de Vue compilados (sin el compilador de plantillas en el navegador, así que sin `eval`) y servidos desde el propio servidor; los datos de cada pantalla viajan en un bloque `application/json` que no se ejecuta, y cada ruta entrega solo los campos que la pantalla muestra. | `app/seguridad.py`, plantilla `formCapsula.html` | `test_seguridad.py`, `tests/e2e/test_capsulas_navegador.py` | ✅ |
| ISO A.8.20 / A.8.22 · HT-09 canal de tiempo real | El canal de cámara **solo lo abre quien tiene sesión**; con `URL_PUBLICA` queda atado a ese dominio (y a `ALLOWED_ORIGINS`); un mensaje que no son bytes o pasa de 2 MiB se descarta y cada conexión tiene un tope de cuadros por segundo (`limits`). | `socket_events.py`, `extensions.py`, `services/tope_cuadros.py`, `settings.py` | `test_evaluacion_camara.py` (apretón de manos real de Engine.IO con origen ajeno) | ✅ |
| ISO A.5.34 · datos clínicos | **Observaciones** del kinesiólogo: fechadas por el servidor, de solo agregar (ni la aplicación ni ninguna identidad de usuario las edita o borra) y visibles solo para el kinesiólogo del paciente (política de fila). Las incompatibilidades entre ejercicios y limitaciones solo las escribe el administrador, con una función que comprueba su rol con el JWT. | migraciones `20261026100000`, `20261027100000` | `test_integracion_rls.py`, `test_seguimiento.py`, `test_compatibilidad.py` | ✅ |
| ISO A.5.34 · datos de salud fuera del sistema · HU-26 | El **reporte de progreso en PDF** solo lo descarga el kinesiólogo a cargo del paciente (otro kinesiólogo, el administrador y la persona mayor reciben 403). Cada página dice a quién pertenece, quién lo generó y cuándo, y que es confidencial. Se entrega como adjunto sin caché (`no-store`), con un nombre de archivo **sin el nombre de la persona**, con tope de descargas por hora y cada descarga queda en la auditoría. El texto de la base se escapa antes de dibujarse. | `blueprints/seguimiento.py` (`reporte_pdf`), `services/reporte.py`, `utils/pdf_reporte.py` | `test_reporte.py`, `test_integracion_app_rls.py` | ✅ |
| ASVS V3 · CSRF | `CSRFProtect` global; cada POST lleva token; una prueba recorre **todas** las rutas con POST y falla si alguna no está cubierta. | `app/extensions.py` | `test_csrf.py` | ✅ |
| ISO A.8.26 / A.8.27 | Arquitectura en capas (ruta → formulario → servicio → repositorio → base) con reglas puras en `services/`; guardado de agregados en una **transacción** (funciones SQL); unicidad y no solapamiento garantizados por la base. | `app/services/`, `app/repositories/`, migraciones | `test_integracion_capsulas.py` | ✅ |
| ISO A.8.25 / A.8.32 | Cambios solo por commit con CI en verde (estilo, seguridad, pruebas, motor de visión, migraciones contra Postgres, imagen). La protección de ramas de GitHub no se usa (decisión del equipo: el control es a nivel de código). | `.github/workflows/ci.yml` | CI | ✅ |
| ISO A.8.29 *Security testing* · ISO A.8.8 | En cada envío: `ruff`, **bandit** (severidad media o alta), **semgrep** (reglas Flask, Python y OWASP Top 10; 0 hallazgos al incorporarlo), **gitleaks** sobre todo el historial, **pip-audit** de las dependencias fijadas. Pruebas de seguridad propias (RLS, auditoría de solo agregar, permisos entre usuarios). | `.github/workflows/ci.yml`, `.gitleaks.toml`, `.gitleaksignore` | CI | ✅ |
| Prueba dinámica (DAST) | No se ha corrido OWASP ZAP contra la aplicación en marcha. | — | — | ⬜ (candidato: tras desplegar con HTTPS) |
| ISO A.8.9 *Configuration* · ASVS V13 | Configuración tipada y validada al arrancar (`pydantic-settings`): si falta una clave o es corta, la app no inicia. Imagen base fijada por *digest*, versiones de dependencias fijadas, CLI de Supabase fijada. | `app/settings.py`, `Dockerfile`, `requirements.lock.txt` | `test_seguridad.py`, CI (job imagen) | ✅ |
| ISO A.8.4 · gestión de secretos | Ninguna clave en el código actual. **Hallazgo:** la historia de Git conserva una clave `anon` de Supabase del proyecto original de 2023 (commit `01e7b5a1`); ese proyecto dejó de existir. Queda registrada y revisada en `.gitleaksignore`; si el proyecto antiguo siguiera activo habría que rotarla. | `.gitleaksignore` | CI (gitleaks) | 🟡 |

## 4. Registro y trazabilidad

| Control | Qué hace el código | Dónde | Prueba | Estado |
|---|---|---|---|---|
| ISO A.8.15 *Logging* · ASVS V16 | **Auditoría de accesos**: quién hizo qué sobre qué paciente, cuándo y con qué resultado, para toda ruta de los módulos de datos clínicos (incluidas cápsulas y programa); sin contraseñas, cuerpos de formulario ni búsquedas. La tabla es **de solo agregar** (un *trigger* impide modificar o borrar) y el administrador la consulta con filtros. Registro de eventos con niveles (`logging`). | `app/auditoria.py`, `services/auditoria.py`, `app/logs.py`, migración `20261021120000` | `test_auditoria.py`, `test_integracion_*` | ✅ |
| ISO A.5.33 (trazabilidad de datos) | Cada fila clínica guarda cuándo se creó y modificó (`moddatetime`) y quién la creó. | migración `20261023100000` | `test_integracion_modelo.py` | ✅ |
| ASVS V16 *Error Handling* | Páginas de error propias sin trazas; los fallos de la base se registran con detalle en el log y se muestran al usuario como un mensaje comprensible. | `blueprints/errores.py`, cada ruta | `test_robustez.py` | ✅ |
| ISO A.8.16 *Monitoring* | No hay alertas automáticas sobre la auditoría. | — | — | ⬜ |

## 5. Lo que queda abierto (para el informe y el siguiente sprint)

1. **HTTPS y despliegue** domiciliario real (E6): sin él, la cámara no funciona fuera de `localhost` y los datos viajarían sin cifrar.
2. **Derechos del titular y conservación** de datos (Ley 21.719) y política de respaldos.
3. **Segundo factor de autenticación**: descartado por decisión del equipo (HU-36); avisar al cliente y reflejarlo en el documento de requisitos.
4. **Prueba dinámica** con OWASP ZAP sobre la aplicación desplegada.
5. **Rotación** de la clave `anon` del proyecto de 2023 si siguiera activo.
