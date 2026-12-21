-- Eliminar una cápsula que ya tuvo pacientes: se ARCHIVA en vez de borrarse.
--
-- Hasta ahora una cápsula con alguna asignación (aunque fuera de hace meses) no se podía eliminar: la clave foránea
-- de AsignacionesCapsula es «on delete restrict» (el historial de asignaciones es dato clínico) y la pantalla lo
-- rechazaba. El kinesiólogo necesita poder quitarla cuando quiera. Ahora la aplicación retira las asignaciones que
-- siguen abiertas y, si queda historial, marca la cápsula como archivada: desaparece de las listas y no se puede volver
-- a asignar, pero la fila y sus ejercicios se conservan para que los resultados ya guardados sigan teniendo a qué apuntar.
-- Idempotente.

alter table "Capsulas" add column if not exists archivada_en timestamptz;
create index if not exists capsulas_activas_usuario_idx on "Capsulas" (fk_id_usuario) where archivada_en is null;
