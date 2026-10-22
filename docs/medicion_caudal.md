# HT-27 — Caudal real de una sesión y recomendación para HU-28

Medición del esquema **actual** (el navegador manda cada cuadro como un JPEG independiente de
calidad 0,7, el servidor lo procesa y responde con las coordenadas), sin modificar el motor.
Reproducible: `tests/e2e/test_caudal.py` (mide), `scripts/analizar_caudal.py` (resume) y
`scripts/estimar_alternativas_caudal.py` (estima las alternativas).

## Cómo se midió y qué limita lo medido

- **Qué:** Chrome 154 con una cámara falsa que reproduce `squat2.mp4` a 640×480, contra la app
  real (gunicorn) y la base local; 12 s por perfil. El navegador registra, por cuadro, bytes
  enviados, tiempo de captura, ida y vuelta y tiempo de backend (`?medir=1`; solo números).
- **El enlace de casa se emuló** con Toxiproxy entre el navegador y el servidor (límite de
  subida + latencia, funciona con WebSocket). Cada perfil es *una emulación*, no una conexión
  domiciliaria real.
- **Pendiente para cerrar el criterio «contrastar contra una conexión domiciliaria real»:**
  medir con `?medir=1` desde una casa real hacia un servidor fuera de esa red (el botón
  Detener descarga el JSON; `analizar_caudal.py` lo resume). `[PENDIENTE: medición en domicilio]`
- El servidor y el navegador corrían en el mismo equipo; la CPU del servidor del box
  puede dar otros tiempos de backend.

## Resultado: esquema actual

| Perfil emulado | Subida | Latencia ida+vuelta | fps efectivos | KB/cuadro | Sube (kbit/s) | Ciclo p50 / p95 |
|---|---|---|---|---|---|---|
| Sin límite (local) | — | 0 ms | 19,3 | 34,5 | 5 448 | 40 / 56 ms |
| Fibra 100 Mbps | 100 Mbps | 20 ms | 13,9 | 34,5 | 3 914 | 68 / 92 ms |
| Cable 20 Mbps | 20 Mbps | 50 ms | 8,3 | 34,5 | 2 333 | 119 / 138 ms |
| ADSL 3 Mbps | 3 Mbps | 80 ms | 4,3 | 34,4 | 1 224 | 230 / 242 ms |
| Rural 1 Mbps | 1 Mbps | 160 ms | 2,0 | 34,3 | 570 | 496 / 514 ms |

Bajada: 18–180 kbit/s (solo coordenadas), irrelevante. Captura 10–20 ms y backend 27–38 ms por cuadro.

**Lectura.** El cliente manda un cuadro y **espera la respuesta** antes de mandar el siguiente
(parar-y-esperar). Por eso cada cuadro cuesta `captura + subida + backend + latencia`; el modelo
reproduce lo medido (ADSL: 18 + 92 + 35 + 80 ≈ 225 ms medidos 230; rural: 20 + 276 + 38 + 160 ≈ 494,
medido 496). Consecuencias:

1. **Con buena conexión el límite no es el ancho de banda sino la latencia**: con fibra y solo
   20 ms de ida y vuelta ya se baja de 19 a 14 fps.
2. **Con menos de ~5 Mbps de subida sí pesa el tamaño del cuadro**: a 3 Mbps quedan 4 fps y a
   1 Mbps, 2 fps.
3. Un cuadro de webcam 640×480 pesa ~34 KB. Con el navegador pidiendo `ideal: 640×480` no hay
   desperdicio importante, salvo cámaras que ignoren esa petición (el servidor reduce a 640 de
   ancho *después* de recibir el cuadro grande).

## Resultado: alternativas, con el motor sin modificar

Sobre `squat2.mp4` (8 sentadillas reales; el video es vertical y pesa más por cuadro que la
webcam, por eso importan las **proporciones**, no los KB absolutos):

| Variante | Repeticiones contadas | KB/cuadro | kbit/s |
|---|---|---|---|
| Actual (JPEG 0,7, 640) | **8** | 107,4 | 22 053 |
| Calidad JPEG 0,5 | 8 | 80,9 | 16 620 |
| Calidad JPEG 0,3 | 8 | 60,5 | 12 420 |
| Ancho 480 | 8 | 68,7 | 14 114 |
| Ancho 320 | 8 | 38,1 | 7 832 |
| Recorte alrededor de la persona, margen 25 % | **4** | 49,9 | 10 253 |
| Recorte, margen 50 % | 8 | 80,2 | 16 467 |
| Recorte, margen 100 % | 8 | 100,2 | 20 578 |
| Un cuadro de cada 2 (15 fps) | **0** | 107,4 | 11 057 |
| Un cuadro de cada 3 (10 fps) | **0** | 107,4 | 7 390 |
| Un cuadro de cada 5 (6 fps) | **0** | 107,5 | 4 461 |
| Video VP8 (crf 30) | 8 | 3,1 | **634** |
| Video H.264 (crf 28) | 8 | 6,1 | 1 246 |

(El recorte se simuló pegándolo de vuelta sobre un lienzo negro del tamaño original, para que
el motor vea las mismas coordenadas. El video se codificó con ffmpeg a partir de un mp4 ya
comprimido; en cámara real el flujo comprimido puede variar.)

**Hallazgo que condiciona toda la solución: el conteo depende de los fps.** Quitar cuadros
(incluso la mitad) deja el conteo en 0 sobre este video. Motivo: el motor arma la sesión tras
`POSTURA_FRAMES_ESTABLES = 8` **cuadros** seguidos en la postura inicial (no por tiempo): a
30 fps son 0,3 s; a 4 fps (ADSL) son 2 s de quietud; a 2 fps (rural), 4 s. Reducir los
cuadros por segundo para ahorrar red no es gratis. Cambiar la regla a tiempo es una decisión
sobre el motor (queda fuera de este sprint) y se registra como riesgo para HU-28.

## Recomendación para HU-28

Entre las tres alternativas del backlog:

1. **Recorte de la región de interés — descartar como solución principal.** Ahorra ~25 % con un
   margen seguro y pierde repeticiones con uno ajustado (4 de 8). Complica cliente y servidor
   para una ganancia pequeña.
2. **Calidad adaptativa — hacer, en conjunto con una mejora de la cadencia de envío.**
   Barata y reversible. Pero no basta sola: JPEG 0,3 reduce solo ~44 % y con 1 Mbps seguirían
   siendo ~4 fps. Lo que más rinde es **dejar 2–3 cuadros en vuelo** en lugar de esperar cada
   respuesta: con el modelo, ADSL pasaría de 4 a ~10 fps (queda limitado por la subida, 92 ms por
   cuadro) y la fibra de 14 a ~19 sin cambiar el tamaño. La calidad debe bajar según el
   `ciclo_ms` medido en vivo y **nunca por debajo de ~10 fps efectivos**, por el hallazgo anterior.
3. **Transporte de video comprimido — es lo único que cambia el orden de magnitud**
   (~35× menos que JPEG: 0,6–1,2 Mbit/s contra 22 Mbit/s en esta muestra, el conteo se mantuvo en 8) y
   permitiría los domicilios de 1 Mbps. Su costo es arquitectónico (WebRTC o `MediaRecorder` +
   decodificación en el servidor, con la latencia de buffer del códec). Dejarlo como **plan B**:
   se justifica solo si la medición en domicilios reales muestra subidas por debajo de ~3 Mbps.

**Orden propuesto para HU-28:** (a) cuadros en vuelo + calidad adaptativa con piso de 10 fps;
(b) medir en 2–3 domicilios reales; (c) pasar a video comprimido solo si (b) lo exige.
La decisión final queda sujeta a esa medición en domicilio `[PENDIENTE]`.
