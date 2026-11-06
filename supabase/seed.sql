-- Datos de prueba para desarrollo local. Las contraseñas (admin123 y kine123) van derivadas con scrypt: desde HU-29 la base
-- no admite texto plano (migración 20261025100000). Solo sirven en la base local.

insert into "Limitaciones" (nombre, descripcion) values
    ('Ninguna', 'Sin limitación física registrada.'),
    ('Silla de ruedas', 'Se desplaza en silla de ruedas.'),
    ('Sin brazos', 'No usa los brazos.')
on conflict do nothing;

insert into "Usuarios" (username, password, rol, nombre_completo) values
    ('admin', 'scrypt:131072:8:1$HfLroDDwJT2Zfi1M$3159513d87b225c50bb8a53dca15ebf4f31537b13dc80b4f1b977ba1be3d6ec519822949517feade86544092b88808d39836c5be0108d7144198265c1506dca0', 'Administrador', 'Administrador de Prueba'),
    ('kine', 'scrypt:131072:8:1$poQyU5J2GobG6csk$f37274e26e4b82f60165b3ba1207243a127221eb5926f2358c00de44f6642bf23dd1ddba90e12217f4f36c0b6bd14c36f6b24c1a4809253ec80f9cfb3a68fdec', 'Kinesiologo', 'Kinesiólogo de Prueba');

-- La biblioteca de ejercicios (Programa de Ejercicios de Otago) la carga la migración 20261023120000.

insert into "Pacientes" (fk_id_kinesiologo, fk_id_limitacion, fecha_nacimiento, nombre_completo, genero, peso, estatura) values
    (2, 1, '1955-03-14', 'Paciente de Prueba', 'Femenino', 68, 1.60);
