from seq import *
W=960
L=[('Usuario','kinesiólogo o persona',100,'user'),('Navegador','camara.js',300,'backend'),('Servidor Flask','socket_events.py',520,'backend'),('Motor de visión','EjercicioSession',700,'focal'),('Base de datos','PostgreSQL',860,'store')]
M=[(0,1,132,'1 · elige ejercicio y cámara','call'),
   (1,2,166,'2 · iniciar_sesion(tipo_ejercicio)','link'),
   (2,3,200,'3 · crea EjercicioSession','call'),
   (2,1,234,'4 · sesion_lista','ret'),
   (1,2,290,'5 · frame (JPEG binario)','link'),
   (2,3,322,'6 · procesar(frame)','call'),
   (3,2,354,'7 · conteo, ángulos, alertas','ret'),
   (2,1,386,'8 · frame_procesado','ret'),
   (1,0,420,'9 · esqueleto y conteo','acc'),
   (2,4,504,'10 · guarda repeticiones y métricas','call')]
F=[(200,254,600,196,'LOOP','[por cada cuadro de video]',False),(300+0,468,640,68,'OPT','[al cerrar la sesión · PLANIFICADO, HU-04]',True)]
F=[(60,254,680,196,'LOOP','[por cada cuadro de video]'),(60,472,860,68,'OPT','[al terminar la sesión · PLANIFICADO Sprint 1, HU-04]',True)]
bars=[(520,166,236),(520,290,392),(700,200,204),(700,322,356)]
body=eyebrow(30,28,'Diagrama de secuencia · evaluación por cámara en vivo')+build(L,556,M,F,bars)
save('secuencia-evaluacion','Diagrama de secuencia · CU-08 y CU-09','Secuencia: evaluación de un ejercicio por cámara',
 'Intercambio de mensajes entre el usuario, el navegador, el servidor Flask, el motor de visión y la base de datos durante una sesión de evaluación.',W,560,body,
 [('line','Llamada'),('line-link','WebSocket (Socket.IO)'),('line-dash','Respuesta'),('line-accent','Retroalimentación al usuario')])
