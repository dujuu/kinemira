# Validar las alertas de calidad con repeticiones mal hechas (HU-33)

**Estado.** Las alertas existen y sus umbrales están documentados en `app/functions.py`, pero **nunca se probaron contra una
repetición mal ejecutada de verdad**: los únicos videos del repositorio muestran ejecución correcta. Esta carpeta de trabajo deja
todo armado para cerrarlo: lo único que falta es **grabar los videos** (lo hace una persona, no el código).
**[PENDIENTE: grabar los 8 videos de la tabla; lo coordina el equipo con un voluntario.]**

Lo que sí se midió ya (25/10/2026): el **control** `squat2.mp4` (8 sentadillas correctas) **no dispara ninguna alerta**
(asimetría máxima 7,1° contra el umbral de 15°). Es la mitad de la validación: que las alertas *callen* cuando no corresponden.

## Qué alertas se validan y con qué umbral

| Alerta | Qué la dispara | Umbral actual (`app/functions.py`) | Origen del umbral |
|---|---|---|---|
| `repeticion_incompleta` | el recorrido del ángulo en la repetición fue menor que el mínimo | cadera 30° · codo 40° · sit_to_stand 50° · knee_extension 40° | heurística propia |
| `movimiento_brusco` | velocidad angular sobre el máximo | 300 °/s | heurística propia |
| `alerta_asimetria` | diferencia entre lados sobre el máximo (no en `knee_extension`) | 15° | heurística propia (máximo observado en correctas: 7,1°) |
| `errores_forma` (tronco / alineación) | inclinación del tronco en sentadilla > 50°; alineación del cuerpo en flexión > 40° | 50° · 40° | calibrados sobre `squat2.mp4` y `push1.mp4` (por encima del máximo de las correctas) |

Todo umbral que se ajuste queda registrado aquí con su justificación y como **heurística propia**, salvo que se cite literatura.

## Qué grabar (mínimo 8 videos, ~20 s cada uno)

Prioridad: los ejercicios de Otago que mide la cámara (**pararse y sentarse** y **extensión de rodilla sentado**); la sentadilla es del
motor original. Cada video, una sola persona, cuerpo completo (o piernas para la rodilla), de frente o de perfil como se usará, luz
pareja y la cámara fija a la altura del pecho, **a 30 cuadros por segundo** y en horizontal.

| Archivo (en `app/static/videos/validacion/`) | Ejercicio | Qué hacer | Se espera |
|---|---|---|---|
| `sit_to_stand_correcta.mp4` | sit_to_stand | 8 repeticiones bien hechas, ritmo normal | ninguna alerta (control) |
| `sit_to_stand_incompleta.mp4` | sit_to_stand | 4 repeticiones que se levantan solo a medias, intercaladas con 4 completas | incompletas ≥ 4 |
| `sit_to_stand_brusca.mp4` | sit_to_stand | 4 repeticiones de golpe, rápido | bruscos ≥ 1 |
| `sit_to_stand_asimetrica.mp4` | sit_to_stand | 4 repeticiones cargando el peso en una sola pierna | asimetrías ≥ 1 |
| `knee_extension_correcta.mp4` | knee_extension | 8 extensiones completas y lentas | ninguna alerta (control) |
| `knee_extension_incompleta.mp4` | knee_extension | 4 extensiones que no estiran la rodilla | incompletas ≥ 4 |
| `knee_extension_brusca.mp4` | knee_extension | 4 extensiones de golpe | bruscos ≥ 1 |
| `squat_tronco_inclinado.mp4` | squat | 4 sentadillas inclinando el tronco hacia adelante | errores de forma ≥ 1 |

Con consentimiento por escrito de quien aparezca; los videos pueden ser datos personales (Ley 19.628): no subirlos al repositorio sin
ese consentimiento y sin avisar si se comparten fuera del equipo.

## Cómo correr la validación

```bash
# 1. Dejar los videos en app/static/videos/validacion/ y ajustar los «min» de su entrada en validacion.json al número de
#    repeticiones mal hechas a propósito que grabaste.
# 2.
venv/bin/python -m scripts.validar_alertas --md docs/validacion_alertas_resultados.md
pytest tests/vision/test_validacion_alertas.py -m vision
```

El script reproduce cada video con el motor igual que la aplicación, cuenta los **episodios** de cada alerta y compara con el
manifiesto; sale con 0 si todo se cumple, 1 si una alerta no disparó cuando correspondía (o disparó sin corresponder) y 2 si faltan
videos. Mientras falten, la prueba se salta **con ese motivo**; en cuanto se agregan al manifiesto, pasa a exigirse.

## Qué hacer con un resultado que no cumple

1. Una alerta **no dispara** en su video: mirar la señal (`scripts/ablacion_filtro.py` genera el CSV del ángulo) y comprobar que la
   mala ejecución realmente cruza el umbral; si lo cruza y no dispara, es un defecto; si no lo cruza, el umbral es demasiado alto.
2. Una alerta **dispara en un control**: el umbral es demasiado bajo para esa persona o encuadre.
3. Ajustar un umbral es una decisión sobre el motor: se hace con el equipo, **en un cambio aparte**, se repiten las pruebas del
   motor (`pytest -m vision`, que protege el conteo) y se anota aquí: valor anterior, valor nuevo, videos que lo justifican y que es
   una heurística propia.
