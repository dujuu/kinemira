#### Rutas alternativas de SEC-01a

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-01a-A1 | BREAK | más intentos de los permitidos por IP o por usuario | 3 · 429 · demasiados intentos |
| SEC-01a-A2 | BREAK | usuario o contraseña vacíos | 4 · formulario con el error |
| SEC-01a-A3 | BREAK | no existe o la clave no coincide | 6 · mensaje genérico de credenciales |
| SEC-01a-A4 | BREAK | cuenta desactivada | 7 · aviso de cuenta desactivada |
| SEC-01a-A5 | BREAK | rol Paciente: su puerta es el código | 8 · el mismo mensaje genérico |
| SEC-01a-A6 | OPT | la clave está en un formato heredado | 9 · re-derivar y guardar la clave |
| SEC-01a-A7 | ALT | clave temporal: debe cambiarla | 12 · 302 a /perfil |

#### Rutas alternativas de SEC-01b

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-01b-A1 | BREAK | más intentos de los permitidos por IP | 3 · 429 · demasiados intentos |
| SEC-01b-A2 | BREAK | código inválido, vencido o revocado | 5 · 401 · «No reconocemos ese código» |
| SEC-01b-A3 | BREAK | falla técnica al validar | 6 · 500 · «Intenta de nuevo en un rato» |

#### Rutas alternativas de SEC-03

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-03-A1 | BREAK | datos incompletos o inválidos | 7 · 400 · formulario con errores |
| SEC-03-A2 | BREAK | falla al guardar | 9 · 500 · aviso y conserva lo escrito |
| SEC-03-A3 | OPT | da de baja al paciente | 11 · Pulsa «Eliminar» y confirma; 12 · POST /paciente/‹id›/eliminar; 13 · inactivar_paciente (baja lógica); 14 · 302 al listado; el historial se conserva |

#### Rutas alternativas de SEC-04

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-04-A1 | OPT | busca o filtra por categoría | 1 · Escribe el texto o elige la categoría; 2 · GET /listar_ejercicios?q=&tipo=; 3 · listar_ejercicios (búsqueda sin tildes) |
| SEC-04-A2 | BREAK | datos inválidos | 6 · formulario con errores |
| SEC-04-A3 | BREAK | falla al guardar | 8 · 500 · aviso y conserva lo escrito |
| SEC-04-A4 | OPT | elimina un ejercicio | 10 · POST /eliminar_ejercicio/‹id›; 11 · contar rutinas y registros que lo usan; 13 · eliminar_ejercicio; 14 · 302 al listado |
| SEC-04-A5 | BREAK | está en uso | 12 · aviso: no se puede eliminar |

#### Rutas alternativas de SEC-05

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-05-A1 | OPT | parte de una cápsula existente | 1 · POST /capsulas/‹id›/duplicar; 2 · duplicar_capsula (función SQL) |
| SEC-05-A2 | BREAK | faltan datos o no calzan con el catálogo | 9 · 400 · errores por ejercicio |
| SEC-05-A3 | BREAK | falla al guardar | 11 · 500 · aviso y conserva lo escrito |

#### Rutas alternativas de SEC-06

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-06-A1 | BREAK | cápsula ajena, fechas incoherentes o solapadas | 5 · 400 · errores en el formulario |
| SEC-06-A2 | BREAK | la base rechaza el solapamiento o falla | 7 · aviso y vuelve al formulario |
| SEC-06-A3 | ALT | hay ejercicios no aptos (RF-14) | 10 · 302 con aviso, ya guardado |

#### Rutas alternativas de SEC-07

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-07-A1 | BREAK | no tiene cápsula vigente | 5 · aviso: hoy no tienes ejercicios |
| SEC-07-A2 | ALT | sin cámara: por tiempo o declarado | 13 · POST /mi/sesion/paso; 14 · registrar la serie sin cámara |
| SEC-07-A3 | BREAK | detiene la sesión | 15 · Pulsa «Salir»; lo hecho queda guardado |

#### Rutas alternativas de SEC-08

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-08-A1 | BREAK | sin cámara o permiso denegado (RF-15) | 2 · aviso y permite elegir otra cámara |
| SEC-08-A2 | BREAK | sin sesión iniciada o token inválido o vencido | 4 · conexión rechazada o error_sesion |
| SEC-08-A3 | BREAK | cuadro inválido, sobre el tope o cola llena | 8 · error_frame: se descarta |
| SEC-08-A4 | BREAK | el motor falla con ese cuadro | 10 · error_frame: la sesión sigue |
| SEC-08-A5 | ALT | no hay persona en cuadro | 12 · pausa con gracia de 15 cuadros |
| SEC-08-A6 | ALT | hay varias personas | 13 · elige a la más cercana |
| SEC-08-A7 | ALT | postura inicial inválida | 14 · no cuenta las repeticiones |

#### Rutas alternativas de SEC-09

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-09-A1 | ALT | cierra la pestaña o se corta la conexión | 2 · disconnect (se guarda como «desconexión») |
| SEC-09-A2 | BREAK | la sesión no tuvo actividad | 4 · acuse: no se guardó nada |
| SEC-09-A3 | BREAK | la sesión ya estaba guardada | 6 · acuse: ya guardado, sin duplicar |
| SEC-09-A4 | BREAK | falla la base de datos | 7 · acuse: no se pudo guardar |

#### Rutas alternativas de SEC-10

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-10-A1 | BREAK | el paciente no es de este kinesiólogo | 3 · 403 o 404 |
| SEC-10-A2 | ALT | sin sesiones registradas | 7 · aviso: aún no hay sesiones |
| SEC-10-A3 | OPT | pide el reporte | REF · CU-11 exportar el reporte de progreso |

#### Rutas alternativas de SEC-11

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-11-A1 | BREAK | no es el kinesiólogo a cargo | 3 · 403 o 404 |
| SEC-11-A2 | BREAK | superó el límite de descargas | 4 · 429 · demasiadas descargas |
| SEC-11-A3 | BREAK | falla al armar o generar el PDF | 7 · aviso y vuelve a Evolución |

#### Rutas alternativas de SEC-12

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-12-A1 | BREAK | texto vacío o demasiado largo | 3 · 400 · formulario con errores |
| SEC-12-A2 | BREAK | falla al guardar | 5 · 500 · aviso y conserva el texto |
| SEC-12-A3 | OPT | decide ajustar el plan | 7 · POST /paciente/‹id›/programa/ajustar; 8 · asignación vigente de hoy; 10 · ajustar_plan (copia y cierra hoy); 11 · 302 al compositor de la copia; REF · CU-05 componer la cápsula (edita la copia) |
| SEC-12-A4 | BREAK | no hay cápsula vigente | 9 · aviso: no hay nada que ajustar |

#### Rutas alternativas de SEC-13

| Ruta | Marco | Condición | Qué ocurre |
|---|---|---|---|
| SEC-13-A1 | BREAK | datos inválidos | 3 · 400 · formulario con errores |
| SEC-13-A2 | BREAK | el nombre de usuario ya existe | 5 · 400 · «Ese usuario ya existe» |
| SEC-13-A3 | BREAK | falla al guardar | 7 · 500 · aviso y conserva lo escrito |
| SEC-13-A4 | OPT | da de baja una cuenta | 9 · POST /usuarios/‹id›/desactivar; 11 · desactivar (activo = falso); 12 · 302 al listado |
| SEC-13-A5 | BREAK | es su propia cuenta o el único administrador | 10 · aviso: no se puede desactivar |
