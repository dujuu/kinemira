from dd import *
from datetime import date
W=960; X0=250; X1=930; D0=date(2026,8,17); D1=date(2026,12,15)
ppd=(X1-X0)/(D1-D0).days
def X(d): return X0+(d-D0).days*ppd
rows=[ # nombre, sub, inicio, fin, estado
 ('Fase 0 · Análisis y planificación','levantamiento, alcance, requisitos',date(2026,8,17),date(2026,9,21),'done'),
 ('Documentos, backlog y motor congelado','commits 02/09 → 09/09',date(2026,9,2),date(2026,9,10),'done'),
 ('Sprint 1 · Ciclo de datos','ejercicio prescrito + registro de sesión',date(2026,9,21),date(2026,10,5),'plan'),
 ('Sprint 2 · Cápsulas de entrenamiento','composición, asignación, biblioteca',date(2026,10,5),date(2026,10,19),'plan'),
 ('Sprint 3 · Ejecución autoguiada','acceso y pantalla de la persona mayor',date(2026,10,19),date(2026,11,2),'plan'),
 ('Sprint 4 · Acompañamiento y seguridad','voz, corrección, refuerzo, cuentas',date(2026,11,2),date(2026,11,16),'plan'),
 ('Sprint 5 · Seguimiento clínico','evolución, plan de mejora, canal cifrado',date(2026,11,16),date(2026,11,30),'plan'),
 ('Sprint 6 · Validación y cierre','pruebas, manual, entrega final',date(2026,11,30),date(2026,12,15),'plan'),
 ('Validación con el cliente','pruebas y carta de aprobación',date(2026,11,23),date(2026,12,1),'focal'),
]
top=84; rh=40
b=[]
b.append(eyebrow(20,30,'Carta Gantt · Proyecto IV · 17/08 → 14/12/2026'))
# grupos
def grp(y0,n,name): return zone(14,y0-4,W-28,n*rh+8,name)
b.append(grp(top,2,'Realizado'))
b.append(grp(top+2*rh+14,7,'Planificado'))
# meses
for m,(d,n) in enumerate([(date(2026,8,17),'AGO'),(date(2026,9,1),'SEP'),(date(2026,10,1),'OCT'),(date(2026,11,1),'NOV'),(date(2026,12,1),'DIC')]):
    x=X(d); b.append(f'<line x1="{x:.0f}" y1="60" x2="{x:.0f}" y2="{top+9*rh+22}" stroke="{RULE}" stroke-width="1"/>')
    b.append(eyebrow(x+4,56,n,MUTED))
for wk in range(17):
    d=date.fromordinal(D0.toordinal()+7*wk); x=X(d)
    b.append(text(x+ppd*3.5,72,str(wk+1),8,SOFT,400,'middle',True))
b.append(f'<line x1="{X0}" y1="78" x2="{X1}" y2="78" stroke="#bfc0c0" stroke-width="1"/>')
y=top
for i,(n,sub,s,e,st) in enumerate(rows):
    if i==2: y+=14
    b.append(text(24,y+18,n,11,INK,600)); b.append(text(24,y+31,sub,9,SOFT,400,'start',True))
    x=X(s); w=max(X(e)-x,4)
    if st=='done': b.append(f'<rect x="{x:.0f}" y="{y+8}" width="{w:.0f}" height="24" rx="4" fill="rgba(79,93,117,0.28)" stroke="{MUTED}" stroke-width="1"/>')
    elif st=='focal': b.append(f'<rect x="{x:.0f}" y="{y+8}" width="{w:.0f}" height="24" rx="4" fill="{ACCT}" stroke="{ACC}" stroke-width="1.4" stroke-dasharray="5,3"/>')
    else: b.append(f'<rect x="{x:.0f}" y="{y+8}" width="{w:.0f}" height="24" rx="4" fill="rgba(79,93,117,0.06)" stroke="{MUTED}" stroke-width="1" stroke-dasharray="5,3"/>')
    y+=rh
# hitos
y+=8
b.append(text(24,y+18,'Hitos del ramo',11,INK,600)); b.append(text(24,y+31,'clave al pie del gráfico',9,SOFT,400,'start',True))
b.append(text(X0,y+52,'A1-A3 avances 1 a 3 · P pruebas y presentación · C carta del cliente · IF informe final · F feria',9,SOFT,400,'start',True))
for lab,d in [('A1',date(2026,10,7)),('A2',date(2026,10,19)),('A3',date(2026,11,9)),('P',date(2026,11,23)),('C',date(2026,11,30)),('IF',date(2026,12,7)),('F',date(2026,12,14))]:
    x=X(d)+ppd/2; cy=y+20
    b.append(f'<polygon points="{x:.0f},{cy-7} {x+7:.0f},{cy} {x:.0f},{cy+7} {x-7:.0f},{cy}" fill="{INK}"/>')
    b.append(text(x,cy+20,lab,8,MUTED,500,'middle',True))
# hoy
xt=X(date(2026,9,30))+ppd/2
b.append(f'<line x1="{xt:.0f}" y1="82" x2="{xt:.0f}" y2="{y+6}" stroke="{ACC}" stroke-width="1.2" stroke-dasharray="4,3"/>')
b.append(label(xt,y+14,'Hoy 30/09',52,ACC))
H=y+74
save('gantt-avance1','Carta Gantt · Proyecto IV','Carta Gantt de Adult-Trainer','Fase 0 realizada y seis sprints quincenales planificados entre el 17 de agosto y el 14 de diciembre de 2026, con los hitos del ramo.',W,H,'\n'.join(b),
 [('box','Realizado'),('box-ext','Planificado (aún no ejecutado)'),('box-focal','Validación con el cliente'),('line-accent','Hoy')])
