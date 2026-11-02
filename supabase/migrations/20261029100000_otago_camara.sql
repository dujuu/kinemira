-- Evaluación por cámara de los ejercicios de Otago medibles con una cámara 2D.
--
-- Hasta ahora solo dos ejercicios de la biblioteca (sentarse y pararse, y el frente de la rodilla) tenían movimiento en el
-- motor. Se suman seis, descritos como datos en app/vision_perfiles.py (un procesador genérico los cuenta). Sus umbrales
-- están SIN CALIBRAR: ver docs/calibracion_otago.md. El resto de los ejercicios (posturas que se sostienen, caminatas,
-- movimientos de cabeza, cuello y tronco) no se miden con cámara y siguen con `tipo_evaluacion` nulo.
--
-- Los valores de `tipo_evaluacion` son las claves de app/functions.EJERCICIOS_VALIDOS (sin la de depuración); una prueba
-- comprueba que la lista de aquí y la del motor no se desalineen. Idempotente.

alter table "Ejercicios" drop constraint if exists ejercicios_tipo_evaluacion_chk;
alter table "Ejercicios" add constraint ejercicios_tipo_evaluacion_chk
    check (tipo_evaluacion is null or tipo_evaluacion in (
        'squat', 'pushup', 'sit_to_stand', 'knee_extension',
        'ankle_pump', 'knee_flexion', 'heel_raise', 'toe_raise', 'knee_bend', 'hip_abduction'));

update "Ejercicios" set tipo_evaluacion = m.clave
from (values
    ('Movimientos del tobillo',                     'ankle_pump'),
    ('Fortalecimiento del posterior de la rodilla', 'knee_flexion'),
    ('Elevaciones de talón',                        'heel_raise'),
    ('Levantar las puntillas de los pies',          'toe_raise'),
    ('Flexión de rodillas',                         'knee_bend'),
    ('Fortalecimiento de la cadera',                'hip_abduction')
) as m(nombre, clave)
where lower("Ejercicios".nombre) = lower(m.nombre) and "Ejercicios".tipo_evaluacion is null;
