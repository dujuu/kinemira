-- HU-30: control de acceso por fila con políticas por rol.
--
-- Hasta aquí todas las tablas tenían RLS activo SIN políticas (denegar todo) y solo entraba la clave de servicio. Ahora el
-- servidor firma por petición un JWT con la identidad de quien la hace (ver app/repositories/identidad.py) y la base aplica
-- sus propias reglas: si una ruta de la aplicación olvidara un permiso, la base igual lo negaría.
--
--   Paciente (persona mayor)  sus datos, la cápsula que le asignaron, su historial de la cápsula.
--   Kinesiólogo               sus pacientes (y todo lo que cuelga de ellos) y SUS cápsulas (son privadas).
--   Administrador             las cuentas, la biblioteca de ejercicios, la auditoría y, como en la aplicación, la ficha de
--                             todo paciente; NO las cápsulas (son del kinesiólogo que las creó).
--   anon                      nada.
--
-- Claims que firma el servidor: role='authenticated', uid (Usuarios.id), rol, pid (Usuarios.fk_id_paciente; solo el Paciente).
-- La clave de servicio (service_role) omite RLS y queda para lo que ocurre antes de saber quién es (ingreso, código de la
-- persona mayor), la auditoría y los datos que el servidor guarda tras verificar un token firmado (registros de las series).
-- Idempotente.

create schema if not exists kinemira;
revoke all on schema kinemira from public;
grant usage on schema kinemira to authenticated, service_role;

-- ------------------------------------------------------------------ identidad (sale del JWT, no se consulta)
create or replace function kinemira.claim(nombre text) returns text
language sql stable parallel safe set search_path = '' as $$
    select nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> nombre
$$;

create or replace function kinemira.usuario_id() returns bigint
language sql stable parallel safe set search_path = '' as $$
    select nullif(kinemira.claim('uid'), '')::bigint
$$;

create or replace function kinemira.paciente_id() returns bigint
language sql stable parallel safe set search_path = '' as $$
    select nullif(kinemira.claim('pid'), '')::bigint
$$;

create or replace function kinemira.rol() returns text
language sql stable parallel safe set search_path = '' as $$
    select kinemira.claim('rol')
$$;

create or replace function kinemira.es_admin() returns boolean
language sql stable parallel safe set search_path = '' as $$
    select coalesce(kinemira.rol() = 'Administrador', false)
$$;

create or replace function kinemira.es_kinesiologo() returns boolean
language sql stable parallel safe set search_path = '' as $$
    select coalesce(kinemira.rol() = 'Kinesiologo', false)
$$;

-- ----------------------------------------------- alcance sobre pacientes y cápsulas (security definer: sin recursión de RLS)
create or replace function kinemira.puede_gestionar_paciente(p_id bigint) returns boolean
language sql stable security definer set search_path = '' as $$
    select kinemira.es_admin()
        or (kinemira.es_kinesiologo() and exists (
                select 1 from public."Pacientes" p
                 where p.id_paciente = p_id and p.fk_id_kinesiologo = kinemira.usuario_id()))
$$;

create or replace function kinemira.puede_ver_paciente(p_id bigint) returns boolean
language sql stable security definer set search_path = '' as $$
    select kinemira.puede_gestionar_paciente(p_id)
        or (kinemira.rol() = 'Paciente' and kinemira.paciente_id() = p_id)
$$;

create or replace function kinemira.puede_gestionar_rutina(p_id bigint) returns boolean
language sql stable security definer set search_path = '' as $$
    select exists (select 1 from public."Rutinas" r
                    where r.id = p_id and kinemira.puede_gestionar_paciente(r.fk_id_paciente))
$$;

create or replace function kinemira.es_capsula_propia(p_id bigint) returns boolean
language sql stable security definer set search_path = '' as $$
    select kinemira.es_kinesiologo() and exists (
        select 1 from public."Capsulas" c where c.id = p_id and c.fk_id_usuario = kinemira.usuario_id())
$$;

create or replace function kinemira.capsula_asignada_a_mi(p_id bigint) returns boolean
language sql stable security definer set search_path = '' as $$
    select kinemira.rol() = 'Paciente' and exists (
        select 1 from public."AsignacionesCapsula" a where a.fk_id_capsula = p_id and a.fk_id_paciente = kinemira.paciente_id())
$$;

grant execute on all functions in schema kinemira to authenticated, service_role;

-- ----------------------------------------------------------------------------------------------- permisos de tabla
-- Mínimos: la política decide QUÉ filas; el permiso de tabla decide QUÉ operaciones existen para el rol.
grant select                         on "Limitaciones", "Ejercicios", "EjercicioNiveles"                        to authenticated;
grant insert, update, delete         on "Limitaciones", "Ejercicios"                                            to authenticated;
-- Usuarios: la contraseña (password) NUNCA se puede leer con una identidad de usuario; las altas y cambios de cuentas las
-- hace el servidor con la clave de servicio, tras verificar el rol en la ruta.
grant select (id, username, rol, nombre_completo, activo, creado_en, ultimo_acceso, debe_cambiar_password,
              modificado_en, fk_id_paciente)                                                                    on "Usuarios" to authenticated;
grant select, insert, update         on "Pacientes"                                                             to authenticated;
grant select, insert, update, delete on "Sesiones", "Rutinas", "RutinaEjercicios"                               to authenticated;
grant select                         on "Registros"                                                             to authenticated;
grant select, insert, update, delete on "Capsulas", "CapsulaEjercicios", "AsignacionesCapsula", "AccesosPaciente" to authenticated;
grant select                         on "Auditoria"                                                             to authenticated;
grant usage, select on all sequences in schema public to authenticated;
grant execute on function public.guardar_capsula(bigint, bigint, text, text, text, jsonb) to authenticated;
grant execute on function public.duplicar_capsula(bigint, bigint, text) to authenticated;

-- -------------------------------------------------------------------------------------------------------- políticas
-- Se recrean siempre (idempotente): primero se borran las de esta migración.
do $$
declare
    p record;
begin
    for p in select policyname, tablename from pg_policies where schemaname = 'public' and policyname like 'kmr\_%' loop
        execute format('drop policy %I on public.%I', p.policyname, p.tablename);
    end loop;
end $$;

create policy kmr_limitaciones_leer on "Limitaciones" for select to authenticated using (true);
create policy kmr_limitaciones_insertar on "Limitaciones" for insert to authenticated with check (kinemira.es_admin());
create policy kmr_limitaciones_modificar on "Limitaciones" for update to authenticated
    using (kinemira.es_admin()) with check (kinemira.es_admin());
create policy kmr_limitaciones_borrar on "Limitaciones" for delete to authenticated using (kinemira.es_admin());

create policy kmr_ejercicios_leer on "Ejercicios" for select to authenticated using (true);
create policy kmr_ejercicios_insertar on "Ejercicios" for insert to authenticated with check (kinemira.es_admin());
create policy kmr_ejercicios_modificar on "Ejercicios" for update to authenticated
    using (kinemira.es_admin()) with check (kinemira.es_admin());
create policy kmr_ejercicios_borrar on "Ejercicios" for delete to authenticated using (kinemira.es_admin());

create policy kmr_niveles_leer on "EjercicioNiveles" for select to authenticated using (true);

create policy kmr_usuarios_leer on "Usuarios" for select to authenticated
    using (kinemira.es_admin() or id = kinemira.usuario_id());

-- Pacientes y Capsulas se evalúan por las COLUMNAS de la propia fila (no consultando la tabla): con INSERT ... RETURNING la
-- fila recién creada aún no es visible para una función que consulta la tabla, y la política de lectura fallaría.
create policy kmr_pacientes_leer on "Pacientes" for select to authenticated
    using (kinemira.es_admin()
           or (kinemira.es_kinesiologo() and fk_id_kinesiologo = kinemira.usuario_id())
           or (kinemira.rol() = 'Paciente' and id_paciente = kinemira.paciente_id()));
create policy kmr_pacientes_insertar on "Pacientes" for insert to authenticated
    with check (kinemira.es_admin() or (kinemira.es_kinesiologo() and fk_id_kinesiologo = kinemira.usuario_id()));
create policy kmr_pacientes_modificar on "Pacientes" for update to authenticated
    using (kinemira.es_admin() or (kinemira.es_kinesiologo() and fk_id_kinesiologo = kinemira.usuario_id()))
    with check (kinemira.es_admin() or (kinemira.es_kinesiologo() and fk_id_kinesiologo = kinemira.usuario_id()));

create policy kmr_sesiones_todo on "Sesiones" for all to authenticated
    using (kinemira.puede_gestionar_paciente(fk_id_paciente)) with check (kinemira.puede_gestionar_paciente(fk_id_paciente));
create policy kmr_rutinas_todo on "Rutinas" for all to authenticated
    using (kinemira.puede_gestionar_paciente(fk_id_paciente)) with check (kinemira.puede_gestionar_paciente(fk_id_paciente));
create policy kmr_rutina_ejercicios_todo on "RutinaEjercicios" for all to authenticated
    using (kinemira.puede_gestionar_rutina(fk_id_rutina)) with check (kinemira.puede_gestionar_rutina(fk_id_rutina));

create policy kmr_registros_leer on "Registros" for select to authenticated
    using (kinemira.puede_ver_paciente(fk_id_paciente));

create policy kmr_capsulas_leer on "Capsulas" for select to authenticated
    using ((kinemira.es_kinesiologo() and fk_id_usuario = kinemira.usuario_id()) or kinemira.capsula_asignada_a_mi(id));
create policy kmr_capsulas_insertar on "Capsulas" for insert to authenticated
    with check (kinemira.es_kinesiologo() and fk_id_usuario = kinemira.usuario_id());
create policy kmr_capsulas_modificar on "Capsulas" for update to authenticated
    using (kinemira.es_kinesiologo() and fk_id_usuario = kinemira.usuario_id())
    with check (kinemira.es_kinesiologo() and fk_id_usuario = kinemira.usuario_id());
create policy kmr_capsulas_borrar on "Capsulas" for delete to authenticated
    using (kinemira.es_kinesiologo() and fk_id_usuario = kinemira.usuario_id());

create policy kmr_capsula_ejercicios_leer on "CapsulaEjercicios" for select to authenticated
    using (kinemira.es_capsula_propia(fk_id_capsula) or kinemira.capsula_asignada_a_mi(fk_id_capsula));
create policy kmr_capsula_ejercicios_escribir on "CapsulaEjercicios" for all to authenticated
    using (kinemira.es_capsula_propia(fk_id_capsula)) with check (kinemira.es_capsula_propia(fk_id_capsula));

create policy kmr_asignaciones_leer on "AsignacionesCapsula" for select to authenticated
    using (kinemira.puede_ver_paciente(fk_id_paciente));
create policy kmr_asignaciones_escribir on "AsignacionesCapsula" for all to authenticated
    using (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente))
    with check (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente)
                and kinemira.es_capsula_propia(fk_id_capsula));

create policy kmr_accesos_todo on "AccesosPaciente" for all to authenticated
    using (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente))
    with check (kinemira.es_kinesiologo() and kinemira.puede_gestionar_paciente(fk_id_paciente));

create policy kmr_auditoria_leer on "Auditoria" for select to authenticated using (kinemira.es_admin());
