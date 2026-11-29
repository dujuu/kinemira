# Criterio de accesibilidad de las pantallas de la persona mayor (HT-07)

Qué se exige, con qué número y cómo se comprueba. Es **criterio de aceptación** de todas las historias del recorrido de la
persona mayor (RFN-9): **HU-12** (acceso), **HU-13** (ver mi cápsula), **HU-14** (video), **HU-15** (la cápsula avanza sola),
**HU-16** (pantalla accesible) y **HU-17** (la parte de esa sesión que ve la persona). Una historia de ese recorrido no se
da por terminada si alguna de estas comprobaciones falla.

## Estándar

**WCAG 2.2, nivel AA**, en todo el recorrido (ingreso, inicio, sesión), más las exigencias de abajo, que van más allá del
nivel AA porque el público es de baja visión y poca destreza:

| Exigencia | Valor | De dónde sale |
|---|---|---|
| Contraste del texto | **7:1** como mínimo (contraste mejorado) | WCAG 1.4.6 (AAA). El nivel AA pide 4,5:1 |
| Tamaño del texto base | **24 px** (1,5 rem sobre una base de 16 px) | Legible a distancia de brazo extendido (RFN-9) |
| Dato más importante de la pantalla | en el mayor tamaño: 48 px el título, 112 px el contador | RFN-9 |
| Tamaño de lo que se toca | **72 px** de alto (mínimo exigido en pruebas: 64 px) | WCAG 2.5.8 pide 24 px y 2.5.5 (AAA), 44 px |
| Acciones visibles por pantalla | como máximo **dos acciones**, «Detener» incluida. En la ejecución, «Terminé», «Ver ejemplo» y «Seguir con el ejercicio» comparten **un solo botón** (cambia según el momento) para respetar ese máximo. Como al pausar o seguir los botones cambian de lugar, durante 700 ms después de cada cambio los dos botones de la ejecución no responden: así un doble toque (o un temblor) no cae sobre «Detener» | RFN-9 |
| Foco | visible en todo control, trazo de 6 px | WCAG 2.4.7 y 2.4.13 |
| Vocabulario | sin términos técnicos ni códigos de error (token, servidor, 404, ángulo...) | RFN-6 |
| Movimiento | se respeta `prefers-reduced-motion` | WCAG 2.3.3 |

Las pantallas usan una interfaz **aparte** de la del profesional (`layouts/paciente.html`, `css/paciente-app.css`), con sus
propios colores en `tokens.css` (`--px-*`); no son la del profesional con otros estilos.

## Cómo se comprueba (todo automático)

1. **Contraste y tamaños, calculados** (`tests/test_accesibilidad_paciente.py`, corre en el CI): cada par de colores de los
   tokens, cada regla del CSS que fija color y fondo, y los tamaños de texto y de objetivos, con la fórmula de WCAG.
2. **Dos acciones como máximo y lenguaje simple** (mismo archivo): cuenta los botones y enlaces de cada pantalla de la
   sesión, del inicio y del ingreso; revisa idioma, título, un solo `h1`, etiquetas de los campos y texto alternativo; y
   busca vocabulario técnico en el HTML, en el JavaScript y en los mensajes de las rutas.
3. **axe-core en Chrome real** (`tests/e2e/test_persona_mayor.py`, corre en el CI en el job «Pruebas de navegador»):
   recorre el flujo completo (enlace, inicio, video, ejercicio declarado, de tiempo y con cámara, descanso, fin y detenida)
   y pasa axe-core con las reglas WCAG 2.0, 2.1 y 2.2 AA **más** `color-contrast-enhanced` (7:1) en cada pantalla.
   La prueba falla ante cualquier violación y también si una pantalla tiene más de dos acciones visibles.

**Guía por voz y resumen (Sprint 4).** La voz es una ayuda, nunca la única vía: todo lo que se dice (la corrección y el
refuerzo) también aparece escrito, en regiones `role="status"`, y si el navegador no tiene voz en español la pantalla funciona
igual. La voz es lenta (0,9), sin servicio externo, y la fija el kinesiólogo por paciente. El resumen de `/mi/resumen` es una
página del servidor sin script, con una sola acción y revisada con axe-core como las demás pantallas.

Hallazgo de la verificación: axe encontró un contraste insuficiente (texto atenuado sobre el fondo azul del ejercicio
actual) que los cálculos por tokens no veían; se corrigió y quedó cubierto.

**Aviso de grabación (28/11/2026).** Cuando el paciente autorizó el video, el ejercicio con cámara se graba y la persona lo sabe: aparece
«Se está grabando este ejercicio» dentro del bloque de la cámara. Es **solo texto** (un párrafo `role="status"`, sin botón ni enlace), así que
la pantalla sigue con **dos acciones como máximo** («Terminé» / «Ver ejemplo» / «Seguir» y «Detener»), y se oculta junto con la cámara al
pausar con «Ver ejemplo» (la grabación también se pausa: lo que pasa mientras se mira el ejemplo no queda en el video). Está en el mismo
estilo que los demás avisos (`px-mensaje--aviso`, colores de los tokens ya revisados a 7:1). El kinesiólogo ve el mismo texto en su pantalla de
evaluación (`.aviso-grabacion` en `camara.css`, colores de los tokens). Lo cubre `tests/test_accesibilidad_paciente.py`; grabar nunca puede
cortar ni demorar el ejercicio, y si no se puede grabar la pantalla no muestra ningún error (solo la consola).

**Ver el video (28/11/2026, módulo 3).** La página `/grabaciones/<id>` (`VerGrabacion.vue`) es del **kinesiólogo**, no de la persona mayor, y
sigue el mismo criterio que sus demás pantallas: el reproductor es el nativo del navegador (`<video controls>`, que ya se maneja con el
teclado y con lector de pantalla), **no arranca solo** (`preload="metadata"`, sin `autoplay`), lleva un `aria-label` con el ejercicio y el
paciente y un texto alternativo si el navegador no lo puede mostrar. «Este video se elimina el dd/mm» es un aviso `role="note"` con
texto (no depende del color) y las dos acciones son enlaces con texto («Descargar el video», «Volver al historial»). En el historial,
«Ver video» lleva un texto oculto con el ejercicio y la fecha para que el lector de pantalla no lea veinte enlaces iguales. Una fila sin
video, o con el video ya vencido, no dice nada. El texto de la casilla de autorización (`FormularioPaciente.vue`) es un `<label>` real
unido a su ayuda con `aria-describedby`. Los videos **no tienen sonido**, así que no corresponde subtitularlos; lo que se ve en ellos
también queda dicho en el historial (repeticiones, duración y alertas de la serie), que es la alternativa en texto (WCAG 1.2.1). Lo cubre
`tests/test_ver_grabaciones.py`.

**Evaluación en vivo asignada a un paciente (28/11/2026, módulo 4).** En la pantalla «Tiempo real» del kinesiólogo, **«Paciente (opcional)»** es un
`<select>` con su `<label>` visible y la primera opción dice qué pasa si no se elige («Ninguno (solo probar la cámara)»). El aviso **«Se guardará
en la ficha de …»** y el de modo libre ocupan **el mismo espacio**, una región `role="status"`, así que el cambio se anuncia sin buscarlo y no
depende del color. Con un paciente elegido, los movimientos sin ejercicio en la biblioteca llevan el texto **«(sin ejercicio en la biblioteca)»** y están deshabilitados (no se distinguen solo por el color) y no queda seleccionado uno que no sirve. Mientras la sesión arranca o corre, los selectores de paciente, movimiento y cámara quedan deshabilitados (el paciente y el
movimiento se fijan al pulsar «Iniciar»). Si el servidor no da la sesión (por ejemplo, el movimiento no está en la biblioteca) la pantalla lo dice
con el texto del estado y **no arranca**: no cae en silencio al modo libre. Lo cubre `tests/test_evaluacion_presencial.py` (la parte de la
pantalla) y `tests/js/evaluacion_presencial.test.js`.

## Perfil sensorial (13/11/2026)

El kinesiólogo registra cuánto ve y cuánto oye la persona (`normal`, `reducida` o `ausente`) y la pantalla de la persona se adapta; con los dos
sentidos normales no cambia nada. Reglas en `app/services/perfil_sensorial.py`; detalle y límites en `docs/registro_cambios.md` (entrada del
13/11/2026).

| Perfil | Qué cambia |
|---|---|
| No ve | Lee en voz alta cada ejercicio, salta el video, empieza con Enter, espacio o un toque fuera de un botón (Escape detiene) y le dice hacia dónde moverse para quedar frente a la cámara |
| Ve poco | Los textos de la sesión suben un escalón de tamaño |
| No oye | No usa la voz; el aviso, el número y el estado de la cámara se agrandan y llevan borde grueso |
| Oye con dificultad | La voz sigue, más lenta, con los mismos avisos grandes |
| No ve ni oye | Sesión acompañada: se avisa a quien acompaña y al kinesiólogo; no se promete autonomía |

Reglas que no se discuten: **nada parpadea** (un destello puede dañar a quien tiene epilepsia fotosensible), **la voz nunca es el único canal** y **el kinesiólogo decide la
voz** (si la apaga para quien no ve, se le avisa; es lo correcto si la persona usa un lector de pantalla, para no oír dos voces a la vez).

**Nada de esto se ha probado con personas reales**, ni la voz con audio real, ni con lectores de pantalla; tampoco el lado izquierdo/derecho del encuadre con una persona frente a
una cámara. Está probado con una voz falsa, puntos sintéticos y axe-core.

## Lo que la automatización NO reemplaza

- **Prueba con una persona mayor real** (HU-16 la exige): `docs/pauta_prueba_persona_mayor.md`. Ninguna herramienta dice si
  la persona entiende qué hacer. **[PENDIENTE: realizarla; la organiza el equipo con el cliente]**.
- Lector de pantalla: axe revisa los atributos, pero no se escuchó la lectura real (NVDA, VoiceOver, TalkBack).
- La voz real: las pruebas usan una voz falsa que anota lo dicho; no se escuchó con el parlante ni la voz en español de un equipo
  real de una casa. **[PENDIENTE: probarla en el equipo de la persona mayor.]**
- Los videos de demostración no tienen subtítulos ni descripción: hoy se muestran sin sonido y con una etiqueta. Cuando el
  cliente entregue los videos reales, pedirlos con subtítulos (WCAG 1.2.2).
