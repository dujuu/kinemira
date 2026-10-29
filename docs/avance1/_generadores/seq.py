from dd import *
def frame(x,y,w,h,op,guard,dash=False):
    d=' stroke-dasharray="6,3"' if dash else ''
    s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="rgba(45,49,66,0.02)" stroke="rgba(45,49,66,0.30)" stroke-width="1"{d}/>'
    s+=f'<rect x="{x}" y="{y}" width="{len(op)*7+18}" height="16" rx="2" fill="#f5f5f5" stroke="rgba(45,49,66,0.30)" stroke-width="1"/>'
    s+=text(x+(len(op)*7+18)/2,y+12,op,8,MUTED,500,'middle',True,ls='0.12em')
    s+=text(x+len(op)*7+26,y+12,guard,8,MUTED,400,'start',True)
    return s
def build(lifes, bottom, msgs, frames=(), bars=()):
    """lifes: list of (name, sub, x, kind). msgs: (i_from,i_to,y,text,style) style: call|ret|acc|link"""
    xs=[l[2] for l in lifes]
    b=[]
    for (n,sub,x,k) in lifes:
        b.append(f'<line x1="{x}" y1="92" x2="{x}" y2="{bottom}" stroke="rgba(45,49,66,0.20)" stroke-width="1" stroke-dasharray="3,3"/>')
    for f in frames: b.append(frame(*f[:5],**({'dash':f[5]} if len(f)>5 else {})) if False else frame(f[0],f[1],f[2],f[3],f[4],f[5],f[6] if len(f)>6 else False))
    for (x,y1,y2) in bars: b.append(f'<rect x="{x-4}" y="{y1}" width="8" height="{y2-y1}" fill="rgba(45,49,66,0.06)" stroke="{MUTED}" stroke-width="0.8"/>')
    for (i,j,y,t,st) in msgs:
        x1,x2=xs[i],xs[j]; d=1 if x2>x1 else -1
        x1+=4*d; x2-=4*d
        color={'call':MUTED,'ret':MUTED,'acc':ACC,'link':LINK}[st]
        mk={'call':'arrow','ret':'arrow','acc':'arrow-accent','link':'arrow-link'}[st]
        dash='4,3' if st=='ret' else None
        b.append(line(x1,y,x2,y,color,dash=dash,marker=mk,sw=1.3 if st=='acc' else 1.2))
        b.append(text((x1+x2)/2,y-6,t,8.5,ACC if st=='acc' else (LINK if st=='link' else MUTED),500 if st=='acc' else 400,'middle',True))
    for (n,sub,x,k) in lifes:
        b.append(node(x-70,44,140,44,n,sub,kind=k))
    return '\n'.join(b)
