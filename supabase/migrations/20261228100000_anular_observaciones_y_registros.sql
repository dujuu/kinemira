-- Anular (no borrar) una observación o una evaluación que quedó en la ficha equivocada.
--
-- Hasta ahora no había forma de corregirlo: la observación y el resultado seguían contando como de ese paciente para siempre. Anular deja
-- la fila intacta y a la vista, con quién la anuló, cuándo y por qué; desde ahí ya no cuenta en evolución, adherencia, sugerencias ni reportes.
--
-- Solo el kinesiólogo a cargo del paciente, una sola vez y a su nombre: el permiso alcanza ÚNICAMENTE a las tres columnas de la anulación
-- (nadie puede editar el texto ni el resultado) y la política solo deja tocar filas sin anular, así que tampoco se puede deshacer.
-- Aplicar ANTES de publicar la versión de la aplicación que la usa (sus consultas filtran por anulada_en). Idempotente.

do $$
declare
    t text;
begin
    foreach t in array array['Observaciones', 'Registros'] loop
        execute format('alter table public.%I add column if not exists anulada_en timestamptz', t);
        execute format('alter table public.%I add column if not exists anulada_por bigint references public."Usuarios"(id) on delete set null', t);
        execute format('alter table public.%I add column if not exists motivo_anulacion text', t);
        execute format('alter table public.%I drop constraint if exists %I', t, lower(t) || '_anulacion_chk');
        execute format('alter table public.%I add constraint %I check (
            (anulada_en is null and motivo_anulacion is null)
            or (anulada_en is not null and motivo_anulacion is not null and length(btrim(motivo_anulacion)) between 1 and 200))',
            t, lower(t) || '_anulacion_chk');
        execute format('grant update (anulada_en, anulada_por, motivo_anulacion) on public.%I to authenticated', t);
        execute format('drop policy if exists %I on public.%I', 'kmr_' || lower(t) || '_anular', t);
        execute format('create policy %I on public.%I for update to authenticated
            using (anulada_en is null and kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente))
            with check (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente)
                        and anulada_por = kinemira.usuario_id()
                        and anulada_en between now() - interval ''5 minutes'' and now() + interval ''5 minutes'')',
            'kmr_' || lower(t) || '_anular', t);
    end loop;
end $$;

-- La última actividad (HU-24) no cuenta lo anulado.
create or replace function public.ultima_actividad_de(p_ids bigint[])
returns table (fk_id_paciente bigint, ultima timestamptz)
language sql
stable
set search_path = ''
as $$
    select r.fk_id_paciente, max(coalesce(r.finalizado_en, r.iniciado_en)) as ultima
      from public."Registros" r
     where r.fk_id_paciente = any (p_ids) and r.anulada_en is null
     group by r.fk_id_paciente
$$;

revoke all on function public.ultima_actividad_de(bigint[]) from public;
grant execute on function public.ultima_actividad_de(bigint[]) to authenticated, service_role;
