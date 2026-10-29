from dd import *
def dot(x,y): return f'<circle cx="{x}" cy="{y}" r="6" fill="{INK}"/>'
def enddot(x,y): return f'<circle cx="{x}" cy="{y}" r="9" fill="none" stroke="{INK}" stroke-width="1.4"/><circle cx="{x}" cy="{y}" r="5" fill="{INK}"/>'
def t(x,y,s,anchor='middle',col=MUTED): return text(x,y,s,8.5,col,400,anchor,True)
# ---- 1. Sesión de evaluación (implementado)
W=960;b=[eyebrow(30,28,'Diagrama de estados · sesión de evaluación · implementado en EjercicioSession')]
b.append(dot(130,84)); b.append(line(130,90,130,150))
b.append(node(40,150,180,56,'SIN_PERSONA','nadie en cuadro',kind='backend'))
b.append(node(360,150,180,56,'VALIDANDO_POSTURA','espera postura inicial',kind='backend'))
b.append(node(680,150,180,56,'CONTANDO','el conteo corre',kind='focal'))
b.append(node(360,320,180,56,'PERSONA_PERDIDA','pausa, conserva contador',kind='backend'))
b.append(line(220,178,360,178)); b.append(t(290,170,'persona detectada'))
b.append(line(540,178,680,178)); b.append(t(610,164,'postura válida')); b.append(t(610,175,'8 cuadros seguidos'))
b.append(path('M420,150 C420,112 480,112 480,150')); b.append(t(450,104,'postura inválida · reinicia cuenta'))
b.append(path('M770,206 V340 Q770,348 762,348 H540')); b.append(t(655,338,'sin persona · pausa'))
b.append(line(400,206,400,320)); b.append(t(392,268,'sin persona','end'))
b.append(line(500,320,500,206)); b.append(t(508,268,'persona reaparece','start'))
b.append(path('M360,348 H138 Q130,348 130,340 V206')); b.append(t(245,338,'más de 15 cuadros sin persona'))
b.append(enddot(90,420)); b.append(t(110,424,'fin · al desconectarse el navegador, desde cualquier estado (cerrar())','start'))
save('estados-sesion','Diagrama de estados · sesión de evaluación','Estados de una sesión de evaluación','Cuatro estados de la sesión de evaluación del motor de visión, con las condiciones de transición ya implementadas.',W,450,'\n'.join(b),
 [('box-focal','Estado en que se cuenta'),('box','Otros estados'),('line','Transición')])
# ---- 2. Cápsula asignada (planificado)
b=[eyebrow(30,28,'Diagrama de estados · cápsula de entrenamiento · propuesta, PLANIFICADO Sprint 2')]
b.append(dot(70,80)); b.append(line(70,86,70,130))
xs=[40,280,520,760]
b.append(node(40,130,150,56,'COMPUESTA','sin paciente',kind='backend'))
b.append(node(280,130,150,56,'ASIGNADA','con vigencia futura',kind='backend'))
b.append(node(520,130,150,56,'VIGENTE','la persona la ejecuta',kind='focal'))
b.append(node(760,130,150,56,'VENCIDA','fuera de vigencia',kind='backend'))
for (a,c,l1,l2) in [(190,280,'asignar','RF-17'),(430,520,'inicio de','vigencia'),(670,760,'término de','vigencia')]:
    b.append(line(a,158,c,158)); b.append(t((a+c)/2,136,l1)); b.append(t((a+c)/2,148,l2))
b.append(path('M580,130 C580,92 610,92 610,130')); b.append(t(595,84,'ajuste del plan · RF-22'))
b.append(path('M835,186 V250 H115 V194',MUTED,dash='4,3')); b.append(t(475,242,'duplicar como plantilla · HU-10 crea una copia'))
save('estados-capsula','Diagrama de estados · cápsula de entrenamiento','Estados de una cápsula de entrenamiento','Ciclo de vida propuesto de una cápsula: compuesta, asignada, vigente y vencida, con el ajuste del plan y la reutilización como plantilla.',W,290,'\n'.join(b),
 [('box-focal','Estado en que se ejecuta'),('box','Otros estados'),('line','Transición'),('line-dash','Copia')])
