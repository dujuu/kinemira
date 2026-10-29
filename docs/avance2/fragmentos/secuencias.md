### 5.2.1 CU-01 · Autenticarse (personal clínico)

![Figura 2. Secuencia: ingreso del personal clínico.](diagramas/sec-01a-ingreso-clinico.png)

El kinesiólogo o el administrador inicia sesión con usuario y contraseña; se muestran los rechazos posibles antes de crear la sesión. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 12 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/auth.py · login()`.

{{alt:SEC-01a}}

### 5.2.2 CU-01 · Autenticarse (persona mayor)

![Figura 3. Secuencia: ingreso de la persona mayor con su código.](diagramas/sec-01b-ingreso-persona-mayor.png)

La persona mayor entra con el enlace o código que le dio su kinesiólogo, sin contraseña, y confirma con un solo botón. Participan: Persona mayor, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 11 mensajes, 3 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/ingreso.py · enlace(), formulario()`.

{{alt:SEC-01b}}

### 5.2.3 CU-03 · Gestionar pacientes

![Figura 4. Secuencia: registrar y dar de baja un paciente.](diagramas/sec-03-gestionar-pacientes.png)

El kinesiólogo crea la ficha con la limitación elegida de un catálogo; puede dar de baja al paciente conservando su historial. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 14 mensajes, 6 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/pacientes.py · nuevo(), eliminar()`.

{{alt:SEC-03}}

### 5.2.4 CU-04 · Gestionar ejercicios

![Figura 5. Secuencia: gestionar la biblioteca de ejercicios.](diagramas/sec-04-gestionar-ejercicios.png)

El administrador busca, crea y elimina ejercicios de la biblioteca; un ejercicio en uso no se puede eliminar. Participan: Administrador, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 14 mensajes, 10 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/ejercicios.py · listar(), eliminar()`.

{{alt:SEC-04}}

### 5.2.5 CU-05 · Componer cápsula

![Figura 6. Secuencia: componer una cápsula de entrenamiento.](diagramas/sec-05-componer-capsula.png)

El kinesiólogo arma la secuencia de ejercicios de una cápsula, define series, repeticiones y descanso, y la guarda. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 12 mensajes, 4 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/capsulas.py · _compositor(), duplicar()`.

{{alt:SEC-05}}

### 5.2.6 CU-06 · Asignar cápsula a paciente

![Figura 7. Secuencia: asignar una cápsula a un paciente.](diagramas/sec-06-asignar-capsula.png)

El kinesiólogo asigna una cápsula propia a un paciente con fechas y frecuencia; las fechas no pueden solaparse y se advierte, sin bloquear, si hay ejercicios no aptos. Participan: Kinesiólogo, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 10 mensajes, 3 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/programa.py · asignar()`.

{{alt:SEC-06}}

### 5.2.7 CU-07 · Ejecutar cápsula autoguiada

![Figura 8. Secuencia: ejecución autoguiada de una cápsula.](diagramas/sec-07-ejecutar-capsula.png)

La persona mayor recorre su cápsula de hoy: el servidor decide el ejercicio de cada serie con un token firmado, la evaluación por cámara se incluye y al final se muestra el resumen. Participan: Persona mayor, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 18 mensajes, 4 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/mi.py · inicio(), sesion(), token(), paso(), resumen()`.

{{alt:SEC-07}}

### 5.2.8 CU-08 · Evaluar ejercicio por cámara

![Figura 9. Secuencia: evaluación del ejercicio por cámara.](diagramas/sec-08-evaluar-por-camara.png)

El navegador envía los cuadros por el canal en tiempo real y el motor devuelve conteo, esqueleto y alertas; se muestran los casos en que la sesión se rechaza, se pausa o se descarta un cuadro. Participan: Persona mayor, Navegador, Canal Socket.IO, Motor de visión, Repositorio + BD. El diagrama tiene 17 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/socket_events.py · iniciar_sesion, frame, finalizar_sesion, disconnect`.

{{alt:SEC-08}}

### 5.2.9 CU-09 · Registrar sesión

![Figura 10. Secuencia: registrar el resultado de una sesión.](diagramas/sec-09-registrar-sesion.png)

Al terminar una serie, o si se corta la conexión, el servidor guarda el resultado una sola vez, lo audita y calcula la frase de logro; no guarda sesiones sin actividad. Participan: Navegador, Canal Socket.IO, Servicios, Repositorio + BD. El diagrama tiene 10 mensajes, 4 de ellos en rutas alternativas. Fuente en el código: `app/socket_events.py · _guardar_sesion(); app/services/registros.py`.

{{alt:SEC-09}}

### 5.2.10 CU-10 · Consultar evolución

![Figura 11. Secuencia: consultar la evolución de un paciente.](diagramas/sec-10-consultar-evolucion.png)

El kinesiólogo abre la pestaña Evolución de su paciente y ve el historial, la adherencia y el cambio respecto de las sesiones anteriores. Participan: Kinesiólogo, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 7 mensajes, 2 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/pacientes.py · ficha(); app/blueprints/_ficha.py · _evolucion_de()`.

{{alt:SEC-10}}

### 5.2.11 CU-11 · Exportar reporte de progreso

![Figura 12. Secuencia: exportar el reporte de progreso en PDF.](diagramas/sec-11-exportar-reporte.png)

Solo el kinesiólogo a cargo descarga el reporte; el archivo no se guarda en caché y la descarga queda en la auditoría. Participan: Kinesiólogo, Navegador, Rutas Flask, Servicios, Repositorio + BD. El diagrama tiene 9 mensajes, 3 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/seguimiento.py · reporte_pdf()`.

{{alt:SEC-11}}

### 5.2.12 CU-12 · Registrar observaciones y plan

![Figura 13. Secuencia: registrar una observación y ajustar el plan.](diagramas/sec-12-observaciones-y-plan.png)

El kinesiólogo guarda una observación fechada y, si corresponde, ajusta el plan: la cápsula vigente se copia y la anterior queda en el historial. Participan: Kinesiólogo, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 11 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/seguimiento.py · observar(), ajustar()`.

{{alt:SEC-12}}

### 5.2.13 CU-13 · Gestionar cuentas

![Figura 14. Secuencia: gestionar cuentas de usuario.](diagramas/sec-13-gestionar-cuentas.png)

El administrador crea una cuenta con su rol y una clave temporal que se muestra una sola vez, y puede desactivar cuentas con dos protecciones. Participan: Administrador, Navegador, Rutas Flask, Repositorio + BD. El diagrama tiene 12 mensajes, 7 de ellos en rutas alternativas. Fuente en el código: `app/blueprints/usuarios.py · nuevo(), desactivar()`.

{{alt:SEC-13}}
