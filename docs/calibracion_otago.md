# Calibración de los ejercicios de Otago medidos por cámara

**Estado: los umbrales de todos estos ejercicios están SIN CALIBRAR.** Son una heurística de partida, sacada de la geometría del movimiento que
describe el manual de Otago, **no de mediciones sobre personas**, y no hay literatura que los respalde. Sirven para que el sistema cuente y para
tener dónde ajustar; **no** deben leerse como una medición clínica hasta que se calibren con personas y los valide el kinesiólogo.

Este documento deja todo listo para calibrar: qué parámetros hay, qué se mide con la cámara y qué no (y por qué), cómo grabar, cómo correr
`scripts/calibrar_ejercicio.py` y qué hacer con el resultado.

## 1. Los 23 ejercicios de Otago: cuáles mide la cámara

| | Cantidad |
|---|---|
| Medidos con un perfil de `app/vision_perfiles.py` (procesador genérico) | 6 |
| Medidos con un procesador propio del motor (`sit_to_stand`, `knee_extension`) | 2 |
| **No** medidos con la cámara | 15 |

«No medido con la cámara» no significa «sin dosis»: esos ejercicios siguen en la biblioteca y en las cápsulas, y se hacen por tiempo o se declaran.
El kinesiólogo ve que se hicieron, pero no cuántas repeticiones salieron bien.

### 1.1 Perfiles de Otago (procesador genérico)

Un perfil dice qué se mide (un ángulo o una inclinación), cómo se combinan los dos lados del cuerpo, desde dónde debe grabar la cámara, desde qué
valor se considera **reposo**, desde cuál se considera que **llegó**, y el recorrido mínimo para que la repetición no se marque «incompleta».
Una repetición se cuenta al ir del reposo a la llegada y volver al reposo.

| Clave | Ejercicio (biblioteca) | Qué se mide | Lados | Vista | Reposo | Llegada | Recorrido mín. | Calibrado |
|---|---|---|---|---|---|---|---|---|
| `ankle_pump` | Movimientos del tobillo | ángulo del tobillo | el mayor | perfil | ≤ 100° | ≥ 120° | 20° | **no** |
| `knee_flexion` | Fortalecimiento del posterior de la rodilla | ángulo de la rodilla | el menor | perfil | ≥ 150° | ≤ 100° | 40° | **no** |
| `heel_raise` | Elevaciones de talón | inclinación del pie | promedio | perfil | ≤ 8° | ≥ 20° | 12° | **no** |
| `toe_raise` | Levantar las puntillas de los pies | inclinación del pie | promedio | perfil | ≥ -3° | ≤ -10° | 8° | **no** |
| `knee_bend` | Flexión de rodillas | ángulo de la rodilla | promedio | perfil | ≥ 165° | ≤ 145° | 15° | **no** |
| `hip_abduction` | Fortalecimiento de la cadera | separación de la pierna de la vertical | el mayor | frente | ≤ 8° | ≥ 20° | 12° | **no** |

«Reposo» y «Llegada» llevan el signo de la comparación (`≤ 100°` = el valor debe estar en 100° o menos). Cuándo se mueve un solo lado (un pie a la
vez), se sigue el lado que corresponde a «Lados»: el mayor, el menor o el promedio de los que se ven.

**Por qué esos números (cada uno es una suposición a comprobar):**

- **`ankle_pump`** (Movimientos del tobillo): El pie en neutro forma ~90° con la pierna; apuntarlo hacia abajo lo lleva sobre 120°. Se sigue el pie que más se mueve (el manual pide un pie a la vez). Con el modelo «lite» el punto del pie es el más ruidoso del cuerpo.
- **`knee_flexion`** (Fortalecimiento del posterior de la rodilla): De pie la rodilla está cerca de 180°; llevar el talón hacia el glúteo la baja bajo 100°. Se sigue la rodilla más flexionada (un lado a la vez), igual que la extensión de rodilla sigue la más extendida.
- **`heel_raise`** (Elevaciones de talón): Con el pie plano la inclinación talón→punta es ~0°; al alzarse sobre las puntas supera 20°. Es un ángulo pequeño y sensible al ruido de los puntos del talón y la punta: el que más depende de la calibración.
- **`toe_raise`** (Levantar las puntillas de los pies): Contraparte de las elevaciones de talón: la punta sube y la inclinación se vuelve negativa. El recorrido es corto (el pie es pequeño en el cuadro); el umbral es el más incierto de la tabla.
- **`knee_bend`** (Flexión de rodillas): El manual pide agacharse «a medio camino», hasta que los talones empiezan a levantarse: una flexión corta de rodilla, no una sentadilla. Por eso el umbral de llegada es mucho más alto que el de la flexión de rodilla de pie.
- **`hip_abduction`** (Fortalecimiento de la cadera): De pie con la pierna recta la separación de la vertical es ~0°; llevarla hacia el lado de forma controlada la lleva a 20° o más. Se sigue la pierna que más se aleja; se mide de frente, no de perfil.

### 1.2 Con procesador propio (anteriores a la tabla)

| Clave | Ejercicio | Postura inicial / reposo | Llegada | Recorrido mín. | Calibrado |
|---|---|---|---|---|---|
| `sit_to_stand` | Sentarse y pararse | cadera ≤ 100° | cadera ≥ 160° | 50° | **no** |
| `knee_extension` | Fortalecimiento del frente de la rodilla | rodilla ≤ 110° | rodilla ≥ 160° | 40° | **no** |

Parámetros comunes a todos los ejercicios con conteo (`app/functions.py`): postura inicial estable durante 8 cuadros seguidos,
visibilidad mínima de cada punto 0.5, gracia de 15 cuadros al perder a la persona y velocidad angular máxima de
300 °/s para marcar un movimiento brusco.

### 1.3 Ejercicios sin medición por cámara

| Ejercicio | Por qué no |
|---|---|
| Movimientos de cabeza | El giro de la cabeza no tiene una medida con signo fiable en un cuadro 2D con el modelo lite (la nariz y las orejas se tapan al girar). |
| Movimientos del cuello | El movimiento es un repliegue de la barbilla hacia atrás: casi todo ocurre en profundidad y una cámara 2D no lo ve. |
| Extensión de la espalda | Arquear la espalda hacia atrás no se distingue de inclinarse con un ángulo sin signo; haría falta saber hacia dónde mira la persona. |
| Movimientos del tronco | El giro del tronco se ve de frente como un acortamiento del ancho de los hombros, sin saber hacia qué lado gira ni cuánto. |
| Pararse de talón a puntas de los pies | Es una postura que se sostiene (segundos), no una repetición: la app solo evalúa por cámara los ejercicios por repeticiones. |
| Pararse sobre una pierna | Es una postura que se sostiene (segundos), no una repetición: la app solo evalúa por cámara los ejercicios por repeticiones. |
| Caminar hacia los lados | Se mide en pasos y la cámara de un puesto fijo no sigue a quien camina; los pasos de lado no se distinguen de frente. |
| Caminar hacia atrás | Se mide en pasos; un cuadro 2D no distingue caminar hacia atrás de hacia adelante. |
| Caminar de talón a puntas de los pies | Se mide en pasos y exige ver que un pie quede en línea con el otro, algo que se pierde con la profundidad. |
| Caminar hacia atrás de talón a puntas de los pies | Se mide en pasos y combina las dos dificultades anteriores. |
| Caminar con el talón | Se mide en pasos y exige distinguir el apoyo del talón de la punta en un pie en movimiento. |
| Caminar de puntas de los pies | Se mide en pasos y exige distinguir el apoyo de la punta del talón en un pie en movimiento. |
| Caminar y dar la vuelta | Es un recorrido en forma de ocho: la persona sale del cuadro de una cámara fija. |
| Caminar en escalones | Ejercicio avanzado en escalera: exige otro encuadre y supervisión presencial. |
| Plan de caminata | Son minutos de caminata fuera del alcance de la cámara; se declara. |

Dos de ellos (las posturas que se sostienen) se podrían medir si la app aprendiera a evaluar **segundos sostenidos** en vez de repeticiones; hoy el
recorrido de la persona mayor solo usa la cámara en ejercicios por repeticiones. Es un cambio de la app, no de calibración: queda como trabajo futuro.

## 2. Qué grabar

**Quiénes:** personas **sanas** del equipo y conocidos, mayores de edad, con consentimiento escrito (los videos pueden ser datos personales; Ley 19.628; no se
suben al repositorio sin ese consentimiento). Calibrar con personas sanas ajusta el conteo; **no** valida el sistema para adultos mayores, que se mueven más
despacio, con menos recorrido y con apoyo: eso lo cubren las pruebas de la historia HU-34 y la revisión del kinesiólogo.

**Cuántas:** al menos **3 personas por ejercicio**, de distinta estatura, con **10 repeticiones** buenas cada una, a ritmo normal y a ritmo lento. Más, por
ejercicio, **una grabación con repeticiones mal hechas a propósito** (recorrido corto, brusco), para ver que se marcan.

**Cómo:**
- Un solo cuerpo en el cuadro, de cuerpo entero (o de las piernas, según el ejercicio), cámara fija a la altura de la cintura, en horizontal.
- La **vista** de la tabla: «perfil» = la cámara ve a la persona de lado; «frente» = de frente. Es parte del parámetro: otro encuadre da otros ángulos.
- 30 cuadros por segundo, luz pareja, ropa que deje ver las articulaciones (nada largo que tape las rodillas ni los pies).
- Cada persona dice en voz alta, o anota, **cuántas repeticiones hizo**: es la verdad con la que se compara el conteo del motor. Que la anote una segunda persona.

## 3. Cómo correr la calibración

```bash
# un video (o varios): el motor lo reproduce igual que la app y se compara con las repeticiones anotadas a mano
venv/bin/python scripts/calibrar_ejercicio.py videos/persona1_knee_bend.mp4 --tipo knee_bend --esperadas 10

# varios videos del mismo ejercicio: junta todos los cuadros para sugerir umbrales
venv/bin/python scripts/calibrar_ejercicio.py videos/p1.mp4 videos/p2.mp4 videos/p3.mp4 --tipo knee_bend --esperadas 10 10 10 --csv salida.csv

# la tabla de parámetros vigente
venv/bin/python scripts/calibrar_ejercicio.py --tabla
```

Para cada video el script informa: repeticiones contadas contra las anotadas, cuándo se armó la sesión, el recorrido de cada repetición, la distribución
del valor del ejercicio (mínimo, percentiles 10/50/90 y máximo) y **umbrales sugeridos**. Con `--csv` deja un archivo con el valor de cada cuadro para graficarlo.

**La sugerencia no se aplica a ciegas:** pone el reposo y la llegada a un cuarto del recorrido observado desde cada extremo (para que haya histéresis y no se cuente
dos veces por ruido) y exige la mitad del recorrido típico. Una persona la revisa mirando la curva.

### Criterios para dar un ejercicio por calibrado (propuesta del equipo, **a confirmar con el kinesiólogo**)
1. El conteo del motor **coincide con el conteo a mano** en todas las grabaciones buenas (a ritmo normal y lento).
2. En la grabación con repeticiones mal hechas a propósito, las repeticiones de recorrido corto **se marcan como incompletas o no se cuentan**.
3. Ninguna repetición se cuenta dos veces ni se cuenta durante el acomodo previo.
4. El kinesiólogo revisó los umbrales finales y dijo que le parecen razonables para el público del programa.

## 4. Qué hacer cuando un ejercicio queda calibrado

1. Editar su fila en `app/vision_perfiles.py` (`reposo`, `llegada`, `rango_minimo`) y poner `calibrado=True`; escribir en `supuesto` con qué personas y qué grabaciones se hizo.
2. Regenerar la tabla de este documento: `python -c "from app import vision_perfiles as V; print(V.tabla_markdown())"` y pegarla en la sección 1.1.
3. Ajustar la prueba `test_ningun_perfil_se_declara_calibrado_sin_haberlo_calibrado` (tests/vision/test_perfiles_otago.py) para ese perfil.
4. Correr `pytest -m "not vision and not e2e"` y `pytest -m vision`, anotar el cambio en `docs/registro_cambios.md` (valor anterior, valor nuevo, grabaciones que lo justifican) y **citar que es una heurística calibrada con N personas**, no una norma clínica.

Los ejercicios con procesador propio (`sit_to_stand`, `knee_extension`) se calibran igual, pero sus umbrales viven en constantes de `app/functions.py`.

## 5. Lo que este trabajo no resuelve

- Los umbrales de las personas mayores del programa pueden ser distintos de los de personas sanas (menos recorrido, más lentitud, apoyo en una mesa que puede tapar puntos): hay que repetir con ellas.
- Con el modelo de pose actual («lite») los puntos del pie (talón y punta) son los más ruidosos del cuerpo: `heel_raise`, `toe_raise` y `ankle_pump` son los que más probablemente necesiten otro enfoque (por ejemplo, el desplazamiento vertical del talón normalizado por el largo de la pierna).
- Ningún perfil detecta errores de forma ni asimetría: todavía no se definieron para estos ejercicios.
- La app no distingue qué lado trabaja la persona en los ejercicios de un lado a la vez (cuenta el lado que más se mueve).
