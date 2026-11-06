-- HU-25: observaciones fechadas sobre el paciente y ajuste del plan sin perder el historial.
--
-- Observaciones: notas clínicas del kinesiólogo, fechadas; son un registro (no se editan ni se borran desde la aplicación; se
-- borran con la ficha del paciente, igual que sus sesiones). Solo las ve y las escribe su kinesiólogo.
--
-- ajustar_plan: la cápsula vigente se COPIA (la original queda intacta, con los ejercicios a los que apuntan los resultados ya
-- guardados), la asignación vieja se CIERRA por fecha (hoy) y la copia se asigna desde mañana. Todo en una transacción: o queda
-- el plan nuevo funcionando o queda el viejo como estaba. Se ejecuta con los permisos de quien llama (RLS aplica).
-- Idempotente.

create table if not exists "Observaciones" (
    id            bigint generated always as identity primary key,
    fk_id_paciente bigint not null references "Pacientes"(id_paciente) on delete cascade,
    fk_id_usuario bigint not null references "Usuarios"(id) on delete restrict,
    fecha         date   not null default (now() at time zone 'America/Santiago')::date,
    texto         text   not null check (length(btrim(texto)) between 1 and 1000),
    creado_en     timestamptz not null default now()
);
create index if not exists observaciones_paciente_fecha on "Observaciones" (fk_id_paciente, fecha desc, id desc);

alter table "Observaciones" enable row level security;
revoke all on "Observaciones" from anon, authenticated;
grant select, insert on "Observaciones" to authenticated;
grant all on "Observaciones" to service_role;

drop policy if exists kmr_observaciones_leer on "Observaciones";
drop policy if exists kmr_observaciones_insertar on "Observaciones";
create policy kmr_observaciones_leer on "Observaciones" for select to authenticated
    using (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente));
create policy kmr_observaciones_insertar on "Observaciones" for insert to authenticated
    with check (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente)
                and fk_id_usuario = kinemira.usuario_id());

create or replace function public.ajustar_plan(p_asignacion bigint, p_usuario bigint, p_nombre text, p_hoy date)
returns table (id_capsula bigint, id_asignacion bigint)
language plpgsql
set search_path = ''
as $$
declare
    a record;
    v_capsula bigint;
    v_asignacion bigint;
    v_inicio date := p_hoy + 1;
    v_termino date;
begin
    select * into a from public."AsignacionesCapsula" where id = p_asignacion for update;
    if not found or a.fecha_inicio > p_hoy or a.fecha_termino < p_hoy then
        raise exception 'La asignación no está vigente' using errcode = 'P0002';
    end if;
    v_capsula := public.duplicar_capsula(a.fk_id_capsula, p_usuario, p_nombre);
    v_termino := greatest(a.fecha_termino, v_inicio + 6);          -- al menos una semana para la cápsula ajustada
    update public."AsignacionesCapsula" set fecha_termino = p_hoy where id = a.id;
    insert into public."AsignacionesCapsula" (fk_id_capsula, fk_id_paciente, fecha_inicio, fecha_termino, frecuencia_semanal, creado_por)
    values (v_capsula, a.fk_id_paciente, v_inicio, v_termino, a.frecuencia_semanal, p_usuario)
    returning id into v_asignacion;
    return query select v_capsula, v_asignacion;
end;
$$;

revoke all on function public.ajustar_plan(bigint, bigint, text, date) from public;
grant execute on function public.ajustar_plan(bigint, bigint, text, date) to authenticated, service_role;
