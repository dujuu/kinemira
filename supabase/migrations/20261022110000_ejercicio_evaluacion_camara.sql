-- HU-03: con qué movimiento del motor de visión se evalúa cada ejercicio de la biblioteca.
--
-- `tipo_evaluacion` nulo = el ejercicio se puede asignar a rutinas pero la cámara aún no
-- lo evalúa. Los valores son las claves del motor (app/functions.py: EJERCICIOS_VALIDOS,
-- sin la de depuración); un test comprueba que ambas listas no se desalineen.
-- Idempotente.

alter table "Ejercicios" add column if not exists tipo_evaluacion text;

alter table "Ejercicios" drop constraint if exists ejercicios_tipo_evaluacion_chk;
alter table "Ejercicios" add constraint ejercicios_tipo_evaluacion_chk
    check (tipo_evaluacion is null or tipo_evaluacion in ('squat', 'pushup', 'sit_to_stand', 'knee_extension'));

-- Los dos ejercicios del seed ya tienen movimiento equivalente en el motor.
update "Ejercicios" set tipo_evaluacion = 'squat'  where tipo_evaluacion is null and nombre = 'Sentadilla';
update "Ejercicios" set tipo_evaluacion = 'pushup' where tipo_evaluacion is null and nombre = 'Flexión de brazos';
