-- Evaluación en vivo asignada a un paciente: la sesión que el kinesiólogo mide en consulta, sin pasar por una rutina ni una cápsula, se
-- guarda con `modo = 'presencial'`.
--
--  * modo: 'rutina' (evaluación suelta desde una rutina), 'autoguiado' (la persona mayor sola), 'supervisado' (el kinesiólogo la acompaña
--    en una cápsula) y ahora 'presencial' (el kinesiólogo evalúa a un paciente en la pantalla de tiempo real; no tiene cápsula ni
--    asignación, así que no cuenta para el plan del día).
--
-- Solo se amplía la lista permitida: los registros que ya existen no cambian. Idempotente (se puede correr más de una vez).

alter table "Registros" drop constraint if exists registros_modo_chk;
alter table "Registros" add constraint registros_modo_chk
    check (modo is null or modo in ('rutina', 'autoguiado', 'supervisado', 'presencial'));
