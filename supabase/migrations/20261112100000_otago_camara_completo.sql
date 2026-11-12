-- Evaluación por cámara de los 15 ejercicios de Otago que faltaban: con esto los 23 de la biblioteca tienen medición.
--
-- La migración 20261029100000 dejó sin cámara las posturas que se sostienen, las caminatas y los movimientos de cabeza, cuello,
-- espalda y tronco. Ahora cada uno tiene un perfil en app/vision_perfiles.py; el motor cuenta en la unidad del ejercicio
-- (repeticiones, segundos sostenidos, pasos, vueltas o minutos caminando). Son aproximaciones con una sola cámara 2D y sus
-- umbrales están SIN CALIBRAR: ver docs/calibracion_otago.md.
--
-- Los valores de `tipo_evaluacion` son las claves de app/functions.EJERCICIOS_VALIDOS (sin la de depuración); una prueba
-- comprueba que la lista de aquí y la del motor no se desalineen. Idempotente.

alter table "Ejercicios" drop constraint if exists ejercicios_tipo_evaluacion_chk;
alter table "Ejercicios" add constraint ejercicios_tipo_evaluacion_chk
    check (tipo_evaluacion is null or tipo_evaluacion in (
        'squat', 'pushup', 'sit_to_stand', 'knee_extension',
        'ankle_pump', 'knee_flexion', 'heel_raise', 'toe_raise', 'knee_bend', 'hip_abduction',
        'head_turn', 'neck_retraction', 'back_extension', 'trunk_rotation', 'tandem_stand', 'one_leg_stand', 'side_walk',
        'walk_backward', 'tandem_walk', 'tandem_walk_backward', 'heel_walk', 'toe_walk', 'figure_eight', 'stair_step',
        'walking_plan'));

update "Ejercicios" set tipo_evaluacion = m.clave
from (values
    ('Movimientos de cabeza',                             'head_turn'),
    ('Movimientos del cuello',                            'neck_retraction'),
    ('Extensión de la espalda',                           'back_extension'),
    ('Movimientos del tronco',                            'trunk_rotation'),
    ('Pararse de talón a puntas de los pies',             'tandem_stand'),
    ('Pararse sobre una pierna',                          'one_leg_stand'),
    ('Caminar hacia los lados',                           'side_walk'),
    ('Caminar hacia atrás',                               'walk_backward'),
    ('Caminar de talón a puntas de los pies',             'tandem_walk'),
    ('Caminar hacia atrás de talón a puntas de los pies', 'tandem_walk_backward'),
    ('Caminar con el talón',                              'heel_walk'),
    ('Caminar de puntas de los pies',                     'toe_walk'),
    ('Caminar y dar la vuelta',                           'figure_eight'),
    ('Caminar en escalones',                              'stair_step'),
    ('Plan de caminata',                                  'walking_plan')
) as m(nombre, clave)
where lower("Ejercicios".nombre) = lower(m.nombre) and "Ejercicios".tipo_evaluacion is null;
