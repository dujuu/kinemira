"""Guiones por diapositiva y por nivel de detalle (S = breve, M = medio, L = completo).

Se hablan a ~140 palabras por minuto. Todas las cifras salen del informe
«Informe de Avance 2 · Parte 2» (30/10/2026); nada se agrega que el informe no diga.
"""

N = {}

N["portada"] = {
    "S": "Buenos días. Somos Juan Meneses y Andrea Navia y presentamos la segunda parte del Informe de Avance 2 de Kinemira: "
         "cómo se diseñó e implementó el sistema. Les mostraremos las herramientas, lo que ya funciona, cómo interactúan los "
         "componentes, los datos y lo que falta.",
    "M": "Buenos días. Somos Juan Meneses y Andrea Navia, y presentamos la segunda parte del Informe de Avance 2 de Kinemira, "
         "el sistema que evalúa por cámara el ejercicio terapéutico de personas mayores, para el Hogar de Cristo. Esta parte "
         "cubre cómo se diseñó e implementó: las herramientas, el alcance del producto, los diagramas de interacción, el modelo "
         "de datos y el refinamiento por sprints.",
}

N["mirada"] = {
    "M": "Para ubicarnos: Kinemira tiene tres perfiles de usuario. El kinesiólogo arma cápsulas de ejercicios a partir de la "
         "biblioteca del Programa de Ejercicios de Otago, se las asigna a una persona mayor y revisa su evolución. La persona "
         "mayor hace sus ejercicios en casa: entra con un código personal, una guía por voz y por texto la acompaña, la cámara "
         "del navegador cuenta sus repeticiones y recibe refuerzo positivo. El administrador mantiene cuentas, biblioteca y "
         "auditoría. Todo esto se reparte en cinco subsistemas, que son los que después aparecen en los diagramas.",
}

N["herr"] = {
    "S": "Primero, con qué se construyó. Todo está escrito en Python 3.12. El servidor es Flask con Socket.IO, empaquetado en un "
         "contenedor Docker. La cámara la captura el navegador y manda los cuadros en tiempo real; el motor de visión, con "
         "MediaPipe y OpenCV, corre dentro del mismo proceso del servidor, así que no hay una segunda conexión de red entre la "
         "aplicación y el motor. Los datos viven en PostgreSQL 17 con Supabase local. Y todo está en GitHub, con integración "
         "continua. Elegimos herramientas que se pueden reproducir, probar sin intervención manual y correr desde un navegador.",
    "M": "Primero, con qué se construyó. Todo el sistema está escrito en Python 3.12. El servidor es Flask con Socket.IO sobre un "
         "contenedor Docker: Flask arma las pantallas y Socket.IO mantiene la conexión en vivo con la cámara. La cámara la "
         "captura el navegador y envía los cuadros; el motor de visión, con MediaPipe y OpenCV, corre dentro del mismo proceso "
         "del servidor, por eso no existe una segunda conexión de red entre la aplicación y el motor. Los datos viven en "
         "PostgreSQL 17, servido por Supabase local. Para publicar, Caddy entrega el HTTPS que la cámara exige fuera de "
         "localhost. Y cada cambio se prueba automáticamente en GitHub Actions. Las versiones quedaron fijadas a propósito.",
    "L": "Primero, con qué se construyó. Todo el sistema está escrito en Python 3.12. El servidor es Flask con Socket.IO sobre un "
         "contenedor Docker: Flask arma las pantallas y Socket.IO mantiene la conexión en vivo con la cámara. La cámara la "
         "captura el navegador y envía los cuadros; el motor de visión, con MediaPipe y OpenCV, corre dentro del mismo proceso "
         "del servidor, por eso no existe una segunda conexión de red entre la aplicación y el motor. Ese motor ya existía de "
         "la etapa anterior y no se modificó; lo que se construyó es todo lo que lo rodea. Los datos viven en PostgreSQL 17, servido "
         "por Supabase local. Para publicar, Caddy entrega el HTTPS que la cámara exige fuera de localhost. Una precisión sobre "
         "la interfaz: la que se entrega hoy son páginas que arma el servidor, las del sprint 6; la versión en Vue 3 con Vite "
         "está en piloto en una rama aparte y conserva las mismas pantallas.",
}

N["criterios"] = {
    "S": "¿Por qué estas herramientas? Cinco criterios: continuidad con el prototipo de 2023; reproducibilidad, con versiones "
         "fijadas y el modelo de pose verificado con una huella SHA-256; portabilidad, porque todo corre desde un navegador; "
         "seguridad de datos de salud; y que todo se pueda probar en la integración continua. A la derecha, lo que descartamos: "
         "capturar la cámara en el servidor, porque el contenedor no accede al hardware; la API antigua de MediaPipe, que fue "
         "retirada; y varios procesos, porque las sesiones de cámara viven en memoria.",
    "M": "¿Por qué estas y no otras? Aplicamos cinco criterios. Continuidad: Flask, el inicio de sesión y el esquema de Postgres "
         "venían del prototipo de 2023 y se modernizaron sin cambiar de framework. Reproducibilidad: versiones fijadas y el "
         "modelo de pose verificado con una huella SHA-256, porque los umbrales clínicos están calibrados contra una versión "
         "concreta de MediaPipe. Portabilidad, seguridad de datos de salud y verificabilidad en el CI. A la derecha, lo que "
         "descartamos: capturar la cámara en el servidor, porque el contenedor no accede al hardware; la API antigua de "
         "MediaPipe, que fue retirada; y varios procesos, porque las sesiones de cámara viven en memoria. Y una decisión "
         "central para datos de salud: la seguridad también en la base, para que, si una ruta olvidara un permiso, la base "
         "igual lo negara.",
}

N["github"] = {
    "S": "El código está en GitHub, en el repositorio kinemira. Los pull requests 1, 2 y 3 son de los sprints 1, 2 y 3 y "
         "están unidos; el cuarto reúne los sprints 4 y 5 y sigue abierto. El sprint 6 está en su rama, todavía sin subir. La "
         "integración continua tiene ocho trabajos: calidad y seguridad, secretos, análisis estático, pruebas de la aplicación, "
         "pruebas del motor con videos reales, migraciones contra un Postgres real, imagen del contenedor y pruebas de "
         "navegador con accesibilidad. En los pull requests 1 a 4 todos terminaron en verde.",
    "M": "El código está en GitHub, en el repositorio kinemira. El historial conserva la línea original de diciembre de 2023, los "
         "cambios de portabilidad de julio de 2026 y el trabajo de Proyecto IV. Los pull requests 1, 2 y 3 son de los sprints 1, 2 y 3 y "
         "están unidos; el cuarto reúne los sprints 4 y 5 y sigue abierto. El sprint 6 está en su rama, todavía sin "
         "subir. La integración continua tiene ocho trabajos: calidad y seguridad, búsqueda de secretos en todo el historial, "
         "análisis estático, pruebas de la aplicación, pruebas del motor con videos reales, migraciones y políticas de fila "
         "contra un Postgres real, construcción de la imagen y pruebas de navegador con accesibilidad. En los pull requests 1 a "
         "4 todos terminaron en verde. No hay protección de ramas; fue decisión del equipo.",
}

N["alcance"] = {
    "S": "Ahora, el alcance. De los trece casos de uso del documento de requisitos, once están implementados, uno en proceso y "
         "uno descartado. El descartado es la verificación de segundo factor: fue decisión del equipo, está por confirmar con el "
         "cliente, y el riesgo se compensa con contraseñas derivadas, límites de intentos y auditoría. En proceso está ejecutar "
         "la cápsula autoguiada. Tres de los implementados, consultar evolución, exportar reporte y gestionar cuentas, son del "
         "sprint 6 y falta subirlos. Y una precisión: «implementado» significa que hay código y pruebas automáticas; todavía "
         "ninguno tiene validación con personas mayores reales.",
    "M": "Ahora, el alcance. La tabla actualiza los casos de uso del documento de requisitos con lo que hoy existe en el código. "
         "De los trece, once están implementados, uno en proceso y uno descartado. El descartado es la verificación de segundo "
         "factor: fue decisión del equipo del 22 de octubre, está por confirmar con el cliente, y el riesgo se compensa con "
         "contraseñas derivadas, límites de intentos por IP y por usuario, sesión de 8 horas, auditoría y políticas de fila. En "
         "proceso está ejecutar la cápsula autoguiada. Tres de los implementados, consultar evolución, exportar reporte y "
         "gestionar cuentas, son del sprint 6 y falta subirlos. Y una precisión importante: «implementado» significa que hay "
         "código y pruebas automáticas; todavía ninguno tiene validación con personas mayores reales, que es la historia HU-34.",
    "L": "Ahora, el alcance. La tabla actualiza los casos de uso del documento de requisitos con lo que hoy existe en el código, "
         "y cada uno apunta a uno de los cinco subsistemas. De los trece, once están implementados, uno en proceso y uno "
         "descartado. El descartado es la verificación de segundo factor: fue decisión del equipo del 22 de octubre, está por "
         "confirmar con el cliente, y el riesgo se compensa con contraseñas derivadas, límites de intentos por IP y por usuario, "
         "sesión de 8 horas, auditoría y políticas de fila. En proceso está ejecutar la cápsula autoguiada: el recorrido, las "
         "pantallas y la sesión supervisada existen, así como la voz, la corrección, el refuerzo y el resumen. Tres de los "
         "implementados, consultar evolución, exportar reporte y gestionar cuentas, son del sprint 6 y falta subirlos. Y una "
         "precisión importante: «implementado» significa que hay código y pruebas automáticas; todavía ninguno tiene "
         "validación con personas mayores reales, que es la historia HU-34.",
}

N["pend"] = {
    "S": "Lo que queda fuera o pendiente. El segundo factor, descartado. El uso desde el domicilio: el código está listo, pero "
         "faltan el dominio y el servidor. El caudal solo se midió con una conexión emulada; faltan dos o tres domicilios "
         "reales. Las alertas y las pruebas con personas mayores y con el kinesiólogo tienen script, protocolo y consentimiento "
         "en borrador, pero no se han ejecutado. A la derecha, los límites que imponen las herramientas: la cámara exige HTTPS, "
         "hay un solo proceso con hilos, y el alojamiento está por definir.",
    "M": "Lo que queda fuera o pendiente. El segundo factor, descartado. El uso desde el domicilio: el código está listo, con "
         "Caddy y HTTPS, pero faltan el dominio y el servidor; existe la opción de alojarlo en los servidores de la Universidad, "
         "aún por gestionar. El caudal solo se midió con una conexión emulada; faltan dos o tres domicilios reales. La "
         "validación de las alertas y las pruebas con personas mayores y con el kinesiólogo tienen script, protocolo y "
         "consentimiento en borrador, pero no se han ejecutado. Y hay datos clínicos que dependen del cliente, como la matriz "
         "de ejercicios no aptos, que nace vacía. A la derecha, los límites que imponen las herramientas: la cámara exige HTTPS, "
         "hay un solo proceso con hilos, y el alojamiento está por definir.",
}

N["bpmn"] = {
    "S": "El proceso de negocio quedó con cuatro carriles, uno por actor. El administrador crea cuentas y mantiene la "
         "biblioteca; el kinesiólogo registra al paciente, compone y asigna la cápsula y entrega el código de acceso; la persona "
         "mayor entra con ese código, sin contraseña, y ejecuta la serie; el sistema la evalúa por cámara y guarda la sesión "
         "solo si hubo actividad; y el kinesiólogo revisa la evolución y ajusta el plan copiando la cápsula.",
    "M": "El proceso de negocio quedó con cuatro carriles, uno por actor. El administrador crea cuentas y mantiene la "
         "biblioteca; el kinesiólogo registra al paciente, compone y asigna la cápsula y entrega el código de acceso; la persona "
         "mayor entra con ese código, sin contraseña, y ejecuta la serie; el sistema la evalúa por cámara y guarda la sesión "
         "solo si hubo actividad; y el kinesiólogo revisa la evolución y ajusta el plan. Respecto de la parte 1, cambió el "
         "ingreso, que ya no exige recordar una clave; apareció la biblioteca de ejercicios; la asignación valida solapamientos "
         "y advierte sin bloquear; la ejecución es un ciclo por serie, que permite hacer el recorrido sin cámara; y ajustar el "
         "plan copia la cápsula para conservar qué hizo la persona y bajo qué plan.",
}

N["proto"] = {
    "S": "Las pantallas se diseñaron a partir de los cuatro mockups de la parte 1 y lo construido sigue esas líneas, con dos "
         "decisiones que vienen de la población usuaria. La pantalla de la persona mayor usa texto de 24 píxeles, objetivos "
         "táctiles de 72 y nunca más de dos acciones a la vez. Y el kinesiólogo llega a cada paciente desde su ficha. A la "
         "izquierda, el ejercicio en curso y el mensaje al terminar; a la derecha, la evolución de un paciente de ejemplo, con "
         "el plan actual y la adherencia. Son capturas de la versión del sprint 6.",
    "M": "Las pantallas se diseñaron a partir de los cuatro mockups de la parte 1 y lo construido sigue esas líneas, con dos "
         "decisiones que vienen de la población usuaria. La pantalla de la persona mayor usa texto de 24 píxeles, objetivos "
         "táctiles de 72 y nunca más de dos acciones a la vez. Y el kinesiólogo llega a cada paciente desde su ficha. A la "
         "izquierda, el ejercicio en curso y el mensaje al terminar el recorrido; a la derecha, la evolución de un paciente de "
         "ejemplo, con el plan actual, la adherencia por semana y desde donde se ajusta el plan o se descarga el reporte. Son "
         "capturas de la versión del sprint 6; cuando se suba la interfaz en Vue 3 las volveremos a tomar.",
}

N["proto_alcance"] = {
    "S": "Lo que ya se puede hacer. De los trece casos de uso, once están implementados, uno en proceso, que es ejecutar la "
         "cápsula autoguiada, y uno descartado, el segundo factor. A la izquierda, la persona mayor: texto de 24 píxeles, "
         "botones de 72 y como máximo dos acciones a la vez. A la derecha, el kinesiólogo ve la evolución y la adherencia de su "
         "paciente; en la captura, un paciente de ejemplo. Una precisión: «implementado» significa código y pruebas "
         "automáticas; todavía no hay validación con personas mayores reales.",
}

N["proto_pm"] = {
    "M": "Estas son las pantallas de la persona mayor. Primero, el inicio, con la cápsula del día. Luego, el ejercicio en curso, "
         "con sus indicaciones, la guía por voz y por texto, y solo dos botones. Y al terminar, el resumen con refuerzo "
         "positivo, que puede decir, por ejemplo, que hoy hizo más que la vez pasada. Todo el texto es de 24 píxeles, los "
         "objetivos táctiles de 72, y nunca hay más de dos acciones a la vez.",
}

N["proto_k"] = {
    "M": "Y las del kinesiólogo, que llega a cada paciente desde su ficha. La evolución del paciente muestra el plan actual, la "
         "adherencia por semana y el historial, y desde ahí ajusta el plan, deja una observación o descarga el reporte. A la "
         "derecha, el compositor de cápsulas, donde elige ejercicios de la biblioteca y define series, repeticiones y descanso. "
         "Los datos de las capturas son de ejemplo.",
}

N["inter_crit"] = {
    "S": "Pasamos a las interacciones. Hicimos las dos cosas que permite la pauta: trece diagramas de secuencia, uno por caso de "
         "uso, con dos para CU-01 porque tiene dos formas de ingresar, y cinco diagramas de comunicación, uno por subsistema. "
         "Suman 157 mensajes y 53 rutas alternativas, y cada mensaje lleva el nombre real de una ruta, un evento o una función "
         "del código. Los marcos distinguen el flujo principal de lo que lo interrumpe, es opcional o se repite.",
    "M": "Pasamos a las interacciones. Hicimos las dos cosas que permite la pauta: trece diagramas de secuencia, uno por caso de "
         "uso, con dos para CU-01 porque tiene dos formas de ingresar, y cinco diagramas de comunicación, uno por subsistema. "
         "Suman 157 mensajes y 53 rutas alternativas, y cada mensaje lleva el nombre real de una ruta, un evento o una función "
         "del código. Los participantes son las capas reales: actor, navegador, rutas Flask, servicios, repositorio con base de "
         "datos, canal Socket.IO y motor de visión. Y dibujamos cada rechazo que el código implementa, no solo los que nombra "
         "el documento de requisitos; por eso aparecen rutas como el límite de intentos o el 403 por paciente ajeno.",
}

N["sec08"] = {
    "S": "Un ejemplo, el corazón técnico: evaluar un ejercicio por cámara. El navegador envía los cuadros por el canal en tiempo "
         "real y el motor responde con el conteo, el esqueleto y las alertas. Hay siete rutas alternativas: sin cámara o con "
         "permiso denegado, sesión inválida, un cuadro que se descarta, un fallo del motor que no cierra la sesión, pausa cuando "
         "no hay nadie en cuadro, elegir a la persona más cercana cuando hay varias, y no contar repeticiones si la postura "
         "inicial es inválida.",
    "M": "Un ejemplo, el corazón técnico: evaluar un ejercicio por cámara. El navegador envía los cuadros por el canal en tiempo "
         "real y el motor responde con el conteo, el esqueleto y las alertas. Hay siete rutas alternativas: sin cámara o con "
         "permiso denegado, sesión inválida, un cuadro que se descarta, un fallo del motor que no cierra la sesión, pausa cuando "
         "no hay nadie en cuadro, elegir a la persona más cercana cuando hay varias, y no contar repeticiones si la postura "
         "inicial es inválida. Una falla puntual de un cuadro no corta la sesión. Y mientras evalúa, el servidor no escribe "
         "nada en la base: el resultado se guarda al cerrar.",
}

N["sec07"] = {
    "M": "Otro ejemplo: ejecutar la cápsula autoguiada. La persona mayor recorre su cápsula de hoy; el servidor decide el "
         "ejercicio de cada serie con un token firmado, y la evaluación por cámara se incluye cuando corresponde. Hay rutas "
         "alternativas: si no tiene cápsula vigente, se le avisa que hoy no tiene ejercicios; si no tiene cámara, la serie se "
         "registra por tiempo o por declaración; y si detiene la sesión, lo hecho queda guardado. Este es el caso de uso que "
         "sigue marcado como en proceso en el alcance.",
}

N["colab_coher"] = {
    "M": "Los diagramas colaborativos muestran los mismos mensajes desde otro punto de vista: quién habla con quién. No se "
         "dibujaron aparte: un script los deriva de las trece secuencias, de modo que un vínculo existe si y solo si algún "
         "mensaje lo recorre. El resultado: 32 vínculos que reúnen los 157 mensajes, ningún vínculo que exista solo en una ruta "
         "alternativa, y 20 rutas HTTP citadas, de las cuales ninguna deja de existir en el código. Lo que el script no "
         "verifica es que cada texto describa fielmente la función; eso lo revisamos leyendo el código de cada ruta y evento. "
         "En la figura, la evaluación por visión: el navegador habla directo con el canal en tiempo real y este con el motor.",
}

N["colab"] = {
    "M": "Los diagramas colaborativos muestran los mismos mensajes sin el orden en el tiempo: quién habla con quién. A la "
         "izquierda, la evaluación por visión: no pasa por las rutas Flask; el navegador habla directo con el canal Socket.IO y "
         "este con el motor, que corre en el mismo proceso. A la derecha, seguimiento y reportes tiene dos entradas: el canal en "
         "tiempo real, que guarda lo realizado, y las rutas del kinesiólogo, que lo leen o lo anotan. Cuentas y acceso, y "
         "gestión clínica, siguen el patrón de formulario, ruta y repositorio.",
}

N["coher"] = {
    "M": "¿Cómo sabemos que los diagramas no se contradicen? Porque los colaborativos se derivan de las secuencias con un "
         "script. La tabla muestra lo verificado: 13 secuencias, 157 mensajes y 53 rutas alternativas; 32 vínculos que reúnen "
         "los 157 mensajes; cero vínculos que existan solo en una ruta alternativa; y 20 rutas HTTP citadas, ninguna "
         "inexistente. A la derecha, las relaciones entre interacciones: ejecutar la cápsula incluye evaluar por cámara; "
         "evaluar incluye registrar la sesión; consultar la evolución puede pedir el reporte; y ajustar el plan termina "
         "editando la copia de la cápsula. Lo que el script no comprueba, lo revisamos leyendo el código.",
}

N["inter5"] = {
    "S": "Cada caso de uso tiene su diagrama de secuencia: trece en total, con 157 mensajes y 53 rutas alternativas, es decir, "
         "los errores, rechazos y opciones que el código realmente implementa. En la figura, evaluar un ejercicio por cámara: "
         "el navegador envía cuadros por el canal en tiempo real y el motor devuelve conteo, esqueleto y alertas; si no hay "
         "persona en cuadro, la sesión pausa, y si hay varias, elige a la más cercana. Además hay un diagrama de comunicación "
         "por subsistema. No se dibujaron aparte: un script los deriva de las mismas secuencias y comprueba que las 20 rutas "
         "HTTP citadas existen en el código.",
}

N["datos"] = {
    "S": "Los datos viven en PostgreSQL 17 con Supabase local. El esquema real tiene 16 tablas, 157 columnas, 34 claves foráneas "
         "y 30 políticas de seguridad por fila; se crea solo con 20 migraciones versionadas, que el CI aplica contra un "
         "Postgres real. La figura muestra la prescripción: cada ejercicio tiene su dosis por nivel de Otago, una cápsula "
         "agrupa ejercicios con series, repeticiones y descanso, y se asigna a un paciente por un período; la base garantiza "
         "que las asignaciones de un paciente no se solapen. Y la base también se defiende sola: cada consulta lleva un token "
         "de dos minutos con la identidad de quien la hace, y un kinesiólogo solo alcanza a sus pacientes.",
    "M": "Los datos viven en PostgreSQL 17 con Supabase local. Elegimos Postgres porque da lo que el modelo necesita: "
         "restricciones de exclusión, funciones transaccionales, políticas por fila e índices para buscar sin tildes. El esquema "
         "real tiene 16 tablas, 157 columnas, 34 claves foráneas y 30 políticas de seguridad por fila, y se crea solo con 20 "
         "migraciones versionadas, que el CI aplica contra un Postgres real. La figura muestra la prescripción: cada ejercicio "
         "tiene su dosis por nivel de Otago, una cápsula agrupa ejercicios con series, repeticiones y descanso, y se asigna a "
         "un paciente por un período; la base garantiza que las asignaciones de un paciente no se solapen. Y la base también se "
         "defiende sola: cada consulta lleva un token de dos minutos con la identidad de quien la hace, y un kinesiólogo solo "
         "alcanza a sus pacientes.",
    "L": "Los datos viven en PostgreSQL 17, servido por Supabase local, que expone la base como API REST. Elegimos Postgres "
         "porque el prototipo ya lo usaba y porque da lo que el modelo necesita: restricciones de exclusión, funciones "
         "transaccionales, políticas por fila e índices para buscar sin tildes. El esquema real tiene 16 tablas, 157 columnas, "
         "34 claves foráneas y 30 políticas de seguridad por fila, y se crea solo con 20 migraciones versionadas, que el CI "
         "aplica contra un Postgres real. Es demasiado para un solo diagrama, así que el informe lo muestra en cuatro vistas. "
         "Esta es la de la prescripción: cada ejercicio tiene su dosis por nivel de Otago y puede declararse no apto para "
         "ciertas limitaciones; una cápsula agrupa ejercicios con orden, series, repeticiones y descanso, y se asigna a un "
         "paciente por un período. Las otras vistas son las cuentas y el acceso, el seguimiento de lo realizado y la "
         "estructura heredada del prototipo, que sigue enlazada para no perder lo evaluado antes de las cápsulas.",
}

N["seguridad"] = {
    "M": "La seguridad no está solo en las rutas: está en la base. Activamos la seguridad por fila en todas las tablas; cada "
         "petición consulta con un token de dos minutos, firmado por el servidor, con la identidad de quien la hace. Con las 30 "
         "políticas, un kinesiólogo solo alcanza a sus pacientes, la persona mayor solo a lo suyo, y la contraseña no se puede "
         "leer con ninguna identidad de usuario. A la derecha, las decisiones de modelado que lo refuerzan: baja lógica para "
         "conservar el historial; una restricción de exclusión que impide solapar asignaciones aunque lleguen dos peticiones a "
         "la vez; funciones SQL transaccionales; ajustar el plan como copia; solo la huella del código de acceso; y una "
         "auditoría de solo agregar.",
    "L": "La seguridad no está solo en las rutas: está en la base. Activamos la seguridad por fila en todas las tablas; cada "
         "petición consulta con un token de dos minutos, firmado por el servidor, con la identidad de quien la hace. Con las 30 "
         "políticas, un kinesiólogo solo alcanza a sus pacientes, la persona mayor solo a lo suyo, y la contraseña no se puede "
         "leer con ninguna identidad de usuario. La clave de servicio, que omite las políticas, queda solo para el ingreso, la "
         "auditoría y lo que el servidor guarda después de verificar un token firmado. A la derecha, las decisiones de modelado "
         "que lo refuerzan: baja lógica para conservar el historial; una restricción de exclusión que impide solapar "
         "asignaciones aunque lleguen dos peticiones a la vez; funciones SQL transaccionales, donde queda todo o no queda "
         "nada; ajustar el plan como copia, para no perder qué hizo la persona bajo qué plan; solo la huella del código de "
         "acceso, de modo que un volcado de la base no permita calcular los códigos; y una auditoría de solo agregar.",
}

N["dif_modelo"] = {
    "M": "El 9 de septiembre hicimos un modelo objetivo de 17 tablas. El real tiene 16 y lo sigue en lo esencial, pero decidimos "
         "distinto en puntos concretos. La Bitácora pasó a ser Auditoría, de solo agregar. No guardamos los reportes, porque el "
         "PDF se genera al pedirlo y así no hay copias que se desfasen. Cada paciente tiene una sola limitación, y falta "
         "confirmar con el cliente si puede tener varias. La relación entre ejercicio y limitación es de exclusión, por eso se "
         "llama incompatibilidades. La retroalimentación se calcula y no se guarda. Y no existen los campos del segundo factor.",
}

N["sprints"] = {
    "S": "Trabajamos por sprints sobre ramas que salen de la rama de Proyecto IV. En el sprint 1 "
         "se cerró la seguridad y se separaron las capas; en el 2 llegaron la biblioteca de Otago y las cápsulas; en el 3, el "
         "ingreso y el recorrido de la persona mayor; en el 4, la guía por voz y el acceso por fila en la base; en el 5, la "
         "conexión adaptable, la evolución y las observaciones; y en el 6, la adherencia y el reporte en PDF. Cada historia se "
         "cerró con su código, sus pruebas y, si tocaba la base, su migración.",
    "M": "Trabajamos por sprints sobre ramas que salen de la rama de Proyecto IV. En el sprint 1 "
         "se cerró la seguridad del servidor y de la base, se separaron las capas y se rediseñó la interfaz; en el 2 llegaron "
         "la biblioteca de Otago, las cápsulas y las asignaciones; en el 3, el ingreso con código y el recorrido autoguiado y "
         "supervisado de la persona mayor; en el 4, las contraseñas derivadas, el acceso por fila en la base y la guía por voz "
         "con corrección y refuerzo; en el 5, la conexión adaptable, la evolución y las observaciones; y en el 6, la "
         "adherencia, el reporte en PDF y los manuales. Cada historia se cerró con su código, sus pruebas y, si tocaba la "
         "base, su migración. Los tres primeros pull requests están unidos; el cuarto, abierto; el sexto, sin subir.",
}

N["refinado"] = {
    "M": "El refinamiento no fue solo agregar: varias decisiones se corrigieron al avanzar. El prototipo tenía rutinas vacías; "
         "pasamos a cápsulas, la unidad que pidió el cliente, y las rutinas siguen enlazadas para no perder lo evaluado. "
         "Pasamos de seguridad en las rutas a seguridad también en la base. La persona mayor pasó de una contraseña a un código "
         "personal. La advertencia de ejercicio no apto se movió de componer a asignar, porque una cápsula no tiene limitación "
         "hasta que se asigna. Las contraseñas heredadas se migraron a derivadas. El segundo factor se descartó. Y el "
         "transporte de cámara se volvió adaptable, después de medir el caudal.",
}

N["impl"] = {
    "M": "Trabajamos por sprints: seguridad y capas en el primero, cápsulas y biblioteca de "
         "Otago en el segundo, la persona mayor en el tercero, voz y acceso por fila en el cuarto, evolución y conexión "
         "adaptable en el quinto, adherencia y reporte en el sexto. Los tres primeros están unidos, el cuarto está abierto y el "
         "sexto sigue sin subir. A la derecha, lo que se corrigió al avanzar: de rutinas vacías a cápsulas; de seguridad solo en "
         "las rutas a seguridad también en la base; de una clave a un código personal para la persona mayor; de advertir al "
         "componer a advertir al asignar; del segundo factor al riesgo aceptado; y de un transporte de cámara fijo a uno "
         "adaptable.",
}

N["impl_pend"] = {
    "S": "Cómo llegamos hasta aquí: seis sprints. Seguridad y capas, cápsulas y biblioteca de "
         "Otago, la persona mayor, voz y acceso por fila, evolución y conexión adaptable, y adherencia y reporte. Los tres "
         "primeros están unidos, el cuarto y el quinto en un pull request abierto, y el sexto sin subir. Y lo que falta, que es "
         "lo más importante: validar con personas mayores reales y con el kinesiólogo, medir la conexión en domicilios, y que "
         "el cliente decida el alojamiento y datos clínicos como el umbral de abandono. Los hitos: el 23 de noviembre, "
         "presentación al cliente; el 30, carta de aprobación; y el 14 de diciembre, la feria.",
}

N["decisiones"] = {
    "M": "Las decisiones de diseño, cada una con su costo. La cámara la captura el navegador: no necesitamos hardware en el "
         "contenedor, pero se exige HTTPS y consume subida de la casa. Capas con reglas puras: se prueban sin servidor ni base, "
         "a cambio de más archivos pequeños. Seguridad en la base: un secreto más y políticas que probar contra Postgres real. "
         "Pantalla de la persona mayor aparte: dos layouts que mantener. Ajustar el plan copiando: cápsulas duplicadas en el "
         "historial. Lo clínico lo define el cliente: datos que nacen vacíos o por validar. Sin segundo factor: riesgo "
         "aceptado. Y un solo proceso con hilos: un servidor por despliegue.",
}

N["supuestos"] = {
    "M": "Y los supuestos, con qué pasa si son falsos y cómo se validan. Que la persona mayor tiene un computador o teléfono con "
         "cámara: si no, queda el modo supervisado. Que la conexión alcanza para unos 20 cuadros por segundo: el sistema adapta "
         "calidad y tamaño, pero falta medirlo en domicilios. Que recuerda un código de diez caracteres o usa su enlace. Que el "
         "código caduca a los 180 días, por confirmar con el cliente. Que siete días sin actividad marcan un posible "
         "abandono, y es configurable. Y que las frases y los tiempos de cada ejercicio son razonables: están marcados como "
         "pendientes de validar hasta que el kinesiólogo los revise.",
}

N["dec_sup"] = {
    "M": "Resumimos las decisiones y los supuestos. Entre las decisiones: la cámara en el navegador, que exige HTTPS; las reglas "
         "puras entre capas; la seguridad también en la base; ajustar el plan copiando la cápsula, y lo clínico definido por el "
         "cliente. Entre los supuestos, los que más pesan: que la persona mayor tiene un dispositivo con cámara, que la "
         "conexión de su casa alcanza para unos 20 cuadros por segundo, y que los tiempos y las frases de la guía son "
         "razonables. Ninguno está validado todavía en terreno; por eso la prueba con personas mayores es lo siguiente.",
}

N["proximos"] = {
    "S": "Lo que sigue. Con el cliente: avisar que el segundo factor se descartó, decidir el alojamiento y confirmar la "
         "vigencia del código, el umbral de abandono y si un paciente puede tener varias limitaciones. En terreno: agendar las "
         "pruebas y firmar los consentimientos, probar con personas mayores y con el kinesiólogo, validar las alertas y medir en "
         "domicilios. Del equipo: subir el sprint 6 y unir el pull request 4. Y los hitos del ramo: el 23 de noviembre, "
         "presentación al cliente; el 30, entrega técnica y carta de aprobación; el 7 de diciembre, informe final; y el 14, la "
         "feria.",
    "M": "Lo que sigue. Con el cliente: avisar que el segundo factor se descartó y reflejarlo en el documento de requisitos, "
         "decidir dominio y servidor, confirmar la vigencia del código, el umbral de abandono y si un paciente puede tener "
         "varias limitaciones, y la firma de la carta de aprobación. En terreno: agendar las pruebas y firmar los "
         "consentimientos, probar con personas mayores y con el kinesiólogo, validar las alertas con repeticiones mal hechas y "
         "medir el caudal en dos o tres domicilios. Del equipo: subir el sprint 6 con su pull request y la corrida del CI, "
         "unir el pull request 4 y volver a tomar las capturas cuando se suba la interfaz en Vue 3. Y los hitos del ramo: el "
         "23 de noviembre, presentación al cliente; el 30, entrega técnica y carta de aprobación; el 7 de diciembre, informe "
         "final; y el 14, la feria.",
}

N["cierre"] = {
    "S": "Para cerrar: Kinemira ya es un sistema completo alrededor del motor de visión, con diagramas coherentes y verificados "
         "con un script. Lo que falta es validarlo con personas mayores y con el kinesiólogo, y que el cliente defina lo "
         "clínico. Muchas gracias; quedamos atentos a sus preguntas.",
}
