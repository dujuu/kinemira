# Especificación UX/UI: perfiles, usuarios y cuentas de GerontoApp-Modular

Sesión: 2026-10-03-refactor-perfiles-usuarios-ux · Fase 1/7 · Autor: ux-designer
Consumidores: design-system-engineer (Fase 2), coder (Fases 4 y 5), accessibility-specialist (Fase 7).

Código base analizado: `GerontoApp-Modular/GerontoApp-Modular/app/` (controllers.py, layouts kineLayout/adminLayout/loginLayout, login.html, listarPacientes, infoPaciente, editarPaciente, listarSesiones, kine.html, admin.html). Paleta tomada de `docs/avance1/mockups/` (#2e44ad, #2b66f0, #eb6c36; fondo #d6dffb; texto #1b1f3b; fuente Noto Sans).

Convención de este documento: los textos entre comillas son copy final y literal. `[Institución]` es un marcador: nombre y logo reales viven en un único punto configurable (ver 0.3). No se cambia la marca existente en esta fase.

---

## 0. Principios y decisiones transversales

### 0.1 Usuarios y contexto de uso

| Usuario | Rol en el sistema | Dispositivo | Necesidades clave |
|---|---|---|---|
| Kinesiólogo/a | `Kinesiologo` | Tablet 768 y escritorio; a veces móvil | Entrar rápido, encontrar un paciente en pocos toques, registrar sesiones sin perder datos, cambiar su propia contraseña sin ayuda |
| Administrador/a | `Administrador` | Escritorio, a veces tablet | Crear cuentas, desactivar a quien deja la institución, recuperar acceso de alguien que olvidó su clave, sin dejar el sistema sin administrador |
| Paciente (persona mayor) | Sin login | No usa esta interfaz | Fuera de alcance. Sus datos se muestran solo a personal |

### 0.2 Reglas globales de diseño

1. Targets táctiles y de clic >= 44x44 px (botones, ítems de menú, filas con acción, checkboxes con su label clicable).
2. Densidad moderada: tabla con filas de 56 px mínimo en escritorio; texto base 16 px; nunca menos de 14 px para texto secundario.
3. Nunca ícono solo para acciones primarias o destructivas: siempre texto visible (en móvil se admite ícono + texto corto). Ícono solo permitido con `aria-label` y tooltip y solo en acciones secundarias de tabla en escritorio (ver 4.4).
4. Color nunca es el único portador de significado: chips y alertas llevan ícono + texto.
5. `<html lang="es">`. Viewport: `width=device-width, initial-scale=1` (sin `user-scalable=no` ni `maximum-scale`).
6. Un solo layout base (`layouts/base.html`) con variantes por bloque; fin de la duplicación kine/admin/login (el layout de login es una variante sin navbar).
7. Toda acción que cambia estado es `POST` con token CSRF. Prohibido `GET` para desactivar, eliminar o cerrar sesión.
8. Mensajes del servidor (flash) persistentes hasta que el usuario los descarta; solo los de éxito se autodescartan (ver 8.3). Sin `getElementById('alert-message')` único.
9. Contraseñas: nunca se muestran salvo la temporal una sola vez (ver 4.7); nunca se rellenan de vuelta en formularios tras error.

### 0.3 Marca configurable (punto único)

- Se define una única fuente de verdad: variables de configuración expuestas a todas las plantillas por un context processor: `brand.nombre` (por defecto el texto actual del proyecto), `brand.logo` (ruta en `static/assets/`), `brand.sitio_url` (opcional), `brand.pie` (opcional).
- Ninguna plantilla escribe "SENAMA" ni "Hogar de Cristo" directamente. El logo del header, el favicon, el `<title>` (`{pagina} · {brand.nombre}`), el pie de página, el login y las páginas de error lo leen de `brand`.
- El pie con redes sociales actual pasa a bloque opcional de `brand.pie`; si está vacío no se renderiza.
- En los wireframes de este documento: `[Institución]`.

### 0.4 Paleta funcional (a validar por design-system-engineer)

| Token sugerido | Valor | Uso | Nota de contraste (verificar con herramienta) |
|---|---|---|---|
| `--gt-primary` | #2e44ad | Botón primario, ítem de navbar activo, enlaces | Sobre blanco alto contraste (~8:1) |
| `--gt-primary-hover` | oscurecer 10% de primary | Hover primario | |
| `--gt-accent` | #2b66f0 | Foco, enlaces secundarios | Sobre blanco ~4.8:1: OK para texto normal solo justo; preferir primary para texto |
| `--gt-warm` | #eb6c36 | Acento decorativo, indicadores | Sobre blanco ~3:1: NO usar como color de texto pequeño ni como único borde de foco; si es fondo de botón, texto #1b1f3b |
| `--gt-bg` | #d6dffb atenuado (propuesta #f4f6fd para fondo de página) | Fondo | El #d6dffb completo como fondo de página cansa; usarlo en cabeceras o chips |
| `--gt-text` | #1b1f3b | Texto principal | |
| Semánticos | success #1f7a4d, warning #8a5a00 sobre #fff4d6, danger #b3261e, info #2e44ad | Alertas y chips | Pares texto/fondo >= 4.5:1 |

Foco visible global: anillo de 3 px `#2b66f0` con separación de 2 px, contraste >= 3:1 contra fondo adyacente; nunca `outline: none` sin sustituto.

### 0.5 Breakpoints

| Nombre | Ancho de referencia | Bootstrap | Contenedor |
|---|---|---|---|
| Móvil | 375 | `<576` | Fluido, margen 16 px |
| Tablet | 768 | `md` | Fluido, margen 24 px |
| Escritorio | 1200 | `xl` | `max-width: 1140px` centrado, margen 24 px |

### 0.6 Modelo de datos mínimo que la UI asume (a confirmar por backend)

`Usuarios`: `id, username, password(hash), rol, nombre_completo, activo (bool, default true), creado_en, ultimo_acceso`. Para el flujo de contraseña temporal se recomienda (opcional) `debe_cambiar_password (bool)`; ver Assumptions.

---

## 1. Login

**Ruta:** `GET/POST /login` (acepta `?next=/ruta`).

**Objetivo:** que el personal ingrese a su cuenta en menos de 15 segundos, sin ambigüedad ante errores.

**Usuario:** Kinesiólogo/a y Administrador/a. Necesidad: entrar rápido, ver si la clave está bien escrita, saber qué hacer si no puede entrar.

### 1.1 Layout por breakpoint

Móvil 375 (tarjeta a ancho completo, sin sombra, fondo `--gt-bg`):
```
+-----------------------------------+
|            [logo Institución]     |
|        GerontoApp                 |
|   Inicia sesión para continuar    |
|                                   |
|  [alerta de error aquí, si hay]   |
|                                   |
|  Usuario                          |
|  [______________________________] |
|  Contraseña                       |
|  [___________________] [Mostrar]  |
|                                   |
|  [        Iniciar sesión        ] |
|                                   |
|  ¿No puedes entrar? Contacta a    |
|  un administrador.                |
+-----------------------------------+
```

Tablet 768: tarjeta centrada, ancho 480 px, sombra suave, padding 32 px, centrada vertical y horizontalmente.

Escritorio 1200: igual que tablet; opcional panel lateral izquierdo (50%) con logo grande y el texto "Seguimiento kinesiológico para personas mayores" sobre `--gt-primary`, formulario a la derecha (50%). El panel lateral se oculta bajo `lg`.

### 1.2 Inventario de componentes

- Logo (`brand.logo`, `alt="[Institución]"` resuelto desde `brand.nombre`), título `h1` "GerontoApp" (nombre de producto existente), subtítulo.
- Flash/alert (ver 8.3) en la parte superior del formulario, `role="alert"` para errores.
- Form field: Usuario (text, `autocomplete="username"`, `autocapitalize="none"`, `autofocus`, `spellcheck="false"`).
- Form field: Contraseña (password, `autocomplete="current-password"`) con botón "Mostrar" / "Ocultar" (`type="button"`, `aria-pressed`, `aria-controls="password"`).
- Botón primario "Iniciar sesión" ancho completo (en móvil y tablet), alto 48 px.
- Texto de ayuda sin enlace de recuperación (no hay autoservicio): "¿No puedes entrar? Contacta a un administrador."
- Campo oculto `next` (solo si es una ruta interna válida; ver 1.5) y `csrf_token`.

### 1.3 Jerarquía de contenido
1. Identidad (logo + nombre) 2. Título de la tarea 3. Error (si existe) 4. Campos 5. Acción primaria 6. Ayuda.

### 1.4 Estados

| Elemento | Default | Hover | Focus | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Campo Usuario/Contraseña | Borde gris #8a90b5, fondo blanco, label arriba | Borde primary | Anillo foco 3 px | n/a | n/a | Borde danger + ícono; solo se marca el campo vacío ("Ingresa tu usuario." / "Ingresa tu contraseña.") | n/a |
| Botón Mostrar/Ocultar | Texto "Mostrar" | Fondo gris claro | Anillo foco | n/a | n/a | n/a | Texto cambia a "Ocultar", `aria-pressed="true"` |
| Botón Iniciar sesión | Primary lleno | Primary oscurecido | Anillo foco | Tras enviar: deshabilitado | Spinner + texto "Ingresando..." y `aria-busy="true"`; evita doble envío | n/a | Redirige (no hay pantalla de éxito) |
| Alerta | No visible | n/a | Recibe foco programático al renderizarse con error | n/a | n/a | Ver 1.6 | n/a |

### 1.5 Comportamiento de `next`
- Si el usuario llega a una ruta protegida sin sesión, se redirige a `/login?next=<ruta>`; tras autenticarse se redirige a esa ruta.
- `next` solo se acepta si es una ruta relativa interna (empieza con `/` y no con `//`, sin esquema ni host). Si no es válida, se ignora y se usa la portada del rol (`/inicio`).
- Mensaje informativo cuando hay `next` (sesión expirada o acceso protegido): "Inicia sesión para continuar."
- Si el usuario ya tiene sesión y entra a `/login`, se redirige a su portada.

### 1.6 Copy exacto

| Situación | Texto | Tipo | Notas |
|---|---|---|---|
| Título | "Inicia sesión" | h1 | |
| Subtítulo | "Ingresa con tu usuario y contraseña." | p | |
| Label usuario | "Usuario" | | |
| Label contraseña | "Contraseña" | | Corrige el typo "Constraseña" |
| Botón | "Iniciar sesión" | | |
| Mostrar/ocultar | "Mostrar" / "Ocultar" | | `aria-label` completo: "Mostrar contraseña" / "Ocultar contraseña" |
| Credenciales inválidas (usuario inexistente O clave errada, mismo mensaje) | "Usuario o contraseña incorrectos." | danger | Un solo mensaje para no revelar si el usuario existe |
| Cuenta desactivada | "Tu cuenta está desactivada. Contacta a un administrador." | warning | Solo se muestra si las credenciales son correctas; con credenciales incorrectas siempre se muestra el mensaje genérico |
| Campos vacíos | "Ingresa tu usuario." / "Ingresa tu contraseña." | error de campo | Validación nativa + servidor |
| Sesión cerrada | "Cerraste sesión correctamente." | success | Tras `POST /logout` |
| Sesión expirada / acceso protegido | "Inicia sesión para continuar." | info | |
| Error de red/servidor al enviar | "No pudimos iniciar tu sesión. Intenta de nuevo en un momento." | danger | |
| Ayuda | "¿No puedes entrar? Contacta a un administrador." | texto secundario | |

Al fallar, se conserva el valor de Usuario y se vacía Contraseña; el foco va al campo Contraseña.

### 1.7 Accesibilidad
- Labels visibles y asociados con `for`; no depender solo del placeholder ni de floating labels sin texto persistente.
- Alerta de error con `role="alert"`; el mensaje se asocia a los campos con `aria-describedby` y `aria-invalid="true"` solo en errores de campo vacío.
- Orden de tabulación: Usuario > Contraseña > Mostrar > Iniciar sesión.
- Botón Mostrar: `aria-pressed`, no cambia el foco; la contraseña revelada no se anuncia automáticamente.
- Compatible con gestores de contraseñas (`autocomplete` correctos).
- Título de página: "Iniciar sesión · [Institución]".

### 1.8 Criterios de aceptación
- [ ] Credenciales erróneas (usuario inexistente o clave mala) muestran exactamente "Usuario o contraseña incorrectos." y nada más que lo distinga.
- [ ] Cuenta con `activo = false` y credenciales correctas muestra "Tu cuenta está desactivada. Contacta a un administrador." y no inicia sesión.
- [ ] Mostrar/Ocultar alterna el tipo del campo y `aria-pressed`; funciona con teclado.
- [ ] `next` externo (`//evil.com`, `https://...`) se ignora.
- [ ] No existe el texto "Constraseña". `lang="es"`.
- [ ] El mensaje de error no desaparece solo.
- [ ] Doble envío evitado (botón deshabilitado + "Ingresando...").

---

## 2. Navbar compartida por rol y menú de usuario

**Objetivo:** orientar (dónde estoy, a dónde puedo ir) y dar acceso permanente a perfil y cierre de sesión.

**Usuario:** todo usuario autenticado. Necesidad: encontrar secciones sin interpretar íconos; cerrar sesión con seguridad en equipos compartidos.

### 2.1 Ítems por rol

| Rol | Ítems (etiqueta + ícono) | Ruta |
|---|---|---|
| Kinesiologo | Inicio (`fa-house`), Pacientes (`fa-users`), Tiempo real (`fa-video`) | `/inicio`, `/pacientes`, `/video_template` |
| Administrador | Inicio (`fa-house`), Usuarios (`fa-user-gear`), Ejercicios (`fa-dumbbell`) | `/inicio`, `/usuarios`, `/listar_ejercicios` |

Etiqueta de "Tiempo real": texto corto "Tiempo real" (antes solo tooltip largo "Retroalimentación en tiempo real"; el tooltip puede quedar como `title`).

Nota para implementación: `/inicio` redirige a `administrador_main` o `kinesiologo_main` según rol; mientras existan las rutas actuales, el ítem Inicio apunta a la ruta del rol. Los nombres de ruta actuales pueden mantenerse como alias.

### 2.2 Layout por breakpoint

Escritorio 1200 (alto 64 px, fondo blanco, borde inferior 1 px, o fondo `--gt-primary` con texto blanco; decisión del design-system-engineer, mantener consistente):
```
[logo] [Institución]   Inicio  Pacientes  Tiempo real          [ (JM) Juan Meneses v ]
                       ======                                   Kinesiólogo
```
Ítem activo: subrayado/indicador inferior de 3 px + peso 600 + `aria-current="page"`.

Tablet 768: igual que escritorio con los ítems en la barra; el nombre del usuario se acorta a iniciales + nombre truncado (máx. 18 caracteres con elipsis, nombre completo en `title`).

Móvil 375: barra con logo, botón hamburguesa "Menú" (con texto visible o `aria-label="Abrir menú"`), y avatar de usuario a la derecha. Menú se despliega bajo la barra a ancho completo:
```
+-----------------------------------+
| [logo]            (JM)    [ Menú ]|
+-----------------------------------+
| Inicio                            |
| Pacientes                         |
| Tiempo real                       |
| --------------------------------- |
| Juan Meneses                      |
| Kinesiólogo                       |
| Mi perfil                         |
| Cerrar sesión                     |
+-----------------------------------+
```
En móvil el bloque de usuario se integra al menú plegable (sin segundo dropdown anidado).

### 2.3 Menú de usuario (escritorio y tablet)

Disparador: botón con avatar de iniciales (círculo 36 px, fondo `--gt-primary`, texto blanco) + nombre + chevron. Alto de botón 44 px. `aria-haspopup="menu"`, `aria-expanded`.

Contenido del panel (ancho 260 px, alineado a la derecha):
```
+-----------------------------+
| Juan Meneses                |
| Kinesiólogo  (chip de rol)  |
| ---------------------------- |
| [ícono] Mi perfil           |
| ---------------------------- |
| [ícono] Cerrar sesión       |
+-----------------------------+
```
- "Cerrar sesión" es un `<form method="post" action="/logout">` con botón de texto (token CSRF); estilo normal (no rojo lleno; el rojo se reserva a acciones destructivas de datos).
- Cierra con Esc, clic fuera o selección; el foco vuelve al disparador.
- Navegación con flechas arriba/abajo, Inicio/Fin (patrón de menú de Bootstrap Dropdown es aceptable con ítems `button`/`a` reales).

### 2.4 Inventario
Logo/marca (enlace a Inicio, `aria-label="Ir al inicio"`), lista de navegación (`<nav aria-label="Principal">`), disparador de menú de usuario, panel de menú, avatar de iniciales, chip de rol, botón hamburguesa, enlace "Saltar al contenido" (primer elemento focuseable; `href="#contenido"`; texto "Saltar al contenido").

El logo ya no enlaza a un sitio externo en pestaña nueva: enlaza a Inicio. El enlace externo (si se desea) vive en el pie vía `brand.sitio_url`.

### 2.5 Estados de ítem de navegación

| Estado | Visual |
|---|---|
| Default | Texto `--gt-text` sobre fondo de barra, ícono + etiqueta |
| Hover | Fondo `--gt-bg` (tinte primary 8%), sin cambiar el color a rojo (se elimina el hover rojo actual) |
| Focus | Anillo 3 px |
| Active (ruta actual) | Indicador inferior 3 px primary + `aria-current="page"` + peso 600 |
| Disabled | No aplica en navegación; un ítem sin permiso no se renderiza |
| Loading | No aplica |

Disparador de usuario: default / hover (fondo tinte) / focus (anillo) / abierto (`aria-expanded="true"`, fondo tinte).

### 2.6 Copy
"Inicio", "Pacientes", "Tiempo real", "Usuarios", "Ejercicios", "Mi perfil", "Cerrar sesión", "Menú", "Saltar al contenido". Rol visible: "Administrador" o "Kinesiólogo" (con tilde; el valor interno sigue siendo `Kinesiologo`). Texto de avatar: iniciales (máx. 2) derivadas de `nombre_completo`; `aria-hidden="true"` porque el nombre ya se lee.

### 2.7 Accesibilidad
- `<nav aria-label="Principal">`; un solo `h1` por página, no la navbar.
- Ícono decorativo `aria-hidden="true"`; el texto es la etiqueta accesible.
- Menú móvil operable con teclado; Esc lo cierra y devuelve el foco al botón.
- Relación nombre/rol del usuario disponible para lectores de pantalla en el disparador: `aria-label="Menú de usuario: Juan Meneses, Kinesiólogo"`.

### 2.8 Criterios de aceptación
- [ ] "Cerrar sesión" tiene texto visible y es `POST` con CSRF; `GET /logout` ya no cierra sesión (responde 405 o redirige).
- [ ] Un kinesiólogo no ve "Usuarios" ni "Ejercicios"; un administrador no ve "Pacientes" (ver Assumptions).
- [ ] El ítem activo se marca en cada pantalla, incluso en rutas hijas (p. ej. `/paciente/12` marca "Pacientes").
- [ ] "Mi perfil" aparece en ambos roles.
- [ ] Un solo parcial de navbar (`components/navbar.html`) parametrizado por rol.

---

## 3. Mi perfil

**Ruta:** `GET /perfil`, `POST /perfil` (editar nombre), `POST /perfil/contrasena` (cambiar clave).

**Objetivo:** que cada usuario vea los datos de su cuenta, corrija su nombre y cambie su contraseña por su cuenta.

**Usuario:** cualquier usuario autenticado. Necesidades: confirmar que está en la cuenta correcta, mantener su clave segura sin pedir ayuda, entender claramente qué requisitos cumple su nueva clave.

### 3.1 Layout por breakpoint

Móvil 375 (una columna, tarjetas apiladas):
```
Mi perfil
Administra los datos de tu cuenta.

+-- Datos de la cuenta ---------------+
| (JM)  Juan Meneses                  |
|       [Kinesiólogo]  [Activa]       |
| Usuario        jmeneses             |
| Cuenta creada  12 mar 2026          |
| Último acceso  3 oct 2026, 09:14    |
+-------------------------------------+
+-- Nombre -----------------------------+
| Nombre completo                       |
| [____________________________]        |
| [ Guardar cambios ]                   |
+---------------------------------------+
+-- Cambiar contraseña -----------------+
| Contraseña actual [____________][Mostrar]
| Nueva contraseña  [____________][Mostrar]
|  requisitos (checklist)               |
| Repite la nueva   [____________][Mostrar]
| [ Cambiar contraseña ]                |
+---------------------------------------+
```

Tablet 768: una columna centrada, `max-width: 640px`; tarjetas apiladas.

Escritorio 1200: dos columnas dentro del contenedor: izquierda (4/12) tarjeta "Datos de la cuenta" (sticky); derecha (8/12) tarjetas "Nombre" y "Cambiar contraseña" apiladas.

### 3.2 Inventario
Page header (título "Mi perfil" + descripción), tarjeta de resumen con avatar de iniciales, chips de rol y estado, lista de definición (usuario, fechas), formulario Nombre (form field), formulario Contraseña (3 form fields con mostrar/ocultar), checklist de requisitos (lista con estado por requisito), botones, flash.

Campos de solo lectura (usuario, rol, fechas) se muestran como texto, no como inputs deshabilitados. Nota bajo "Usuario": "El usuario y el rol los gestiona un administrador."

### 3.3 Jerarquía
1. Quién soy (resumen) 2. Corregir nombre (acción frecuente, riesgo bajo) 3. Cambiar contraseña (acción menos frecuente, riesgo alto, formulario separado con su propio botón).

Dos formularios independientes: un error en uno no borra el otro.

### 3.4 Requisitos de contraseña (política propuesta, ver Assumptions)
- Al menos 8 caracteres.
- Al menos una letra y un número.
- Distinta de la contraseña actual.
- No contiene el nombre de usuario.
- Coincide con la repetición.

Checklist en vivo (`aria-live="polite"`, se anuncia el cambio cuando un requisito pasa a cumplido, sin sobrecargar: se actualiza al salir del campo y al escribir con debounce de 400 ms). Cada línea con ícono + texto: pendiente ("circle" gris), cumplido ("check" verde, texto "Cumplido" oculto visualmente, `visually-hidden`), incumplido tras intento de envío ("x" rojo). No solo color.

### 3.5 Estados

| Elemento | Default | Hover | Focus | Disabled | Loading | Error | Success |
|---|---|---|---|---|---|---|---|
| Guardar cambios (nombre) | Primary; deshabilitado si el valor no cambió | Oscurecido | Anillo | Gris, `aria-disabled`; mientras no hay cambios | Spinner + "Guardando..." | Mensaje bajo el campo, borde danger | Flash "Tus datos se guardaron." y el encabezado de la tarjeta de resumen refleja el nuevo nombre |
| Cambiar contraseña | Primary (disabled hasta llenar los 3 campos) | Oscurecido | Anillo | Deshabilitado hasta que los 3 campos tengan contenido | Spinner + "Cambiando..." | Error en el campo correspondiente | Flash success, los 3 campos se vacían; el foco va al flash |
| Campo contraseña | Borde gris | Borde primary | Anillo | n/a | n/a | Borde danger + texto de error debajo | Sin marca de éxito por campo (evita ruido), solo el checklist |
| Página completa | Datos cargados | | | | Skeleton de tarjeta de resumen (solo si la carga supera 300 ms) | 500 con 8.x | |
| Empty | No aplica (siempre hay datos). "Último acceso" vacío: "Sin registro" | | | | | | |

### 3.3 (cont.) Copy exacto

| Elemento | Texto |
|---|---|
| Título de página | "Mi perfil" |
| Descripción | "Administra los datos de tu cuenta." |
| Tarjeta 1 título | "Datos de la cuenta" |
| Etiquetas | "Usuario", "Rol", "Estado", "Cuenta creada", "Último acceso" |
| Ayuda de usuario/rol | "El usuario y el rol los gestiona un administrador." |
| Último acceso nulo | "Sin registro" |
| Tarjeta 2 título | "Nombre" |
| Label nombre | "Nombre completo" |
| Botón nombre | "Guardar cambios" |
| Tarjeta 3 título | "Cambiar contraseña" |
| Descripción | "Por seguridad, ingresa tu contraseña actual para elegir una nueva." |
| Labels | "Contraseña actual", "Nueva contraseña", "Repite la nueva contraseña" |
| Título checklist | "Tu nueva contraseña debe cumplir:" |
| Requisitos | "Al menos 8 caracteres", "Al menos una letra y un número", "Distinta de la contraseña actual", "No contiene tu nombre de usuario", "Coincide con la repetición" |
| Botón contraseña | "Cambiar contraseña" |
| Éxito nombre | "Tus datos se guardaron." |
| Éxito contraseña | "Tu contraseña se cambió correctamente." |
| Error nombre vacío | "Ingresa tu nombre completo." |
| Error nombre largo | "El nombre no puede superar los 100 caracteres." |
| Error actual incorrecta | "La contraseña actual no es correcta." |
| Error no cumple requisitos | "La nueva contraseña no cumple los requisitos." |
| Error igual a la actual | "La nueva contraseña debe ser distinta de la actual." |
| Error no coincide | "Las contraseñas no coinciden." |
| Error servidor | "No pudimos guardar los cambios. Intenta de nuevo." |

Si la contraseña actual es incorrecta no se invalida la sesión; se recomienda limitar intentos (backend; ver Warnings).

### 3.6 Si el usuario llega con contraseña temporal
Si existe `debe_cambiar_password`, tras iniciar sesión se redirige a `/perfil` con banner info persistente: "Tu contraseña es temporal. Cámbiala para continuar." y las demás rutas redirigen a `/perfil` hasta cambiarla. En ese estado la tarjeta "Nombre" sigue disponible y el campo "Contraseña actual" se etiqueta igual (la temporal).

### 3.7 Accesibilidad
- Cada campo con `<label>` visible; errores con `id` referenciado por `aria-describedby` y `aria-invalid="true"`.
- Al fallar el envío, el foco va al primer campo con error (o al resumen de error con `role="alert"` si hay más de uno).
- Autocomplete: `current-password`, `new-password` (x2); `autocomplete="name"` en nombre.
- Checklist: lista `<ul>`; los estados no dependen del color.
- Botones deshabilitados con `aria-disabled` y texto de ayuda visible del motivo no necesario (los requisitos ya son visibles).

### 3.8 Criterios de aceptación
- [ ] Cambiar contraseña exige la actual correcta; con la actual errónea muestra "La contraseña actual no es correcta." sin cambiar nada.
- [ ] Nunca se muestra la contraseña ni su hash en ningún lugar.
- [ ] Tras éxito se mantiene la sesión y los campos se vacían.
- [ ] Editar nombre actualiza el nombre mostrado en navbar y portada sin cerrar sesión.
- [ ] Usuario y rol son de solo lectura (no hay forma de auto-promoverse editando el POST: el servidor ignora `rol`/`username` en este endpoint).
- [ ] Los dos formularios se envían y validan por separado.

---

## 4. Administración de usuarios

**Rutas:** `GET /usuarios` (listado), `GET/POST /usuarios/nuevo`, `GET/POST /usuarios/<id>/editar`, `POST /usuarios/<id>/desactivar`, `POST /usuarios/<id>/reactivar`, `POST /usuarios/<id>/restablecer`. Solo rol Administrador (otros: 403).

**Objetivo:** que un administrador gestione el ciclo de vida de las cuentas con seguridad y poca fricción.

**Usuario:** Administrador/a. Necesidades: encontrar rápido a una persona, crear la cuenta de un colega nuevo, bloquear acceso a quien se va (sin borrar su historial), dar una clave nueva a quien la olvidó, y no poder dejar el sistema inutilizable por error.

### 4.1 Listado `/usuarios`

Layout escritorio 1200:
```
Usuarios                                          [+ Nuevo usuario]
Gestiona las cuentas de acceso a GerontoApp.

[ Buscar por nombre o usuario  (lupa) ]  [Rol: Todos v]  [Estado: Todos v]  [Limpiar filtros]
                                                              
Mostrando 8 de 12 usuarios                                  
+-------------------+-----------+--------------+-----------+----------------+--------------+
| Nombre            | Usuario   | Rol          | Estado    | Último acceso  | Acciones     |
+-------------------+-----------+--------------+-----------+----------------+--------------+
| (JM) Juan Meneses | jmeneses  | [Kinesiólogo]| [Activo]  | 3 oct, 09:14   | Editar  [...]|
| (AL) Ana López    | alopez    | [Administrador]| [Activo]| Hoy, 08:02     | Editar  [...]|
| (PR) Pedro Ruiz   | pruiz     | [Kinesiólogo]| [Inactivo]| 14 sep         | Editar  [...]|
+-------------------+-----------+--------------+-----------+----------------+--------------+
Página 1 de 2                                         [Anterior] [1] [2] [Siguiente]
```
Menú de acciones por fila ("[...]" = botón con texto "Más acciones", 44 px): "Restablecer contraseña", "Desactivar" o "Reactivar". "Editar" es botón secundario visible con texto.

Tablet 768: la columna "Último acceso" se oculta; resto igual; búsqueda y filtros en una fila (búsqueda ancho 50%).

Móvil 375: la tabla se transforma en lista de tarjetas (patrón "tabla responsiva", ver 9.5):
```
+-------------------------------------+
| (JM) Juan Meneses                   |
| jmeneses                            |
| [Kinesiólogo] [Activo]              |
| Último acceso: 3 oct, 09:14         |
| [ Editar ]  [ Más acciones v ]      |
+-------------------------------------+
```
Filtros se colapsan tras un botón "Filtros" (con contador cuando hay activos: "Filtros (2)").

Reglas del listado:
- Búsqueda por nombre o usuario, insensible a mayúsculas y tildes, aplicada por GET (`?q=`), con botón o Enter; sin búsqueda en vivo obligatoria. Filtros `?rol=administrador|kinesiologo&estado=activo|inactivo`. Los parámetros se reflejan en la URL (compartible, funciona con "atrás").
- Orden por defecto: activos primero, luego nombre ascendente. Cabeceras "Nombre" y "Último acceso" ordenables (`aria-sort`).
- Paginación de 10 por página.
- Contador de resultados con `aria-live="polite"`.
- Fila del propio administrador: chip adicional "Tú" y la acción "Desactivar" no se ofrece (ver 4.6).
- Usuarios inactivos: texto en gris (contraste >= 4.5:1) + chip "Inactivo"; no se ocultan por defecto.

Estados del listado:

| Estado | Comportamiento |
|---|---|
| Default | Tabla con datos |
| Hover (fila) | Fondo tinte; no clicable completa (las acciones son botones) |
| Focus | Anillo en cada botón y control |
| Loading | Skeleton de 5 filas si la carga supera 300 ms; botón buscar con spinner |
| Empty (sin usuarios con filtros) | Empty state (9.4): ícono `fa-user-slash`, título "No hay usuarios que coincidan", texto "Prueba con otra búsqueda o quita los filtros.", acción "Limpiar filtros" |
| Empty (sistema sin usuarios) | Caso teórico; texto "Aún no hay usuarios.", acción "Crear usuario" |
| Error | Alerta danger con "No pudimos cargar los usuarios. Intenta de nuevo." y botón "Reintentar" |
| Success | Flash tras acciones (ver tabla de mensajes, 8.4) |

### 4.2 Crear usuario `/usuarios/nuevo`

Layout: una columna, tarjeta `max-width: 640px` en tablet y escritorio, ancho completo en móvil. Botones al pie: "Crear usuario" (primario) y "Cancelar" (secundario, enlace a `/usuarios`). En móvil, botones apilados a ancho completo con el primario arriba.

```
< Volver a usuarios
Nuevo usuario
Crea una cuenta de acceso para personal de la institución.

Nombre completo *      [______________________]
Usuario *              [______________________]
  Solo minúsculas, números, punto y guion bajo. Entre 3 y 30 caracteres.
Rol *                  ( ) Kinesiólogo   ( ) Administrador
  Kinesiólogo: gestiona pacientes y sesiones. Administrador: gestiona usuarios y ejercicios.
Contraseña inicial *   [______________________] [Mostrar]  [Generar]
  (checklist de requisitos igual a 3.4)
Repite la contraseña * [______________________]

[ Crear usuario ]  [ Cancelar ]
```
- El rol es un grupo de radios (2 opciones, visibles de un vistazo) con descripción de cada una; sin valor preseleccionado para evitar error de privilegio. 
- "Generar" crea una contraseña aleatoria cumpliendo los requisitos y la muestra en el campo (visible) para que el administrador la comunique; lleva texto de ayuda: "Compártela por un canal seguro. La persona podrá cambiarla en Mi perfil."
- Alternativa simplificada aceptable para implementación: omitir "Repite la contraseña" cuando la contraseña se generó automáticamente.
- Éxito: redirige a `/usuarios` con flash "Usuario creado: {nombre}." 
- Validación del nombre de usuario único en servidor (y en vivo opcional en blur): error "Ese usuario ya existe. Elige otro."

Estados de campo (form field, ver 9.8): default, hover, focus, disabled (no aplica en alta), error (borde danger + ícono + mensaje bajo el campo con `aria-describedby`), success (no se marca por campo). Botón primario: deshabilitado durante envío con spinner "Creando...".

### 4.3 Editar usuario `/usuarios/<id>/editar`

Mismo formulario que 4.2 con:
- Campos: Nombre completo, Rol (radios). Usuario (username) de solo lectura en la primera versión (texto, no input) con nota "El usuario no se puede cambiar." (evita romper referencias; si el backend lo permite, mover a decisión posterior).
- Sin campo de contraseña. En su lugar, tarjeta lateral/inferior "Acceso" con:
  - Estado actual (chip) y fechas (creada, último acceso).
  - Botón "Restablecer contraseña" (secundario).
  - Botón "Desactivar usuario" (secundario con borde danger) o "Reactivar usuario" (secundario primary).
- En el propio usuario administrador: el cambio de rol a Kinesiólogo se bloquea si es el último administrador activo (ver 4.6); radios del rol deshabilitados con texto de ayuda: "Eres el único administrador activo. Asigna otro administrador antes de cambiar tu rol."
- Para editar el propio nombre se ofrece enlace "Para cambiar tu contraseña ve a Mi perfil." (no se restablece la propia clave desde aquí).
- Botón "Guardar cambios" (deshabilitado hasta que haya cambios) y "Cancelar".
- Éxito: flash "Cambios guardados." y vuelve al listado conservando filtros previos.

Layout escritorio: columna principal 8/12 (formulario) + columna 4/12 (tarjeta "Acceso"). Tablet/móvil: la tarjeta "Acceso" queda debajo del formulario.

### 4.4 Desactivar y reactivar (con confirmación en modal)

Se usa desactivación lógica (`activo = false`), nunca borrado físico, para conservar la historia de sesiones y registros.

**Modal de desactivar** (se abre desde "Desactivar" en menú de la fila o botón de edición):
```
+------------------------------------------+
| Desactivar a Pedro Ruiz?            [X]  |
|                                          |
| Pedro Ruiz no podrá iniciar sesión.      |
| Sus pacientes y sesiones se conservan.   |
| Podrás reactivar la cuenta cuando quieras.|
|                                          |
|                 [Cancelar] [Desactivar]  |
+------------------------------------------+
```
- Título: "¿Desactivar a {nombre}?" (con signos de interrogación de apertura).
- Cuerpo: "{nombre} no podrá iniciar sesión. Sus pacientes y sesiones se conservan. Puedes reactivar la cuenta cuando quieras."
- Botones: "Cancelar" (secundario, foco inicial) y "Desactivar" (danger). El foco inicial va en "Cancelar" (acción segura por defecto).
- Enviar: botón con spinner "Desactivando..."; `POST /usuarios/<id>/desactivar`.
- Éxito: flash "Usuario desactivado: {nombre}." 

**Modal de reactivar** (confirmación liviana, no destructiva):
- Título: "¿Reactivar a {nombre}?"
- Cuerpo: "{nombre} podrá volver a iniciar sesión con su contraseña actual."
- Botones: "Cancelar" / "Reactivar" (primary).
- Éxito: flash "Usuario reactivado: {nombre}."

Comportamiento común del modal (componente 9.6): foco atrapado, Esc y clic en el fondo cancelan (mientras no esté enviando), foco vuelve al botón que lo abrió, `role="dialog" aria-modal="true" aria-labelledby aria-describedby`. Si JavaScript falla, el botón de la fila debe caer a una página de confirmación `GET` o el formulario debe quedar inerte (nunca una acción sin confirmar).

### 4.5 Restablecer contraseña (contraseña temporal mostrada una sola vez)

Flujo:
1. El administrador elige "Restablecer contraseña" (fila o pantalla de edición).
2. Modal de confirmación: título "¿Restablecer la contraseña de {nombre}?"; cuerpo "Se creará una contraseña temporal y la actual dejará de funcionar. Se mostrará una sola vez."; botones "Cancelar" / "Restablecer" (primary; no danger porque es reversible por repetición).
3. `POST /usuarios/<id>/restablecer` genera una contraseña aleatoria (>= 12 caracteres, legible: sin 0/O, 1/l/I) la guarda hasheada, marca `debe_cambiar_password` si existe.
4. La respuesta (misma página, no redirección con querystring) muestra un modal/tarjeta de resultado, la contraseña temporal NO se guarda en sesión ni en flash persistente más allá de esa única respuesta:

```
+------------------------------------------------+
| Contraseña temporal creada                [X]  |
|                                                |
| Entrégasela a Pedro Ruiz. Esta es la única     |
| vez que podrás verla.                          |
|                                                |
|   [ q7K-mP4x-Vw2n ]            [ Copiar ]      |
|                                                |
| La persona deberá cambiarla al iniciar sesión. |
|                                                |
|                       [ Ya la copié, cerrar ]  |
+------------------------------------------------+
```
- Contraseña en fuente monoespaciada 20 px, seleccionable, `aria-label="Contraseña temporal"`; botón "Copiar" cambia a "Copiado" durante 3 s con anuncio `aria-live="polite"` ("Contraseña copiada al portapapeles.").
- El modal no se cierra con clic en el fondo ni con Esc accidental sin advertencia; el único cierre es el botón "Ya la copié, cerrar" o la X; al cerrar, la contraseña se elimina del DOM. Recargar la página no la vuelve a mostrar.
- Cabecera de la respuesta con `Cache-Control: no-store`.
- Éxito: tras cerrar, flash "Contraseña restablecida para {nombre}."
- Un administrador no puede restablecer su propia contraseña desde aquí (usa "Mi perfil"); la opción no se muestra en su fila.
- Error: "No pudimos restablecer la contraseña. No se hizo ningún cambio." 

### 4.6 Protecciones de seguridad

| Regla | Comportamiento de UI | Mensaje |
|---|---|---|
| Un admin no puede desactivarse a sí mismo | El botón/acción "Desactivar" no se renderiza en su propia fila ni en su pantalla de edición; en su lugar texto de ayuda | "No puedes desactivar tu propia cuenta." |
| No dejar el sistema sin administrador activo (desactivar al último admin activo) | Acción deshabilitada con `aria-disabled` y tooltip/texto visible; el servidor también lo rechaza (validación obligatoria, la UI no es la defensa) | "No puedes desactivar al único administrador activo." |
| No degradar el rol del último admin activo | Radios de rol deshabilitados en edición; servidor valida | "Debe quedar al menos un administrador activo." |
| Un admin no se restablece su propia contraseña | Acción no mostrada | (ayuda) "Para cambiar tu contraseña ve a Mi perfil." |
| Cuenta desactivada con sesión abierta | Sesión se invalida en la siguiente solicitud (backend: comprobar `activo` en `user_loader`); redirige a `/login` | "Tu cuenta está desactivada. Contacta a un administrador." |
| Doble clic / reenvío | Botón en loading y deshabilitado | n/a |
| Acceso a `/usuarios*` por no administrador | Página 403 (ver 6) | |

La UI debe mostrar el motivo cuando una acción está deshabilitada (texto visible, no solo `title`), porque `title` no es accesible en táctil.

### 4.7 Chips de rol y estado

| Chip | Texto | Estilo | Ícono |
|---|---|---|---|
| Rol Administrador | "Administrador" | Fondo primary 12%, texto #1f2f85 | `fa-user-shield` |
| Rol Kinesiólogo | "Kinesiólogo" | Fondo #e3f3ee, texto #145a40 | `fa-user-doctor` |
| Estado Activo | "Activo" | Fondo #e1f4e8, texto #14532d | `fa-circle-check` |
| Estado Inactivo | "Inactivo" | Fondo #ececf0, texto #4a4d5e | `fa-circle-pause` |
| Propia cuenta | "Tú" | Borde primary, fondo blanco, texto primary | `fa-user` |

### 4.8 Accesibilidad (usuarios)
- Tabla con `<caption class="visually-hidden">Lista de usuarios</caption>`, `<th scope="col">`, `aria-sort`.
- Menú "Más acciones": `aria-haspopup="menu"`; el nombre del usuario forma parte del `aria-label` ("Más acciones para Pedro Ruiz") para distinguir botones repetidos.
- Modal con trampa de foco y regreso de foco.
- Después de aplicar filtros el foco permanece en el control o va al contador de resultados.
- La contraseña temporal se anuncia con el contenedor del modal (`aria-describedby`) y se puede leer por teclado; el botón Copiar tiene alternativa de selección manual.

### 4.9 Criterios de aceptación
- [ ] Búsqueda y filtros combinables, reflejados en URL; "Limpiar filtros" los reinicia.
- [ ] Crear usuario valida nombre único, requisitos de clave y rol obligatorio; la contraseña se guarda hasheada.
- [ ] Desactivar y reactivar piden confirmación en modal; son `POST`; conservan datos.
- [ ] El admin logueado no puede desactivarse ni quedar sin otro admin activo; la restricción se aplica en servidor y se explica en la UI.
- [ ] La contraseña temporal aparece una sola vez, no queda en logs, flash ni URL, y recargar no la muestra de nuevo.
- [ ] Un usuario desactivado no puede iniciar sesión y una sesión abierta suya se cierra en la siguiente petición.
- [ ] Un kinesiólogo que abre `/usuarios` ve la página 403.
- [ ] Tabla se convierte en tarjetas en 375 px sin scroll horizontal.

---

## 5. Pacientes: listado y ficha con pestañas

Reemplaza las rutas sueltas `info_paciente`, `editar_paciente`, `listar_sesiones` y `crear_rutina` por una sola ficha. Las rutas existentes pueden quedar como redirecciones 301/302 durante la transición.

**Usuario:** Kinesiólogo/a. Necesidad: ver "mis pacientes", abrir uno y trabajar con sus datos, sesiones y rutinas en un solo lugar sin perder el contexto.

### 5.1 Listado de pacientes `/pacientes`

Reemplaza `/listar_pacientes/<id_kinesiologo>` (el id sale de la sesión; se evita exponer y manipular el id en la URL). Esto también cierra la brecha de que un kinesiólogo vea pacientes de otro cambiando el id.

Layout escritorio 1200:
```
Pacientes                                             [+ Nuevo paciente]
Personas que atiendes en [Institución].

[ Buscar por nombre (lupa) ]                         Mostrando 12 pacientes

+-----------------------+--------+--------------------+----------------+
| Nombre                | Edad   | Última sesión      | Acciones       |
+-----------------------+--------+--------------------+----------------+
| (MG) María González   | 78 años| 28 sep 2026        | [Abrir ficha]  |
| (JP) José Pérez       | 82 años| Sin sesiones       | [Abrir ficha]  |
+-----------------------+--------+--------------------+----------------+
```
- Toda la fila lleva un enlace en el nombre (`<a>` a `/paciente/<id>`) y un botón explícito "Abrir ficha". Se retiran los 5 botones de colores por fila (info, sesiones, rutinas, editar, eliminar); esas acciones viven en la ficha.
- "Última sesión" y "Edad" solo se muestran si el backend las puede proveer sin costo de diseño; si no, se omiten (no inventar datos). Mínimo viable: Nombre + "Abrir ficha".
- Edad calculada desde `fecha_nacimiento`; texto "78 años".
- "Nuevo paciente" abre `/pacientes/nuevo` (página con el formulario de 5.4) en lugar del formulario incrustado a la izquierda; esto libera el listado y funciona mejor en móvil.

Tablet 768: igual que escritorio sin columna "Última sesión".
Móvil 375: lista de tarjetas (nombre, edad, botón "Abrir ficha"); botón "Nuevo paciente" fijo al pie de la pantalla (barra inferior de acción, 56 px) o en el encabezado a ancho completo.

Estados del listado:

| Estado | Comportamiento |
|---|---|
| Default | Tabla/tarjetas |
| Hover | Fondo tinte en la fila |
| Focus | Anillo en enlace y botón |
| Loading | Skeleton (solo si > 300 ms) |
| Empty (sin pacientes) | Ícono `fa-users`, título "Aún no tienes pacientes", texto "Registra a tu primer paciente para comenzar a planificar sesiones.", acción primaria "Registrar paciente" |
| Empty (búsqueda sin resultados) | Título "No encontramos pacientes con ese nombre", texto "Revisa la ortografía o prueba con menos letras.", acción "Limpiar búsqueda" |
| Error | Alerta "No pudimos cargar tus pacientes. Intenta de nuevo." + "Reintentar" |
| Success | Flash tras crear/editar/eliminar (8.4) |

### 5.2 Ficha de paciente `/paciente/<id>`

Pestañas controladas por query param `?pestana=datos|sesiones|rutinas` (por defecto `datos`), con carga de servidor por pestaña (enlaces, no solo JS), de modo que atrás/adelante y enlaces compartibles funcionen.

Layout escritorio 1200:
```
Inicio > Pacientes > María González                       (breadcrumb)

(MG)  María González                         [Editar datos]  [Más acciones v]
      78 años · Femenino                                      
-------------------------------------------------------------------------
 [ Datos ]  [ Sesiones (5) ]  [ Rutinas (2) ]
=========
 (contenido de la pestaña activa)
```
- Cabecera fija de paciente: avatar de iniciales (se retira la imagen de ejemplo "Messirve.png"), nombre (`h1`), edad y género.
- "Más acciones" contiene "Eliminar paciente" (danger, con modal 5.5). "Editar datos" es visible, secundario.
- Contadores en pestañas solo si el dato está disponible.

Tablet 768: igual; pestañas con scroll horizontal si no caben.
Móvil 375: cabecera compacta (avatar 48 px + nombre), pestañas en una barra desplazable de 3 ítems a ancho distribuido (cada una >= 44 px de alto, cubre el ancho); acciones de cabecera colapsan en "Más acciones".

Pestaña Datos (modo lectura) en lista de definición:
```
Nombre completo     María González
Fecha de nacimiento 14 mar 1948 (78 años)
Género              Femenino
Peso                62,5 kg
Estatura            1,55 m
```
Con botón "Editar datos" que cambia la pestaña a modo edición (misma pestaña, formulario con los mismos campos, botones "Guardar cambios" / "Cancelar"). Se retira el texto de relleno ("bla bla") de la ficha actual. Valores vacíos: "No registrado".

Pestaña Sesiones:
- Cabecera de pestaña: "Sesiones" + botón primario "Registrar sesión".
- Tabla/tarjetas: Fecha, Objetivo, Evaluación (chip), Comentarios (truncados a 80 caracteres con "ver más"), acciones "Editar" y "Eliminar" (texto visible en tarjeta; en tabla de escritorio pueden ser botones con ícono + `aria-label` y tooltip, solo si el espacio lo exige).
- Chips de evaluación: "No logrado" (danger suave), "Medianamente logrado" (warning suave), "Cumple las expectativas" (success suave); con ícono.
- Formulario "Registrar sesión" en offcanvas lateral (escritorio/tablet) o pantalla completa (móvil): Fecha, Objetivo, Evaluación (select con opción inicial "Selecciona una evaluación" deshabilitada), Comentarios (textarea). El texto "Evalua esta sesión:" se reemplaza por esa opción inicial.
- Empty: ícono `fa-calendar-days`, "Aún no hay sesiones registradas", "Registra la primera sesión de {nombre} para comenzar el seguimiento.", acción "Registrar sesión".

Pestaña Rutinas:
- Cabecera: "Rutinas" + botón primario "Crear rutina".
- Tarjetas por rutina: título, objetivo, duración, notas (resumen), acciones "Ver ejercicios" y "Eliminar" (modal).
- Formulario "Crear rutina": Título, Objetivo, Duración, Notas (campos existentes: titulo, objetivo, duracion, notas).
- Empty: ícono `fa-dumbbell`, "Este paciente aún no tiene rutinas", "Crea una rutina y agrégale ejercicios del catálogo.", acción "Crear rutina".
- Nota para backend: la consulta de rutinas actual no filtra por paciente (`select('*')`); la ficha debe filtrar por `fk_id_paciente`.

### 5.3 Estados de la ficha

| Estado | Comportamiento |
|---|---|
| Default | Datos cargados, pestaña activa resaltada (`aria-selected="true"`) |
| Hover pestaña | Fondo tinte |
| Focus | Anillo; flechas izq/der mueven el foco entre pestañas (patrón tabs ARIA) |
| Disabled | Una pestaña sin permiso no se renderiza; no hay pestañas deshabilitadas |
| Loading | Skeleton en el panel al cambiar pestaña (> 300 ms); `aria-busy` |
| Error de carga de pestaña | Alerta dentro del panel "No pudimos cargar esta sección. Intenta de nuevo." + "Reintentar" (el resto de la ficha sigue usable) |
| Empty | Ver cada pestaña |
| Success | Flash en la parte superior de la ficha tras guardar |

### 5.4 Formulario de paciente (crear y editar; mismos campos)

Campos: Nombre completo*, Fecha de nacimiento*, Género* (radios "Femenino", "Masculino"; si el modelo admite más opciones, agregar "Otro" en una decisión posterior del cliente: [PENDIENTE]), Peso (kg), Estatura (m). Ayuda de unidades dentro de la etiqueta y `inputmode="decimal"`.

Validación:
- Nombre: obligatorio, máx. 100.
- Fecha: no futura; edad esperada 40–110 años como advertencia suave, no bloqueo: "Revisa la fecha: la edad resultante es de {n} años."
- Peso: entre 20 y 300; Estatura: entre 1,00 y 2,20 (el HTML actual usa 0–2,20; el rango inferior es una propuesta a validar con el equipo clínico).
- Los campos ocultos `idPaciente` y `fkIdKinesiologo` desaparecen del formulario; el servidor toma el kinesiólogo de la sesión.
- Se retira el botón "Limpiar" (riesgo de pérdida de datos y confunde con "Cancelar"); en su lugar "Cancelar".

Copy: títulos "Nuevo paciente" / "Editar datos de {nombre}"; botones "Registrar paciente" / "Guardar cambios" / "Cancelar"; errores: "Ingresa el nombre del paciente.", "Ingresa la fecha de nacimiento.", "La fecha de nacimiento no puede ser futura.", "Selecciona el género.", "El peso debe estar entre 20 y 300 kg.", "La estatura debe estar entre 1,00 y 2,20 m."

### 5.5 Eliminar paciente (modal obligatorio)

El enlace GET actual a `/eliminar_paciente/<id>` se reemplaza por `POST /paciente/<id>/eliminar`.
- Título: "¿Eliminar a {nombre}?"
- Cuerpo: "Se eliminarán sus datos, sesiones y rutinas. Esta acción no se puede deshacer."
- Para reducir errores, campo de confirmación escribiendo el nombre es opcional; mínimo: foco inicial en "Cancelar".
- Botones: "Cancelar" / "Eliminar paciente" (danger).
- Éxito: flash "Paciente eliminado: {nombre}." y redirige a `/pacientes`.
- Mismo patrón para eliminar sesión ("¿Eliminar la sesión del {fecha}?") y rutina ("¿Eliminar la rutina {título}?"), ambos `POST`.

### 5.6 Mapa de rutas nuevas de pacientes (ver sección 10 para el resumen)

### 5.7 Accesibilidad
- Tabs: `role="tablist"`, `role="tab"`, `role="tabpanel"`, `aria-controls`, `aria-labelledby`; tabindex rovingo (solo la pestaña activa en el orden de tabulación; flechas para cambiar).
- Breadcrumb `<nav aria-label="Ruta de navegación">` con `aria-current="page"` en el último ítem; el primer ítem lleva texto "Inicio" (no solo ícono).
- La cabecera del paciente es el `h1`; los títulos de pestaña son `h2`.
- Todas las acciones de tabla incluyen el contexto en `aria-label`: "Editar sesión del 28 de septiembre".
- Los chips de evaluación incluyen texto, no solo color.

### 5.8 Criterios de aceptación
- [ ] `/pacientes` lista solo pacientes del kinesiólogo en sesión y no acepta id por URL.
- [ ] Un kinesiólogo que abre `/paciente/<id>` de otro kinesiólogo recibe 403 (o 404 si el equipo decide no revelar existencia; ver Warnings).
- [ ] Estado vacío en listado y en cada pestaña con acción primaria.
- [ ] Datos / Sesiones / Rutinas accesibles por URL con `?pestana=` y por teclado.
- [ ] Eliminaciones son `POST` con modal; no quedan enlaces GET destructivos.
- [ ] No hay datos de ejemplo, imagen de relleno ni texto "bla bla" en la ficha.
- [ ] Rutinas filtradas por paciente.

---

## 6. Páginas de error 403, 404 y 500

**Objetivo:** explicar qué pasó, sin culpar, y dar una salida clara.

**Usuario:** cualquier persona; puede no estar autenticada (500 y 404) o estar autenticada sin permiso (403).

### 6.1 Layout común (todos los breakpoints)
Tarjeta centrada vertical y horizontalmente dentro del layout base (con navbar si hay sesión; sin navbar si no). Ancho máx. 560 px; padding 32 px; en móvil ancho completo con margen 16 px.
```
              [ícono 64 px, decorativo]
                       403
          No tienes permiso para ver esta página
   Tu cuenta no tiene acceso a esta sección. Si crees que
   es un error, contacta a un administrador.

        [ Ir al inicio ]   [ Volver ]
```
- Código de error visible como texto secundario (para soporte).
- Botón primario "Ir al inicio" (a la portada del rol, o a `/login` si no hay sesión: etiqueta "Ir a iniciar sesión"). Secundario "Volver" (`history.back()`, solo si hay historial; si no, se omite).
- Marca desde `brand`; mismo estilo que el resto; se reemplaza `404.css` y el contenido de `404.html`/`500.html` por un único parcial con variantes.
- El 403 no filtra qué recurso existe (no menciona ids ni nombres).

### 6.2 Copy exacto

| Código | `h1` | Texto | Botón primario | Ícono sugerido |
|---|---|---|---|---|
| 403 | "No tienes permiso para ver esta página" | "Tu cuenta no tiene acceso a esta sección. Si crees que es un error, contacta a un administrador." | "Ir al inicio" | `fa-lock` |
| 404 | "No encontramos esta página" | "La dirección puede estar mal escrita o la página ya no existe." | "Ir al inicio" | `fa-compass` |
| 500 | "Algo salió mal de nuestro lado" | "No pudimos completar la solicitud. Intenta de nuevo en unos minutos. Si el problema continúa, avísale a un administrador." | "Ir al inicio" | `fa-triangle-exclamation` |
| 405 (opcional) | "Esta acción no está disponible" | "Vuelve al inicio e inténtalo desde allí." | "Ir al inicio" | `fa-ban` |
| Sin sesión (401 vía login_required) | No es página de error: redirige a `/login?next=...` con "Inicia sesión para continuar." | | | |

500: no mostrar traza ni detalles técnicos; opcional un código de referencia corto (`Referencia: 7F3A-92`) vinculado al log del servidor [PENDIENTE: depende de backend].

### 6.3 Estados
Páginas estáticas: default, hover/focus en botones (estándar), sin loading ni empty. El 500 debe renderizar aun si falla la sesión o la base de datos (plantilla sin consultas; la navbar con datos de usuario se omite si no se puede resolver el usuario: layout "mínimo").

### 6.4 Accesibilidad
`h1` único con el mensaje; `<title>`: "{código}: {h1 corto} · [Institución]"; foco inicial en el `h1` (`tabindex="-1"`) para lectores de pantalla; ícono `aria-hidden`; contraste AA.

### 6.5 Criterios de aceptación
- [ ] 403 se devuelve con estado HTTP 403 para kinesiólogo en `/usuarios*` (hoy no existe verificación de rol).
- [ ] 404 y 500 con estado correcto y misma estructura visual; no se muestra el "Error404" actual como ruta navegable.
- [ ] Ninguna página de error muestra información técnica.
- [ ] Botón "Ir al inicio" lleva a la portada correcta según rol o a login.

---

## 7. Portadas por rol (mínimo requerido)

`kine.html` y `admin.html` (hoy con "a") quedan fuera del alcance de pantallas pedidas pero son destino de "Inicio". Requisito mínimo para no dejar una pantalla rota:
- Encabezado "Hola, {nombre}" y una frase de una línea.
- Kinesiólogo: dos tarjetas de acceso ("Pacientes", "Tiempo real").
- Administrador: dos tarjetas ("Usuarios", "Ejercicios") y, si hay datos, un contador "N usuarios activos".
- Se retira el texto largo con fondo azul que nombra una institución específica; el texto institucional, si se quiere conservar, sale de `brand`.
- Estados vacíos no aplican. Copy opcional: "Elige una sección para comenzar."

---

## 8. Componentes reutilizables y guía de copy

### 8.1 Catálogo de componentes (API de datos)

Convención: parciales Jinja en `app/templates/components/`; se usan con `{% from %}` macros o `{% include %}` con contexto. Los nombres son sugeridos; design-system-engineer puede ajustarlos manteniendo los campos.

#### 9.1 Navbar (`components/navbar.html`)
Datos: `current_user` (nombre_completo, rol), `request.endpoint` (para ítem activo), `brand`.
Variantes: `rol = 'Administrador' | 'Kinesiologo'` (define ítems, ver 2.1). Estados: ver 2.5. Slot opcional: ninguno.
Reglas: ítems definidos en un solo mapa de configuración `NAV_ITEMS[rol] = [{etiqueta, icono, endpoint, activo_en: [endpoints]}]`.

#### 9.2 Page header (`components/page_header.html`)
Datos: `titulo` (str, obligatorio, se renderiza como `h1`), `descripcion` (str, opcional), `migas` (lista de `{etiqueta, url|None}`, opcional; el último sin url), `acciones` (slot HTML: botones; máx. 1 primario).
Layout: título a la izquierda, acciones a la derecha en escritorio/tablet; en móvil acciones debajo, a ancho completo. Estados: ninguno propio (estático); los botones heredan.

#### 9.3 Flash / alert (`components/flash.html`)
Datos: lista de `(categoria, mensaje)` desde `get_flashed_messages(with_categories=true)`. Categorías normalizadas: `success`, `info`, `warning`, `danger` (las categorías existentes `danger` para eliminación exitosa se reemplazan por `success`; ver 8.3).
Props opcionales: `titulo`, `persistente` (bool; por defecto `true` salvo `success`), `descartable` (bool, por defecto true).
Comportamiento: contenedor único `<div id="flash-region">` con `aria-live`: `role="alert"` para `danger`/`warning`, `role="status"` para `success`/`info`. `success` se autodescarta a los 6 s (se pausa en hover/focus; se respeta `prefers-reduced-motion`; el usuario puede cerrarlo antes); el resto permanece hasta cerrar. Un único script que opera sobre todos los `.alert[data-autodismiss]`, sin ids duplicados ni dependencia de `window.onload`. Ícono por categoría + texto.
Estados: default, hover (botón cerrar), focus (anillo en cerrar), dismissed (se remueve del DOM).

#### 9.4 Empty state (`components/empty_state.html`)
Datos: `icono` (clase FA), `titulo` (str), `texto` (str), `accion` (objeto opcional `{etiqueta, url|form_action, estilo}`), `accion_secundaria` (opcional).
Layout: centrado, ícono 48 px en círculo `--gt-bg`, título `h2`/`h3` según contexto, texto máx. 60 caracteres por línea, acción primaria. Estados: default; la acción hereda hover/focus. Usa `role="status"` solo cuando aparece tras una búsqueda dinámica.

#### 9.5 Tabla responsiva (`components/data_table.html`)
Datos: `columnas` (lista `{clave, etiqueta, ordenable, ocultar_bajo: 'md'|'xl'|None, alinear}`), `filas` (lista de dicts), `acciones_por_fila` (callable/slot), `caption` (obligatorio, visually-hidden), `vacio` (objeto empty_state), `orden` (`{clave, dir}`).
Comportamiento: >= 768 px tabla (`table-hover`, sin rayado agresivo, fila 56 px); < 768 px cada fila se renderiza como tarjeta con pares etiqueta/valor (se repite la etiqueta con `data-label`), título = primera columna, acciones al pie; sin scroll horizontal. Cabeceras ordenables como botones con `aria-sort`.
Estados: default, hover fila, focus en controles, loading (skeleton), empty (empty_state), error (alert + reintentar).

#### 9.6 Chips de rol y estado (`components/chip.html`)
Datos: `tipo` ('rol'|'estado'|'evaluacion'|'etiqueta'), `valor` (p. ej. 'Administrador', 'Kinesiologo', 'activo', 'inactivo', 'No logrado'...), opcional `texto` para sobreescribir.
Mapa valor > {texto, icono, clase} centralizado (ver 4.7 para rol/estado; ver 5.2 para evaluación). Siempre ícono + texto; `aria-hidden` en el ícono. No interactivo (no son botones). Alto 28 px, texto 14 px, radio 999 px.

#### 9.7 Modal de confirmación (`components/confirm_modal.html`)
Datos: `id`, `titulo`, `cuerpo` (str o slot), `confirmar_etiqueta`, `confirmar_estilo` ('danger'|'primary'), `cancelar_etiqueta` (por defecto "Cancelar"), `form_action` (URL POST), `metodo` ('post'), `campos_ocultos` (opcional, p. ej. `csrf_token` se inyecta siempre).
Activación: cualquier botón con `data-confirm-target="#id"` y `data-confirm-title/-body` para personalizar por fila (un solo modal por página reutilizado, para no duplicar N modales por fila).
Estados: cerrado, abierto (foco atrapado, foco inicial en Cancelar), enviando (botón confirmar con spinner + deshabilitado + texto "Procesando...", cierre bloqueado), error (alerta dentro del modal: "No pudimos completar la acción. Intenta de nuevo."; se mantiene abierto).
Accesibilidad: `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, `aria-describedby`; Esc cancela; foco devuelto al disparador. Variante `modal_resultado` (para contraseña temporal, 4.5) con cierre solo explícito.

#### 9.8 Form field con error (`components/form_field.html`)
Datos: `nombre` (name e id), `etiqueta` (str), `tipo` ('text'|'password'|'date'|'number'|'select'|'textarea'|'radio-group'), `valor`, `error` (str|None), `ayuda` (str|None), `requerido` (bool), `autocomplete`, `inputmode`, `opciones` (para select/radio: lista `{valor, etiqueta, descripcion}`), `mostrar_ocultar` (bool, solo password), `solo_lectura` (bool).
Render: label visible arriba del control (no flotante), marca de obligatorio "*" con leyenda al inicio del formulario "Los campos con * son obligatorios.", ayuda bajo el control, error bajo el control con ícono; `aria-describedby="{id}-ayuda {id}-error"`, `aria-invalid="true"` si hay error.
Estados: default, hover, focus, disabled (fondo gris, texto >= 4.5:1... los disabled están exentos pero se mantiene legible), solo lectura (se muestra como texto), error, loading (n/a; el botón del formulario lleva el estado).
Tamaños: alto 48 px, texto 16 px (evita zoom automático en iOS).

#### Componentes de apoyo (menores)
Avatar de iniciales (`components/avatar.html`; datos: `nombre`, `tamano` 32|36|48|64; color derivado de un hash estable a una paleta de 4 tonos con contraste AA contra texto blanco), Breadcrumb (parte de page_header), Skeleton (utilidad), Botón con loading (`data-loading-text`, aplicado por un script único de formularios).

### 8.2 Guía de copy

**Tono:** español neutro, claro y respetuoso; segunda persona informal-neutra ("tú": "Ingresa tu usuario", "Tu cuenta está desactivada"); frases cortas, voz activa, sin jerga técnica ("error 500", "token", "hash"), sin exclamaciones ni humor, sin culpar ("Algo salió mal" en lugar de "Ingresaste mal"). Pensado para personal de salud ocupado.

**Verbos de acción (etiquetas de botón):**

| Intención | Verbo | No usar |
|---|---|---|
| Crear | "Crear", "Registrar" (para pacientes y sesiones) | "Agregar", "Añadir", "Submit" |
| Guardar edición | "Guardar cambios" | "Editar" (como botón de guardado), "Aceptar" |
| Abrir | "Abrir ficha", "Ver ejercicios" | "Info", "Detalles" |
| Entrar a editar | "Editar" / "Editar datos" | "Modificar" |
| Desactivar | "Desactivar" / "Reactivar" | "Bloquear", "Eliminar" (no se elimina) |
| Eliminar datos | "Eliminar" + objeto | "Borrar", "Quitar" |
| Cancelar | "Cancelar" | "Volver" si descarta cambios |
| Sesión | "Iniciar sesión" / "Cerrar sesión" | "Login", "Salir", "Logout" |
| Volver | "Volver" (navegación), "Volver a usuarios" | |

Reglas: botón = verbo + objeto cuando hay ambigüedad ("Eliminar paciente", "Restablecer contraseña"); primero la acción positiva a la derecha en modales (Cancelar a la izquierda); los textos del botón de modal repiten el verbo del título.

**Mayúsculas:** estilo oración ("Mi perfil", no "Mi Perfil"). Fechas: "3 oct 2026" (abreviado) y "3 de octubre de 2026" en textos largos; hora 24 h ("09:14"). Decimales con coma ("62,5 kg", "1,55 m"). Los signos de apertura "¿" y "¡" siempre.

**Errores:** decir qué pasó y qué hacer ("No pudimos guardar los cambios. Intenta de nuevo."); error de campo breve y específico; sin "Por favor" repetido; sin mayúsculas sostenidas.

### 8.3 Comportamiento de alertas (reemplaza el JS actual)

- Región de flash única bajo la navbar (o sobre el formulario en login), `max-width` del contenedor.
- `success`: autodescarte a los 6 s con posibilidad de cerrar; `info`: persistente hasta cerrar; `warning` y `danger`: persistentes.
- Sin `id="alert-message"` repetido ni script que falle cuando no hay alerta (el script actual lanza TypeError si no existe el elemento). Un único `components/flash.js` defensivo.
- Máximo 3 alertas apiladas; la más reciente arriba.
- Categorías: se unifica el uso; eliminar con éxito es `success` (no `danger`), editar con éxito es `success` (no `info`).

### 8.4 Tabla de mensajes flash (copy exacto)

| Evento | Categoría | Mensaje |
|---|---|---|
| Login: credenciales incorrectas | danger | "Usuario o contraseña incorrectos." |
| Login: cuenta desactivada | warning | "Tu cuenta está desactivada. Contacta a un administrador." |
| Login: acceso protegido | info | "Inicia sesión para continuar." |
| Logout | success | "Cerraste sesión correctamente." |
| Perfil: nombre guardado | success | "Tus datos se guardaron." |
| Perfil: contraseña cambiada | success | "Tu contraseña se cambió correctamente." |
| Perfil: actual incorrecta | danger | "La contraseña actual no es correcta." |
| Perfil: contraseña temporal pendiente | info | "Tu contraseña es temporal. Cámbiala para continuar." |
| Usuario creado | success | "Usuario creado: {nombre}." |
| Usuario editado | success | "Cambios guardados." |
| Usuario desactivado | success | "Usuario desactivado: {nombre}." |
| Usuario reactivado | success | "Usuario reactivado: {nombre}." |
| Contraseña restablecida | success | "Contraseña restablecida para {nombre}." |
| Intento de auto-desactivación | warning | "No puedes desactivar tu propia cuenta." |
| Intento de desactivar último admin | warning | "No puedes desactivar al único administrador activo." |
| Intento de degradar último admin | warning | "Debe quedar al menos un administrador activo." |
| Usuario duplicado | danger | "Ese usuario ya existe. Elige otro." |
| Acción sobre usuario inexistente | warning | "No encontramos a ese usuario." |
| Paciente registrado | success | "Paciente registrado: {nombre}." |
| Paciente editado | success | "Datos de {nombre} guardados." |
| Paciente eliminado | success | "Paciente eliminado: {nombre}." |
| Sesión registrada | success | "Sesión registrada." |
| Sesión editada | success | "Sesión actualizada." |
| Sesión eliminada | success | "Sesión eliminada." |
| Rutina creada | success | "Rutina creada." |
| Rutina eliminada | success | "Rutina eliminada." |
| Error genérico de guardado | danger | "No pudimos guardar los cambios. Intenta de nuevo." |
| Error genérico de carga | danger | "No pudimos cargar la información. Intenta de nuevo." |
| Sin permiso (acción) | danger | "No tienes permiso para realizar esta acción." |
| Formulario inválido (resumen) | danger | "Revisa los campos marcados." |

---

## 9. Numeración de referencia

Las referencias "9.x" y "8.x" de las secciones 4 a 6 corresponden a los subapartados del catálogo 8.1 (Navbar 9.1, Page header 9.2, Flash 9.3, Empty state 9.4, Tabla 9.5, Chip 9.6, Modal 9.7, Form field 9.8). Los subtítulos del catálogo conservan esa numeración (9.1 a 9.8) para evitar romper referencias entre fases.

---

## 10. Mapa de rutas y URLs previstas

| Método | URL | Rol | Pantalla / acción | Reemplaza / notas |
|---|---|---|---|---|
| GET | `/` | Todos | Redirige a `/inicio` o `/login` | `main` |
| GET, POST | `/login` | Público | Login (con `?next=`) | Se mantiene |
| POST | `/logout` | Autenticado | Cierra sesión y redirige a `/login` | Quitar GET |
| GET | `/inicio` | Autenticado | Redirige a portada del rol | Alias de `administrador_main` / `kinesiologo_main` (se mantienen) |
| GET | `/perfil` | Autenticado | Mi perfil | Nueva |
| POST | `/perfil` | Autenticado | Guardar nombre | Nueva |
| POST | `/perfil/contrasena` | Autenticado | Cambiar contraseña | Nueva |
| GET | `/usuarios` | Administrador | Listado (`?q=&rol=&estado=&orden=&pagina=`) | Reemplaza stub `/listar_usuarios` (redirige) |
| GET, POST | `/usuarios/nuevo` | Administrador | Crear usuario | Nueva |
| GET, POST | `/usuarios/<int:id>/editar` | Administrador | Editar nombre y rol | Nueva |
| POST | `/usuarios/<int:id>/desactivar` | Administrador | Desactiva (con modal) | Nueva |
| POST | `/usuarios/<int:id>/reactivar` | Administrador | Reactiva (con modal) | Nueva |
| POST | `/usuarios/<int:id>/restablecer` | Administrador | Crea contraseña temporal y la muestra una vez | Nueva |
| GET | `/pacientes` | Kinesiólogo | Listado de mis pacientes (`?q=&pagina=`) | Reemplaza `/listar_pacientes/<id>` (redirige) |
| GET, POST | `/pacientes/nuevo` | Kinesiólogo | Registrar paciente | Reemplaza el formulario incrustado |
| GET | `/paciente/<int:id>` | Kinesiólogo (dueño) | Ficha con `?pestana=datos|sesiones|rutinas` | Reemplaza `/info_paciente`, `/listar_sesiones`, `/crear_rutina` |
| GET, POST | `/paciente/<int:id>/editar` | Kinesiólogo (dueño) | Editar datos (o modo edición de la pestaña Datos) | Reemplaza `/editar_paciente` |
| POST | `/paciente/<int:id>/eliminar` | Kinesiólogo (dueño) | Elimina con modal | Reemplaza GET `/eliminar_paciente` |
| POST | `/paciente/<int:id>/sesiones` | Kinesiólogo (dueño) | Registrar sesión | Reemplaza POST `/listar_sesiones/<id>` |
| GET, POST | `/sesion/<int:id>/editar` | Kinesiólogo (dueño) | Editar sesión | Reemplaza `/editar_sesion` |
| POST | `/sesion/<int:id>/eliminar` | Kinesiólogo (dueño) | Eliminar sesión | Reemplaza GET |
| POST | `/paciente/<int:id>/rutinas` | Kinesiólogo (dueño) | Crear rutina | Reemplaza POST `/crear_rutina` |
| POST | `/rutina/<int:id>/eliminar` | Kinesiólogo (dueño) | Eliminar rutina | Reemplaza GET |
| GET | `/video_template` | Kinesiólogo | Tiempo real | Sin cambios |
| GET | `/listar_ejercicios` y relacionadas | Administrador | Catálogo de ejercicios | Sin cambios de ruta en esta fase; quedan fuera del alcance, pero debe exigir rol admin |
| GET | cualquier otra | Todos | 404 | |

Regla de autorización: todas las rutas `/usuarios*` exigen `rol == 'Administrador'` (403 en caso contrario); las de pacientes, sesiones y rutinas exigen que el recurso pertenezca al kinesiólogo en sesión. Hoy solo existe `@login_required`: cualquier usuario autenticado puede abrir cualquier ruta.

---

## 11. Evaluación heurística de la UI actual

Escala de severidad (Nielsen): 0 no es problema, 1 cosmético, 2 menor, 3 mayor, 4 catastrófico. Fuente: lectura de las plantillas y controllers.

| # | Heurística | Hallazgo (evidencia) | Severidad | Resolución en esta spec |
|---|---|---|---|---|
| 1 | Visibilidad del estado | Sin indicador de ítem activo en la navbar; sin loading al enviar formularios | 3 | 2.5, 9.7, estados loading |
| 2 | Visibilidad del estado | Alertas se ocultan a 1,5 s por `setTimeout`; el JS lanza TypeError si no hay `#alert-message`; el id se repite en cada alerta | 3 | 8.3, 9.3 |
| 3 | Coincidencia con el mundo real | Íconos sin texto en navbar y acciones; el logout es un ícono de "entrar" (`fa-right-to-bracket`) con botón rojo | 3 | 2, 0.2 regla 3 |
| 4 | Control y libertad del usuario | Eliminar paciente, sesión, rutina y ejercicio por enlace GET sin confirmación | 4 | 5.5, 4.4, 10 |
| 5 | Control y libertad | Botón "Limpiar"/"Eliminar" en formularios que borra campos; en sesiones el botón "Eliminar" solo limpia el formulario | 3 | 5.4 (se retira) |
| 6 | Consistencia | Layouts kine/admin/login duplicados; estilos inline; hover rojo en navbar; categorías flash inconsistentes (eliminar = danger, editar = info) | 2 | 0.2, 8.3 |
| 7 | Prevención de errores | Sin verificación de rol (`@login_required` solamente); `listar_pacientes/<id_kinesiologo>` permite ver pacientes de otro por URL; campos ocultos `fkIdKinesiologo` editables en cliente | 4 | 5.1, 10 |
| 8 | Prevención de errores | Contraseñas comparadas en texto plano (`usuarioData["password"] == password`) y almacenadas sin hash | 4 | 0.6, 3.4 (backend; fuera de UI) |
| 9 | Reconocer antes que recordar | Estado de login revela si el usuario existe ("Usuario no encontrado" vs "Contraseña incorrecta") | 3 | 1.6 |
| 10 | Mensajes de error | Typo "Constraseña"; "Contraseña incorrecta" vs "Usuario no encontrado" separados; flash tras editar paciente redirige a `listar_pacientes` sin el parámetro requerido (ruta rota) | 3 | 1.6; backend |
| 11 | Flexibilidad y eficiencia | Sin búsqueda ni filtros en listados; sin paginación | 2 | 4.1, 5.1 |
| 12 | Diseño estético y minimalista | Ficha con datos de ejemplo ("bla bla", imagen "Messirve.png"); `<i class="fa-solid fa-">` vacío; texto institucional largo sobre fondo azul en la portada | 2 | 5.2, 7 |
| 13 | Ayuda a reconocer y recuperar errores | Sin estados vacíos; tabla vacía se ve como pantalla rota; sin páginas 403; 404 y 500 sin salida clara (no evaluadas en detalle) | 3 | 5.1, 6 |
| 14 | Ayuda y documentación | Login sin indicación de qué hacer ante bloqueo o clave olvidada | 2 | 1.6 |
| 15 | Accesibilidad | `<html lang="en">` con contenido en español; `maximum-scale=1, user-scalable=no` bloquea el zoom (falla WCAG 1.4.4); inputs flotantes sin label persistente; links como botones con `role="button"`; targets pequeños (`btn p-2` con ícono); hover rojo con bajo contraste (#f38787 sobre #ac1111); tooltips como única etiqueta; `<label>` envolviendo radios con `for="genero"` inexistente | 3 | 0.2, 9.8, secciones de accesibilidad |
| 16 | Accesibilidad | Sin enlace "Saltar al contenido"; breadcrumb con ícono de casa sin texto; `h1` ausente en varias vistas; `<footer>` con enlaces a redes en nueva pestaña sin aviso | 2 | 2.4, 5.7 |
| 17 | Consistencia / mantenibilidad | Tres pantallas para un paciente (info, editar, sesiones) sin vista unificada; formulario incrustado junto a la tabla rompe en móvil | 3 | 5 |
| 18 | Marca | "SENAMA" fijo en layouts, favicon, footer y portada, aunque el cliente es otro | 3 | 0.3 |
| 19 | Seguridad percibida | `logout` acepta GET (cerrable por enlace externo/precarga) | 2 | 2.8, 10 |

Resumen: 3 hallazgos catastróficos (4) están en gestión de datos y autorización más que en estética; la spec los traduce en reglas de interfaz (confirmación, POST) y los marca para backend en Warnings.

---

## 12. Criterios de aceptación globales (transversales)
- [ ] `lang="es"`, viewport sin bloqueo de zoom, un `h1` por vista, enlace "Saltar al contenido".
- [ ] Contraste de texto >= 4.5:1 y de controles/íconos significativos >= 3:1.
- [ ] Todas las acciones destructivas por `POST` con modal y CSRF.
- [ ] Todas las listas con estado vacío; todas las acciones asíncronas con estado de carga.
- [ ] Navegación completa por teclado y foco visible.
- [ ] Sin texto de marca fijo en plantillas; todo desde `brand`.
- [ ] Sin scroll horizontal a 375 px (excepto la barra de pestañas y tablas con contenido ancho explícitamente permitido).
- [ ] Funciona con zoom del 200% sin pérdida de contenido.
