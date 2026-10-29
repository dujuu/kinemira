from seq import *
W=960
L=[('Persona mayor','usuaria final',100,'user'),('Navegador','pantalla accesible',330,'backend'),('Servidor + motor','Flask · MediaPipe',600,'focal'),('Base de datos','PostgreSQL',850,'store')]
M=[(0,1,132,'1 · ingresa con acceso simple','call'),
   (1,2,166,'2 · autentica y pide su cápsula','link'),
   (2,3,200,'3 · consulta cápsula vigente','call'),
   (3,2,234,'4 · ejercicios, series, descansos','ret'),
   (2,1,268,'5 · cápsula y video de cada ejercicio','ret'),
   (1,2,326,'6 · cuadros de video','link'),
   (2,1,358,'7 · conteo, ángulos y alertas','ret'),
   (1,0,392,'8 · voz, corrección y felicitación','acc'),
   (2,3,426,'9 · guarda la serie realizada','call'),
   (1,0,486,'10 · resumen al terminar la cápsula','call')]
F=[(60,290,800,164,'LOOP','[por cada serie de cada ejercicio, con descanso entre series]')]
bars=[(600,166,270),(600,326,428)]
body=eyebrow(30,28,'Diagrama de secuencia · ejecución autoguiada · PLANIFICADO Sprints 3 y 4')+build(L,520,M,F,bars)
save('secuencia-capsula','Diagrama de secuencia · CU-07','Secuencia: ejecución autoguiada de una cápsula',
 'Flujo planificado en el que la persona mayor recorre su cápsula: acceso, carga de la cápsula, evaluación por serie con guía por voz, registro y resumen.',W,520+4,body,
 [('line','Llamada'),('line-link','Acceso y video (WebSocket)'),('line-dash','Respuesta'),('line-accent','Guía al usuario')])
