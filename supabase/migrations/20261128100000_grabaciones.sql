-- Video de los ejercicios: consentimiento por paciente, tabla de grabaciones y bucket privado.
--
-- El navegador graba su propia cámara (sin audio) y sube un archivo por ejercicio; el archivo va a un bucket PRIVADO de Storage
-- ("grabaciones", sin políticas: solo entra el servidor con la clave de servicio) y la fila de "Grabaciones" dice de quién es
-- y cuándo vence (eliminar_en = creado_en + 14 días; ver services/grabaciones.py). Solo se graba a quien tiene
-- "Pacientes".autoriza_video; por defecto nadie. Lo vencido lo borra la purga (flask purgar-grabaciones y, al subir o al
-- listar, a lo más una vez por hora).
--
-- Quién lo ve: SOLO el kinesiólogo del paciente. No usa kinemira.puede_gestionar_paciente porque esa función incluye al
-- administrador; el video de una persona mayor no es de la administración del sistema. Ningún usuario escribe en la tabla:
-- inserta el servidor tras verificar un ticket firmado y borra la purga (permisos de tabla: solo select).
-- Idempotente.

-- --------------------------------------------------------------------------------------------------- consentimiento
alter table "Pacientes" add column if not exists autoriza_video boolean not null default false;
alter table "Pacientes" add column if not exists autoriza_video_en timestamptz;

-- ------------------------------------------------------------------------------------------------------- grabaciones
-- fk_id_paciente:  al borrar la ficha se borran las filas. La aplicación solo da de baja (repositories/pacientes.py) y nunca borra
--                  una ficha; si alguien la borra a mano, antes debe correr la purga o los archivos quedarían en el bucket.
-- fk_id_usuario:   quien grabó (la persona mayor con su cuenta o el kinesiólogo); su cuenta puede desaparecer sin perder la fila.
-- fk_id_ejercicio: restrict, como Registros: un ejercicio con video vigente no se borra (y nunca queda un video sin ejercicio).
-- sesion_camara:   la sesión de cámara que dio el video (única: subir dos veces la misma sesión deja una sola fila).
create table if not exists "Grabaciones" (
    id              bigint generated always as identity primary key,
    fk_id_paciente  bigint      not null references "Pacientes"(id_paciente) on delete cascade,
    fk_id_usuario   bigint      references "Usuarios"(id) on delete set null,
    fk_id_ejercicio bigint      not null references "Ejercicios"(id) on delete restrict,
    sesion_camara   text        not null unique,
    ruta            text        not null unique,
    mime            text        not null check (mime in ('video/webm', 'video/mp4')),
    bytes           integer     not null check (bytes > 0),
    duracion        numeric     check (duracion is null or duracion >= 0),
    creado_en       timestamptz not null default now(),
    eliminar_en     timestamptz not null,
    check (eliminar_en > creado_en)
);
create index if not exists grabaciones_paciente_creado_idx on "Grabaciones" (fk_id_paciente, creado_en desc);
create index if not exists grabaciones_eliminar_en_idx on "Grabaciones" (eliminar_en);     -- la purga busca lo vencido

-- ------------------------------------------------------------------------------------------------------------ acceso
alter table "Grabaciones" enable row level security;
revoke all on "Grabaciones" from anon, authenticated;
grant select on "Grabaciones" to authenticated;          -- sin insert, update ni delete: solo el servicio escribe
grant all on "Grabaciones" to service_role;

-- Kinesiólogo cuyo paciente es p_id (security definer: lee "Pacientes" sin depender de sus políticas; sin recursión de RLS).
create or replace function kinemira.es_kine_del_paciente(p_id bigint) returns boolean
language sql stable security definer set search_path = '' as $$
    select kinemira.es_kinesiologo() and exists (
        select 1 from public."Pacientes" p
         where p.id_paciente = p_id and p.fk_id_kinesiologo = kinemira.usuario_id())
$$;
revoke all on function kinemira.es_kine_del_paciente(bigint) from public;
grant execute on function kinemira.es_kine_del_paciente(bigint) to authenticated, service_role;

drop policy if exists kmr_grabaciones_leer on "Grabaciones";
create policy kmr_grabaciones_leer on "Grabaciones" for select to authenticated
    using (kinemira.es_kine_del_paciente(fk_id_paciente));

-- ---------------------------------------------------------------------------------------------------- bucket privado
-- Sin políticas sobre storage.objects: ni "anon" ni "authenticated" leen ni escriben; el video se sirve por rutas de la
-- aplicación, nunca por una URL del bucket. El tope (50 MiB, el de Storage) y los tipos son una segunda barrera: la
-- aplicación ya limita a GRABACIONES_MAX_MB y a video/webm y video/mp4. Se protege por si la base no trae Storage (Postgres suelto).
do $$
begin
    if to_regclass('storage.buckets') is not null then
        insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
        values ('grabaciones', 'grabaciones', false, 52428800, array['video/webm', 'video/mp4'])
        on conflict (id) do update
            set public = false, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;
    end if;
end $$;
