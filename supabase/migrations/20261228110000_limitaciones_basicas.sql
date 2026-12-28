-- Una instalación nueva solo tenía «Ninguna»: las otras dos del catálogo vivían en el seed de desarrollo, que no se aplica en un
-- servidor, y no hay pantalla para agregarlas. Son las mismas que el sistema distingue desde 2023; no se agregan contraindicaciones
-- (las define el kinesiólogo). Se puede repetir sin efecto.
insert into "Limitaciones" (nombre, descripcion)
select v.nombre, v.descripcion
from (values ('Silla de ruedas', 'Se desplaza en silla de ruedas.'), ('Sin brazos', 'No usa los brazos.')) as v(nombre, descripcion)
where not exists (select 1 from "Limitaciones" l where lower(l.nombre) = lower(v.nombre));
