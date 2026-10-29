from dd import *
W=960;H=440;b=[]
b.append(eyebrow(30,28,'Modelo de contexto · nivel 0'))
b.append(zone(340,84,300,322,'Límite del sistema',dash=True))
b.append(node(360,124,260,242,'Adult-Trainer','aplicación web de evaluación',tag='sistema',kind='focal'))
# actores izquierda
acts=[(160,'Persona mayor','paciente','ACCESO','CÁPSULA Y GUÍA'),(240,'Kinesiólogo','profesional tratante','PLAN Y FICHAS','PROGRESO'),(320,'Administrador','gestión de cuentas','ALTA Y BAJA','ESTADO CUENTAS')]
for cy,n,sub,fin,fout in acts:
    b.append(node(30,cy-28,170,56,n,sub,kind='user'))
    b.append(line(200,cy-14,360,cy-14,MUTED)); b.append(text(280,cy-19,fin,8,MUTED,500,'middle',True,ls='0.06em'))
    b.append(line(360,cy+14,200,cy+14,MUTED)); b.append(text(280,cy+9,fout,8,MUTED,500,'middle',True,ls='0.06em'))
b.append(node(770,212,160,56,'Cámara web','del equipo',kind='external'))
b.append(line(770,226,620,226,LINK)); b.append(text(695,221,'VIDEO EN VIVO',8,LINK,500,'middle',True,ls='0.06em'))
b.append(line(620,254,770,254,MUTED,dash='4,3')); b.append(text(695,249,'ELEGIR CÁMARA',8,MUTED,500,'middle',True,ls='0.06em'))
save('contexto-nivel0','Modelo de contexto · Adult-Trainer','Contexto de Adult-Trainer: sistema y entorno externo',
 'El sistema Adult-Trainer rodeado por tres actores humanos y la cámara web, con los flujos de información entre ellos.',W,H,'\n'.join(b),
 [('box-focal','Sistema'),('box-user','Actor humano'),('box-ext','Dispositivo externo'),('line','Flujo de información')])
