from dd import *
import textwrap
def wrap(s,n): return textwrap.wrap(s,n)
def lanes(names,y0,lh,W,lx=20,lw=112):
    b=[]
    for i,n in enumerate(names):
        y=y0+i*lh
        b.append(f'<rect x="{lx}" y="{y}" width="{W-2*lx}" height="{lh}" fill="{"rgba(45,49,66,0.025)" if i%2==0 else "none"}" stroke="rgba(45,49,66,0.14)" stroke-width="1"/>')
        b.append(f'<line x1="{lx+lw}" y1="{y}" x2="{lx+lw}" y2="{y+lh}" stroke="rgba(45,49,66,0.14)" stroke-width="1"/>')
        for k,ln in enumerate(wrap(n.upper(),13)): b.append(text(lx+10,y+lh/2-4+k*11,ln,8,MUTED,500,'start',True,ls='0.1em'))
    return b
def task(cx,cy,title,ref,planned=True,focal=False,w=96,h=52):
    st=ACC if focal else (MUTED if planned else INK)
    fill=ACCT if focal else '#ffffff'
    d=' stroke-dasharray="4,3"' if planned and not focal else ''
    s=f'<rect x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{st}" stroke-width="1.2"{d}/>'
    ls=wrap(title,15); y=cy-(len(ls)-1)*6-(3 if ref else 0)
    for k,l in enumerate(ls): s+=text(cx,y+k*12+3,l,10,INK,600,'middle')
    if ref: s+=text(cx,cy+h/2-6,ref,7.5,SOFT,400,'middle',True)
    return s
def ev(cx,cy,end=False,r=10): 
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#f5f5f5" stroke="{INK}" stroke-width="{3 if end else 1.4}"/>'
def gw(cx,cy,q):
    s=f'<polygon points="{cx},{cy-28} {cx+30},{cy} {cx},{cy+28} {cx-30},{cy}" fill="#ffffff" stroke="{MUTED}" stroke-width="1.2"/>'
    s+=text(cx,cy+3,'×',14,MUTED,400,'middle')
    return s
def tt(x,y,s,a='middle',c=MUTED): return text(x,y,s,8,c,500,a,True,ls='0.06em')
# ---------- TO-BE
W=1130;y0=50;lh=104;b=[eyebrow(30,28,'BPM · proceso TO-BE de Adult-Trainer · propuesta')]
b+=lanes(['Administrador','Kinesiólogo','Sistema','Persona mayor'],y0,lh,W)
cy=[y0+lh*i+lh/2 for i in range(4)]
A1,K1,K2,S1,P1,S2,G1,S3=230,334,446,558,670,782,886,996
# flujos
def P(d,dash=None,col=MUTED): return path(d,col,dash)
b.append(line(170,cy[0],178,cy[0]))
b.append(P(f'M282,{cy[0]} H{K1} V{cy[1]-26}'))
b.append(line(K1+48,cy[1],K2-48,cy[1]))
b.append(P(f'M{K2+48},{cy[1]} H{S1} V{cy[2]-26}'))
b.append(P(f'M{S1+48},{cy[2]} H{P1} V{cy[3]-26}'))
b.append(P(f'M{P1+48},{cy[3]} H{S2} V{cy[2]+26}'))
b.append(line(S2+48,cy[2],G1-30,cy[2]))
b.append(P(f'M{G1},{cy[2]+28} V{y0+4*lh-14} H{P1} V{cy[3]+26}')); b.append(label(G1+22,y0+4*lh-14,'SÍ',24,MUTED))
b.append(line(G1+30,cy[2],S3-48,cy[2])); b.append(tt(G1+42,cy[2]-6,'NO'))
b.append(line(S3,cy[2]-26,S3,cy[1]+26))
b.append(line(S3+48,cy[1],1082,cy[1]))
b.append(P(f'M{S3},{cy[1]-26} V{y0+lh+12} H{K2} V{cy[1]-26}',dash='4,3'))
b.append(label((S3+K2)/2,y0+lh+12,'SI REQUIERE AJUSTE · RF-22',150))
# elementos
b.append(ev(160,cy[0]))
b.append(task(A1,cy[0],'Crea las cuentas','CU-13 · RF-13'))
b.append(task(K1,cy[1],'Registra paciente y limitación','CU-03',planned=False))
b.append(task(K2,cy[1],'Compone y asigna la cápsula','CU-05 · CU-06'))
b.append(task(S1,cy[2],'Presenta su cápsula vigente','RF-18'))
b.append(task(P1,cy[3],'Ejecuta el ejercicio ante la cámara','CU-07',focal=True))
b.append(task(S2,cy[2],'Evalúa, guía por voz y corrige','CU-08',planned=False))
b.append(gw(G1,cy[2],'')); b.append(text(G1-8,cy[2]+46,'¿Quedan ejercicios?',8,MUTED,500,'end',True))
b.append(task(S3,cy[2],'Registra la sesión','CU-09 · RF-10'))
b.append(task(S3,cy[1],'Revisa evolución y observa','CU-10 · CU-12'))
b.append(ev(1092,cy[1],end=True))
save('bpm-tobe','BPM · proceso TO-BE','Proceso TO-BE: del plan del kinesiólogo al seguimiento','Proceso propuesto con carriles para administrador, kinesiólogo, sistema y persona mayor, desde la creación de cuentas hasta la revisión de la evolución.',W,y0+4*lh+24,'\n'.join(b),
 [('box','Existe en el sistema actual'),('box-ext','Planificado'),('box-focal','Actividad central'),('line','Flujo'),('line-dash','Ajuste del plan')])
# ---------- AS-IS
W=960;lh=130;b=[eyebrow(30,28,'BPM · proceso AS-IS · reconstruido de la carta del cliente, por validar')]
b+=lanes(['Kinesiólogo','Persona mayor'],y0,lh,W)
c=[y0+lh*i+lh/2 for i in range(2)]
X=[240,400,560,720]
b.append(ev(160,c[0]))
b.append(line(170,c[0],X[0]-48,c[0]))
b.append(P(f'M{X[0]+48},{c[0]} H{X[1]} V{c[1]-24}')); 
b.append(line(X[1]+48,c[1],X[2]-48,c[1]))
b.append(P(f'M{X[2]+48},{c[1]} H{X[3]} V{c[0]+24}'))
b.append(line(X[3]+48,c[0],850,c[0]))
b.append(task(X[0],c[0],'Prescribe ejercicios en la sesión',None,planned=False))
b.append(task(X[1],c[1],'Ejercita por su cuenta entre sesiones',None,planned=False))
b.append(task(X[2],c[1],'Cuenta lo que recuerda haber hecho',None,planned=False))
b.append(task(X[3],c[0],'Evalúa el avance con lo declarado',None,planned=False))
b.append(ev(862,c[0],end=True)); b.append(text(862,c[0]+28,'Sin registro',8,MUTED,500,'middle',True))
b.append(text(X[1],c[1]+44,'Nadie verifica si lo hace ni si lo hace bien',10,ACC,400,'middle',italic=True))
b.append(text(X[3],c[0]-44,'No queda rastro de lo que realmente hizo',10,ACC,400,'middle',italic=True))
save('bpm-asis','BPM · proceso AS-IS','Proceso AS-IS: el seguimiento entre sesiones','Reconstrucción del proceso actual: el kinesiólogo prescribe, la persona ejercita sola y el avance se evalúa con lo que ella recuerda.',W,y0+2*lh+24,'\n'.join(b),
 [('box','Actividad actual'),('line','Flujo'),('line-accent','Punto de dolor')])
