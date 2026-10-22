-- HU-22: la guía por voz se activa o desactiva por paciente (la fija el kinesiólogo en su ficha, según la persona o el box).
-- Por defecto activada. La política de actualización de Pacientes (rls_por_rol) ya limita el cambio al kinesiólogo del paciente.
alter table "Pacientes" add column if not exists guia_por_voz boolean not null default true;
comment on column "Pacientes".guia_por_voz is 'HU-22: la pantalla de la persona mayor habla (cuenta repeticiones, corrige, felicita).';
