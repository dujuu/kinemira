-- Esquema de Adult-Trainer / GerontoApp-Modular, reconstruido a partir de
-- los campos que usan app/models.py y app/controllers.py, ya que el
-- proyecto original de Supabase (creado en 2023 por los autores) dejó de
-- estar disponible (dominio sin resolución DNS, ver docs/registro_cambios.md).
--
-- Nota de seguridad (heredada, ver diagnóstico D3): el login compara
-- contraseñas en texto plano (`usuarioData["password"] == password` en
-- app/controllers.py), así que aquí también se guardan en texto plano
-- para no romper esa lógica. No usar este esquema tal cual en producción.

create table "Limitaciones" (
    id bigint generated always as identity primary key,
    silla_de_ruedas boolean not null default false,
    sin_brazos boolean not null default false
);

create table "Usuarios" (
    id bigint generated always as identity primary key,
    username text not null unique,
    password text not null,
    rol text not null check (rol in ('Administrador', 'Kinesiologo')),
    nombre_completo text not null
);

create table "Pacientes" (
    id_paciente bigint generated always as identity primary key,
    fk_id_kinesiologo bigint not null references "Usuarios"(id) on delete cascade,
    fk_id_limitacion bigint references "Limitaciones"(id),
    fecha_nacimiento date,
    nombre_completo text not null,
    genero text,
    peso numeric,
    estatura numeric
);

create table "Ejercicios" (
    id bigint generated always as identity primary key,
    fk_id_usuario bigint references "Usuarios"(id),
    fk_id_limitacion bigint references "Limitaciones"(id),
    tipo text,
    dificultad text,
    equipamiento text,
    grupo_muscular text,
    descripcion text,
    link_video text,
    nombre text not null
);

create table "Sesiones" (
    id bigint generated always as identity primary key,
    fk_id_paciente bigint not null references "Pacientes"(id_paciente) on delete cascade,
    fecha date,
    objetivo text,
    evaluacion text,
    comentarios text
);

create table "Rutinas" (
    id bigint generated always as identity primary key,
    fk_id_paciente bigint not null references "Pacientes"(id_paciente) on delete cascade,
    titulo text not null,
    objetivo text,
    duracion text,
    notas text
);

create table "Registros" (
    id bigint generated always as identity primary key,
    fk_id_sesion bigint references "Sesiones"(id) on delete cascade,
    fk_id_ejercicio bigint references "Ejercicios"(id),
    serie integer,
    repeticiones integer,
    peso numeric,
    duracion numeric,
    comentarios text,
    esfuerzo_percibido integer,
    evaluacion text
);

-- RLS deshabilitado y permisos abiertos al rol "anon" para reproducir el
-- comportamiento original (la app usaba la anon key directamente para
-- todo el CRUD, sin autenticación a nivel de Postgres). Para un
-- despliegue real habría que habilitar RLS y escribir políticas por rol.
alter table "Limitaciones" disable row level security;
alter table "Usuarios" disable row level security;
alter table "Pacientes" disable row level security;
alter table "Ejercicios" disable row level security;
alter table "Sesiones" disable row level security;
alter table "Rutinas" disable row level security;
alter table "Registros" disable row level security;

grant usage on schema public to anon, authenticated;
grant all on all tables in schema public to anon, authenticated;
grant all on all sequences in schema public to anon, authenticated;
alter default privileges in schema public grant all on tables to anon, authenticated;
alter default privileges in schema public grant all on sequences to anon, authenticated;
