-- Seguridad de datos: cierra el acceso directo a la base desde las claves públicas.
--
-- Antes, RLS estaba deshabilitado y "anon" tenía todos los permisos: cualquiera
-- con la anon key (pública por diseño) podía leer o escribir pacientes y
-- sesiones por PostgREST sin pasar por la aplicación. Ahora todas las tablas
-- tienen RLS activo y sin políticas (denegar todo), y se revocan los permisos
-- de "anon" y "authenticated". La aplicación accede con la clave service_role,
-- que vive solo en el servidor (SUPABASE_SERVICE_ROLE_KEY) y omite RLS.
-- Idempotente.

alter table "Limitaciones" enable row level security;
alter table "Usuarios"     enable row level security;
alter table "Pacientes"    enable row level security;
alter table "Ejercicios"   enable row level security;
alter table "Sesiones"     enable row level security;
alter table "Rutinas"      enable row level security;
alter table "Registros"    enable row level security;

revoke all on all tables    in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
alter default privileges in schema public revoke all on tables    from anon, authenticated;
alter default privileges in schema public revoke all on sequences from anon, authenticated;

-- service_role omite RLS pero necesita permisos de tabla.
grant usage on schema public to service_role;
grant all on all tables    in schema public to service_role;
grant all on all sequences in schema public to service_role;
alter default privileges in schema public grant all on tables    to service_role;
alter default privileges in schema public grant all on sequences to service_role;
