-- Perfil sensorial de la persona: cuanto ve y cuanto oye. Lo fija el kinesiologo en la ficha y decide que ayudas se encienden en la
-- pantalla de la persona (voz que lee y guia el encuadre, avisos visuales mas grandes, letra grande, sesion acompanada).
-- Tres niveles por sentido: normal (por defecto), reducida y ausente. Con «normal» en los dos, todo funciona como antes.
-- La politica de actualizacion de Pacientes (rls_por_rol) ya limita el cambio al kinesiologo del paciente.
alter table "Pacientes" add column if not exists vision text not null default 'normal';
alter table "Pacientes" add column if not exists audicion text not null default 'normal';

alter table "Pacientes" drop constraint if exists pacientes_vision_chk;
alter table "Pacientes" add constraint pacientes_vision_chk check (vision in ('normal', 'reducida', 'ausente'));
alter table "Pacientes" drop constraint if exists pacientes_audicion_chk;
alter table "Pacientes" add constraint pacientes_audicion_chk check (audicion in ('normal', 'reducida', 'ausente'));

comment on column "Pacientes".vision is 'normal | reducida | ausente. Decide la letra grande, la lectura en voz alta del ejercicio y la guia de encuadre por voz.';
comment on column "Pacientes".audicion is 'normal | reducida | ausente. Decide si la voz se usa (y a que velocidad) y si los avisos visuales se agrandan.';
