-- Perfil de usuarios: estado, trazabilidad y cambio de contraseña obligatorio.
--
-- Migración suave: no modifica ni invalida las contraseñas existentes. Las
-- legadas en texto plano se re-hashean solas en el primer login correcto, o
-- todas de una vez con `python scripts/hash_seed.py --apply`.
-- Idempotente: se puede ejecutar más de una vez.

alter table "Usuarios" add column if not exists activo boolean not null default true;
alter table "Usuarios" add column if not exists creado_en timestamptz not null default now();
alter table "Usuarios" add column if not exists ultimo_acceso timestamptz;
alter table "Usuarios" add column if not exists debe_cambiar_password boolean not null default false;
