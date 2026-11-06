-- HU-11: qué ejercicios NO son aptos para qué limitación. Es una definición CLÍNICA: la tabla nace VACÍA y la llena el
-- administrador con lo que defina el cliente (kinesiólogo); el equipo no inventa incompatibilidades. La advertencia que la usa
-- informa pero nunca bloquea (la decisión clínica es del profesional).
-- Idempotente.

create table if not exists "EjercicioIncompatibilidades" (
    fk_id_ejercicio  bigint not null references "Ejercicios"(id) on delete cascade,
    fk_id_limitacion bigint not null references "Limitaciones"(id) on delete cascade,
    motivo           text   check (motivo is null or length(motivo) <= 200),
    definido_por     bigint references "Usuarios"(id) on delete set null,
    creado_en        timestamptz not null default now(),
    primary key (fk_id_ejercicio, fk_id_limitacion)
);
create index if not exists incompatibilidades_por_limitacion on "EjercicioIncompatibilidades" (fk_id_limitacion);

alter table "EjercicioIncompatibilidades" enable row level security;
revoke all on "EjercicioIncompatibilidades" from anon, authenticated;
grant select on "EjercicioIncompatibilidades" to authenticated;
grant all on "EjercicioIncompatibilidades" to service_role;

drop policy if exists kmr_incompatibilidades_leer on "EjercicioIncompatibilidades";
create policy kmr_incompatibilidades_leer on "EjercicioIncompatibilidades" for select to authenticated using (true);

-- Reemplaza TODAS las incompatibilidades de un ejercicio de una vez (o quedan las nuevas o quedan las anteriores).
-- Solo la ejecuta el administrador: comprueba su rol con el JWT dentro de la función (security definer, porque la tabla no
-- admite escrituras directas de ninguna identidad de usuario).
create or replace function public.definir_incompatibilidades(p_ejercicio bigint, p_items jsonb, p_usuario bigint)
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
    n integer;
begin
    if not kinemira.es_admin() then
        raise exception 'Solo el administrador define incompatibilidades' using errcode = '42501';
    end if;
    if p_items is null or jsonb_typeof(p_items) <> 'array' then
        raise exception 'Lista de incompatibilidades no válida' using errcode = '22023';
    end if;
    delete from public."EjercicioIncompatibilidades" where fk_id_ejercicio = p_ejercicio;
    insert into public."EjercicioIncompatibilidades" (fk_id_ejercicio, fk_id_limitacion, motivo, definido_por)
    select p_ejercicio, (e ->> 'fk_id_limitacion')::bigint, nullif(btrim(e ->> 'motivo'), ''), p_usuario
      from jsonb_array_elements(p_items) as t(e);
    get diagnostics n = row_count;
    return n;
end;
$$;

revoke all on function public.definir_incompatibilidades(bigint, jsonb, bigint) from public;
grant execute on function public.definir_incompatibilidades(bigint, jsonb, bigint) to authenticated, service_role;
