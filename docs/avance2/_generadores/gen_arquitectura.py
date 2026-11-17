"""Arquitectura del producto con las herramientas elegidas (tipo arquitectura, una sola variante)."""
from dd import *

W, H = 1000, 480
b = [eyebrow(30, 28, 'Arquitectura · herramientas seleccionadas')]
# zonas
b.append(zone(30, 70, 210, 250, 'Equipo de la persona usuaria'))
b.append(zone(460, 70, 290, 300, 'Contenedor Docker · Kinemira'))
b.append(zone(780, 70, 190, 250, 'Supabase local'))
# conexiones (antes que los nodos)
b.append(path('M220,170 H410 V150 H480', LINK, marker='arrow-link')); b.append(label(330,162,'HTTP · WEBSOCKET',100,LINK))
b.append(path('M135,134 V92 H300', MUTED, dash='5,4'))
b.append(path('M420,92 H445 V122 H480', MUTED, dash='5,4'))
b.append(line(605,182,605,262)); b.append(label(605,224,'LLAMADA EN PROCESO',112))
b.append(line(730,128,800,128,LINK,marker='arrow-link')); b.append(label(765,120,'HTTP · JWT',60,LINK))
b.append(line(880,172,880,240)); b.append(label(880,208,'SQL',32))
b.append(line(605,418,605,370,MUTED,dash='4,3')); b.append(label(605,396,'IMAGEN',48))
# nodos
b.append(node(50,134,170,72,'Navegador','cámara · voz · Vue 3 · JS',kind='user'))
b.append(node(300,66,120,52,'Caddy','HTTPS · publicación',kind='external'))
b.append(node(480,100,250,82,'Flask + Socket.IO','blueprints · servicios · repositorios',kind='backend'))
b.append(node(480,262,250,82,'Motor de visión','MediaPipe · OpenCV · OneEuro',kind='focal'))
b.append(node(800,100,150,72,'PostgREST','API de datos · RLS',kind='backend'))
b.append(node(800,240,150,72,'PostgreSQL 17','16 tablas · migraciones',kind='store'))
b.append(node(480,418,250,36,'GitHub · Actions','CI: lint, pruebas, imagen',kind='external'))
save('arquitectura','Arquitectura del producto','Arquitectura de Kinemira con las herramientas elegidas',
     'El navegador se comunica con la aplicación Flask en un contenedor Docker, que usa el motor de visión en proceso y consulta a Supabase local; Caddy solo se usa al publicar.',
     W,H,'\n'.join(b),
     [('box-focal','Motor ya existente'),('box','Componente'),('box-store','Almacén'),('box-ext','Externo u opcional'),('line','Llamada'),('line-link','HTTP y tiempo real'),('line-dash','Solo al publicar')])
