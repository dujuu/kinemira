-- HU-13 / HU-15 / HU-17: los resultados guardados dicen de qué cápsula salen, quién la condujo y cómo se midió.
--
--  * fk_id_capsula / fk_id_item_capsula / fk_id_asignacion: a qué cápsula, ejercicio de la cápsula y asignación
--    pertenece la serie (`on delete set null`: editar o borrar la cápsula no borra el historial clínico).
--  * serie: ya existía; ahora la llena el recorrido (una fila por serie).
--  * modo: 'rutina' (evaluación suelta desde una rutina), 'autoguiado' (la persona mayor sola) o 'supervisado' (el
--    kinesiólogo la acompaña).
--  * medicion: 'camara' (la contó el motor), 'tiempo' (cuenta regresiva completa) o 'declarada' (la persona dijo que
--    terminó): lo medido por el sistema nunca se mezcla con lo que dijo la persona.
--  * repeticiones_objetivo: lo que se pedía en esa serie.
-- Idempotente.

alter table "Registros" add column if not exists fk_id_capsula bigint references "Capsulas"(id) on delete set null;
alter table "Registros" add column if not exists fk_id_item_capsula bigint references "CapsulaEjercicios"(id) on delete set null;
alter table "Registros" add column if not exists fk_id_asignacion bigint references "AsignacionesCapsula"(id) on delete set null;
alter table "Registros" add column if not exists modo text;
alter table "Registros" add column if not exists medicion text;
alter table "Registros" add column if not exists repeticiones_objetivo smallint;

alter table "Registros" drop constraint if exists registros_modo_chk;
alter table "Registros" add constraint registros_modo_chk check (modo is null or modo in ('rutina', 'autoguiado', 'supervisado'));
alter table "Registros" drop constraint if exists registros_medicion_chk;
alter table "Registros" add constraint registros_medicion_chk check (medicion is null or medicion in ('camara', 'tiempo', 'declarada'));
alter table "Registros" drop constraint if exists registros_serie_chk;
alter table "Registros" add constraint registros_serie_chk check (serie is null or serie between 1 and 10);

-- Lo que se pregunta cada día: «¿qué hizo este paciente hoy en esta cápsula?».
create index if not exists registros_capsula_dia_idx on "Registros" (fk_id_paciente, fk_id_item_capsula, finalizado_en desc)
    where fk_id_item_capsula is not null;
