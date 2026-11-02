# Pruebas con el kinesiólogo y personas mayores (HU-34)

Esta historia **no se valida escribiendo código**: se valida con personas. Este protocolo dice qué se hace, qué se anota y cómo se decide si
los supuestos se cumplieron. **Los resultados los llena el equipo después de las pruebas**; aquí no hay ninguno inventado.

## Lo que se quiere averiguar
| # | Supuesto del mapa de impacto | Cómo se mira |
|---|---|---|
| S1 | **La pantalla accesible basta para que la persona mayor use el sistema sola.** | Tareas 1, 3 y 8 de la pauta, sin ayuda del conductor (`pauta_prueba_persona_mayor.md`). |
| S2 | **El refuerzo positivo sostiene la adherencia.** | En la sesión solo se ve la *reacción* (¿entendió la felicitación y la comparación del resumen?, ¿habría preferido sin voz?). La adherencia **sostenida** solo se mide con días de uso: ver «Piloto de adherencia» abajo. Una sesión **no** alcanza para afirmarlo. |

Meta comprometida (criterios de la historia): **al menos tres personas mayores completan una cápsula**, los hallazgos quedan
documentados y **los bloqueantes corregidos**, y se registra **si los supuestos se cumplieron**.

## Participantes
- **Personas mayores:** de 3 a 5, del perfil del programa, de a una. **[PENDIENTE: quiénes, cuándo y dónde; lo agenda el equipo con el
  Hogar de Cristo.]** Se identifican como P1, P2, P3…, **nunca por nombre** en las notas ni en el CSV.
- **Kinesiólogo:** al menos uno (el del cliente, Rodrigo Romo, si puede). Identificado como K1.
- **Equipo:** una persona conduce y otra anota. **Quien conduce no ayuda ni explica**: dice la consigna y espera.

## Antes (checklist)
- [ ] Consentimiento firmado por cada participante (`consentimiento.md`). Sin consentimiento no se prueba ni se anota.
- [ ] Un código de acceso nuevo para cada persona y una cápsula de prueba con 4 ejercicios (con cámara, de tiempo, declarado y con video).
- [ ] El equipo que usarán (computador o tablet con cámara y parlante), con una voz en español instalada.
- [ ] Hojas de observación impresas o la planilla `resultados.csv` abierta.
- [ ] **Datos de prueba, no reales:** el kinesiólogo trabaja con pacientes de ejemplo; no se cargan datos de salud de personas reales para la prueba.

## Durante
- **Persona mayor:** las 10 tareas de `pauta_prueba_persona_mayor.md`, más lectura (tarea `L`: ¿alcanza a leer desde su distancia?).
- **Kinesiólogo:** las 8 tareas de `pauta_kinesiologo.md` (ingresar, registrar paciente, armar una cápsula, asignarla, entregar el código,
  ver evolución y adherencia, anotar una observación y descargar el reporte).
- Anotar el **tiempo** de cada tarea, las **frases textuales** («¿y ahora qué hago?») y los **errores**.
- Cada tarea se califica: **sola** (sin ayuda), **con_ayuda** (necesitó que el conductor explicara) o **no_logro**.

## Después
1. Pasar las notas a `resultados.csv` (una fila por participante y tarea) y los problemas a `hallazgos.csv`.
2. Correr el resumen, que aplica los criterios sin interpretar:

   ```bash
   python scripts/resumir_pruebas.py            # lee docs/pruebas_usuarios/resultados.csv y hallazgos.csv
   ```
3. Clasificar cada hallazgo: **bloqueante** (impide completar la cápsula o poner en riesgo a la persona), **mayor** (la persona
   se confunde pero sigue) o **menor** (molesta, no frena). **Los bloqueantes se corrigen antes de dar la historia por cumplida**; luego se
   repite la prueba con otra persona.
4. Registrar la decisión y los cambios en `docs/registro_cambios.md`, y copiar el resumen al informe final.
5. **Escribir en el informe si S1 y S2 se cumplieron, no se cumplieron o no se pudieron evaluar**, con la evidencia (frases textuales y tareas).

## Criterios (los aplica `scripts/resumir_pruebas.py`)
| Criterio | Regla |
|---|---|
| C1. Meta comprometida | Al menos **3 personas mayores** completan la cápsula (tarea 8 lograda, sola o con ayuda). |
| C2. Autonomía (S1) | Al menos el **80 %** de las personas (redondeado hacia arriba: 4 de 5, 3 de 3) logra las tareas 1, 3 y 8 **sola**. |
| C3. Sin explicaciones repetidas | Ninguna tarea necesita ayuda o falla en **más de una** persona. |
| C4. Lectura | Ninguna persona dice que no puede leer algún texto de la sesión. |
| C5. Bloqueantes | **Ningún hallazgo bloqueante abierto.** |

Si hay menos de 3 personas con datos, el resumen dice **«No evaluable»**, no «cumplido».

## Piloto de adherencia (para S2, opcional y solo con acuerdo del cliente)
Con al menos una persona, entregarle el código durante **dos semanas** y, al final, leer en la pestaña **Evolución → Adherencia al plan**
las sesiones hechas contra las esperadas. Es la única forma de mirar si el refuerzo sostiene el uso. Con un solo caso **no se generaliza**: se
informa tal cual, como observación. **[PENDIENTE: que el cliente autorice el piloto y asigne a la persona.]**

## Lo que NO se hace
- No se graba video ni audio de la persona sin consentimiento escrito. La cámara del sistema no guarda imágenes.
- No se guarda el nombre de la persona en notas, CSV ni capturas.
- No se ayuda ni se explica durante una tarea: si la persona no puede, se anota «con_ayuda» o «no_logro» **y eso es un dato**, no un fallo del conductor.
