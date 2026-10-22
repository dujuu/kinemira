-- Auditoría de accesos: quién hizo qué y cuándo sobre datos de pacientes y cuentas.
--
-- Registro de SOLO AGREGAR: la aplicación inserta y consulta, nunca modifica ni
-- borra. Se refuerza en dos capas: se revocan UPDATE/DELETE/TRUNCATE a service_role
-- y un trigger rechaza cualquier UPDATE o DELETE aunque alguien recupere el permiso.
-- No guarda contraseñas, cuerpos de formularios ni parámetros de búsqueda.
-- Retención: purgar o archivar es una operación administrativa deliberada
-- (deshabilitar el trigger), no algo que la aplicación pueda hacer.
-- Idempotente.

create table if not exists "Auditoria" (
    id            bigint generated always as identity primary key,
    ocurrido_en   timestamptz not null default now(),
    usuario_id    integer,
    username      text,
    rol           text,
    accion        text not null,
    metodo        text,
    ruta          text,
    paciente_id   integer,
    estado_http   smallint,
    resultado     text not null check (resultado in ('ok', 'fallido', 'denegado', 'bloqueado', 'error')),
    ip            text,
    agente        text
);

create index if not exists auditoria_ocurrido_en_idx on "Auditoria" (ocurrido_en desc);
create index if not exists auditoria_usuario_idx     on "Auditoria" (usuario_id, ocurrido_en desc);
create index if not exists auditoria_paciente_idx    on "Auditoria" (paciente_id, ocurrido_en desc);

alter table "Auditoria" enable row level security;
revoke all on "Auditoria" from anon, authenticated;
grant select, insert on "Auditoria" to service_role;
revoke update, delete, truncate on "Auditoria" from service_role;
grant usage, select on all sequences in schema public to service_role;

create or replace function auditoria_solo_agregar() returns trigger
language plpgsql as $$
begin
    raise exception 'La tabla Auditoria es de solo agregar (%).', tg_op using errcode = '42501';
end;
$$;

drop trigger if exists auditoria_inmutable on "Auditoria";
create trigger auditoria_inmutable
    before update or delete on "Auditoria"
    for each row execute function auditoria_solo_agregar();

drop trigger if exists auditoria_sin_truncate on "Auditoria";
create trigger auditoria_sin_truncate
    before truncate on "Auditoria"
    for each statement execute function auditoria_solo_agregar();
