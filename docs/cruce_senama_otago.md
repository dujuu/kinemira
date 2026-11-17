# Cruce entre el protocolo del cliente (SENAMA 2016) y la biblioteca de Otago

**Estado: PROPUESTA, sin validar.** Qué ejercicio de un programa «equivale» a uno de otro es un juicio clínico. Lo hizo el equipo de desarrollo
leyendo los textos; **no lo ha revisado ningún kinesiólogo**. La biblioteca de ejercicios del sistema **no se modificó**: este documento es
la lista de lo que habría que decidir con el kinesiólogo del cliente antes de tocarla.

## 1. De dónde sale cada lado

| | Documento | Qué aporta |
|---|---|---|
| Cliente | *Estándares de Calidad para Establecimientos de Larga Estadía para Adultos Mayores. Protocolos SENAMA 2016* (SENAMA; ISBN 978-956-8846-10-7), protocolo 15 «Actividad Física y Gerontopsicomotricidad», págs. 207-221 | El documento que el cliente tenía en la reunión (se comparó su primera página con la fotografiada: título, campos de cabecera, los 15 objetivos y el párrafo inicial coinciden palabra por palabra). Su **Anexo N° 1** trae **12** ejercicios de fuerza con instrucciones paso a paso y un anexo de equilibrio. |
| Sistema | Programa de Ejercicios de Otago, en la base (`catalogo_otago`, 23 ejercicios) | Lo que hoy puede prescribir, medir con cámara y registrar. |

> **Corrección.** En un resumen anterior se habló de «13 ejercicios» del Anexo 1. Son **12** entradas (11 músculos, y el tríceps aparece dos veces: el ejercicio y su
> alternativa). El error fue de conteo, no del documento.

## 2. Los 12 ejercicios de fuerza del Anexo 1 frente al catálogo

«Coincide» = trabaja el mismo grupo muscular con un movimiento equivalente. «Parecido» = comparten movimiento pero cambia el punto de partida o el apoyo.
«No existe» = el catálogo no tiene un ejercicio para eso. Las filas con `*` son las que el protocolo recomienda también para quien está en silla de ruedas.

| # | Anexo 1 (posición) | Catálogo de Otago | Cruce |
|---|---|---|---|
| 1 | Abductores de hombro / deltoides (sentado, brazos a los lados hasta la altura de los hombros) `*` | — | **No existe** (Otago no tiene ejercicios de brazos) |
| 2 | Flexo-extensores de tronco (de semirreclinado, sentarse y ponerse de pie con almohadas en el respaldo) | Sentarse y pararse | **Parecido** (el protocolo parte semirreclinado) |
| 3 | Flexores de codo / bíceps (con pesas, sentado o de pie) `*` | — | **No existe** |
| 4 | Flexores plantares / gastrocnemio (de pie, en punta de pies) | Elevaciones de talón | **Coincide** |
| 5 | Extensores de codo / tríceps (sentado, brazo sobre la cabeza) `*` | — | **No existe** |
| 6 | Extensores de codo, alternativa (levantar el cuerpo con los brazos de la silla) | — | **No existe** |
| 7 | Flexores de rodilla / isquiotibiales (de pie, flexionar la rodilla) | Fortalecimiento del posterior de la rodilla | **Coincide** |
| 8 | Flexores de cadera / psoas (de pie, rodilla al pecho; en silla de ruedas, triple flexión) | — | **No existe** |
| 9 | Flexores de hombro / pectorales (sentado, brazos al frente) `*` | — | **No existe** |
| 10 | Extensores de rodilla / cuádriceps (sentado, estirar la pierna) `*` | Fortalecimiento del frente de la rodilla | **Coincide** |
| 11 | Extensión de cadera / glúteos (de pie, pierna hacia atrás) | — | **No existe** (la cadera del catálogo es la lateral) |
| 12 | Abductores de cadera / glúteo medio (de pie, pierna hacia el lado) | Fortalecimiento de la cadera | **Coincide** |

**Resumen:** 4 coinciden, 1 es parecido y 7 no existen. Los 7 que faltan son cinco de **brazos y hombros** (1, 3, 5, 6, 9) y dos de **cadera** (8, 11).
De los 5 ejercicios que el protocolo marca para silla de ruedas, **solo uno** (extensores de rodilla) existe en el catálogo: hoy una persona en silla de
ruedas tiene muy poco que hacer con la biblioteca de Otago, y el protocolo del cliente pone el acento justamente en que «la silla de ruedas no es un impedimento».

## 3. Equilibrio (último anexo del protocolo)

| Protocolo | Catálogo | Cruce |
|---|---|---|
| El equilibrio estático se trabaja con los mismos ejercicios de piernas, quitando el apoyo de a poco (dos manos, una mano, un dedo, sin apoyo; sin apoyo y con ojos cerrados, en pareja) | Las cápsulas ya tienen un campo de **apoyo** y un **nivel** A-D por ejercicio | **Parecido**: la idea es la misma; faltaría confirmar que las opciones de apoyo del sistema equivalen a esos escalones |
| Marcha con talón-con-dedo en una línea | Caminar de talón a puntas de los pies | **Coincide** |
| Caminar en zigzag | — | **No existe** |
| Caminar sobre una superficie blanda | — | **No existe** (además es un riesgo de caída que habría que valorar) |
| Caminar y sobrepasar obstáculos | — (hay «Caminar en escalones», que no es lo mismo) | **No existe** |

## 4. Dosis: lo que dice el protocolo y lo que hace hoy el sistema

| | Protocolo | Sistema hoy |
|---|---|---|
| Fuerza | Modelo **1×2×3**: 1 minuto de ejercicio, 2 de descanso, 3 veces; **8 a 15** repeticiones por ciclo; ritmo 3 s subir, 1 s pausa, 3 s bajar; 2 veces por semana, sin repetir el mismo grupo muscular en días seguidos | Cada ítem de cápsula tiene series, cantidad y descanso (`descanso_seg`): **se puede escribir** 3 series de 8 a 15 con 120 s de descanso. No hay una plantilla que lo haga solo, ni se mide el ritmo 3-1-3. |
| Progresión | Si no llega a 8, bajar el peso; si llega a 15, subirlo | **Hecho** como sugerencia al kinesiólogo (`services/progresion.py`, solo ejercicios de `fortalecimiento` medidos con cámara). |
| Resistencia | 50-69 % de la frecuencia cardíaca máxima (Tanaka: 208 − 0,7 × edad) | **No existe**: el sistema no mide el pulso. |
| Elongación | 20-30 s, 3-5 veces por sesión, siempre después de calentar | Los ejercicios de flexibilidad existen, sin esa pauta. |
| Equilibrio y coordinación | Todos los días | La frecuencia es por cápsula (veces por semana), no por tipo de ejercicio. |

## 5. Precauciones del protocolo y su estado en el sistema

| Precaución del protocolo | Estado |
|---|---|
| No contener la respiración (exhalar al esfuerzo) | Sin aviso. Podría ser una frase de la guía por voz (**pendiente de validar**). |
| Prótesis de cadera: etapa tardía de rehabilitación, sin cruzar las piernas ni inclinarse más de 90° | No hay una limitación de «prótesis de cadera» en el catálogo: se podría agregar y definir sus ejercicios incompatibles (mecanismo HU-11, que ya advierte sin bloquear). |
| El dolor articular no es normal; ante fatiga, mareo o visión borrosa, sentar y controlar el pulso | Sin aviso. La persona puede detener, pero el sistema no le pregunta cómo se siente. |
| Evitar movimientos balísticos, circunducción de cuello, saltos, cambios bruscos de posición | El motor ya detecta movimientos bruscos; lo demás no está en la biblioteca. |
| Hidratación (500 cc), calzado, piso e iluminación, no hacer actividad sin haber comido | Fuera del alcance del sistema. |

## 6. Qué habría que decidir con el kinesiólogo del cliente

1. ¿Los cruces de la sección 2 son correctos? En especial «Parecido» (fila 2) y los 4 «Coincide».
2. ¿Se agregan a la biblioteca los ejercicios de brazos, hombros y cadera que faltan? Cada uno necesita instrucciones en lenguaje simple, **un perfil de movimiento
   validado con video real** (el motor de visión está congelado: un ejercicio nuevo se mide con un perfil, no tocando el motor) y su lista de limitaciones incompatibles.
   Sin cámara se podrían ofrecer como «declarados» (la persona dice que los hizo), que es honesto pero no mide nada.
3. ¿Se quiere una **plantilla de cápsula «1×2×3»** que cargue 3 series, 8-15 repeticiones y 120 s de descanso?
4. ¿Las opciones de apoyo del sistema equivalen a los escalones de apoyo del protocolo de equilibrio?
5. ¿Qué precauciones del protocolo se quieren como aviso (prótesis de cadera, no contener la respiración, preguntar cómo se siente)?
6. Para quien no ve: ¿qué ejercicios se consideran seguros sin acompañante? (hoy el sistema solo advierte para equilibrio y caminata; ver `services/perfil_sensorial.py`).

## 7. Qué NO se hizo

- No se modificó ningún ejercicio, cápsula ni dato de la biblioteca.
- No se buscaron videos ni imágenes secuenciales de los ejercicios (primero hay que decidir cuáles interesan, punto 2).
- La fotografía de los ejercicios que el cliente mostró en la reunión **no estaba** en la carpeta `proyecto 4/reunion con cliente/` (solo las dos del documento de referencia):
  se asumió que eran los del Anexo 1, sin confirmarlo.
