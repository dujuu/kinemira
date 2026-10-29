#### Limitaciones

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `nombre` | text |  | sí |  |
| `descripcion` | text |  | sí |  |
| `activa` | boolean |  | no |  |

#### Usuarios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `username` | text | UQ | no |  |
| `password` | text |  | no | Solo derivada con scrypt; nunca legible con una identidad de usuario. |
| `rol` | text |  | no | Administrador, Kinesiologo o Paciente. |
| `nombre_completo` | text |  | no |  |
| `activo` | boolean |  | no |  |
| `creado_en` | timestamptz |  | no |  |
| `ultimo_acceso` | timestamptz |  | sí |  |
| `debe_cambiar_password` | boolean |  | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | sí | Obligatoria si y solo si el rol es Paciente. |

#### Pacientes

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id_paciente` | bigint | PK | no |  |
| `fk_id_kinesiologo` | bigint | FK → Usuarios | no |  |
| `fk_id_limitacion` | bigint | FK → Limitaciones | sí |  |
| `fecha_nacimiento` | date |  | sí |  |
| `nombre_completo` | text |  | no |  |
| `genero` | text |  | sí |  |
| `peso` | numeric |  | sí |  |
| `estatura` | numeric |  | sí |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |
| `activo` | boolean |  | no | Baja lógica: el historial clínico se conserva. |
| `inactivado_en` | timestamptz |  | sí |  |
| `inactivado_por` | bigint | FK → Usuarios | sí |  |
| `guia_por_voz` | boolean |  | no | La voz se puede desactivar por paciente. |

#### Ejercicios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_usuario` | bigint | FK → Usuarios | sí |  |
| `fk_id_limitacion` | bigint | FK → Limitaciones | sí |  |
| `tipo` | text |  | sí |  |
| `dificultad` | text |  | sí |  |
| `equipamiento` | text |  | sí |  |
| `grupo_muscular` | text |  | sí |  |
| `descripcion` | text |  | sí |  |
| `link_video` | text |  | sí |  |
| `nombre` | text |  | no |  |
| `tipo_evaluacion` | text |  | sí |  |
| `unidad_dosis` | text |  | no |  |
| `por_lado` | boolean |  | no |  |
| `usa_tobillera` | boolean |  | no |  |
| `cantidad_base` | smallint |  | sí |  |
| `descanso_base_seg` | smallint |  | no |  |
| `fuente` | text |  | sí |  |
| `busqueda` | text |  | sí | Columna generada para la búsqueda sin tildes. |

#### Sesiones

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `fecha` | date |  | sí |  |
| `objetivo` | text |  | sí |  |
| `evaluacion` | text |  | sí |  |
| `comentarios` | text |  | sí |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |

#### Rutinas

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `titulo` | text |  | no |  |
| `objetivo` | text |  | sí |  |
| `duracion` | text |  | sí |  |
| `notas` | text |  | sí |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |

#### Registros

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_sesion` | bigint | FK → Sesiones | sí |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | sí |  |
| `serie` | integer |  | sí |  |
| `repeticiones` | integer |  | sí |  |
| `peso` | numeric |  | sí |  |
| `duracion` | numeric |  | sí |  |
| `comentarios` | text |  | sí |  |
| `esfuerzo_percibido` | integer |  | sí |  |
| `evaluacion` | text |  | sí |  |
| `fk_id_paciente` | bigint | FK → Pacientes | sí |  |
| `fk_id_rutina` | bigint | FK → Rutinas | sí |  |
| `sesion_camara` | uuid |  | sí | Índice único parcial: una sesión no se guarda dos veces. |
| `iniciado_en` | timestamptz |  | sí |  |
| `finalizado_en` | timestamptz |  | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `motivo_fin` | text |  | sí |  |
| `repeticiones_incompletas` | integer |  | no |  |
| `movimientos_bruscos` | integer |  | no |  |
| `alertas_asimetria` | integer |  | no |  |
| `rango_medio` | numeric |  | sí |  |
| `asimetria_maxima` | numeric |  | sí |  |
| `detalle` | jsonb |  | no | Tipo de ejercicio, cuadros y errores de forma. |
| `fk_id_capsula` | bigint | FK → Capsulas | sí |  |
| `fk_id_item_capsula` | bigint | FK → CapsulaEjercicios | sí |  |
| `fk_id_asignacion` | bigint | FK → AsignacionesCapsula | sí |  |
| `modo` | text |  | sí | rutina, autoguiado o supervisado. |
| `medicion` | text |  | sí | camara, tiempo o declarada. |
| `repeticiones_objetivo` | smallint |  | sí |  |

#### Auditoria

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `ocurrido_en` | timestamptz |  | no |  |
| `usuario_id` | integer |  | sí | Sin clave foránea a propósito: el registro sobrevive a la baja. |
| `username` | text |  | sí |  |
| `rol` | text |  | sí |  |
| `accion` | text |  | no |  |
| `metodo` | text |  | sí |  |
| `ruta` | text |  | sí |  |
| `paciente_id` | integer |  | sí | Sin clave foránea a propósito. |
| `estado_http` | smallint |  | sí |  |
| `resultado` | text |  | no |  |
| `ip` | text |  | sí |  |
| `agente` | text |  | sí |  |

#### RutinaEjercicios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_rutina` | bigint | FK → Rutinas | no |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `orden` | integer |  | no |  |

#### EjercicioNiveles

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `nivel` | char(1) |  | no | A, B, C o D (niveles de Otago). |
| `cantidad` | smallint |  | no |  |
| `series` | smallint |  | no |  |
| `apoyo` | text |  | sí |  |
| `nota` | text |  | sí |  |

#### Capsulas

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_usuario` | bigint | FK → Usuarios | no |  |
| `nombre` | text |  | no |  |
| `objetivo` | text |  | sí |  |
| `notas` | text |  | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `modificado_en` | timestamptz |  | no |  |

#### CapsulaEjercicios

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_capsula` | bigint | FK → Capsulas | no |  |
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `orden` | integer |  | no | Único dentro de la cápsula. |
| `series` | smallint |  | no |  |
| `cantidad` | smallint |  | no |  |
| `descanso_seg` | smallint |  | no |  |
| `nivel` | char(1) |  | sí |  |
| `apoyo` | text |  | sí |  |
| `tobillera_kg` | numeric(4, 1) |  | sí |  |

#### AsignacionesCapsula

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_capsula` | bigint | FK → Capsulas | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `fecha_inicio` | date |  | no |  |
| `fecha_termino` | date |  | no | Sin solapamiento por paciente (restricción de exclusión). |
| `frecuencia_semanal` | smallint |  | no |  |
| `creado_por` | bigint | FK → Usuarios | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `modificado_en` | timestamptz |  | no |  |

#### AccesosPaciente

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `huella` | text | UQ | no | HMAC-SHA256 del código; el código no se guarda. |
| `creado_por` | bigint | FK → Usuarios | sí |  |
| `creado_en` | timestamptz |  | no |  |
| `expira_en` | timestamptz |  | no | El código caduca a los 180 días. |
| `revocado_en` | timestamptz |  | sí |  |
| `ultimo_uso` | timestamptz |  | sí |  |

#### Observaciones

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `id` | bigint | PK | no |  |
| `fk_id_paciente` | bigint | FK → Pacientes | no |  |
| `fk_id_usuario` | bigint | FK → Usuarios | no |  |
| `fecha` | date |  | no |  |
| `texto` | text |  | no |  |
| `creado_en` | timestamptz |  | no |  |

#### EjercicioIncompatibilidades

| Columna | Tipo | Clave | Nulo | Nota |
|---|---|---|---|---|
| `fk_id_ejercicio` | bigint | FK → Ejercicios | no |  |
| `fk_id_limitacion` | bigint | FK → Limitaciones | no |  |
| `motivo` | text |  | sí |  |
| `definido_por` | bigint | FK → Usuarios | sí |  |
| `creado_en` | timestamptz |  | no |  |
