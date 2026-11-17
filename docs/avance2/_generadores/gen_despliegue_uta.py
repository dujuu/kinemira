"""Despliegue de Kinemira en un servidor de la UTA. Escenario propuesto: todo lo que depende de la UTI está por confirmar."""
from dd import *

W, H = 1000, 440
b = []
# zonas
b.append(zone(30, 70, 220, 300, 'Personas usuarias'))
b.append(zone(300, 70, 420, 300, 'Servidor de la UTA (por confirmar)', dash=True))
b.append(zone(760, 70, 210, 300, 'Respaldo y publicación'))
# conexiones (antes que los nodos)
b.append(path('M230,138 H280 V118 H330', LINK, marker='arrow-link'))
b.append(path('M230,278 H280 V134 H330', LINK, marker='arrow-link'))
b.append(label(268,104,'HTTPS',44,LINK))
b.append(line(510,146,510,176,LINK,marker='arrow-link')); b.append(label(560,161,'reenvía',44,LINK))
b.append(line(510,236,510,266,LINK,marker='arrow-link')); b.append(label(560,251,'JWT · SQL',60,LINK))
b.append(path('M690,296 H745 V140 H780', MUTED, dash='4,3')); b.append(label(745,206,'copia (por definir)',120))
# nodos
b.append(node(50,110,180,60,'Kinesiólogo','navegador en la clínica',kind='user'))
b.append(node(50,240,180,60,'Persona mayor','computador o teléfono en casa',kind='user'))
b.append(node(330,96,360,50,'Caddy','HTTPS con certificado · puertos 80 y 443',kind='backend'))
b.append(node(330,176,360,60,'Flask + Socket.IO + motor de visión','contenedor Docker · un proceso',kind='focal'))
b.append(node(330,266,360,60,'Supabase local: PostgREST + PostgreSQL 17','datos clínicos · políticas por fila',kind='store'))
b.append(node(780,110,170,60,'Respaldo de la base','frecuencia y lugar por definir',kind='external'))
b.append(node(780,220,170,60,'GitHub · Actions','imagen y pruebas en cada cambio',kind='external'))
save('despliegue-uta','Despliegue en un servidor de la UTA','Despliegue de Kinemira en un servidor de la UTA (escenario propuesto)',
     'Las personas usuarias llegan por HTTPS a Caddy en un servidor de la UTA, que reenvía a un contenedor Docker con la aplicación y a Supabase. El respaldo y el servidor dependen de lo que confirme la UTI.',
     W,H,'\n'.join(b),
     [('box-ext','Por confirmar con la UTI'),('box','Componente'),('box-store','Almacén'),('line-link','HTTP y tiempo real'),('line-dash','Copia de seguridad')])
