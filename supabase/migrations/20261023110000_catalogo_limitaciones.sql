-- HU-06: la limitación física pasa de dos casillas de sí/no a un catálogo ampliable.
--
-- Antes: "Limitaciones" = (silla_de_ruedas, sin_brazos); agregar una tercera obligaba a migrar el
-- esquema, y el alta de pacientes guardaba siempre el mismo valor fijo. Ahora cada fila tiene
-- nombre y descripción: se amplía con un INSERT, sin tocar el esquema. Los datos existentes se
-- traspasan por nombre y los ids no cambian (los pacientes siguen apuntando a la misma fila).
-- Idempotente.

alter table "Limitaciones" add column if not exists nombre text;
alter table "Limitaciones" add column if not exists descripcion text;
alter table "Limitaciones" add column if not exists activa boolean not null default true;

do $$
begin
    if exists (select 1 from information_schema.columns
               where table_name = 'Limitaciones' and column_name = 'silla_de_ruedas') then
        update "Limitaciones" set
            nombre = case when silla_de_ruedas and sin_brazos then 'Silla de ruedas y sin brazos'
                          when silla_de_ruedas then 'Silla de ruedas'
                          when sin_brazos then 'Sin brazos'
                          else 'Ninguna' end,
            descripcion = case when silla_de_ruedas and sin_brazos then 'Se desplaza en silla de ruedas y no usa los brazos.'
                               when silla_de_ruedas then 'Se desplaza en silla de ruedas.'
                               when sin_brazos then 'No usa los brazos.'
                               else 'Sin limitación física registrada.' end
        where nombre is null;
    end if;
end $$;

-- Filas repetidas (varias "Ninguna" heredadas): se distinguen por su id para poder exigir nombre único.
update "Limitaciones" l set nombre = l.nombre || ' (' || l.id || ')'
from (select id, row_number() over (partition by lower(nombre) order by id) as n from "Limitaciones") d
where d.id = l.id and d.n > 1;

-- Catálogo base si la tabla está vacía o le falta "Ninguna" (base nueva).
insert into "Limitaciones" (nombre, descripcion)
select 'Ninguna', 'Sin limitación física registrada.'
where not exists (select 1 from "Limitaciones" where lower(nombre) = 'ninguna');

alter table "Limitaciones" alter column nombre set not null;
create unique index if not exists limitaciones_nombre_uidx on "Limitaciones" (lower(nombre));

-- Los datos ya viven en nombre/descripcion: las dos casillas sobran.
alter table "Limitaciones" drop column if exists silla_de_ruedas;
alter table "Limitaciones" drop column if exists sin_brazos;

-- Todo paciente tiene una limitación elegida del catálogo (los sin dato quedan como "Ninguna").
update "Pacientes" set fk_id_limitacion = (select id from "Limitaciones" where lower(nombre) = 'ninguna' limit 1)
where fk_id_limitacion is null;
alter table "Pacientes" alter column fk_id_limitacion set not null;
