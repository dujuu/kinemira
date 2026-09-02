# Guión de presentación — Adult-Trainer, Avance de Visión Computacional

Guión oral para las 13 diapositivas del deck (`index.html`). Pensado para ~8-10 minutos de exposición. Ajusta el tono a tu forma de hablar — esto es una base, no un texto para leer palabra por palabra.

---

### 1. Portada
"Buenos días. Voy a presentar el avance de visión computacional sobre Adult-Trainer, una app de tele-rehabilitación que cuenta repeticiones de ejercicio. El código lo heredé de otro equipo de 2023; mi aporte de este semestre es hacer el tracking de pose más robusto, con evidencia cuantitativa de que funciona — no solo 'se ve bien'."

### 2. Contexto
"Adult-Trainer usa MediaPipe para detectar la pose del paciente y cuenta sentadillas y flexiones a partir del ángulo articular. Lo que ya funcionaba era la detección y la interfaz. El problema que diagnostiqué es que los landmarks de MediaPipe tiemblan de frame a frame — ese ruido se propaga al ángulo y genera repeticiones falsas. Mi aporte son tres mejoras de visión computacional, todas diseñadas para envolver la lógica heredada sin reescribirla."

### 3. Aportes
"Los tres aportes son: primero, un filtro temporal que elimina ese temblor antes de calcular ángulos. Segundo, una máquina de estados que hace el conteo robusto — valida que la postura inicial sea correcta y maneja los casos de que no haya nadie en cámara o que haya más de una persona. Y tercero, detección de errores de forma: la app ahora avisa si el ejercicio se está haciendo mal. El principio en los tres casos es el mismo — nunca toco la lógica de conteo heredada, la envuelvo."

### 4. L1 · OneEuro
"Este es el filtro OneEuro (Casiez, Roussel & Vogel, 2012), integrado sobre las trayectorias de los landmarks antes de calcular los ángulos. La idea es un pasa-bajos cuyo corte se adapta a la velocidad de la señal: si el punto está quieto, suaviza fuerte y elimina el temblor; si se mueve rápido, afloja el suavizado para no meter retraso. Se aplica antes de calcular los ángulos, así que toda la lógica de conteo hereda el suavizado sin modificarse. El resultado medido: entre 33 y 50 por ciento menos jitter, y en un video de flexiones el conteo se corrigió de 14 a 4 repeticiones reales."

### 5. Ablación
"Para no quedarme en 'se ve mejor', hice un estudio de ablación: reprocesé los mismos dos videos con el filtro apagado y encendido, de forma determinista, para aislar su efecto. En la sentadilla — mi caso de control, con movimiento limpio — el filtro no rompe nada: el conteo se mantiene en 8 igual. En la flexión — mi caso de tratamiento, con señal ruidosa — el jitter baja 50 por ciento y el conteo se corrige de 14 a 4, que verifiqué visualmente cuadro por cuadro contra el video real."

### 6. Comparación de métodos
"Pero, ¿por qué específicamente OneEuro y no otro suavizado? Comparé media móvil, mediana, promedio exponencial y OneEuro, todos aplicados sobre la misma señal de ángulo. El resultado es contraintuitivo: ninguno de estos métodos, aplicado sobre el ángulo, recupera el conteo correcto — el error se queda en 9 o 10 repeticiones. La razón es que el ruido nace en la posición de los landmarks, no en el ángulo ya calculado. Solo cuando filtro los landmarks directamente, antes de derivar el ángulo, el conteo se corrige casi del todo. Esto no es una preferencia estética, es una decisión de diseño validada con datos."

### 7. Clásico vs. profundo
"Una pregunta que también me hice: ¿y si en vez de un modelo de aprendizaje profundo como MediaPipe, uso solo técnicas clásicas de visión — bordes, contornos, matching de puntos clave? Implementé cuatro métodos y los comparé sobre los mismos videos: un pipeline de contornos con Shi-Tomasi y flujo óptico, matching por descriptor ORB, MediaPipe crudo y MediaPipe con mi filtro. El hallazgo es contundente: los métodos clásicos no tienen ninguna noción de qué es una articulación — el de contornos terminó siguiendo un pliegue de ropa, no el codo. Esto no se arregla ajustando parámetros: se necesita un modelo entrenado para reconocer anatomía humana. Es la razón de fondo por la que este proyecto usa aprendizaje profundo como base."

### 8. L5 · L6
"El segundo aporte es la robustez del conteo. Antes, el contador corría siempre, incluso sin nadie en cámara. Ahora hay una máquina de estados: sin persona, validando postura, contando, persona perdida. Solo se cuenta en el estado 'contando', y para llegar ahí la postura inicial tiene que sostenerse válida varios frames. Si aparece más de una persona, elige la más cercana a la cámara y avisa. De paso corregí un bug heredado: en vista de perfil, exigir que todos los landmarks fueran visibles hacía que la sesión nunca armara — ahora basta con que se vea un lado del cuerpo."

### 9. Errores de forma
"El tercer aporte, y el que creo que aporta más valor clínico: la app ahora detecta errores de forma. Para la sentadilla, mide la inclinación del tronco; para la flexión, la alineación cuerpo completo. Los umbrales no los inventé — los calibré midiendo repeticiones correctas y poniendo el límite por encima del máximo observado. Con esa calibración, cero falsas alarmas sobre las repeticiones bien hechas."

### 10. Verificación
"Todo esto lo verifiqué con rigor, no solo 'corrí la app y se veía bien': cada cambio pasa validación de sintaxis y la app levanta correctamente; las transiciones de la máquina de estados tienen tests deterministas con landmarks sintéticos; el estudio de ablación es reproducible; los umbrales de forma salen de mediciones reales; y cada cambio queda registrado en una bitácora que alimenta el informe final."

### 11. Estado
"En resumen: tres aportes de visión computacional implementados y verificados. Reduje el jitter entre 33 y 50 por ciento, medido. Cero falsas alarmas de forma sobre repeticiones correctas. Y lo más importante — la lógica de conteo heredada nunca se reescribió, cada mejora la envuelve sin romper lo que ya funcionaba."

### 12. Próximos pasos
"Lo que sigue: probar todo el sistema en vivo con cámara real, no solo con videos grabados; calibrar los umbrales con más sujetos, grabando repeticiones bien y mal hechas; confirmar que las alertas se disparan correctamente con un video de reps defectuosas; y cerrar el informe final con toda la bitácora de cambios."

### 13. Cierre
"En definitiva: Adult-Trainer ahora ve mejor lo que hace el paciente. Tracking suavizado, conteo robusto y errores de forma detectados, cada uno con evidencia cuantificada, no solo intuición. Gracias."

---

**Preguntas que podrían hacerte (y respuesta corta):**

- *¿Por qué no entrenaste tu propio modelo de pose?* — Fuera de alcance para un avance de un semestre; MediaPipe/BlazePose ya está validado y entrenado con muchos más datos de los que yo podría recolectar. Mi aporte es la capa de robustez alrededor de esa estimación.
- *¿Por qué el matching ORB salió tan mal?* — Porque busca el punto con el descriptor más parecido en toda la imagen, sin ninguna noción de qué es una articulación; en escenas con fondo repetitivo (árboles, ropa) engancha lo que no es.
- *¿Los umbrales sirven para cualquier persona?* — No necesariamente; se calibraron con pocos videos. Está declarado como limitación y como trabajo futuro (validar con más sujetos).
