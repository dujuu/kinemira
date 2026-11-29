-- Quién puede mover la autorización de video de un paciente ("Pacientes".autoriza_video y autoriza_video_en).
--
-- Es el consentimiento que permite grabar, así que solo lo decide el kinesiólogo DUEÑO del paciente. Las políticas de "Pacientes"
-- (kmr_pacientes_insertar / kmr_pacientes_modificar) también dejan pasar al administrador porque él gestiona fichas, y los permisos de
-- tabla no distinguen columnas: con su propio JWT, directo contra la API, el administrador podía encender, apagar o dar de alta un
-- paciente ya autorizado. La aplicación nunca se lo permite (pacientes.nuevo y pacientes.editar son solo del kinesiólogo), pero la base
-- no debe depender de eso.
--
-- El disparador solo mira las identidades de usuario ('anon', 'authenticated'): el servidor con la clave de servicio ('service_role') y las
-- migraciones ('postgres') pasan. A esas dos identidades solo les exige, para tocar la casilla:
--   * ser kinesiólogo (kinemira.es_kinesiologo()) y
--   * ser el dueño de la ficha (fk_id_kinesiologo = kinemira.usuario_id()).
-- Cambiar cualquier otra columna (nombre, reasignar al kinesiólogo, dar de baja) no se toca. Una persona mayor, otro kinesiólogo o un
-- anónimo ya no llegan a la fila por las políticas; esto cierra el caso del administrador. Idempotente.

create or replace function kinemira.proteger_autorizacion_de_video() returns trigger
language plpgsql set search_path = '' as $$
begin
    if current_user in ('anon', 'authenticated') then
        if tg_op = 'INSERT' then
            if (new.autoriza_video or new.autoriza_video_en is not null)
               and not (kinemira.es_kinesiologo() and new.fk_id_kinesiologo = kinemira.usuario_id()) then
                raise exception 'Solo el kinesiologo del paciente puede autorizar el video' using errcode = '42501';
            end if;
        elsif (new.autoriza_video is distinct from old.autoriza_video
               or new.autoriza_video_en is distinct from old.autoriza_video_en)
              and not (kinemira.es_kinesiologo() and old.fk_id_kinesiologo = kinemira.usuario_id()) then
            raise exception 'Solo el kinesiologo del paciente puede cambiar la autorizacion de video' using errcode = '42501';
        end if;
    end if;
    return new;
end $$;

drop trigger if exists pacientes_autorizacion_de_video on "Pacientes";
create trigger pacientes_autorizacion_de_video before insert or update on "Pacientes"
    for each row execute function kinemira.proteger_autorizacion_de_video();
