-- MER Adult-Trainer - Proyecto 4 (PostgreSQL / Supabase)
-- Importable en Lucidchart (Import Data > ERD from SQL), dbdiagram.io y DBeaver.

-- Usuarios: Cuentas del sistema (RF-1, RF-13, RFN-1, RFN-2)
CREATE TABLE "Usuarios" (
    id                         BIGSERIAL PRIMARY KEY,
    username                   varchar(60) NOT NULL,
    password_hash              varchar(255) NOT NULL,
    rol                        varchar(20) NOT NULL,
    nombre_completo            varchar(120) NOT NULL,
    email                      varchar(120),
    mfa_habilitado             boolean NOT NULL,
    mfa_secret                 varchar(64),
    activo                     boolean NOT NULL,
    fecha_creacion             timestamptz NOT NULL,
    UNIQUE (username),
    CHECK (rol IN ('Administrador','Kinesiologo','PersonaMayor')),
    CHECK (rol = 'PersonaMayor' OR mfa_habilitado = true)
);

-- Bitacora: Trazabilidad de cambios (RFN-7)
CREATE TABLE "Bitacora" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_usuario              bigint REFERENCES "Usuarios"(id),
    fecha_hora                 timestamptz NOT NULL,
    accion                     varchar(30) NOT NULL,
    entidad                    varchar(40) NOT NULL,
    id_entidad                 bigint,
    detalle                    text,
    CHECK (accion IN ('crear','editar','eliminar','acceso'))
);

-- Pacientes: Ficha clinica (RF-2)
CREATE TABLE "Pacientes" (
    id_paciente                BIGSERIAL PRIMARY KEY,
    fk_id_kinesiologo          bigint NOT NULL REFERENCES "Usuarios"(id),
    fk_id_usuario              bigint REFERENCES "Usuarios"(id),
    nombre_completo            varchar(120) NOT NULL,
    rut                        varchar(12),
    fecha_nacimiento           date,
    genero                     varchar(20),
    peso                       numeric(5,2),
    estatura                   numeric(3,2),
    telefono_contacto          varchar(20),
    fecha_registro             timestamptz NOT NULL,
    UNIQUE (fk_id_usuario)
);

-- Limitaciones: Catalogo ampliable (RF-3)
CREATE TABLE "Limitaciones" (
    id                         BIGSERIAL PRIMARY KEY,
    nombre                     varchar(80) NOT NULL,
    descripcion                text,
    activo                     boolean NOT NULL,
    UNIQUE (nombre)
);

-- Ejercicios: Biblioteca categorizada (RF-4)
CREATE TABLE "Ejercicios" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_usuario              bigint REFERENCES "Usuarios"(id),
    nombre                     varchar(120) NOT NULL,
    categoria                  varchar(20) NOT NULL,
    tipo                       varchar(40),
    dificultad                 varchar(20),
    equipamiento               varchar(60),
    grupo_muscular             varchar(60),
    descripcion                text,
    link_video                 text,
    clave_motor_vision         varchar(40),
    activo                     boolean NOT NULL,
    CHECK (categoria IN ('movilidad','fortalecimiento','equilibrio','flexibilidad'))
);

-- Rutinas: Rutina del paciente (RF-5)
CREATE TABLE "Rutinas" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_paciente             bigint NOT NULL REFERENCES "Pacientes"(id_paciente),
    titulo                     varchar(120) NOT NULL,
    objetivo                   text,
    duracion                   varchar(40),
    notas                      text
);

-- RutinaEjercicio: Cierra la brecha: rutinas vacias (RF-5)
CREATE TABLE "RutinaEjercicio" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_rutina               bigint NOT NULL REFERENCES "Rutinas"(id),
    fk_id_ejercicio            bigint NOT NULL REFERENCES "Ejercicios"(id),
    orden                      integer NOT NULL,
    series                     integer,
    repeticiones               integer,
    UNIQUE (fk_id_rutina, orden),
    CHECK (orden > 0)
);

-- Capsulas: Cabecera de la capsula (RF-16)
CREATE TABLE "Capsulas" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_kinesiologo          bigint NOT NULL REFERENCES "Usuarios"(id),
    nombre                     varchar(120) NOT NULL,
    objetivo                   text,
    descripcion                text,
    es_plantilla               boolean NOT NULL,
    fecha_creacion             timestamptz NOT NULL,
    activo                     boolean NOT NULL
);

-- CapsulaEjercicio: Secuencia ordenada (RF-16)
CREATE TABLE "CapsulaEjercicio" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_capsula              bigint NOT NULL REFERENCES "Capsulas"(id),
    fk_id_ejercicio            bigint NOT NULL REFERENCES "Ejercicios"(id),
    orden                      integer NOT NULL,
    series                     integer NOT NULL,
    repeticiones_objetivo      integer NOT NULL,
    descanso_segundos          integer NOT NULL,
    UNIQUE (fk_id_capsula, orden),
    CHECK (orden > 0),
    CHECK (series > 0 AND repeticiones_objetivo > 0 AND descanso_segundos >= 0)
);

-- AsignacionesCapsula: Capsula vigente del paciente (RF-17, RF-18)
CREATE TABLE "AsignacionesCapsula" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_capsula              bigint NOT NULL REFERENCES "Capsulas"(id),
    fk_id_paciente             bigint NOT NULL REFERENCES "Pacientes"(id_paciente),
    fk_id_kinesiologo          bigint NOT NULL REFERENCES "Usuarios"(id),
    fecha_inicio               date NOT NULL,
    fecha_termino              date,
    frecuencia_semanal         integer NOT NULL,
    estado                     varchar(20) NOT NULL,
    notas                      text,
    CHECK (estado IN ('vigente','finalizada','suspendida')),
    CHECK (fecha_termino IS NULL OR fecha_termino >= fecha_inicio),
    CHECK (frecuencia_semanal BETWEEN 1 AND 7)
);

-- Observaciones: Plan de mejora (RF-22)
CREATE TABLE "Observaciones" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_paciente             bigint NOT NULL REFERENCES "Pacientes"(id_paciente),
    fk_id_kinesiologo          bigint NOT NULL REFERENCES "Usuarios"(id),
    fk_id_asignacion           bigint REFERENCES "AsignacionesCapsula"(id),
    fecha                      timestamptz NOT NULL,
    tipo                       varchar(20) NOT NULL,
    texto                      text NOT NULL,
    CHECK (tipo IN ('observacion','ajuste_plan'))
);

-- Sesiones: Sesion ejecutada (RF-10, RF-19)
CREATE TABLE "Sesiones" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_paciente             bigint NOT NULL REFERENCES "Pacientes"(id_paciente),
    fk_id_asignacion           bigint REFERENCES "AsignacionesCapsula"(id),
    fk_id_rutina               bigint REFERENCES "Rutinas"(id),
    modo                       varchar(15) NOT NULL,
    fecha_hora_inicio          timestamptz NOT NULL,
    fecha_hora_fin             timestamptz,
    estado                     varchar(20) NOT NULL,
    objetivo                   text,
    evaluacion                 text,
    comentarios                text,
    CHECK (modo IN ('supervisado','autoguiado')),
    CHECK (estado IN ('en_curso','completada','interrumpida')),
    CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio),
    CHECK (fk_id_asignacion IS NOT NULL OR fk_id_rutina IS NOT NULL)
);

-- Registros: Metricas por serie (RF-7, RF-10)
CREATE TABLE "Registros" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_sesion               bigint NOT NULL REFERENCES "Sesiones"(id),
    fk_id_ejercicio            bigint NOT NULL REFERENCES "Ejercicios"(id),
    fk_id_capsula_ejercicio    bigint REFERENCES "CapsulaEjercicio"(id),
    serie                      integer NOT NULL,
    repeticiones_objetivo      integer,
    repeticiones_realizadas    integer NOT NULL,
    repeticiones_validas       integer,
    angulo_min                 numeric(5,2),
    angulo_max                 numeric(5,2),
    rango_movimiento           numeric(5,2),
    velocidad_media            numeric(6,3),
    asimetria                  numeric(5,2),
    calidad_promedio           numeric(5,2),
    duracion                   numeric(7,2),
    esfuerzo_percibido         integer,
    comentarios                text,
    UNIQUE (fk_id_sesion, fk_id_ejercicio, serie),
    CHECK (serie > 0 AND repeticiones_realizadas >= 0),
    CHECK (repeticiones_validas IS NULL OR repeticiones_validas <= repeticiones_realizadas)
);

-- Retroalimentaciones: Correccion y refuerzo (RF-8, RF-20, RF-21)
CREATE TABLE "Retroalimentaciones" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_registro             bigint NOT NULL REFERENCES "Registros"(id),
    tipo                       varchar(15) NOT NULL,
    codigo_evento              varchar(40) NOT NULL,
    mensaje                    text NOT NULL,
    nro_repeticion             integer,
    instante                   timestamptz NOT NULL,
    canal                      varchar(10) NOT NULL,
    CHECK (tipo IN ('correccion','refuerzo')),
    CHECK (canal IN ('visual','voz','ambos'))
);

-- Reportes: Exportacion de progreso (RF-12)
CREATE TABLE "Reportes" (
    id                         BIGSERIAL PRIMARY KEY,
    fk_id_paciente             bigint NOT NULL REFERENCES "Pacientes"(id_paciente),
    fk_id_usuario_genera       bigint NOT NULL REFERENCES "Usuarios"(id),
    fecha_generacion           timestamptz NOT NULL,
    rango_desde                date NOT NULL,
    rango_hasta                date NOT NULL,
    formato                    varchar(10) NOT NULL,
    ruta_archivo               text,
    CHECK (formato IN ('PDF','CSV')),
    CHECK (rango_hasta >= rango_desde)
);

-- PacienteLimitacion: N:M paciente-limitacion (RF-3)
CREATE TABLE "PacienteLimitacion" (
    fk_id_paciente             bigint REFERENCES "Pacientes"(id_paciente),
    fk_id_limitacion           bigint REFERENCES "Limitaciones"(id),
    observacion                text,
    fecha_registro             date NOT NULL,
    PRIMARY KEY (fk_id_paciente, fk_id_limitacion)
);

-- EjercicioLimitacion: Aptitud ejercicio/limitacion (RF-14)
CREATE TABLE "EjercicioLimitacion" (
    fk_id_ejercicio            bigint REFERENCES "Ejercicios"(id),
    fk_id_limitacion           bigint REFERENCES "Limitaciones"(id),
    apto                       boolean NOT NULL,
    motivo                     text,
    PRIMARY KEY (fk_id_ejercicio, fk_id_limitacion)
);

-- Indices de apoyo a las consultas de historial y evolucion (RF-11)
CREATE INDEX idx_paciente_kine       ON "Pacientes" (fk_id_kinesiologo);
CREATE INDEX idx_asig_paciente_est   ON "AsignacionesCapsula" (fk_id_paciente, estado);
CREATE INDEX idx_sesion_paciente_fec ON "Sesiones" (fk_id_paciente, fecha_hora_inicio DESC);
CREATE INDEX idx_registro_sesion     ON "Registros" (fk_id_sesion);
CREATE INDEX idx_retro_registro_tipo ON "Retroalimentaciones" (fk_id_registro, tipo);
CREATE INDEX idx_obs_paciente_fecha  ON "Observaciones" (fk_id_paciente, fecha DESC);
CREATE INDEX idx_bitacora_fecha      ON "Bitacora" (fecha_hora DESC);
