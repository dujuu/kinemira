-- HT-06: modelo de datos con trazabilidad e integridad para el seguimiento clínico.
--
--  * Marcas de creación y modificación en las tablas clínicas (valor por defecto en la base;
--    la modificación la mantiene la extensión estándar `moddatetime`, no el código).
--  * Autor del alta (`creado_por`) en pacientes, rutinas y sesiones.
--  * Borrado lógico de pacientes: eliminar una ficha la marca inactiva y NO borra su historial
--    (la ficha clínica se conserva; Ley 20.584). El borrado físico queda solo para operaciones
--    de mantenimiento: la aplicación ya no lo usa.
--  * Un usuario con pacientes no se puede borrar (antes la cascada borraba sus pacientes).
--  * Índices de apoyo para el historial y la evolución, creados antes de que existan los datos.
-- Idempotente.

create extension if not exists moddatetime with schema extensions;

do $$
declare
    t text;
begin
    foreach t in array array['Pacientes', 'Sesiones', 'Rutinas', 'Ejercicios', 'RutinaEjercicios', 'Usuarios']
    loop
        execute format('alter table %I add column if not exists creado_en timestamptz not null default now()', t);
        execute format('alter table %I add column if not exists modificado_en timestamptz not null default now()', t);
        execute format('drop trigger if exists %I on %I', t || '_modificado_en', t);
        execute format('create trigger %I before update on %I for each row execute function extensions.moddatetime(''modificado_en'')',
                       t || '_modificado_en', t);
    end loop;
end $$;

alter table "Pacientes" add column if not exists creado_por bigint references "Usuarios"(id) on delete restrict;
alter table "Rutinas"   add column if not exists creado_por bigint references "Usuarios"(id) on delete restrict;
alter table "Sesiones"  add column if not exists creado_por bigint references "Usuarios"(id) on delete restrict;

alter table "Pacientes" add column if not exists activo boolean not null default true;
alter table "Pacientes" add column if not exists inactivado_en timestamptz;
alter table "Pacientes" add column if not exists inactivado_por bigint references "Usuarios"(id) on delete restrict;
alter table "Pacientes" drop constraint if exists pacientes_inactivacion_chk;
alter table "Pacientes" add constraint pacientes_inactivacion_chk check (activo or inactivado_en is not null);

-- Un kinesiólogo con pacientes no se puede borrar (se desactiva); antes la cascada borraba sus pacientes.
alter table "Pacientes" drop constraint if exists "Pacientes_fk_id_kinesiologo_fkey";
alter table "Pacientes" add constraint "Pacientes_fk_id_kinesiologo_fkey"
    foreign key (fk_id_kinesiologo) references "Usuarios"(id) on delete restrict;

-- Un ejercicio con resultados guardados no se puede borrar (antes: error genérico de la base).
alter table "Registros" drop constraint if exists "Registros_fk_id_ejercicio_fkey";
alter table "Registros" add constraint "Registros_fk_id_ejercicio_fkey"
    foreign key (fk_id_ejercicio) references "Ejercicios"(id) on delete restrict;

create index if not exists pacientes_kine_activos_idx   on "Pacientes" (fk_id_kinesiologo) where activo;
create index if not exists rutinas_paciente_idx         on "Rutinas"   (fk_id_paciente);
create index if not exists sesiones_paciente_fecha_idx  on "Sesiones"  (fk_id_paciente, fecha desc);
create index if not exists registros_evolucion_idx      on "Registros" (fk_id_paciente, fk_id_ejercicio, finalizado_en desc);
