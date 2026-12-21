-- Editar una cápsula que un paciente está usando ya no le borra el avance.
--
-- guardar_capsula borraba TODOS los ejercicios de la cápsula y los volvía a insertar: cada edición les cambiaba el id. Los
-- resultados guardados apuntan al ejercicio de la cápsula (Registros.fk_id_item_capsula, «on delete set null»), así que al
-- guardar quedaban sin vínculo y el avance de hoy del paciente (qué series ya hizo) se reiniciaba; además, el token de una serie
-- a medias apuntaba a un id que ya no existía.
-- Ahora cada ejercicio nuevo se empareja con uno existente del MISMO ejercicio de la biblioteca (el 1.º con el 1.º, el 2.º con el
-- 2.º si está repetido): ese conserva su id y solo cambia su posición y su dosis. Lo que sobra se borra y lo que falta se agrega.
-- Misma firma y mismo resultado que antes. Idempotente (create or replace).

create or replace function public.guardar_capsula(
    p_id bigint, p_usuario bigint, p_nombre text, p_objetivo text, p_notas text, p_items jsonb
) returns bigint
language plpgsql
set search_path = ''
as $$
declare
    v_id bigint;
    v_item bigint;
    r record;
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
        -- El orden es único por cápsula: se aparta el actual para poder reordenar sin chocar consigo mismo.
        update public."CapsulaEjercicios" set orden = orden + 1000000 where fk_id_capsula = v_id;
    end if;

    -- Cada ejercicio de la lista nueva toma al primer existente (aún sin reclamar) del mismo ejercicio de la biblioteca: conserva su id
    -- y cambia de posición y de dosis. Si no hay ninguno, se agrega. Los existentes sin reclamar conservan el orden apartado.
    for r in
        select (e ->> 'fk_id_ejercicio')::bigint as ejercicio, (ord * 10)::integer as posicion, (e ->> 'series')::smallint as series,
               (e ->> 'cantidad')::smallint as cantidad, coalesce((e ->> 'descanso_seg')::smallint, 0) as descanso_seg,
               nullif(e ->> 'nivel', '')::char(1) as nivel, nullif(e ->> 'apoyo', '') as apoyo,
               (e ->> 'tobillera_kg')::numeric as tobillera_kg
          from jsonb_array_elements(p_items) with ordinality as t(e, ord)
         order by ord
    loop
        select id into v_item from public."CapsulaEjercicios"
         where fk_id_capsula = v_id and fk_id_ejercicio = r.ejercicio and orden >= 1000000
         order by orden, id limit 1;
        if v_item is not null then
            update public."CapsulaEjercicios"
               set orden = r.posicion, series = r.series, cantidad = r.cantidad, descanso_seg = r.descanso_seg,
                   nivel = r.nivel, apoyo = r.apoyo, tobillera_kg = r.tobillera_kg
             where id = v_item;
        else
            insert into public."CapsulaEjercicios"
                (fk_id_capsula, fk_id_ejercicio, orden, series, cantidad, descanso_seg, nivel, apoyo, tobillera_kg)
            values (v_id, r.ejercicio, r.posicion, r.series, r.cantidad, r.descanso_seg, r.nivel, r.apoyo, r.tobillera_kg);
        end if;
    end loop;
    -- Los que nadie reclamó (se quitaron de la cápsula) se borran.
    delete from public."CapsulaEjercicios" where fk_id_capsula = v_id and orden >= 1000000;
    return v_id;
end;
$$;
