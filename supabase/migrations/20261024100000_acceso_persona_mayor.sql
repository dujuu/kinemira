-- HU-12: acceso de la persona mayor (rol «Paciente»).
--
--  * La cuenta de una persona mayor es una fila de `Usuarios` con rol «Paciente» vinculada a su ficha
--    (`fk_id_paciente`, única): solo alcanza sus propios datos. La crea el kinesiólogo desde la ficha, no el
--    administrador. Su contraseña es un valor aleatorio que nadie conoce: el único camino de entrada es el código.
--  * Entra con un CÓDIGO PERSONAL (10 caracteres sin letras ambiguas, también como enlace) en vez de usuario y
--    contraseña: sin segundo factor, por decisión registrada en el documento de requisitos (RFN-2). De cada código
--    solo se guarda su huella (HMAC con una clave del servidor), nunca el código; caduca, se puede revocar y
--    regenerar, y solo hay uno activo por paciente.
-- Idempotente.

alter table "Usuarios" drop constraint if exists "Usuarios_rol_check";
alter table "Usuarios" add constraint "Usuarios_rol_check" check (rol in ('Administrador', 'Kinesiologo', 'Paciente'));

alter table "Usuarios" add column if not exists fk_id_paciente bigint references "Pacientes"(id_paciente) on delete cascade;
create unique index if not exists usuarios_paciente_uidx on "Usuarios" (fk_id_paciente) where fk_id_paciente is not null;
alter table "Usuarios" drop constraint if exists usuarios_rol_paciente_chk;
alter table "Usuarios" add constraint usuarios_rol_paciente_chk check ((rol = 'Paciente') = (fk_id_paciente is not null));

create table if not exists "AccesosPaciente" (
    id             bigint generated always as identity primary key,
    fk_id_paciente bigint      not null references "Pacientes"(id_paciente) on delete cascade,
    huella         text        not null unique check (char_length(huella) = 64),
    creado_por     bigint      references "Usuarios"(id) on delete restrict,
    creado_en      timestamptz not null default now(),
    expira_en      timestamptz not null,
    revocado_en    timestamptz,
    ultimo_uso     timestamptz,
    check (expira_en > creado_en)
);
-- Un solo código activo por paciente (regenerar revoca el anterior).
create unique index if not exists accesos_paciente_activo_uidx on "AccesosPaciente" (fk_id_paciente) where revocado_en is null;

alter table "AccesosPaciente" enable row level security;
revoke all on "AccesosPaciente" from anon, authenticated;
grant all on "AccesosPaciente" to service_role;
grant usage, select on all sequences in schema public to service_role;
