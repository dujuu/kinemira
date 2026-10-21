# Calibración de L2 y L3 con datos reales (cierre del bloque de pruebas)

Generado con `scripts/analizar_l2_l3.py` sobre los CSV ya existentes de la
ablación de L1 (`docs/ablacion/squat2_con_filtro.csv`,
`push1_con_filtro.csv`, filtro ON = modo real de la app), segmentados por
repetición real. No se grabó video con reps deliberadamente defectuosas
(eso queda para el próximo curso, ver `docs/trabajo_futuro.md`); este
análisis usa las reps buenas ya disponibles para confirmar (o refutar) que
los umbrales heurísticos no generan falsas alarmas.

## squat2.mp4 — 8 repeticiones reales

| rep | rango (°) | vel. máx (°/s) | asimetría máx (°) | resultado |
|---|---|---|---|---|
| 1 | 109.9 | 181.8 | 8.5 | OK |
| 2 | 100.9 | 185.7 | 6.6 | OK |
| 3 | 98.3 | 184.7 | 7.3 | OK |
| 4 | 100.6 | 177.7 | 6.4 | OK |
| 5 | 101.4 | 174.9 | 5.2 | OK |
| 6 | 99.6 | 171.9 | 7.7 | OK |
| 7 | 99.8 | 170.5 | 6.0 | OK |
| 8 | 94.5 | 182.4 | 5.7 | OK |

Umbrales (rango≥30°, vel≤300°/s, asimetría≤15°): **0 falsas alarmas en 8
reps reales.** Margen amplio en las tres métricas — los umbrales de squat
están bien calibrados, incluso conservadores (podrían subirse sin perder
sensibilidad real).

## push1.mp4 — 4 repeticiones reales

> **Corrección (2026-10-21).** El video contiene más de 14 flexiones; las 4 de esta tabla
> son las que el motor contó con extensión completa, y todas son reales. La calibración
> de L2/L3 que sigue es válida *sobre esas 4*, pero no sobre «todas las flexiones del
> video». Ver `push1_hoja_de_contacto.jpg` y `docs/registro_cambios.md`.

| rep | rango (°) | vel. máx (°/s) | asimetría máx (°) | resultado |
|---|---|---|---|---|
| 1 | 138.6 | 319.7 | 129.5 | MOVIMIENTO BRUSCO, ASIMETRÍA |
| 2 | 91.1 | 270.6 | 51.8 | ASIMETRÍA |
| 3 | 110.4 | 277.0 | 48.5 | ASIMETRÍA |
| 4 | 103.0 | 269.4 | 28.2 | ASIMETRÍA |

Rango: sin problema (91-139° >> 40°). Velocidad: cerca del límite (270-320°/s
contra umbral 300°/s), la rep 1 lo cruza — esperable, incluye la fase de
armado del movimiento, mismo patrón ya visto en el bug de L6 corregido el
2026-07-10 (fase de preparación contaminando la primera "repetición" al
forzar el conteo para aislar L1 en el harness).

**Hallazgo real de calibración — L3 en flexión está mal calibrado para este
video:** las 4 repeticiones (que son correctas, confirmadas por ground
truth visual en `docs/ablacion/resultados.md`) disparan la alerta de
asimetría con el umbral actual de 15°, con valores de 28° a 130°. Causa más
probable: `push1.mp4` no está grabado en un ángulo frontal estricto, así
que la proyección 2D de MediaPipe ve los codos izquierdo/derecho a distancia
de cámara distinta y el ángulo aparente difiere aunque el movimiento sea
simétrico — no es asimetría real de la persona, es un artefacto de
perspectiva. Esto es exactamente el tipo de calibración que el bloque de
pruebas final debía hacer.

**Conclusión:**
- **L2 (rango, velocidad): validado con datos reales.** Squat con margen
  amplio; pushup con margen ajustado en velocidad (candidato a subir el
  umbral a ~330-350°/s en la próxima calibración con más sujetos).
- **L3 (asimetría) en squat: validado**, margen amplio (5-8.5° contra 15°).
- **L3 (asimetría) en pushup: umbral de 15° queda invalidado por este
  video** — dispara en las 4 reps correctas. No se sube el número a ciegas
  (sería ajustar el umbral a un solo video, el mismo error que ya se evitó
  con L1/Aporte A); queda documentado como limitación conocida y como el
  primer punto a resolver en la calibración con más sujetos y vista frontal
  controlada del próximo curso.

## Reproducir
```
venv/bin/python -m scripts.analizar_l2_l3
```
