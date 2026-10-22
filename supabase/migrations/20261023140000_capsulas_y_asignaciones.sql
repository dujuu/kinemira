-- HU-08, HU-09 y HU-10: cápsulas de entrenamiento y su asignación a pacientes.
--
-- Una CÁPSULA es una secuencia ordenada de ejercicios de la biblioteca (Otago) con su dosis: series,
-- cantidad (repeticiones, segundos, pasos... según el ejercicio), descanso entre series, nivel A-D,
-- apoyo y peso de tobillera. Es PRIVADA de su autor (el kinesiólogo); para reutilizarla se duplica.
--
--  * Guardar y duplicar son funciones SQL (se llaman con `rpc`): Postgres las ejecuta en UNA
--    transacción, así que una cápsula se guarda completa o no se guarda (no queda a medias).
--  * Las restricciones de la tabla son la segunda barrera de validación (series y cantidad positivas,
--    descanso razonable, tobillera acotada); la primera es el formulario.
--  * La ASIGNACIÓN fija vigencia y frecuencia semanal. Un paciente no puede tener dos cápsulas con fechas
--    solapadas: lo garantiza una restricción de exclusión (extensión estándar `btree_gist`), no solo el código.
--  * Una cápsula asignada no se puede borrar (el historial de asignaciones es dato clínico).
-- Idempotente.

create extension if not exists btree_gist with schema extensions;

create table if not exists "Capsulas" (
    id            bigint generated always as identity primary key,
    fk_id_usuario bigint not null references "Usuarios"(id) on delete restrict,
    nombre        text   not null check (char_length(btrim(nombre)) between 1 and 100),
    objetivo      text   check (objetivo in ('salud', 'fuerza', 'flexibilidad', 'equilibrio')),
    notas         text   check (char_length(notas) <= 500),
    creado_en     timestamptz not null default now(),
    modificado_en timestamptz not null default now()
);
create index if not exists capsulas_usuario_idx on "Capsulas" (fk_id_usuario, lower(nombre));

create table if not exists "CapsulaEjercicios" (
    id              bigint generated always as identity primary key,
    fk_id_capsula   bigint   not null references "Capsulas"(id) on delete cascade,
    fk_id_ejercicio bigint   not null references "Ejercicios"(id) on delete restrict,
    orden           integer  not null check (orden > 0),
    series          smallint not null check (series between 1 and 10),
    cantidad        smallint not null check (cantidad between 1 and 999),
    descanso_seg    smallint not null default 0 check (descanso_seg between 0 and 600),
    nivel           char(1)  check (nivel in ('A', 'B', 'C', 'D')),
    apoyo           text     check (apoyo in ('con_apoyo', 'sin_apoyo', 'ayuda_de_marcha', 'dos_manos', 'una_mano')),
    tobillera_kg    numeric(4, 1) check (tobillera_kg between 0 and 20),
    unique (fk_id_capsula, orden)
);
create index if not exists capsula_ejercicios_ejercicio_idx on "CapsulaEjercicios" (fk_id_ejercicio);

drop trigger if exists "Capsulas_modificado_en" on "Capsulas";
create trigger "Capsulas_modificado_en" before update on "Capsulas"
    for each row execute function extensions.moddatetime('modificado_en');

create table if not exists "AsignacionesCapsula" (
    id                 bigint generated always as identity primary key,
    fk_id_capsula      bigint   not null references "Capsulas"(id) on delete restrict,
    fk_id_paciente     bigint   not null references "Pacientes"(id_paciente) on delete cascade,
    fecha_inicio       date     not null,
    fecha_termino      date     not null,
    frecuencia_semanal smallint not null default 3 check (frecuencia_semanal between 1 and 7),
    creado_por         bigint references "Usuarios"(id) on delete restrict,
    creado_en          timestamptz not null default now(),
    modificado_en      timestamptz not null default now(),
    check (fecha_termino >= fecha_inicio),
    constraint asignaciones_sin_solapamiento
        exclude using gist (fk_id_paciente with =, daterange(fecha_inicio, fecha_termino, '[]') with &&)
);
-- La consulta «cápsula vigente de este paciente» es de las más frecuentes del sistema.
create index if not exists asignaciones_paciente_vigencia_idx on "AsignacionesCapsula" (fk_id_paciente, fecha_inicio desc, fecha_termino);

drop trigger if exists "AsignacionesCapsula_modificado_en" on "AsignacionesCapsula";
create trigger "AsignacionesCapsula_modificado_en" before update on "AsignacionesCapsula"
    for each row execute function extensions.moddatetime('modificado_en');

-- ------------------------------------------------------------ funciones
-- p_items: arreglo JSON en el orden final; cada elemento trae fk_id_ejercicio, series, cantidad y, si
-- corresponde, descanso_seg, nivel, apoyo y tobillera_kg. Sin SECURITY DEFINER: corren con los permisos
-- de quien llama (solo service_role puede ejecutarlas).
create or replace function public.guardar_capsula(
    p_id bigint, p_usuario bigint, p_nombre text, p_objetivo text, p_notas text, p_items jsonb
) returns bigint
language plpgsql
set search_path = ''
as $$
declare
    v_id bigint;
begin
    if p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) = 0 then
        raise exception 'La cápsula necesita al menos un ejercicio' using errcode = '22023';
    end if;
    if jsonb_array_length(p_items) > 30 then
        raise exception 'Una cápsula admite hasta 30 ejercicios' using errcode = '22023';
    end if;

    if p_id is null then
        insert into public."Capsulas" (fk_id_usuario, nombre, objetivo, notas)
        values (p_usuario, btrim(p_nombre), p_objetivo, nullif(btrim(coalesce(p_notas, '')), ''))
        returning id into v_id;
    else
        update public."Capsulas"
           set nombre = btrim(p_nombre), objetivo = p_objetivo, notas = nullif(btrim(coalesce(p_notas, '')), '')
         where id = p_id and fk_id_usuario = p_usuario
        returning id into v_id;
        if v_id is null then
            raise exception 'Cápsula no encontrada' using errcode = 'P0002';
        end if;
        delete from public."CapsulaEjercicios" where fk_id_capsula = v_id;
    end if;

    insert into public."CapsulaEjercicios"
        (fk_id_capsula, fk_id_ejercicio, orden, series, cantidad, descanso_seg, nivel, apoyo, tobillera_kg)
    select v_id, (e ->> 'fk_id_ejercicio')::bigint, (ord * 10)::integer, (e ->> 'series')::smallint,
           (e ->> 'cantidad')::smallint, coalesce((e ->> 'descanso_seg')::smallint, 0),
           nullif(e ->> 'nivel', '')::char(1), nullif(e ->> 'apoyo', ''), (e ->> 'tobillera_kg')::numeric
      from jsonb_array_elements(p_items) with ordinality as t(e, ord);
    return v_id;
end;
$$;

create or replace function public.duplicar_capsula(p_id bigint, p_usuario bigint, p_nombre text)
returns bigint
language plpgsql
set search_path = ''
as $$
declare
    v_nuevo bigint;
begin
    insert into public."Capsulas" (fk_id_usuario, nombre, objetivo, notas)
    select fk_id_usuario, left(coalesce(nullif(btrim(p_nombre), ''), nombre || ' (copia)'), 100), objetivo, notas
      from public."Capsulas" where id = p_id and fk_id_usuario = p_usuario
    returning id into v_nuevo;
    if v_nuevo is null then
        raise exception 'Cápsula no encontrada' using errcode = 'P0002';
    end if;
    insert into public."CapsulaEjercicios"
        (fk_id_capsula, fk_id_ejercicio, orden, series, cantidad, descanso_seg, nivel, apoyo, tobillera_kg)
    select v_nuevo, fk_id_ejercicio, orden, series, cantidad, descanso_seg, nivel, apoyo, tobillera_kg
      from public."CapsulaEjercicios" where fk_id_capsula = p_id;
    return v_nuevo;     -- la copia nace sin asignar: no se copia ninguna asignación
end;
$$;

-- ------------------------------------------------------------- permisos
alter table "Capsulas"            enable row level security;
alter table "CapsulaEjercicios"   enable row level security;
alter table "AsignacionesCapsula" enable row level security;
revoke all on "Capsulas", "CapsulaEjercicios", "AsignacionesCapsula" from anon, authenticated;
grant all on "Capsulas", "CapsulaEjercicios", "AsignacionesCapsula" to service_role;
grant usage, select on all sequences in schema public to service_role;

revoke execute on function public.guardar_capsula(bigint, bigint, text, text, text, jsonb) from public, anon, authenticated;
revoke execute on function public.duplicar_capsula(bigint, bigint, text) from public, anon, authenticated;
grant execute on function public.guardar_capsula(bigint, bigint, text, text, text, jsonb) to service_role;
grant execute on function public.duplicar_capsula(bigint, bigint, text) to service_role;
