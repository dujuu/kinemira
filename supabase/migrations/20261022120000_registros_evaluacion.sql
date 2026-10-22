-- HU-04: guardar el resultado de una sesión de evaluación con cámara.
--
-- La tabla Registros existía pero nadie insertaba en ella. Cada fila es UNA sesión de
-- cámara de un ejercicio de una rutina de un paciente:
--   * sesion_camara: identificador único de la sesión (idempotencia). Finalizar y luego
--     desconectarse, o cualquier reintento, no puede crear dos registros: lo garantiza
--     un índice único, no solo el código.
--   * iniciado_en / finalizado_en / creado_en: fecha y hora propias (base de la vista de
--     evolución). `motivo_fin`: 'finalizada' (botón Detener) o 'desconexion' (cerrar la
--     pestaña o cortarse la red: se guarda lo realizado hasta ese punto).
--   * calidad que ya calcula el motor: repeticiones incompletas, movimientos bruscos,
--     alertas de asimetría (episodios, no cuadros), rango medio y asimetría máxima.
-- Al borrar el paciente se borran sus registros. Idempotente.

alter table "Registros" add column if not exists fk_id_paciente bigint references "Pacientes"(id_paciente) on delete cascade;
alter table "Registros" add column if not exists fk_id_rutina bigint references "Rutinas"(id) on delete set null;
alter table "Registros" add column if not exists sesion_camara uuid;
alter table "Registros" add column if not exists iniciado_en timestamptz;
alter table "Registros" add column if not exists finalizado_en timestamptz;
alter table "Registros" add column if not exists creado_en timestamptz not null default now();
alter table "Registros" add column if not exists motivo_fin text;
alter table "Registros" add column if not exists repeticiones_incompletas integer not null default 0;
alter table "Registros" add column if not exists movimientos_bruscos integer not null default 0;
alter table "Registros" add column if not exists alertas_asimetria integer not null default 0;
alter table "Registros" add column if not exists rango_medio numeric;
alter table "Registros" add column if not exists asimetria_maxima numeric;
alter table "Registros" add column if not exists detalle jsonb not null default '{}'::jsonb;

alter table "Registros" drop constraint if exists registros_motivo_fin_chk;
alter table "Registros" add constraint registros_motivo_fin_chk
    check (motivo_fin is null or motivo_fin in ('finalizada', 'desconexion'));

create unique index if not exists registros_sesion_camara_uidx on "Registros" (sesion_camara) where sesion_camara is not null;
create index if not exists registros_paciente_fecha_idx on "Registros" (fk_id_paciente, finalizado_en desc);
create index if not exists registros_ejercicio_idx on "Registros" (fk_id_ejercicio);
