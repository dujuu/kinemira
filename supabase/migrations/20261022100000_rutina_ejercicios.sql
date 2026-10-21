-- HU-01: ejercicios dentro de una rutina (relación muchos a muchos con orden).
--
-- * `id` propio: el mismo ejercicio puede aparecer dos veces en una rutina (por eso la
--   clave NO es (rutina, ejercicio)) y hay que poder quitar una aparición concreta.
-- * `orden` en pasos de 10 (10, 20, 30...) para insertar o mover sin renumerar todo.
-- * Al borrar una rutina se borran sus filas (sin huérfanas). Al borrar un ejercicio
--   de la biblioteca, en cambio, la base lo RECHAZA mientras esté en alguna rutina: no se
--   vacían en silencio las rutinas de los kinesiólogos (la aplicación avisa antes).
-- Idempotente.

create table if not exists "RutinaEjercicios" (
    id              bigint generated always as identity primary key,
    fk_id_rutina    bigint  not null references "Rutinas"(id)    on delete cascade,
    fk_id_ejercicio bigint  not null references "Ejercicios"(id) on delete restrict,
    orden           integer not null check (orden > 0)
);

create index if not exists rutina_ejercicios_rutina_idx    on "RutinaEjercicios" (fk_id_rutina, orden);
create index if not exists rutina_ejercicios_ejercicio_idx on "RutinaEjercicios" (fk_id_ejercicio);

alter table "RutinaEjercicios" enable row level security;
revoke all on "RutinaEjercicios" from anon, authenticated;
grant all on "RutinaEjercicios" to service_role;
grant usage, select on all sequences in schema public to service_role;
