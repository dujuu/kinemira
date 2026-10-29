from dd import *
W=960;b=[eyebrow(30,28,'Diagrama de despliegue · escenario local implementado y escenario WAN pendiente')]
def host(x,y,w,h,name,tag,kind,chips,sub=None):
    stroke,fill,dash=(ACC,ACCT,'') if kind=='focal' else ((MUTED,'#ffffff','4,3') if kind=='pending' else (INK,'#ffffff',''))
    d=f' stroke-dasharray="{dash}"' if dash else ''
    s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#f5f5f5"/><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.2"{d}/>'
    tw=len(tag)*5.6+10
    s+=f'<rect x="{x+8}" y="{y-6}" width="{tw:.0f}" height="12" rx="2" fill="#f5f5f5" stroke="{stroke}" stroke-width="0.8"/>'+text(x+8+tw/2,y+3,tag.upper(),7,stroke,500,'middle',True,ls='0.12em')
    s+=text(x+12,y+26,name,12,INK,600)
    if sub: s+=text(x+12,y+40,sub,9,SOFT,400,'start',True)
    cy=y+(50 if sub else 40)
    for (n,v) in chips:
        s+=f'<rect x="{x+12}" y="{cy}" width="{w-24}" height="24" rx="4" fill="rgba(45,49,66,0.05)" stroke="{MUTED}" stroke-width="0.8"/>'
        s+=text(x+20,cy+16,n,11,INK,400)+text(x+w-20,cy+16,v,9,SOFT,400,'end',True); cy+=32
    return s
b.append(zone(30,66,640,340,'PC del cliente · Hogar de Cristo'))
b.append(zone(700,66,230,340,'Domicilio · pendiente',dash=True))
# rutas primero
b.append(line(250,160,340,160,MUTED)); b.append(text(295,150,'HTTP + WS',8,MUTED,500,'middle',True)); b.append(text(295,178,':5000',8,MUTED,500,'middle',True))
b.append(line(155,300,155,200,MUTED)); b.append(text(163,255,'USB · getUserMedia',8,MUTED,500,'start',True))
b.append(line(490,236,490,300,MUTED)); b.append(text(498,272,'HTTP :54321',8,MUTED,500,'start',True))
b.append(path('M720,196 H644',ACC,dash='5,4',marker='arrow-accent')) 
b.append(text(682,186,'HTTPS :443',8,ACC,500,'middle',True)); 
# nodos
b.append(host(60,104,190,96,'Navegador web','cliente','backend',[('Chrome / Firefox','moderno')]))
b.append(node(60,300,190,56,'Cámara web','hardware del equipo',kind='external'))
b.append(host(340,104,300,132,'Contenedor adult-trainer','docker','backend',[('python:3.12-slim','3.12.13'),('Flask + Socket.IO','3.1.3'),('MediaPipe + OpenCV','0.10.35 / 5.0.0')]))
b.append(host(340,300,300,96,'Supabase local','servicio','store',[('PostgreSQL','17'),]))
b.append(host(720,104,190,96,'Navegador web','cliente','pending',[('con certificado','[PENDIENTE]')]))
b.append(text(30,436,'La cámara del navegador solo opera en contexto seguro (HTTPS o localhost). En el PC local funciona sin certificado; desde otro equipo de la LAN o desde',9,MUTED,400,'start',True))
b.append(text(30,450,'el domicilio requiere HTTPS (HU-31). No hay servidor: el alojamiento remoto no está decidido [PENDIENTE].',9,MUTED,400,'start',True))
save('despliegue','Diagrama de despliegue · Adult-Trainer','Despliegue de Adult-Trainer','Nodos del sistema instalados en el PC del cliente, los protocolos entre ellos y el escenario de acceso remoto pendiente.',W,470,'\n'.join(b),
 [('box','Nodo implementado'),('box-store','Almacén'),('box-ext','Hardware o escenario pendiente'),('line','Ruta local'),('line-accent','Acceso WAN pendiente')])
