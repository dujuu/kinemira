# BPMN revisado (Avance 2): proceso de Kinemira tal como quedó implementado, con carriles por actor.
from dd import *

W, H = 1560, 640
body = []
carriles = [('Administrador', 60, 200), ('Kinesiólogo', 200, 340), ('Sistema', 340, 480), ('Persona mayor', 480, 620)]
for i, (nombre, y0, y1) in enumerate(carriles):
    body.append(f'<rect x="40" y="{y0}" width="1500" height="{y1 - y0}" fill="{"#ffffff" if i % 2 == 0 else "#f7f8fa"}" stroke="{RULE}" stroke-width="1"/>')
    body.append(f'<rect x="40" y="{y0}" width="140" height="{y1 - y0}" fill="#eef1f5" stroke="{RULE}" stroke-width="1"/>')
    body.append(text(110, (y0 + y1) / 2 + 4, nombre, 12, INK, 600, 'middle'))

# eventos de inicio y fin
body.append(f'<circle cx="230" cy="130" r="12" fill="#ffffff" stroke="{INK}" stroke-width="1.5"/>')
body.append(f'<circle cx="1495" cy="260" r="12" fill="#ffffff" stroke="{INK}" stroke-width="3"/>')

# actividades
body += [
    node(250, 100, 190, 60, 'Crea cuentas clínicas', 'CU-13', kind='backend'),
    node(500, 100, 200, 60, 'Mantiene la biblioteca', 'CU-04 · Otago', kind='backend'),
    node(250, 230, 190, 60, 'Registra paciente', 'CU-03 · limitación', kind='backend'),
    node(500, 230, 200, 60, 'Compone y asigna', 'CU-05 · CU-06', kind='backend'),
    node(760, 230, 190, 60, 'Entrega código de acceso', 'HU-12', kind='backend'),
    node(1000, 230, 200, 60, 'Revisa evolución', 'CU-10 · CU-12', kind='backend'),
    node(1260, 230, 180, 60, 'Ajusta el plan', 'copia la cápsula', kind='focal'),
    node(500, 360, 200, 60, 'Guarda la asignación', 'vigencia sin solapes', kind='backend'),
    node(1000, 360, 200, 60, 'Evalúa por cámara', 'guía por voz · corrige', kind='focal'),
    node(1300, 360, 200, 60, 'Guarda la sesión', 'solo si hubo actividad', kind='backend'),
    node(760, 510, 190, 60, 'Entra con su código', 'sin contraseña', kind='backend'),
    node(1000, 510, 200, 60, 'Ejecuta la serie', 'recorrido guiado', kind='focal'),
]

# decisión: ¿quedan series?
body.append('<polygon points="1250,370 1270,390 1250,410 1230,390" fill="#ffffff" stroke="' + INK + '" stroke-width="1"/>')
body.append(text(1250, 352, '¿Quedan series?', 10, INK, 400, 'middle'))

# flujos
body += [
    line(242, 130, 250, 130),
    line(345, 160, 345, 230),
    line(600, 160, 600, 230, color=MUTED, dash='4,3'),
    line(440, 260, 500, 260),
    line(700, 260, 760, 260),
    line(600, 290, 600, 360),
    line(855, 290, 855, 510),
    line(950, 540, 1000, 540),
    line(1100, 510, 1100, 420),
    line(1200, 390, 1230, 390),
    line(1270, 390, 1300, 390),
    text(1285, 382, 'no', 9, MUTED, 400, 'middle'),
    line(1440, 260, 1483, 260),
    line(1260, 260, 1260, 260),
    line(1200, 260, 1260, 260),
]
body.append(path('M1250,410 V540 H1200', color=MUTED, dash='4,3'))
body.append(text(1262, 470, 'sí, siguiente serie', 9, MUTED, 400, 'start'))
body.append(path('M1400,360 V320 H1100 V290', color=MUTED))
body.append(path('M700,390 H730 V540 H760', color=MUTED))

legend_items = [('box', 'Actividad existente'), ('box-focal', 'Actividad central'), ('line', 'Flujo'), ('line-dash', 'Retorno o insumo')]
save('bpm-tobe-avance2', '', 'Proceso de Kinemira revisado (BPMN)',
     'Proceso de Kinemira con carriles por actor: administrador, kinesiólogo, sistema y persona mayor. Recoge el ingreso con código, el recorrido por series y el ajuste del plan.',
     W, H, body, legend_items)
