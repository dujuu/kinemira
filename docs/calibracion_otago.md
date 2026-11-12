# Calibración de los ejercicios de Otago medidos por cámara

**Estado: los 23 ejercicios tienen medición por cámara y los umbrales de todos están SIN CALIBRAR.** Son una heurística de partida, sacada de la geometría del movimiento que
describe el manual de Otago, **no de mediciones sobre personas**, y no hay literatura que los respalde. Sirven para que el sistema cuente y para
tener dónde ajustar; **no** deben leerse como una medición clínica hasta que se calibren con personas y los valide el kinesiólogo.

Este documento deja todo listo para calibrar: qué parámetros hay, qué se mide con la cámara y qué no (y por qué), cómo grabar, cómo correr
`scripts/calibrar_ejercicio.py` y qué hacer con el resultado.

## 1. Los 23 ejercicios de Otago: todos se miden con la cámara

| | Cantidad |
|---|---|
| Medidos con un perfil de `app/vision_perfiles.py` (procesador genérico) | 21 |
| Medidos con un procesador propio del motor (`sit_to_stand`, `knee_extension`) | 2 |
| **No** medidos con la cámara | 0 |

Hasta el 12/11/2026 se medían 8; ese día se agregaron los 15 que faltaban (posturas que se sostienen, caminatas y movimientos de cabeza,
cuello, espalda y tronco). **No son igual de sólidos**: los 8 primeros miden un ángulo claro de una articulación; los 15 nuevos son
aproximaciones con una sola cámara 2D, varias con limitaciones de fondo que la calibración no quita (están escritas una por una más abajo
y resumidas en la sección 5). Ninguno se ha probado todavía con un video real del ejercicio: solo con poses sintéticas.

### 1.1 Perfiles de Otago (procesador genérico)

Un perfil dice qué se mide, desde dónde debe grabar la cámara, desde qué valor se considera **reposo**, desde cuál se considera que **llegó**
y el recorrido mínimo. Hay cuatro formas de contar («Cómo cuenta»), y la **cuenta sale en la unidad en que la biblioteca dosifica el ejercicio**:

| Cómo cuenta | Qué suma | Unidad |
|---|---|---|
| ir y volver | una unidad cada vez que el valor va del reposo a la llegada y vuelve al reposo | repeticiones (o pasos, en los pasos de lado y los escalones) |
| tiempo en la postura | los segundos que el valor pasa más allá de la llegada; se detiene al volver al reposo y **se acumula** entre intentos | segundos |
| cambios de lado | una unidad cada vez que el valor (con signo, «±») pasa de un lado del cero al otro: el pie que va delante se alterna | pasos; en el ocho, dos cambios = una vuelta |
| tiempo con pasos | el tiempo en que hubo un paso hace menos de 3 s | minutos |

Los valores que no son ángulos van en **% de una medida del propio cuerpo** (ancho de hombros, largo del tronco o de la pierna), para que no
dependan de la distancia a la cámara.

| Clave | Ejercicio (biblioteca) | Qué se mide | Cómo cuenta | Cuenta | Vista | Reposo | Llegada | Recorrido mín. | Calibrado |
|---|---|---|---|---|---|---|---|---|---|
| `ankle_pump` | Movimientos del tobillo | ángulo del tobillo | ir y volver | repeticiones | perfil | ≤ 100° | ≥ 120° | 20° | **no** |
| `knee_flexion` | Fortalecimiento del posterior de la rodilla | ángulo de la rodilla | ir y volver | repeticiones | perfil | ≥ 150° | ≤ 100° | 40° | **no** |
| `heel_raise` | Elevaciones de talón | inclinación del pie | ir y volver | repeticiones | perfil | ≤ 8° | ≥ 20° | 12° | **no** |
| `toe_raise` | Levantar las puntillas de los pies | inclinación del pie | ir y volver | repeticiones | perfil | ≥ -3° | ≤ -10° | 8° | **no** |
| `knee_bend` | Flexión de rodillas | ángulo de la rodilla | ir y volver | repeticiones | perfil | ≥ 165° | ≤ 145° | 15° | **no** |
| `hip_abduction` | Fortalecimiento de la cadera | separación de la pierna de la vertical | ir y volver | repeticiones | frente | ≤ 8° | ≥ 20° | 12° | **no** |
| `head_turn` | Movimientos de cabeza | desvío de la nariz (% del ancho de hombros) | ir y volver | repeticiones | frente | ≤ 6 % | ≥ 14 % | 8 % | **no** |
| `neck_retraction` | Movimientos del cuello | adelanto de la oreja (% del tronco) | ir y volver | repeticiones | perfil | ≥ 4 % | ≤ 0 % | 3 % | **no** |
| `back_extension` | Extensión de la espalda | inclinación del tronco hacia atrás | ir y volver | repeticiones | perfil | ≤ 3° | ≥ 10° | 7° | **no** |
| `trunk_rotation` | Movimientos del tronco | ancho de hombros (% del tronco) | ir y volver | repeticiones | frente | ≥ 65 % | ≤ 50 % | 12 % | **no** |
| `tandem_stand` | Pararse de talón a puntas de los pies | separación de los tobillos (% de la pierna) | tiempo en la postura | segundos | perfil | ≤ 8 % | ≥ 15 % | 5 % | **no** |
| `one_leg_stand` | Pararse sobre una pierna | desnivel entre tobillos (% de la pierna) | tiempo en la postura | segundos | frente | ≤ 6 % | ≥ 12 % | 6 % | **no** |
| `side_walk` | Caminar hacia los lados | separación de los tobillos (% de la pierna) | ir y volver | pasos | frente | ≤ 30 % | ≥ 45 % | 15 % | **no** |
| `walk_backward` | Caminar hacia atrás | separación de los tobillos con signo (% de la pierna) | cambios de lado | pasos | perfil | ≤ ±8 % | ≥ ±18 % | 10 % | **no** |
| `tandem_walk` | Caminar de talón a puntas de los pies | separación de los tobillos con signo (% de la pierna) | cambios de lado | pasos | perfil | ≤ ±6 % | ≥ ±12 % | 6 % | **no** |
| `tandem_walk_backward` | Caminar hacia atrás de talón a puntas de los pies | separación de los tobillos con signo (% de la pierna) | cambios de lado | pasos | perfil | ≤ ±6 % | ≥ ±12 % | 6 % | **no** |
| `heel_walk` | Caminar con el talón | separación de los tobillos con signo (% de la pierna) | cambios de lado | pasos | perfil | ≤ ±8 % | ≥ ±15 % | 8 % | **no** |
| `toe_walk` | Caminar de puntas de los pies | separación de los tobillos con signo (% de la pierna) | cambios de lado | pasos | perfil | ≤ ±8 % | ≥ ±15 % | 8 % | **no** |
| `figure_eight` | Caminar y dar la vuelta | hacia dónde mira (nariz respecto de las orejas, % del tronco) | cambios de lado | vueltas | perfil | ≤ ±5 % | ≥ ±10 % | 5 % | **no** |
| `stair_step` | Caminar en escalones | ángulo de la rodilla | ir y volver | pasos | perfil | ≥ 155° | ≤ 125° | 25° | **no** |
| `walking_plan` | Plan de caminata | separación de los tobillos con signo (% de la pierna) | tiempo con pasos | minutos | perfil | ≤ ±8 % | ≥ ±18 % | 10 % | **no** |

«Reposo» y «Llegada» llevan el signo de la comparación (`≤ 100°` = el valor debe estar en 100° o menos; `±` = se compara el tamaño del valor,
a cualquiera de los dos lados del cero). Cuando se mueve un solo lado (un pie a la vez), se sigue el mayor, el menor o el promedio de los lados
que se ven, según el perfil.

**Cómo se arma la sesión:** en casi todos hay que partir quieto en el reposo durante 8 cuadros seguidos. Las posturas sostenidas, el ocho y el
plan de caminata se arman con solo verse de cuerpo entero (no tienen un reposo desde el cual partir).

**Tobillo del lado lejano:** de perfil la otra pierna lo tapa a medias (visibilidad 0,3 a 0,45 en `squat2.mp4` y `push1.mp4`, bajo el mínimo
general de 0,5). Los perfiles que comparan los dos tobillos lo aceptan desde 0,2 (`VISIBILIDAD_TOBILLO_LEJANO`) si el otro se ve bien; con el
mínimo general, sobre `squat2.mp4` solo se podían medir 14 de 395 cuadros.

**Por qué esos números (cada uno es una suposición a comprobar):**

- **`ankle_pump`** (Movimientos del tobillo): El pie en neutro forma ~90° con la pierna; apuntarlo hacia abajo lo lleva sobre 120°. Se sigue el pie que más se mueve (el manual pide un pie a la vez). Con el modelo «lite» el punto del pie es el más ruidoso del cuerpo.
- **`knee_flexion`** (Fortalecimiento del posterior de la rodilla): De pie la rodilla está cerca de 180°; llevar el talón hacia el glúteo la baja bajo 100°. Se sigue la rodilla más flexionada (un lado a la vez), igual que la extensión de rodilla sigue la más extendida.
- **`heel_raise`** (Elevaciones de talón): Con el pie plano la inclinación talón→punta es ~0°; al alzarse sobre las puntas supera 20°. Es un ángulo pequeño y sensible al ruido de los puntos del talón y la punta: el que más depende de la calibración.
- **`toe_raise`** (Levantar las puntillas de los pies): Contraparte de las elevaciones de talón: la punta sube y la inclinación se vuelve negativa. El recorrido es corto (el pie es pequeño en el cuadro); el umbral es el más incierto de la tabla.
- **`knee_bend`** (Flexión de rodillas): El manual pide agacharse «a medio camino», hasta que los talones empiezan a levantarse: una flexión corta de rodilla, no una sentadilla. Por eso el umbral de llegada es mucho más alto que el de la flexión de rodilla de pie.
- **`hip_abduction`** (Fortalecimiento de la cadera): De pie con la pierna recta la separación de la vertical es ~0°; llevarla hacia el lado de forma controlada la lleva a 20° o más. Se sigue la pierna que más se aleja; se mide de frente, no de perfil.
- **`head_turn`** (Movimientos de cabeza): Mirando al frente la nariz queda sobre el centro de los hombros; al girar la cabeza se desplaza unos centímetros (estimado: más del 14 % del ancho de hombros). No distingue izquierda de derecha: cada giro cuenta una repetición. Si la persona mueve los hombros junto con la cabeza, el valor no sube.
- **`neck_retraction`** (Movimientos del cuello): De perfil la oreja queda algo por delante del hombro; al llevar la barbilla hacia atrás retrocede 2 a 4 cm. Es un recorrido del orden del ruido del modelo «lite»: el perfil más dudoso de la tabla, puede necesitar otro enfoque.
- **`back_extension`** (Extensión de la espalda): De pie el tronco está vertical (~0°); al arquear la espalda con las manos en la cintura los hombros se van unos 10° o más hacia atrás. El signo sale de hacia dónde mira la persona (nariz delante de la oreja).
- **`trunk_rotation`** (Movimientos del tronco): De frente el ancho de hombros es ~75 % del largo del tronco; al girar 45° se ve ~0,7 veces más angosto. Depende de la contextura de cada persona: es probable que haya que medir el reposo de cada una. No distingue izquierda de derecha.
- **`tandem_stand`** (Pararse de talón a puntas de los pies): De perfil, con los pies juntos los tobillos se superponen (~0 %); con un pie justo delante del otro quedan separados cerca de un largo de pie (~25 % de la pierna). Se cuentan los segundos en esa postura. No comprueba que el talón toque la punta, ni distingue esta postura de un paso corto detenido.
- **`one_leg_stand`** (Pararse sobre una pierna): Con los dos pies en el suelo los tobillos están a la misma altura; al levantar un pie unos 10 cm o más la diferencia supera el 12 % del largo de la pierna. Se cuentan los segundos con el pie arriba, sin distinguir cuál. Solo de frente: de perfil la perspectiva ya separa los tobillos 5 a 15 % (medido en squat2.mp4) y contaría segundos que no son.
- **`side_walk`** (Caminar hacia los lados): De frente, de pie los tobillos están a ~25 % del largo de la pierna; un paso hacia el lado los separa a más del 45 % y al juntar el otro pie vuelven. Cada abrir y juntar es un paso. Hay que caminar a lo ancho del cuadro.
- **`walk_backward`** (Caminar hacia atrás): De perfil, en cada paso el pie que va delante se alterna y la separación de los tobillos cambia de signo. Cuenta pasos; **no comprueba que sean hacia atrás** (el motor no sabe hacia dónde avanza la persona).
- **`tandem_walk`** (Caminar de talón a puntas de los pies): Igual que caminar, con pasos de un largo de pie (~25 % de la pierna): el umbral es más bajo. No comprueba que el talón toque la punta del otro pie.
- **`tandem_walk_backward`** (Caminar hacia atrás de talón a puntas de los pies): Mismos números que los pasos de talón a punta hacia adelante: el motor cuenta pasos sin saber el sentido.
- **`heel_walk`** (Caminar con el talón): Pasos más cortos que al caminar normal. Cuenta pasos; **no comprueba que la punta vaya levantada** (la inclinación de un pie en movimiento es demasiado ruidosa con el modelo «lite»).
- **`toe_walk`** (Caminar de puntas de los pies): Pasos más cortos que al caminar normal. Cuenta pasos; **no comprueba que el talón vaya levantado**.
- **`figure_eight`** (Caminar y dar la vuelta): Vista de lado, quien recorre un ocho mira hacia un lado del cuadro y luego hacia el otro: dos cambios de orientación son una vuelta completa. Exige que todo el recorrido quepa en el cuadro; si la persona sale, la vuelta en curso se pierde.
- **`stair_step`** (Caminar en escalones): Al subir un escalón la rodilla que sube se dobla bajo 125° y vuelve a estirarse: cada doblar y estirar es un paso. El pasamanos o la baranda pueden tapar las piernas; ejercicio avanzado que el manual pide hacer con apoyo.
- **`walking_plan`** (Plan de caminata): Suma el tiempo en que se siguen detectando pasos (el último hace menos de 3 s) y lo informa en minutos. Solo sirve si la persona camina a la vista de la cámara (de un lado a otro, o marchando en el lugar); la caminata al aire libre del manual queda fuera de su alcance.

### 1.2 Con procesador propio (anteriores a la tabla)

| Clave | Ejercicio | Postura inicial / reposo | Llegada | Recorrido mín. | Calibrado |
|---|---|---|---|---|---|
| `sit_to_stand` | Sentarse y pararse | cadera ≤ 100° | cadera ≥ 160° | 50° | **no** |
| `knee_extension` | Fortalecimiento del frente de la rodilla | rodilla ≤ 110° | rodilla ≥ 160° | 40° | **no** |

Parámetros comunes a todos los ejercicios con conteo (`app/functions.py`): postura inicial estable durante 8 cuadros seguidos,
visibilidad mínima de cada punto 0.5, gracia de 15 cuadros al perder a la persona y velocidad angular máxima de
300 °/s para marcar un movimiento brusco.

### 1.3 Ejercicios sin medición por cámara

Ninguno desde el 12/11/2026. Si al calibrar un perfil resulta que no sirve (los candidatos más probables: `neck_retraction`, `trunk_rotation`,
`figure_eight` y `walking_plan`), se quita su `tipo_evaluacion` del ejercicio desde **Administrador → Ejercicios → Editar** y vuelve a hacerse por
tiempo o declarado, sin tocar el código; conviene anotarlo aquí con el motivo.

## 2. Qué grabar

**Quiénes:** personas **sanas** del equipo y conocidos, mayores de edad, con consentimiento escrito (los videos pueden ser datos personales; Ley 19.628; no se
suben al repositorio sin ese consentimiento). Calibrar con personas sanas ajusta el conteo; **no** valida el sistema para adultos mayores, que se mueven más
despacio, con menos recorrido y con apoyo: eso lo cubren las pruebas de la historia HU-34 y la revisión del kinesiólogo.

**Cuántas:** al menos **3 personas por ejercicio**, de distinta estatura, cada una a ritmo normal y a ritmo lento. Más, por ejercicio, **una
grabación mal hecha a propósito** (recorrido corto, brusco, pasos muy cortos, pie apenas levantado), para ver que se marca o no se cuenta.

**Cómo:**
- Un solo cuerpo en el cuadro, de **cuerpo entero, de la cabeza a los pies** (varios perfiles nuevos usan la nariz, las orejas y los dos tobillos),
  cámara fija a la altura de la cintura, en horizontal.
- La **vista** de la tabla: «perfil» = la cámara ve a la persona de lado; «frente» = de frente. Es parte del parámetro: otro encuadre da otros valores.
- En las **caminatas** la persona camina **a lo ancho del cuadro** (de perfil; de frente en los pasos hacia el lado), sin salir de él: con la cámara a
  unos 4 m caben 5 o 6 pasos; al llegar al borde se detiene, gira y vuelve. Si sale del cuadro hay que volver a pararse quieto para seguir contando.
- 30 cuadros por segundo, luz pareja, ropa que deje ver las articulaciones (nada largo que tape las rodillas ni los pies), sin otra persona detrás.
- Cada video empieza con la persona **2 segundos quieta en la postura de partida** (así se arma la sesión) y contiene **un solo ejercicio**.
- Una segunda persona anota **cuánto hizo** en la unidad del ejercicio: es la verdad con la que se compara la cuenta del motor.

**Lista para pedir los videos (uno o más por fila y por persona):**

| Ejercicio | Clave (`--tipo`) | Vista | Qué grabar en cada video | Qué anotar (`--esperadas`) |
|---|---|---|---|---|
| Sentarse y pararse | `sit_to_stand` | perfil | 10 repeticiones | repeticiones |
| Fortalecimiento del frente de la rodilla | `knee_extension` | perfil | 10 repeticiones | repeticiones |
| Movimientos del tobillo | `ankle_pump` | perfil | 10 repeticiones | repeticiones |
| Fortalecimiento del posterior de la rodilla | `knee_flexion` | perfil | 10 repeticiones | repeticiones |
| Elevaciones de talón | `heel_raise` | perfil | 10 repeticiones | repeticiones |
| Levantar las puntillas de los pies | `toe_raise` | perfil | 10 repeticiones | repeticiones |
| Flexión de rodillas | `knee_bend` | perfil | 10 repeticiones | repeticiones |
| Fortalecimiento de la cadera | `hip_abduction` | frente | 10 repeticiones | repeticiones |
| Movimientos de cabeza | `head_turn` | frente | 10 repeticiones | repeticiones |
| Movimientos del cuello | `neck_retraction` | perfil | 10 repeticiones | repeticiones |
| Extensión de la espalda | `back_extension` | perfil | 10 repeticiones | repeticiones |
| Movimientos del tronco | `trunk_rotation` | frente | 10 repeticiones | repeticiones |
| Pararse de talón a puntas de los pies | `tandem_stand` | perfil | 3 intentos de 10 segundos, bajando el pie o juntando los pies entre uno y otro | segundos |
| Pararse sobre una pierna | `one_leg_stand` | frente | 3 intentos de 10 segundos, bajando el pie o juntando los pies entre uno y otro | segundos |
| Caminar hacia los lados | `side_walk` | frente | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Caminar hacia atrás | `walk_backward` | perfil | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Caminar de talón a puntas de los pies | `tandem_walk` | perfil | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Caminar hacia atrás de talón a puntas de los pies | `tandem_walk_backward` | perfil | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Caminar con el talón | `heel_walk` | perfil | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Caminar de puntas de los pies | `toe_walk` | perfil | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Caminar y dar la vuelta | `figure_eight` | perfil | 2 vueltas completas al ocho | vueltas |
| Caminar en escalones | `stair_step` | perfil | 10 pasos, partiendo de pie con los pies juntos | pasos |
| Plan de caminata | `walking_plan` | perfil | 3 minutos caminando de un lado a otro del cuadro | minutos |

Nombre sugerido de archivo: `<clave>_<persona>_<ritmo>.mp4` (por ejemplo `one_leg_stand_p1_normal.mp4`), y una planilla con lo anotado.

## 3. Cómo correr la calibración

```bash
# un video (o varios): el motor lo reproduce igual que la app y se compara con las repeticiones anotadas a mano
venv/bin/python scripts/calibrar_ejercicio.py videos/persona1_knee_bend.mp4 --tipo knee_bend --esperadas 10

# varios videos del mismo ejercicio: junta todos los cuadros para sugerir umbrales
venv/bin/python scripts/calibrar_ejercicio.py videos/p1.mp4 videos/p2.mp4 videos/p3.mp4 --tipo knee_bend --esperadas 10 10 10 --csv salida.csv

# los que no cuentan repeticiones: lo anotado va en la unidad del ejercicio (aquí, segundos con el pie arriba; 10 pasos)
venv/bin/python scripts/calibrar_ejercicio.py videos/one_leg_stand_p1_normal.mp4 --tipo one_leg_stand --esperadas 30
venv/bin/python scripts/calibrar_ejercicio.py videos/tandem_walk_p1_normal.mp4 --tipo tandem_walk --esperadas 10 --csv pasos.csv

# la tabla de parámetros vigente
venv/bin/python scripts/calibrar_ejercicio.py --tabla
```

Si la sesión **nunca se arma**, el script muestra igual el valor observado en todos los cuadros (y lo avisa): con eso se corrige a mano el
umbral de reposo del perfil y se vuelve a correr; en ese caso no sugiere umbrales.

Para cada video el script informa: lo contado contra lo anotado, cuándo se armó la sesión, el recorrido de cada repetición, la distribución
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
- La app no distingue qué lado trabaja la persona en los ejercicios de un lado a la vez (cuenta el lado que más se mueve, o los segundos sin saber de qué pie).
- **Las caminatas cuentan pasos, no la forma del paso.** El motor no comprueba que sean hacia atrás, sobre los talones, sobre las puntas ni que el talón toque la punta: `walk_backward`, `heel_walk`, `toe_walk`, `tandem_walk` y `tandem_walk_backward` solo difieren en sus umbrales. Verificar la forma sigue siendo del kinesiólogo.
- **Las caminatas exigen caminar dentro del cuadro** de una cámara fija. Una persona en un espacio chico da pocos pasos antes de girar, y de perfil el tobillo del lado lejano se tapa a ratos: es esperable que se pierdan pasos hasta calibrar (y quizá después).
- **`walking_plan` no mide la caminata de 30 minutos al aire libre del manual**: mide minutos caminando frente a la cámara. Si el cliente quiere el plan de caminata tal como lo describe Otago, ese ejercicio debe volver a declararse.
- **`neck_retraction`** mide un recorrido de 2 a 4 cm, del orden del ruido del modelo; **`trunk_rotation`** depende de la contextura de cada persona; **`figure_eight`** pierde la vuelta si la persona sale del cuadro o queda de espaldas un rato. Son los primeros candidatos a quedar fuera si la calibración no los sostiene.
- En la pantalla de la persona mayor, si la cámara no reconoce el movimiento la cuenta no avanza: el ejercicio no termina solo. Mientras un perfil esté sin calibrar conviene usarlo en sesión supervisada (el kinesiólogo puede saltar el ejercicio).
- Si la cámara no está disponible, estos ejercicios se hacen como «declarados» (la persona pulsa «Terminé»), incluidos los de segundos y minutos, que antes tenían cuenta regresiva.
