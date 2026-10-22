-- HU-24: ultima actividad de varios pacientes en una sola consulta (la lista del kinesiologo marca a quien lleva dias sin entrenar).
--
-- PostgREST no agrupa: pedir el ultimo registro de cada paciente obligaria a una consulta por fila o a traer todo el historial.
-- La funcion corre con los permisos de QUIEN LA LLAMA (security invoker, el valor por defecto): la politica de lectura de
-- "Registros" decide que pacientes ve cada quien, asi que pedir el id de un paciente ajeno devuelve nada. Usa el indice
-- registros_paciente_fecha_idx. Idempotente.

create or replace function public.ultima_actividad_de(p_ids bigint[])
returns table (fk_id_paciente bigint, ultima timestamptz)
language sql
stable
set search_path = ''
as $$
    select r.fk_id_paciente, max(coalesce(r.finalizado_en, r.iniciado_en)) as ultima
      from public."Registros" r
     where r.fk_id_paciente = any (p_ids)
     group by r.fk_id_paciente
$$;

revoke all on function public.ultima_actividad_de(bigint[]) from public;
grant execute on function public.ultima_actividad_de(bigint[]) to authenticated, service_role;
