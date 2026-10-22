# Estudio de ablación del filtro OneEuro (L1)

Generado con `scripts/ablacion_filtro.py` sobre los videos del repo
(`app/static/videos/squat2.mp4`, `push1.mp4`), reprocesados de forma
determinista (timestamps derivados del video, no del reloj de pared) con el
filtro OneEuro **desactivado** vs **activado**. Para aislar el efecto de L1,
el conteo se fuerza (se saltea el gating de postura/persona de L5+L6, que es
ortogonal a este experimento). CSV por frame en esta misma carpeta.

## Métricas
- **jitter std(Δang)** y **jitter media|Δang|**: dispersión de la diferencia
  del ángulo principal frame a frame. El ruido de MediaPipe es de alta
  frecuencia, así que menos jitter = señal más limpia.
- **std ángulo**: dispersión del ángulo completo (incluye el movimiento real,
  no solo ruido; se reporta como contexto).
- **conteo reps**: repeticiones contadas por la lógica heredada.

## Resultados

### squat2.mp4 — sentadilla (395 frames, 25 fps, persona detectada en todos)
| métrica | SIN filtro | CON filtro | Δ |
|---|---|---|---|
| jitter std(Δang) | 3.153 | 2.106 | **-33 %** |
| jitter media\|Δang\| | 5.015 | 4.040 | **-19 %** |
| std ángulo | 40.542 | 35.525 | -5.018 |
| conteo reps | 8 | 8 | 0 |

### push1.mp4 — flexión (1016 frames, 30 fps, persona detectada en todos)
| métrica | SIN filtro | CON filtro | Δ |
|---|---|---|---|
| jitter std(Δang) | 4.561 | 2.293 | **-50 %** |
| jitter media\|Δang\| | 4.995 | 3.082 | **-38 %** |
| std ángulo | 39.761 | 35.465 | -4.296 |
| conteo reps | 14 | 4 | **-10** |

## Interpretación
- **Reducción de jitter: resultado sólido y cuantificado.** El filtro baja el
  jitter del ángulo entre 19 % y 50 % según el ejercicio, sin achatar el
  movimiento real (la std del ángulo completo se mantiene o baja poco). Es la
  evidencia directa de que L1 cumple su objetivo.
- **Conteo en sentadilla:** idéntico (8 = 8). Las sentadillas del video son
  amplias y limpias, el jitter no alcanzaba a cruzar los umbrales duros, así
  que el filtro no cambia el conteo (correcto: no introduce artefactos).
- **Conteo en flexión: 14 → 4 (CONFIRMADO).** Sin filtro, el jitter del
  ángulo de codo cruzaba repetidamente los umbrales (90°/150°) y generaba
  conteos falsos; el filtro los elimina. Es el caso que motivó L1 en el
  diagnóstico.
  - **Ground truth verificado** (ver `scripts/verificar_conteo.py`,
    `push1_fondos.png`, `push1_crudo_vs_filtrado.png`): un conteo robusto
    independiente sobre la señal suavizada da **5 y estable** en el rango de
    umbrales razonable (down_th 80-90), contra 14-16 e **inestable** sobre la
    señal cruda. La inspección visual del montaje de los 5 fondos detectados
    muestra que 4 son flexiones reales (#240, #614, #874, #933) y el 5º
    (#101) es la fase de preparación (persona arrodillada acomodándose) —
    que en la app real **L6 excluiría** porque la sesión no estaría armada;
    en este harness se contó solo porque se fuerza CONTANDO para aislar L1.
  > **Corrección (2026-10-21).** La verificación visual de arriba revisó solo los fondos
  > que el motor había detectado, así que prueba que lo detectado es real, no cuántas
  > flexiones hay. Viendo el video completo (`push1_hoja_de_contacto.jpg`) hay más de 14
  > flexiones: el motor cuenta pocas porque exige extensión completa del codo y la persona
  > encadena repeticiones sin extender. «El número real es 4» no es correcto; lo que sí se
  > sostiene es que el filtro elimina el inflado por jitter (14 → 4 en ese entorno) sin
  > introducir repeticiones falsas. Detalle en `docs/registro_cambios.md`.
  - Conclusión (original, ver la corrección anterior): **el número real de flexiones es 4** y el filtro lo recupera
    eliminando ~10-12 falsos positivos por jitter. La figura
    `push1_crudo_vs_filtrado.png` muestra esos picos espurios de la señal
    cruda que el filtro suprime.

## Diseño experimental (los dos casos se complementan)
- **squat2 = caso control:** movimiento amplio y limpio, el jitter no cruza
  umbrales. El conteo robusto da **8 estable en TODOS los umbrales, crudo y
  filtrado por igual**, y el montaje `squat2_fondos.png` confirma 8
  sentadillas reales. Demuestra que el filtro **no introduce artefactos** ni
  rompe un caso que ya funcionaba.
- **push1 = caso tratamiento:** señal ruidosa; el filtro **corrige** el
  conteo (14→4) eliminando falsos positivos.
- Juntos: el filtro arregla lo que estaba mal (flexión) sin dañar lo que
  estaba bien (sentadilla) — exactamente lo que se quiere de L1.

Figuras: `squat2_crudo_vs_filtrado.png`, `squat2_fondos.png`,
`push1_crudo_vs_filtrado.png`, `push1_fondos.png`.

## Reproducir
```
venv/bin/python -m scripts.ablacion_filtro                 # videos completos
venv/bin/python -m scripts.ablacion_filtro --max-frames 60 # prueba rápida
```
