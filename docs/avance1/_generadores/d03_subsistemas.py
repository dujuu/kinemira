from dd import *
W=1000;H=470;b=[]
b.append(eyebrow(30,28,'Modelo de contexto · nivel 1 · subsistemas'))
b.append(zone(190,60,630,390,'Sistema Adult-Trainer',dash=True))
# actores
b.append(node(30,90,130,52,'Administrador',None,kind='user'))
b.append(node(30,190,130,52,'Kinesiólogo',None,kind='user'))
b.append(node(850,306,130,52,'Persona mayor',None,kind='user'))
b.append(node(850,80,130,52,'Cámara web',None,kind='external'))
# subsistemas
b.append(node(210,90,190,64,'SS-01 Cuentas y acceso','RF-01 · RF-13 · RF-18',kind='backend'))
b.append(node(430,90,190,64,'SS-02 Gestión clínica','RF-02…05 · 14 · 16 · 17',kind='backend'))
b.append(node(640,90,160,64,'SS-03 Evaluación','por visión · RF-06…08',kind='focal'))
b.append(node(430,300,190,64,'SS-05 Seguimiento','RF-10 · 11 · 12 · 22',kind='backend'))
b.append(node(640,300,160,64,'SS-04 Acompañamiento','RF-09 · 19…21',kind='backend'))
b.append(node(210,394,590,40,'Base de datos PostgreSQL (Supabase)','usuarios · pacientes · ejercicios · cápsulas · sesiones',kind='store'))
# flujos
b.append(line(160,116,210,116))
b.append(text(185,108,'',8))
b.append(path('M160,216 H470 V154')); b.append(label(315,208,'PLAN Y FICHAS',84))
b.append(line(620,122,640,122))
b.append(line(850,106,800,106,LINK)); b.append(label(825,98,'VIDEO',44,LINK))
b.append(line(720,154,720,300)); b.append(text(730,232,'CONTEO Y ALERTAS',8,MUTED,500,'start',True,ls='0.06em'))
b.append(path('M660,154 V196 H525 V300')); b.append(text(592,188,'MÉTRICAS',8,MUTED,500,'middle',True,ls='0.06em'))
b.append(line(800,332,850,332)); b.append(text(825,324,'GUÍA',8,MUTED,500,'middle',True,ls='0.06em'))
b.append(path('M430,332 H95 V242')); b.append(label(262,324,'PROGRESO',52))
b.append(line(525,364,525,394,MUTED,dash='4,3'))
b.append(line(720,364,720,394,MUTED,dash='4,3'))
save('contexto-subsistemas','Modelo de contexto · Adult-Trainer','Subsistemas de Adult-Trainer y sus flujos internos',
 'Cinco subsistemas dentro del límite del sistema, la base de datos compartida y los actores externos.',W,H,'\n'.join(b),
 [('box-focal','Motor ya implementado'),('box','Subsistema'),('box-store','Almacén'),('box-user','Actor'),('line','Flujo'),('line-dash','Persistencia')])
