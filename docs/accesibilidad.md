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
| Acciones visibles por pantalla | como máximo **dos acciones**, «Detener» incluida | RFN-9 |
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

## Lo que la automatización NO reemplaza

- **Prueba con una persona mayor real** (HU-16 la exige): `docs/pauta_prueba_persona_mayor.md`. Ninguna herramienta dice si
  la persona entiende qué hacer. **[PENDIENTE: realizarla; la organiza el equipo con el cliente]**.
- Lector de pantalla: axe revisa los atributos, pero no se escuchó la lectura real (NVDA, VoiceOver, TalkBack).
- La voz real: las pruebas usan una voz falsa que anota lo dicho; no se escuchó con el parlante ni la voz en español de un equipo
  real de una casa. **[PENDIENTE: probarla en el equipo de la persona mayor.]**
- Los videos de demostración no tienen subtítulos ni descripción: hoy se muestran sin sonido y con una etiqueta. Cuando el
  cliente entregue los videos reales, pedirlos con subtítulos (WCAG 1.2.2).
