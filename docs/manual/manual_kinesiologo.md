# Kinemira — Manual del kinesiólogo

*Hogar de Cristo · Programa Más Adultos Mayores Autovalientes*

Kinemira le permite armar **cápsulas** de ejercicios (basadas en el Programa de Ejercicios de Otago), asignarlas a sus pacientes y
ver cómo evolucionan. La persona mayor hace sus ejercicios sola en su casa, con la cámara de su computador o tablet, y usted ve sus
resultados.

> Lo que usted ve es privado: **solo usted ve a sus pacientes y sus cápsulas**. Otro kinesiólogo no puede abrirlos.

Este manual sigue el orden en que se usa el sistema. Para el administrador de cuentas, vea el [anexo](#anexo-administrador).

---

## 1. Entrar y salir

![Pantalla de ingreso](img/k01_ingreso.png)

1. Escriba su **usuario** y su **contraseña** y pulse **«Iniciar sesión»**.
2. Si es su primer ingreso o el administrador le restableció la contraseña, el sistema le pedirá **cambiarla**.
3. Para salir, abra el menú con su nombre (arriba a la derecha) y elija **«Cerrar sesión»**.

El sistema cierra su sesión solo después de unas horas. Tras varios intentos fallidos se bloquea el ingreso por un rato.

![Inicio del kinesiólogo](img/k02_inicio.png)

El menú superior tiene: **Inicio**, **Pacientes**, **Cápsulas** y **Tiempo real**.

## 2. Su perfil y su contraseña

![Mi perfil](img/k11_perfil.png)

Desde **«Mi perfil»** (menú de su nombre) puede cambiar su nombre y su contraseña. La contraseña nueva debe cumplir la política de largo y
composición que muestra la pantalla.

## 3. Pacientes

![Lista de pacientes](img/k03_pacientes.png)

La lista muestra a sus pacientes con su edad y una marca de **adherencia**:

| Marca | Qué significa |
|---|---|
| **Al día** | Entrenó hace menos días que el umbral de aviso. |
| **Sin actividad hace N días** (rojo, con ícono de advertencia) | Lleva N días sin guardar ningún ejercicio: conviene contactarlo. |
| **Aún no ha entrenado** | Tiene un plan vigente pero todavía no hace ningún ejercicio. |
| **El plan aún no empieza** | Su cápsula parte en una fecha futura. |
| **Sin cápsula vigente** | No hay nada que medir. |

> **El umbral de aviso** (cuántos días sin actividad se consideran abandono) **lo define el cliente**. Hoy parte en 7 días y se cambia
> con la variable `ADHERENCIA_DIAS_SIN_ACTIVIDAD`. **[PENDIENTE: que el Hogar de Cristo lo confirme.]**

Use el cuadro **«Buscar por nombre»** para encontrar a un paciente.

### Registrar un paciente nuevo

![Formulario de paciente nuevo](img/k04_paciente_nuevo.png)

Pulse **«Nuevo paciente»** y complete: nombre completo, fecha de nacimiento, género, **limitación física**, peso y estatura. Los campos con
asterisco (*) son obligatorios.

Al final del formulario está la casilla **«Autoriza que se grabe video de sus ejercicios (se borra a los 14 días)»**. Márquela **solo si la
persona lo aceptó**; viene apagada. Se explica en la sección «Video de los ejercicios» (más abajo).

### La ficha del paciente

![Ficha del paciente](img/k05_ficha.png)

La ficha tiene seis pestañas: **Datos**, **Sesiones**, **Rutinas**, **Programa**, **Evolución** e **Historial**. Desde aquí también puede
**«Editar datos»** o **«Eliminar paciente»** (dar de baja conserva su historial).

## 4. Cápsulas: armar el plan de ejercicios

Una **cápsula** es una secuencia ordenada de ejercicios con su dosis. Son **privadas**: solo las ve quien las creó.

![Lista de cápsulas](img/k09_capsulas.png)

En **Cápsulas** puede ver las suyas, **Duplicar** una existente (para no partir de cero), **Editar** o **Eliminar**.

### Crear una cápsula

![Nueva cápsula](img/k10_capsula_nueva.png)

1. Pulse **«Nueva cápsula»**.
2. En **Datos de la cápsula** escriba el **nombre**, elija el **objetivo** y, si quiere, agregue **notas**.
3. En **Secuencia de ejercicios**, elija un ejercicio de la biblioteca en **«Agregar un ejercicio de la biblioteca»**, escoja el **nivel
   inicial** y pulse **«Agregar»**.
   - El **nivel (A a D)** propone la dosis de la Tabla 4 del Programa de Ejercicios de Otago; usted puede ajustarla después.
   - Para cada ejercicio defina **series**, **cantidad**, **descanso** y, cuando corresponde, **nivel de apoyo** y **peso de la tobillera**.
4. Con los botones **Subir** y **Bajar** cambia el orden; **Quitar** saca un ejercicio.
5. El recuadro **Duración estimada** se calcula con las series, la cantidad y los descansos (no incluye el paso de un ejercicio a otro).
6. Pulse **«Guardar cápsula»**. Nada se guarda hasta ese momento.

Si agrega un ejercicio que la biblioteca marca como **no apto para la limitación del paciente**, el sistema le **avisa**, pero no se lo impide:
la decisión clínica es suya. **[PENDIENTE: el Hogar de Cristo debe entregar qué ejercicios no son aptos para cada limitación; mientras tanto no hay avisos.]**

## 5. Asignar una cápsula y dar acceso a la persona mayor

![Pestaña Programa](img/k06_programa.png)

En la pestaña **Programa** del paciente:

### Asignar la cápsula
En **«Asignar una cápsula»** elija la **cápsula**, la fecha de **inicio**, la de **término** y las **veces por semana** (Otago propone 3, con
un día de descanso entre sesiones) y pulse **«Asignar cápsula»**. Un paciente no puede tener dos cápsulas con fechas que se superponen.

Con la cápsula vigente puede:
- **«Terminar hoy»**: la cápsula deja de regir hoy y queda en el historial.
- **«Sesión supervisada»**: hace la sesión **junto con el paciente** en su pantalla (ver punto 6).

### Dar acceso a la persona mayor
En **«Acceso de la persona mayor»** pulse **«Generar un código nuevo»**.
- El **código se muestra una sola vez**: anótelo o entréguele el **enlace** (con el enlace entra sin escribir nada).
- Un código nuevo **deja sin efecto el anterior**. Con **«Dejar sin efecto»** la persona ya no puede entrar.
- Caduca a los 180 días. El sistema solo guarda una huella del código, no el código.

### Guía por voz
En **«Guía por voz»** puede activar o desactivar la voz de la pantalla del paciente (dice el número de cada repetición, corrige la postura
y felicita; todo aparece también escrito).

## 6. Sesión supervisada

Con **«Sesión supervisada»** usted conduce la cápsula con el paciente al lado. Las series quedan registradas como *supervisadas*.
Dispone de **«Empezar la cápsula»**, **«Saltar este ejercicio»**, **«Más tiempo de descanso»** y **«Detener la sesión»**, y de un panel con
el detalle de lo que detecta la cámara (ángulo principal, alertas, corrección que ve la persona).

## 7. Seguimiento: evolución, adherencia y observaciones

![Pestaña Evolución](img/k07_evolucion.png)

La pestaña **Evolución** reúne:

- **Plan actual** y el botón **«Ajustar el plan»**: la cápsula vigente se **copia**, la anterior termina hoy y queda en el historial con lo
  que el paciente hizo, y la copia rige **desde mañana**. Usted edita la copia. **Nada se borra.**
- **Adherencia al plan**: por semana (lunes a domingo) las sesiones **esperadas** (según las veces por semana) contra las **hechas**.
  Una sesión es un día en que el paciente guardó al menos un ejercicio. La semana en curso se muestra pero no cuenta en el porcentaje.
  Si el paciente lleva más días sin actividad que el umbral, aparece un aviso rojo **«Sin actividad reciente»**.
- **Evolución por ejercicio**: un gráfico y una tabla por ejercicio. **Con menos de tres sesiones solo se muestran los datos, sin
  tendencia** (tres datos no dicen nada); desde tres sesiones se dice si **mejoró**, **bajó** o **se mantiene**. «Sin alertas» es la
  proporción de repeticiones sin repetición incompleta, movimiento brusco, asimetría ni error de forma que detectó la cámara. Solo se compara
  el mismo ejercicio medido de la misma forma. Los ejercicios sin medición («Terminé») no tienen número: se cuenta en cuántos días se hicieron.
- **Observaciones**: anote lo que observa en cada control. Cada una **queda fechada y no se puede modificar ni borrar**.

La pestaña **Historial** lista las evaluaciones con cámara, de la más reciente a la más antigua.

![Pestaña Historial](img/k08_historial.png)

### Video de los ejercicios

Si el paciente **autorizó el video**, la cámara también guarda un video de cada ejercicio que hace con cámara (en casa o en la consulta). El
video **no tiene sonido** y la persona ve un aviso de texto, «Se está grabando este ejercicio».

- **Autorizar.** En **Editar datos** (o al registrar al paciente), marque **«Autoriza que se grabe video de sus ejercicios (se borra a los
  14 días)»**. La ficha, en **Datos**, dice si el video está autorizado y desde cuándo. Sin la casilla no se graba nada.
- **Retirar la autorización.** Desmárquela. Desde ese momento no se graba más, pero **los videos ya grabados no se borran**: siguen disponibles
  hasta que se cumplen los 14 días.
- **Ver.** En la pestaña **Historial**, las series que tienen video traen **«Ver video»** y «se elimina el dd/mm». Se abre una página con el
  reproductor, el ejercicio, el paciente, la fecha y la duración. Una serie sin video, o cuyo video ya se eliminó, no muestra nada.
- **Descargar.** El botón **«Descargar el video»** baja el archivo con un nombre que solo lleva números y la fecha, nunca el nombre del
  paciente. Si lo necesita para su trabajo, descárguelo antes de que se cumpla el plazo: **después ya no se puede recuperar**.
- **Quién lo ve.** Solo usted, como kinesiólogo del paciente. **Ni otro kinesiólogo ni el administrador ni el propio paciente** pueden abrirlo.
  Cada vez que ve, reproduce o descarga un video queda anotado en la auditoría con su nombre y el del paciente. Un video descargado es un dato
  de salud: trátelo como parte de la ficha clínica.
- **Plazo.** El video se elimina solo a los 14 días de grabado. Pasado el plazo la página responde que el video ya no está disponible,
  aunque el archivo todavía no se haya borrado del sistema.

## 8. Descargar el reporte de progreso

En la pestaña **Evolución**, pulse **«Descargar reporte (PDF)»**. El archivo reúne:
la identificación del paciente, el profesional a cargo, la fecha y hora de generación, el plan, la adherencia, la evolución por ejercicio, el
historial de sesiones por día y las observaciones.

- **Solo usted**, como profesional a cargo, puede descargarlo: ni otro kinesiólogo ni el administrador ni el paciente.
- **Cada página** dice a quién pertenece, que es **confidencial** y cuándo se generó. Contiene datos de salud: **trátelo como parte de la ficha
  clínica** y no lo comparta fuera del equipo clínico.
- Cada descarga queda registrada en la auditoría.
- El nombre del archivo no incluye el nombre del paciente.

## 9. Tiempo real

La opción **«Tiempo real»** del menú abre la evaluación de un ejercicio con la cámara, con retroalimentación inmediata, para probar el
motor de visión o corregir a un paciente en la consulta.

- **Solo probar.** Con **«Paciente (opcional)»** en **«Ninguno (solo probar la cámara)»**, que es como abre la pantalla, la evaluación no se
  asocia a nadie y **no se guarda nada**.
- **Evaluar a un paciente en la consulta.** Elija al paciente en **«Paciente (opcional)»** (aparecen solo sus pacientes activos, por orden
  alfabético). La pantalla avisa **«Se guardará en la ficha de …»**. Elija el movimiento, pulse **«Iniciar»** y, al **«Detener»**, el
  resultado queda en el **Historial** de ese paciente como **«Presencial»**, igual que una evaluación hecha desde su rutina. Si el paciente
  autorizó el video, también se graba (la pantalla muestra «Se está grabando este ejercicio»).
- **El movimiento tiene que estar en la biblioteca.** El sistema usa el ejercicio de la biblioteca que tiene asociado ese movimiento. Al elegir
  un paciente, los movimientos que no tienen ejercicio aparecen marcados **«(sin ejercicio en la biblioteca)»** y no se pueden elegir; si el que
  estaba seleccionado no sirve, la pantalla pasa al primero que sí. Si de todos modos el servidor no encuentra el ejercicio, dice **«Ese movimiento
  aún no está en la biblioteca de ejercicios. Pide a un administrador que lo asocie en Ejercicios.»** y no arranca. «Solo articulaciones
  (depuración)» no se puede guardar a un paciente. Sin paciente (solo probar) se ofrecen todos los movimientos, como siempre.
- **No cuenta para el plan del día.** Una sesión presencial no es una serie de la cápsula de hoy: no marca ejercicios como hechos en el plan
  de la persona mayor. Sí aparece en su historial y en su actividad (días «presencial» del panel).
- **Si se corta la conexión.** Lo hecho hasta ese momento queda guardado una sola vez; al reconectar, la cuenta empieza de nuevo y, si hay más
  repeticiones, quedan como otra sesión del mismo paciente.
- Cada vez que se prepara una sesión para un paciente queda anotado en la auditoría (también los intentos rechazados).

## 10. Si algo no funciona

| Situación | Qué hacer |
|---|---|
| «No tienes permiso» (403) al abrir un paciente | Ese paciente no está a su cargo. |
| El paciente dice que su código no funciona | En su ficha, **Programa → Generar un código nuevo**. |
| La cámara del paciente no funciona | El ejercicio puede hacerse igual, **sin medición** (queda como declarado). |
| Olvidó su contraseña | Pida al administrador que la **restablezca**; le dará una temporal. |
| El reporte no se descarga | Reintente; si persiste, avise al equipo (queda registrado el error). |

---

## Anexo: administrador

![Inicio del administrador](img/a01_inicio.png)

El administrador **no ve las cápsulas ni los resultados clínicos de los pacientes**. Su menú: **Inicio**, **Usuarios**, **Ejercicios** y **Auditoría**.

### Usuarios
![Lista de usuarios](img/a02_usuarios.png)

**Usuarios → «Nuevo usuario»** (alta con rol asignable: Kinesiólogo o Administrador). El sistema muestra una **contraseña temporal una sola vez**; la
persona deberá cambiarla al entrar. Desde la lista puede **editar** el nombre y el rol, **desactivar** y **reactivar** cuentas (una cuenta desactivada
pierde su sesión abierta; nunca se borra, para conservar la trazabilidad) y **restablecer la contraseña** (botón «Restablecer contraseña»). No puede desactivarse ni degradar a quien es el único
administrador activo.

![Alta de usuario](img/a03_usuario_nuevo.png)

### Biblioteca de ejercicios
![Biblioteca de ejercicios](img/a04_ejercicios.png)

**Ejercicios** permite crear, editar y eliminar ejercicios (un ejercicio con resultados guardados no se puede eliminar). Cada ejercicio
tiene nombre, categoría, instrucciones, en qué se mide, cantidad habitual, grupo muscular, equipamiento, tipo de evaluación con cámara y un enlace al
video de referencia. Al editar un ejercicio, el administrador también define en **«No apto para…»** las limitaciones para las que no es apto (la lista la entrega el cliente).

### Auditoría
![Auditoría](img/a05_auditoria.png)

**Auditoría** muestra quién hizo qué, sobre qué paciente y cuándo (ingresos, aperturas de ficha, descargas de reportes, ver o descargar un video de
un ejercicio, autorizar o retirar el video de un paciente). No guarda contraseñas ni el contenido de los formularios. El administrador ve en
la auditoría **que** un kinesiólogo abrió un video, pero no puede ver el video.
