from dd import *
W=960;H=640;b=[]
b.append(eyebrow(30,28,'Modelo de casos de uso · notación UML sobre el tipo Architecture'))
b.append(zone(200,50,600,570,'Sistema Adult-Trainer',dash=True))
def actor(cx,cy,name):
    s=f'<circle cx="{cx}" cy="{cy-24}" r="8" fill="#f5f5f5" stroke="{INK}" stroke-width="1.4"/>'
    s+=f'<path d="M{cx},{cy-16} V{cy+10} M{cx-14},{cy-8} H{cx+14} M{cx},{cy+10} L{cx-12},{cy+30} M{cx},{cy+10} L{cx+12},{cy+30}" fill="none" stroke="{INK}" stroke-width="1.4"/>'
    s+=text(cx,cy+48,name,11,INK,600,'middle')
    return s
def uc(cx,cy,idt,name,planned=True,focal=False,w=220):
    stroke=ACC if focal else (MUTED if planned else INK)
    fill=ACCT if focal else '#ffffff'
    dash=' stroke-dasharray="5,3"' if planned else ''
    s=f'<ellipse cx="{cx}" cy="{cy}" rx="{w/2}" ry="23" fill="#f5f5f5"/>'
    s+=f'<ellipse cx="{cx}" cy="{cy}" rx="{w/2}" ry="23" fill="{fill}" stroke="{stroke}" stroke-width="{1.4 if focal else 1}"{dash}/>'
    s+=text(cx,cy-4,idt,8,SOFT,500,'middle',True,ls='0.12em')+text(cx,cy+12,name,11,INK,600,'middle')
    return s
C1,C2=330,690
rows={'01':(430,90),'02':(690,90),'03':(C1,180),'05':(C1,240),'06':(C1,300),'10':(C1,360),'12':(C1,420),'08':(C1,480),'07':(C1,570),
      '04':(C2,180),'13':(C2,240),'11':(C2,360),'09':(C2,480)}
# asociaciones (primero)
# Kinesiólogo bus
b.append(line(104,330,176,330,MUTED,marker=None)); b.append(line(176,180,176,480,MUTED,marker=None))
for k in ('03','05','06','10','12','08'):
    y=rows[k][1]; b.append(line(176,y,220,y,MUTED,marker=None))
# Persona
b.append(line(104,570,220,570,MUTED,marker=None))
# Admin bus
b.append(line(876,210,815,210,MUTED,marker=None)); b.append(line(815,180,815,240,MUTED,marker=None))
for k in ('04','13'):
    y=rows[k][1]; b.append(line(815,y,800,y,MUTED,marker=None))
# include / extend
def dep(x1,y1,x2,y2,lab,lx,ly,w=56):
    return line(x1,y1,x2,y2,MUTED,dash='4,3',marker='arrow-open')+label(lx,ly,lab,w)
b.append(dep(580,90,540,90,'',0,0,0)) # placeholder replaced below
b=b[:-1]
b.append(line(590,90,540,90,MUTED,dash='4,3',marker='arrow-open')); b.append(text(565,80,'«extend»',8,MUTED,500,'middle',True))
b.append(line(C2-110+0,360,440,360,MUTED,dash='4,3',marker='arrow-open')); b.append(text(510,352,'«extend»',8,MUTED,500,'middle',True))
b.append(line(C1,547,C1,503,MUTED,dash='4,3',marker='arrow-open')); b.append(text(C1+8,528,'«include»',8,MUTED,500,'start',True))
b.append(line(440,480,C2-110,480,MUTED,dash='4,3',marker='arrow-open')); b.append(text(510,472,'«include»',8,MUTED,500,'middle',True))
b.append(path(f'M440,570 H{C2} V503',MUTED,dash='4,3',marker='arrow-open')); b.append(text(560,562,'«include»',8,MUTED,500,'middle',True))
# actores
b.append(actor(90,330,'Kinesiólogo'))
b.append(actor(90,570,'Persona mayor'))
b.append(actor(890,210,'Administrador'))
# casos de uso
names={'01':('CU-01 · todos los actores','Autenticarse',False),'02':('CU-02','Verificar segundo factor',True),'03':('CU-03','Gestionar pacientes',False),
 '04':('CU-04','Gestionar ejercicios',False),'05':('CU-05','Componer cápsula',True),'06':('CU-06','Asignar cápsula a paciente',True),
 '07':('CU-07','Ejecutar cápsula autoguiada',True),'08':('CU-08','Evaluar ejercicio por cámara',False),'09':('CU-09','Registrar sesión',True),
 '10':('CU-10','Consultar evolución',True),'11':('CU-11','Exportar reporte de progreso',True),'12':('CU-12','Registrar observaciones y plan',True),'13':('CU-13','Gestionar cuentas',True)}
for k,(cx,cy) in rows.items():
    idt,nm,pl=names[k]; b.append(uc(cx,cy,idt,nm,pl,focal=(k=='07'),w=220 if k!='01' else 200))
save('casos-de-uso','Modelo de casos de uso · Adult-Trainer','Casos de uso de Adult-Trainer','Trece casos de uso del sistema con sus tres actores, relaciones include y extend, distinguiendo los ya existentes de los planificados.',W,H,'\n'.join(b),
 [('box','Existe en el sistema actual'),('box-ext','Planificado'),('box-focal','Caso de uso central'),('line-dash','include / extend')])
