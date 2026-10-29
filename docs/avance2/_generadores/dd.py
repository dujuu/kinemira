# Helpers para generar diagramas con el sistema de diseño de diagram-design (minimal light, paleta por defecto)
import html, pathlib
OUT = pathlib.Path('/home/duju/Escritorio/proyectoVision/docs/avance2/diagramas')
INK='#2d3142'; MUTED='#4f5d75'; SOFT='#7a8399'; ACC='#eb6c36'; LINK='#2e5aa8'; PAPER='#f5f5f5'
ACCT='rgba(235,108,54,0.08)'; RULE='rgba(45,49,66,0.12)'
SANS="'Geist', system-ui, sans-serif"; MONO="'Geist Mono', ui-monospace, monospace"

def esc(s): return html.escape(str(s), quote=False)

def page(slug, eyebrow, title, desc, W, H, body, min_w=None):
    min_w = min_w or W
    return f'''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(title)}</title>
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    :root {{ --color-paper:#f5f5f5; --color-ink:#2d3142; --color-muted:#4f5d75; --color-accent:#eb6c36;
      --font-sans:'Geist',system-ui,sans-serif; --font-serif:'Instrument Serif',serif; --font-mono:'Geist Mono',ui-monospace,monospace; }}
    body {{ font-family:var(--font-sans); background:var(--color-paper); color:var(--color-ink); min-height:100vh; display:flex; align-items:center; justify-content:center; padding:3rem 2rem; }}
    .frame {{ max-width:1200px; width:100%; }}
    .diagram-container {{ width:100%; overflow-x:auto; }}
    .eyebrow {{ font-family:var(--font-mono); font-size:.66rem; font-weight:500; letter-spacing:.18em; text-transform:uppercase; color:var(--color-muted); margin-bottom:.5rem; }}
    h1 {{ font-family:var(--font-serif); font-size:clamp(1.5rem,2.4vw + .75rem,2rem); font-weight:400; letter-spacing:-.02em; line-height:1.15; margin-bottom:1.5rem; }}
    svg {{ width:100%; min-width:{min_w}px; display:block; }}
    @media print {{ .diagram-container {{ overflow-x:visible; }} svg {{ min-width:0; }} }}
  </style>
</head>
<body>
  <div class="frame">
    <p class="eyebrow">{esc(eyebrow)}</p>
    <h1>{esc(title)}</h1>
    <div class="diagram-container">
      <svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{slug}-title {slug}-desc">
        <title id="{slug}-title">{esc(title)}</title>
        <desc id="{slug}-desc">{esc(desc)}</desc>
        <defs>
          <marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="#4f5d75"/></marker>
          <marker id="arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="#eb6c36"/></marker>
          <marker id="arrow-link" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="#2e5aa8"/></marker>
          <marker id="arrow-open" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polyline points="0 0, 8 3, 0 6" fill="none" stroke="#4f5d75" stroke-width="1.2"/></marker>
        </defs>
        <rect width="100%" height="100%" fill="#f5f5f5"/>
{body}
      </svg>
    </div>
  </div>
</body>
</html>
'''

def text(x,y,s,size=12,fill=INK,weight=400,anchor='start',mono=False,italic=False,ls=None):
    fam = MONO if mono else SANS
    extra = f' letter-spacing="{ls}"' if ls else ''
    st = ' font-style="italic"' if italic else ''
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" font-family="{fam}" text-anchor="{anchor}"{extra}{st}>{esc(s)}</text>'

def eyebrow(x,y,s,fill=SOFT,anchor='start'):
    return text(x,y,s.upper(),8,fill,500,anchor,True,ls='0.14em')

def node(x,y,w,h,name,sub=None,tag=None,kind='backend'):
    """kind: focal | backend | store | external | user"""
    fill,stroke,dash,sw = {'focal':(ACCT,ACC,'',1.4),'backend':('#ffffff',INK,'',1),'store':(RULE,MUTED,'',1),
        'external':('rgba(45,49,66,0.03)',MUTED,'4,3',1),'user':('#ffffff',MUTED,'',1)}[kind]
    d = f' stroke-dasharray="{dash}"' if dash else ''
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#f5f5f5"/>'
    s += f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'
    ty = y+h/2+(4 if not sub else -2)
    if tag:
        tw = len(tag)*5.6+10
        s += f'<rect x="{x+8}" y="{y-6}" width="{tw:.0f}" height="12" rx="2" fill="#f5f5f5" stroke="{stroke}" stroke-width="0.8"/>'
        s += text(x+8+tw/2,y+3,tag.upper(),7,stroke if kind!='backend' else MUTED,500,'middle',True,ls='0.12em')
    s += text(x+w/2,ty,name,12,INK,600,'middle')
    if sub: s += text(x+w/2,ty+14,sub,9,SOFT,400,'middle',True)
    return s

def label(cx,cy,s,w=None,color=MUTED):
    w = w or len(s)*5.4+10
    return (f'<rect x="{cx-w/2:.0f}" y="{cy-8}" width="{w:.0f}" height="14" rx="2" fill="#f5f5f5"/>'
            + text(cx,cy+3,s.upper(),8,color,500,'middle',True,ls='0.06em'))

def line(x1,y1,x2,y2,color=MUTED,dash=None,marker='arrow',sw=1.2):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    m = f' marker-end="url(#{marker})"' if marker else ''
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}{m}/>'

def path(d,color=MUTED,dash=None,marker='arrow',sw=1.2):
    dd = f' stroke-dasharray="{dash}"' if dash else ''
    m = f' marker-end="url(#{marker})"' if marker else ''
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{dd}{m}/>'

def zone(x,y,w,h,name,dash=False):
    d = ' stroke-dasharray="4,4"' if dash else ''
    st = 'rgba(45,49,66,0.20)' if dash else 'rgba(45,49,66,0.10)'
    lw = len(name)*5.6+16
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="rgba(45,49,66,0.02)" stroke="{st}" stroke-width="1"{d}/>'
            f'<rect x="{x+10}" y="{y-6}" width="{lw:.0f}" height="12" rx="2" fill="#f5f5f5"/>'
            + text(x+18,y+3,name.upper(),8,SOFT,500,'start',True,ls='0.14em'))

def legend(y, items, W, x0=40):
    """items: list of (kind, text). kinds: box-focal, box, box-store, box-ext, line, line-dash, line-accent, line-link"""
    s = f'<line x1="{x0}" y1="{y-16}" x2="{W-40}" y2="{y-16}" stroke="{RULE}" stroke-width="1"/>'
    x = x0
    for kind,t in items:
        if kind.startswith('box'):
            fill,stroke,dash={'box-focal':(ACCT,ACC,''),'box':('#ffffff',INK,''),'box-store':(RULE,MUTED,''),'box-ext':('rgba(45,49,66,0.03)',MUTED,'4,3'),'box-user':('#ffffff',MUTED,'')}[kind]
            d=f' stroke-dasharray="{dash}"' if dash else ''
            s += f'<rect x="{x}" y="{y-6}" width="16" height="10" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1"{d}/>'; x+=22
        else:
            col={'line':MUTED,'line-dash':MUTED,'line-accent':ACC,'line-link':LINK}[kind]
            d=' stroke-dasharray="4,3"' if kind=='line-dash' else ''
            s += f'<line x1="{x}" y1="{y-1}" x2="{x+20}" y2="{y-1}" stroke="{col}" stroke-width="1.2"{d}/>'; x+=26
        s += text(x,y+2,t,9,MUTED,400,'start',True); x += len(t)*5.5+22
    return s

def save(slug, eyebrow_s, title, desc, W, H, body, legend_items=None):
    if legend_items:
        H2 = H+60
        body += legend(H+28, legend_items, W)
    else: H2=H
    (OUT/f'{slug}.html').write_text(page(slug, eyebrow_s, title, desc, W, H2, body))
    print('ok', slug, W, H2)
