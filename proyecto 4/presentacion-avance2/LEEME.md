# Presentaciones · Informe de Avance 2, Parte 2 (Kinemira)

Cuatro versiones de la misma exposición, armadas con la plantilla UTA del Avance 1
(`Kinemira_Presentacion_Avance1_pauta.pptx`). Los guiones están en las **notas de cada diapositiva**
(vista del presentador), con quién habla y cuánto tiempo.

| Archivo | Diapositivas | Habla (≈) | Juan | Andrea |
|---|---|---|---|---|
| `Kinemira_Avance2_Parte2_05min` | 7 | 4:53 | 2:15 | 2:38 |
| `Kinemira_Avance2_Parte2_10min` | 13 | 9:41 | 4:48 | 4:54 |
| `Kinemira_Avance2_Parte2_15min` | 18 | 14:34 | 7:19 | 7:15 |
| `Kinemira_Avance2_Parte2_20min` | 24 | 19:09 | 9:07 | 10:03 |

Los tiempos se calculan con las palabras del guion a 140 palabras por minuto, más 2 s por cambio
de diapositiva; dejan 25 a 50 segundos de holgura en cada versión. Los `.pdf` son solo de respaldo.

## Reparto propuesto
- **Juan:** portada, herramientas, criterios, GitHub y CI, ejemplos de interacción (en 10, 15 y 20 min), modelo de datos y seguridad en la base.
- **Andrea:** alcance, pendientes, proceso (BPMN), prototipo, sprints, refinamiento, decisiones y supuestos, próximos pasos y cierre.
- Para intercambiar quién habla qué: cambiar la letra `"J"` / `"A"` en `DECKS` de `_generador/generar.py` y volver a ejecutarlo.

## Fuente de los datos
Todo sale del informe `informe-avance21.docx (3).pdf` (entrega del 30/10/2026): cifras, tablas, figuras y
estados. Si algo cambió después de esa fecha (por ejemplo, que el sprint 6 ya se subió al remoto o que la
interfaz en Vue 3 ya es la entregada), hay que ajustar las diapositivas `alcance`, `github`, `sprints`,
`proximos` y sus notas.

## Regenerar
```
cd _generador
python3 preparar.py   # una vez: saca las figuras del PDF y arma la plantilla
python3 generar.py    # escribe los cuatro .pptx (o: python3 generar.py 10 para uno solo)
```
Los textos de las diapositivas están en `slides.py` y los guiones en `notas.py`.
