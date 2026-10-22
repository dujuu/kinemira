-- Datos de prueba para desarrollo local. Contraseñas en texto plano
-- (heredado del código original, ver migración 20260707000000_init_schema.sql).

insert into "Limitaciones" (nombre, descripcion) values
    ('Ninguna', 'Sin limitación física registrada.'),
    ('Silla de ruedas', 'Se desplaza en silla de ruedas.'),
    ('Sin brazos', 'No usa los brazos.')
on conflict do nothing;

insert into "Usuarios" (username, password, rol, nombre_completo) values
    ('admin', 'admin123', 'Administrador', 'Administrador de Prueba'),
    ('kine', 'kine123', 'Kinesiologo', 'Kinesiólogo de Prueba');

insert into "Ejercicios" (fk_id_usuario, fk_id_limitacion, tipo, dificultad, equipamiento, grupo_muscular, descripcion, link_video, nombre, tipo_evaluacion) values
    (1, 1, 'Fuerza', 'Básico', 'Ninguno', 'Piernas', 'Sentadilla asistida por silla', '', 'Sentadilla', 'squat'),
    (1, 1, 'Fuerza', 'Básico', 'Ninguno', 'Brazos', 'Flexión de brazos apoyado en pared o piso', '', 'Flexión de brazos', 'pushup');

insert into "Pacientes" (fk_id_kinesiologo, fk_id_limitacion, fecha_nacimiento, nombre_completo, genero, peso, estatura) values
    (2, 1, '1955-03-14', 'Paciente de Prueba', 'Femenino', 68, 1.60);
