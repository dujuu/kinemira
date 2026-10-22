-- HU-07: búsqueda de ejercicios sin distinguir mayúsculas ni acentos, con índice de apoyo.
--
-- Se usan las extensiones estándar de Postgres: `unaccent` (quita acentos) y `pg_trgm` (índice de
-- trigramas para coincidencias parciales con `ilike '%texto%'`). Con el volumen de la biblioteca no
-- se justifica búsqueda de texto completo. `unaccent` no es inmutable, así que se envuelve en una
-- función inmutable (patrón documentado) para poder usarla en una columna generada. La aplicación
-- normaliza el texto buscado igual (minúsculas y sin tildes) y compara contra `busqueda`. Idempotente.

create extension if not exists unaccent with schema extensions;
create extension if not exists pg_trgm with schema extensions;

create or replace function public.f_unaccent(texto text) returns text
    language sql immutable parallel safe strict
    set search_path = ''
    as $$ select extensions.unaccent('extensions.unaccent'::regdictionary, texto) $$;

alter table "Ejercicios" add column if not exists busqueda text
    generated always as (lower(public.f_unaccent(nombre || ' ' || coalesce(grupo_muscular, '')))) stored;

create index if not exists ejercicios_busqueda_trgm_idx on "Ejercicios" using gin (busqueda extensions.gin_trgm_ops);
create index if not exists ejercicios_tipo_idx on "Ejercicios" (tipo);
