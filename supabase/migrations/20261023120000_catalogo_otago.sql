-- HU-37 / HU-08: biblioteca de ejercicios del Programa de Ejercicios de Otago (adultos mayores).
--
-- Fuentes (no se inventó nada):
--  * Manual original: Campbell AJ y Robertson MC, «Otago Exercise Programme to prevent falls in older
--    adults», ACC / Universidad de Otago (Nueva Zelanda), 2007. Tablas 3 y 4 (niveles y repeticiones).
--  * Descripciones en español: «Folleto de actividades del Programa de Ejercicios de Otago», versión 2,
--    Universidad de Carolina del Norte (UNC), mayo de 2024. «Movimientos del tobillo» no está en ese folleto
--    en español: se tradujo del manual original. El nombre «Caminar de talón a puntas de los pies» corrige
--    un título repetido en la versión en español (el ejercicio 12 de UNC es la caminata en tándem).
--
-- Categorías de la biblioteca = bloques del programa: flexibilidad (calentamiento), fortalecimiento,
-- equilibrio y caminata. Cada ejercicio declara su unidad de dosis (repeticiones, segundos, pasos, minutos
-- o vueltas) y, en la tabla EjercicioNiveles, la dosis por nivel A-D de la Tabla 4. Idempotente.

-- ---------------------------------------------------------------- columnas
alter table "Ejercicios" add column if not exists unidad_dosis text not null default 'repeticiones';
alter table "Ejercicios" add column if not exists por_lado boolean not null default false;
alter table "Ejercicios" add column if not exists usa_tobillera boolean not null default false;
alter table "Ejercicios" add column if not exists cantidad_base smallint;
alter table "Ejercicios" add column if not exists descanso_base_seg smallint not null default 0;
alter table "Ejercicios" add column if not exists fuente text;

alter table "Ejercicios" drop constraint if exists ejercicios_unidad_dosis_chk;
alter table "Ejercicios" add constraint ejercicios_unidad_dosis_chk
    check (unidad_dosis in ('repeticiones', 'segundos', 'pasos', 'minutos', 'vueltas'));
alter table "Ejercicios" drop constraint if exists ejercicios_cantidad_base_chk;
alter table "Ejercicios" add constraint ejercicios_cantidad_base_chk check (cantidad_base is null or cantidad_base > 0);
alter table "Ejercicios" drop constraint if exists ejercicios_descanso_base_chk;
alter table "Ejercicios" add constraint ejercicios_descanso_base_chk check (descanso_base_seg between 0 and 600);

-- `tipo` pasa a ser la categoría del programa; los valores antiguos de texto libre se llevan a ella.
alter table "Ejercicios" drop constraint if exists ejercicios_tipo_chk;
update "Ejercicios" set tipo = case
    when lower(tipo) in ('fuerza', 'fortalecimiento', 'fortalecimiento muscular') then 'fortalecimiento'
    when lower(tipo) = 'equilibrio' then 'equilibrio'
    when lower(tipo) in ('movilidad', 'flexibilidad') then 'flexibilidad'
    when lower(tipo) in ('aeróbico', 'aerobico', 'caminata') then 'caminata'
    else null end
where tipo is not null and tipo not in ('flexibilidad', 'fortalecimiento', 'equilibrio', 'caminata');
alter table "Ejercicios" add constraint ejercicios_tipo_chk
    check (tipo is null or tipo in ('flexibilidad', 'fortalecimiento', 'equilibrio', 'caminata'));

-- ------------------------------------------------------- niveles (Tabla 4)
create table if not exists "EjercicioNiveles" (
    id              bigint generated always as identity primary key,
    fk_id_ejercicio bigint   not null references "Ejercicios"(id) on delete cascade,
    nivel           char(1)  not null check (nivel in ('A', 'B', 'C', 'D')),
    cantidad        smallint not null check (cantidad > 0),
    series          smallint not null default 1 check (series between 1 and 10),
    apoyo           text check (apoyo in ('con_apoyo', 'sin_apoyo', 'ayuda_de_marcha', 'dos_manos', 'una_mano')),
    nota            text,
    unique (fk_id_ejercicio, nivel)
);
alter table "EjercicioNiveles" enable row level security;
revoke all on "EjercicioNiveles" from anon, authenticated;
grant all on "EjercicioNiveles" to service_role;
grant usage, select on all sequences in schema public to service_role;

-- ------------------------------------------------------------ ejercicios
-- (nombre, tipo, unidad, por_lado, tobillera, cantidad_base, descanso, tipo_evaluacion, equipamiento, grupo, descripcion)
insert into "Ejercicios" (nombre, tipo, unidad_dosis, por_lado, usa_tobillera, cantidad_base, descanso_base_seg,
                          tipo_evaluacion, equipamiento, grupo_muscular, descripcion, fuente)
select v.nombre, v.tipo, v.unidad, v.por_lado, v.tobillera, v.cantidad, v.descanso, v.evaluacion, v.equipo, v.grupo, v.descripcion,
       case when v.nombre = 'Movimientos del tobillo' then 'Otago, manual original (ACC, 2007)'
            else 'Otago, folleto en español (UNC, 2024)' end
from (values
 ('Movimientos de cabeza', 'flexibilidad', 'repeticiones', true, false, 5, 0, null, 'Ninguno', 'Cuello',
  E'Póngase de pie y mire hacia adelante.\nGire lentamente la cabeza lo más que pueda hacia la derecha.\nGire lentamente la cabeza lo más que pueda hacia la izquierda.\nRepita cinco veces para cada lado.\nSi se marea durante este ejercicio, hable con su médico o fisioterapeuta.'),
 ('Movimientos del cuello', 'flexibilidad', 'repeticiones', false, false, 5, 0, null, 'Ninguno', 'Cuello',
  E'Póngase de pie y mire hacia adelante.\nColoque una mano en la barbilla.\nGuíe la cabeza hacia atrás.\nRepita cinco veces.'),
 ('Extensión de la espalda', 'flexibilidad', 'repeticiones', false, false, 5, 0, null, 'Ninguno', 'Espalda',
  E'Póngase de pie con los pies separados a la anchura de los hombros.\nColoque las manos en la parte baja de la espalda.\nArquee ligeramente la espalda.\nRepita el ejercicio cinco veces.'),
 ('Movimientos del tronco', 'flexibilidad', 'repeticiones', true, false, 5, 0, null, 'Ninguno', 'Tronco',
  E'Póngase de pie y coloque sus manos en las caderas.\nNo mueva sus caderas.\nGire hasta donde pueda hacia la derecha, con comodidad.\nGire hasta donde pueda hacia la izquierda, con comodidad.\nRepita el ejercicio cinco veces para cada lado.'),
 ('Movimientos del tobillo', 'flexibilidad', 'repeticiones', true, false, 10, 0, null, 'Silla estándar', 'Tobillo',
  E'De pie o sentado.\nApunte el pie hacia abajo y luego tire del pie hacia usted.\nRepita 10 veces con cada pie.'),
 ('Fortalecimiento del frente de la rodilla', 'fortalecimiento', 'repeticiones', true, true, 10, 60, 'knee_extension',
  'Silla estándar con respaldo firme y pesa de tobillo', 'Cuádriceps (frente del muslo)',
  E'Amarre la pesa sobre el tobillo.\nSiéntese en una silla con la espalda bien apoyada.\nEstire la pierna.\nBaje la pierna.\nRepita 10 veces.\nAmarre la pesa sobre su otro tobillo y repita 10 veces en la otra pierna.'),
 ('Fortalecimiento de la cadera', 'fortalecimiento', 'repeticiones', true, true, 10, 60, null,
  'Mesa estable y pesa de tobillo', 'Cadera (abductores)',
  E'Amarre la pesa sobre el tobillo.\nPóngase de pie frente a una mesa y sosténgase de ella.\nMantenga derecha la pierna que hace el ejercicio y el pie hacia adelante.\nLevante la pierna hacia un lado y regrésela.\nRepita 10 veces.\nAmarre la pesa sobre su otro tobillo, dé la vuelta y repita 10 veces.'),
 ('Fortalecimiento del posterior de la rodilla', 'fortalecimiento', 'repeticiones', true, true, 10, 60, null,
  'Mesa estable y pesa de tobillo', 'Isquiotibiales (parte posterior del muslo)',
  E'Amarre la pesa sobre el tobillo.\nPóngase de pie frente a una mesa con las dos manos en la mesa.\nDoble la rodilla, acercando el pie hacia los glúteos.\nRegrese a la posición inicial.\nRepita 10 veces.\nAmarre la pesa sobre su otro tobillo y repita 10 veces en la otra pierna.'),
 ('Elevaciones de talón', 'fortalecimiento', 'repeticiones', false, false, 10, 60, null,
  'Mesa estable', 'Pantorrillas',
  E'Póngase de pie frente a una mesa.\nApóyese en la mesa y mire hacia adelante.\nLos pies deben estar al ancho de los hombros.\nLevántese sobre los dedos de los pies.\nBaje los talones al suelo.\nRepita este ejercicio 10 veces.\nCon el tiempo, a medida que aumentan la fuerza y el equilibrio, progrese de usar dos manos a una mano y luego sin apoyo.'),
 ('Levantar las puntillas de los pies', 'fortalecimiento', 'repeticiones', false, false, 10, 60, null,
  'Mesa estable', 'Músculos de la parte delantera de la pierna (dorsiflexores)',
  E'Póngase de pie cerca de una mesa.\nApóyese en la mesa y mire hacia adelante.\nLos pies deben estar al ancho de los hombros.\nRecárguese sobre los talones, levantando la parte delantera del pie del suelo.\nBaje los pies al suelo.\nRepita este ejercicio 10 veces.\nCon el tiempo, progrese de usar dos manos a una mano y luego sin apoyo.'),
 ('Flexión de rodillas', 'equilibrio', 'repeticiones', false, false, 10, 0, null, 'Mesa estable', 'Piernas',
  E'Póngase de pie frente a una mesa con las dos manos en la mesa.\nColoque los pies al ancho de los hombros.\nAcuclíllese a medio camino, doblando las rodillas.\nLas rodillas van en la línea de los dedos de los pies.\nCuando sienta que sus talones comienzan a levantarse, enderécese.\nRepita 10 veces.\nCon el tiempo, progrese de usar dos manos a una mano y luego sin apoyo.'),
 ('Sentarse y pararse', 'equilibrio', 'repeticiones', false, false, 10, 0, 'sit_to_stand', 'Silla firme y no demasiado baja', 'Piernas',
  E'Siéntese en una silla que no esté demasiado baja.\nColoque los pies detrás de las rodillas.\nInclínese hacia adelante sobre las rodillas.\nUtilice una mano para ayudarse a levantarse.\nRepita 10 veces.\nCon el tiempo, progrese de usar dos manos a una mano y luego ninguna.'),
 ('Pararse de talón a puntas de los pies', 'equilibrio', 'segundos', true, false, 10, 0, null, 'Mesa estable', 'Equilibrio',
  E'Póngase de pie cerca de una mesa y mire hacia adelante.\nColoque un pie directamente delante del otro para que sus pies formen una línea recta.\nMantenga esta posición durante 10 segundos.\nCambie de posición y coloque el otro pie delante.\nMantenga esta posición durante 10 segundos.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Pararse sobre una pierna', 'equilibrio', 'segundos', true, false, 10, 0, null, 'Mesa estable', 'Equilibrio',
  E'Colóquese cerca de una mesa.\nPárese sobre una pierna.\nTrate de mantener esta posición el tiempo indicado.\nPárese sobre la otra pierna y repita.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Caminar hacia los lados', 'equilibrio', 'pasos', false, false, 10, 0, null, 'Mesa estable', 'Equilibrio',
  E'Póngase de pie cerca de una mesa y coloque las manos sobre las caderas.\nDé 10 pasos a la derecha.\nDé 10 pasos a la izquierda.\nRepita este ejercicio 4 veces en cada dirección.'),
 ('Caminar hacia atrás', 'equilibrio', 'pasos', false, false, 10, 0, null, 'Mesa o pared estable', 'Equilibrio',
  E'Póngase de pie y agárrese de una mesa.\nCamine 10 pasos hacia atrás.\nDé la vuelta y agárrese con la otra mano.\nCamine 10 pasos hacia atrás hasta el principio.\nRepita este ejercicio 4 veces en cada dirección.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Caminar de talón a puntas de los pies', 'equilibrio', 'pasos', false, false, 10, 0, null, 'Pared o mesa estable', 'Equilibrio',
  E'Póngase de pie cerca de una pared o mesa, agárrese y mire hacia adelante.\nColoque un pie directamente delante del otro para que sus pies formen una línea recta.\nColoque el pie de atrás justo delante del otro.\nRepita por 10 pasos más.\nDé la vuelta y repita 10 pasos más hasta el punto de partida.\nRepita este ejercicio 4 veces.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Caminar y dar la vuelta', 'equilibrio', 'vueltas', false, false, 2, 0, null, 'Mesa estable', 'Equilibrio',
  E'Póngase de pie cerca de una mesa.\nCamine a su ritmo regular.\nDé la vuelta hacia su lado derecho.\nCamine de nuevo a su posición inicial.\nDé la vuelta hacia su lado izquierdo.\nEl ejercicio es un movimiento en forma de ocho.\nRepita este movimiento 4 veces en cada dirección.'),
 ('Caminar hacia atrás de talón a puntas de los pies', 'equilibrio', 'pasos', false, false, 10, 0, null, 'Pared o mesa estable', 'Equilibrio',
  E'Póngase de pie cerca de una mesa y mire hacia adelante.\nColoque un pie directamente detrás del otro pie.\nColoque el pie del frente justo detrás del otro.\nRepita por 10 pasos más.\nDé la vuelta.\nRepita este ejercicio 4 veces en cada dirección.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Caminar con el talón', 'equilibrio', 'pasos', false, false, 10, 0, null, 'Mesa o pared estable', 'Equilibrio',
  E'Póngase de pie a un lado de una mesa, agárrese y mire hacia adelante.\nRecárguese sobre los talones, levantando la parte delantera del pie del suelo.\nCamine 10 pasos sobre los talones.\nBaje los pies al suelo y dé la vuelta.\nCamine 10 pasos sobre los talones.\nRepita cuatro veces.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Caminar de puntas de los pies', 'equilibrio', 'pasos', false, false, 10, 0, null, 'Mesa o pared estable', 'Equilibrio',
  E'Póngase de pie a un lado de una mesa, agárrese y mire hacia adelante.\nLevántese sobre las puntas de los pies.\nCamine 10 pasos sobre las puntas de los pies.\nBaje los talones al suelo y dé la vuelta.\nCamine 10 pasos sobre las puntas de los pies.\nRepita 4 veces.\nProgrese de mantener el apoyo a ningún apoyo.'),
 ('Caminar en escalones', 'equilibrio', 'pasos', false, false, null, 0, null, 'Escalera con barandilla', 'Equilibrio',
  E'Ejercicio avanzado.\nAgárrese de la barandilla.\nSuba y baje las escaleras la cantidad de pasos que indique el kinesiólogo.'),
 ('Plan de caminata', 'caminata', 'minutos', false, false, 30, 0, null, 'Calzado adecuado', 'Resistencia',
  E'Comience con un calentamiento: marchar en su lugar durante dos minutos.\nCamine a su ritmo habitual, con su ayuda para caminar si la usa, mirando hacia adelante y no hacia abajo.\nTermine con un enfriamiento: marchar en su lugar durante dos minutos.\nSegún el programa: al menos dos veces por semana, hasta 30 minutos (se puede dividir, por ejemplo en tres caminatas de 10 minutos).')
) as v(nombre, tipo, unidad, por_lado, tobillera, cantidad, descanso, evaluacion, equipo, grupo, descripcion)
where not exists (select 1 from "Ejercicios" e where lower(e.nombre) = lower(v.nombre));

-- Los ejercicios ya existentes con estos nombres también se alinean con el programa (sin pisar lo que ya tengan).
update "Ejercicios" set fuente = coalesce(fuente, 'Otago, folleto en español (UNC, 2024)')
where nombre in ('Sentarse y pararse', 'Flexión de rodillas');

-- ---------------------------------------------------- niveles de la Tabla 4
-- Cuando la tabla ofrece dos alternativas para un nivel, la dosis estructurada es la primera y la otra va en `nota`.
-- «repetir» de la tabla = 2 series (progresión «aumentar a 2 series» del manual, Tabla 3).
insert into "EjercicioNiveles" (fk_id_ejercicio, nivel, cantidad, series, apoyo, nota)
select e.id, n.nivel, n.cantidad, n.series, n.apoyo, n.nota
from (values
 ('Flexión de rodillas', 'A', 10, 1, 'con_apoyo', null),
 ('Flexión de rodillas', 'B', 10, 1, 'sin_apoyo', 'Alternativa de la tabla: 10 repeticiones con apoyo, repetir (2 series).'),
 ('Flexión de rodillas', 'C', 10, 2, 'sin_apoyo', null),
 ('Flexión de rodillas', 'D', 10, 3, 'sin_apoyo', null),
 ('Caminar hacia atrás', 'B', 10, 4, 'con_apoyo', null),
 ('Caminar hacia atrás', 'D', 10, 4, 'sin_apoyo', null),
 ('Caminar y dar la vuelta', 'B', 2, 1, 'ayuda_de_marcha', 'Dos vueltas en forma de ocho.'),
 ('Caminar y dar la vuelta', 'C', 2, 1, 'sin_apoyo', 'Dos vueltas en forma de ocho.'),
 ('Caminar hacia los lados', 'B', 10, 4, 'ayuda_de_marcha', null),
 ('Caminar hacia los lados', 'C', 10, 4, 'sin_apoyo', null),
 ('Pararse de talón a puntas de los pies', 'A', 10, 1, 'con_apoyo', null),
 ('Pararse de talón a puntas de los pies', 'B', 10, 1, 'sin_apoyo', null),
 ('Caminar de talón a puntas de los pies', 'C', 10, 2, 'con_apoyo', null),
 ('Caminar de talón a puntas de los pies', 'D', 10, 2, 'sin_apoyo', null),
 ('Pararse sobre una pierna', 'B', 10, 1, 'con_apoyo', null),
 ('Pararse sobre una pierna', 'C', 10, 1, 'sin_apoyo', null),
 ('Pararse sobre una pierna', 'D', 30, 1, 'sin_apoyo', null),
 ('Caminar con el talón', 'C', 10, 4, 'con_apoyo', null),
 ('Caminar con el talón', 'D', 10, 4, 'sin_apoyo', null),
 ('Caminar de puntas de los pies', 'C', 10, 4, 'con_apoyo', null),
 ('Caminar de puntas de los pies', 'D', 10, 4, 'sin_apoyo', null),
 ('Caminar hacia atrás de talón a puntas de los pies', 'D', 10, 2, 'sin_apoyo', null),
 ('Sentarse y pararse', 'A', 5, 1, 'dos_manos', null),
 ('Sentarse y pararse', 'B', 5, 1, 'una_mano', 'Alternativa de la tabla: 10 repeticiones con dos manos de apoyo.'),
 ('Sentarse y pararse', 'C', 10, 1, 'sin_apoyo', 'Alternativa de la tabla: 10 repeticiones con una mano de apoyo, repetir (2 series).'),
 ('Sentarse y pararse', 'D', 10, 2, 'sin_apoyo', null),
 ('Elevaciones de talón', 'C', 10, 2, 'con_apoyo', null),
 ('Elevaciones de talón', 'D', 10, 2, 'sin_apoyo', null),
 ('Levantar las puntillas de los pies', 'C', 10, 2, 'con_apoyo', null),
 ('Levantar las puntillas de los pies', 'D', 10, 2, 'sin_apoyo', null)
) as n(ejercicio, nivel, cantidad, series, apoyo, nota)
join "Ejercicios" e on lower(e.nombre) = lower(n.ejercicio)
on conflict (fk_id_ejercicio, nivel) do nothing;
