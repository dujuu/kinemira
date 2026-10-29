import re, pathlib
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from PIL import Image
BASE=pathlib.Path('/home/duju/Escritorio/proyectoVision/docs/avance2')
md=(BASE/'informe-avance2.md').read_text().split('\n')
doc=Document()
sec=doc.sections[0]; sec.page_width=Cm(21); sec.page_height=Cm(29.7)
for a in ('left_margin','right_margin'): setattr(sec,a,Cm(2.2))
sec.top_margin=Cm(2.6); sec.bottom_margin=Cm(2.2)
USABLE=21-4.4
st=doc.styles['Normal']; st.font.name='Calibri'; st.font.size=Pt(11)
st.element.rPr.rFonts.set(qn('w:eastAsia'),'Calibri')
st.paragraph_format.space_after=Pt(6); st.paragraph_format.line_spacing=1.1
for name,size,color in (('Heading 1',16,'2E44AD'),('Heading 2',13,'2D3142'),('Heading 3',11.5,'4F5D75')):
    h=doc.styles[name]; h.font.name='Calibri'; h.font.size=Pt(size); h.font.bold=True; h.font.color.rgb=RGBColor.from_string(color)
    h.element.rPr.rFonts.set(qn('w:eastAsia'),'Calibri'); h.paragraph_format.space_before=Pt(14 if name=='Heading 1' else 10); h.paragraph_format.space_after=Pt(6); h.paragraph_format.keep_with_next=True
# encabezado / pie según formato UTA
hp=sec.header.paragraphs[0]; hp.alignment=WD_ALIGN_PARAGRAPH.LEFT
for i,t in enumerate(['UNIVERSIDAD DE TARAPACÁ','DEPARTAMENTO DE INGENIERÍA EN COMPUTACIÓN E INFORMÁTICA','FACULTAD DE INGENIERÍA']):
    r=hp.add_run(t+('\n' if i<2 else '')); r.font.size=Pt(8); r.bold=(i==0); r.font.color.rgb=RGBColor(0x4F,0x5D,0x75)
fp=sec.footer.paragraphs[0]; r=fp.add_run('Elaborado por Juan Meneses y Andrea Navia · Kinemira · Informe de Avance 2, Parte 2        Página '); r.font.size=Pt(8)
def field(par,code):
    r=par.add_run(); r.font.size=Pt(8)
    for t,txt in (('begin',None),('instr',code),('end',None)):
        if t=='instr':
            e=OxmlElement('w:instrText'); e.set(qn('xml:space'),'preserve'); e.text=txt
        else:
            e=OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'),t)
        r._r.append(e)
field(fp,'PAGE')
def shade(cell,color):
    tcPr=cell._tc.get_or_add_tcPr(); s=OxmlElement('w:shd'); s.set(qn('w:val'),'clear'); s.set(qn('w:color'),'auto'); s.set(qn('w:fill'),color); tcPr.append(s)
def add_inline(par,text,size=None,bold=False):
    for part in re.split(r'(\*\*.+?\*\*|`.+?`|(?<![\w*])\*[^*\s][^*]*?\*(?![\w*]))',text):
        if not part: continue
        if part.startswith('**') and part.endswith('**'):
            r=par.add_run(part[2:-2]); r.bold=True
        elif part.startswith('`') and part.endswith('`'):
            inner=part[1:-1]
            if inner.startswith('[PENDIENTE'):
                r=par.add_run(inner); r.bold=True; r.font.highlight_color=7
            else:
                r=par.add_run(inner); r.font.name='Consolas'; r._r.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Consolas'); r.font.size=Pt((size or 11)-1)
                continue
        elif part.startswith('*') and part.endswith('*') and len(part)>2:
            r=par.add_run(part[1:-1]); r.italic=True
        else:
            r=par.add_run(part); r.bold=bold
        if size: r.font.size=Pt(size)
def add_picture(par,path,width_cm):
    p=BASE/path
    im=Image.open(p); w,h=im.size
    wcm=min(width_cm,USABLE); 
    if wcm*h/w>21: wcm=21*w/h
    par.add_run().add_picture(str(p),width=Cm(wcm))
def cell_fill(cell,text,size):
    cell.text=''; par=cell.paragraphs[0]; par.paragraph_format.space_after=Pt(2); par.paragraph_format.line_spacing=1.0
    m=re.fullmatch(r'!\[[^\]]*\]\(([^)]+)\)',text.strip())
    if m: add_picture(par,m.group(1),8.2); return
    add_inline(par,text,size)
def add_table(rows):
    hdr=[c.strip() for c in rows[0].strip().strip('|').split('|')]
    body=[[c.strip() for c in r.strip().strip('|').split('|')] for r in rows[2:]]
    ncol=len(hdr); size=8 if ncol>=6 else (9 if ncol>=4 else 9.5)
    if not any(hdr): # tabla de portada sin encabezado
        pass
    t=doc.add_table(rows=0,cols=ncol); t.style='Table Grid'; t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.autofit=False
    allrows=([hdr] if any(hdr) else [])+body
    weights=[]
    for j in range(ncol):
        cells=[r[j] if j<len(r) else '' for r in allrows]
        if any(c.startswith('![') for c in cells): weights.append(-1); continue
        weights.append(min(max(sum(len(c) for c in cells)/max(len(cells),1),6),55)**0.85+4)
    imgcols=[j for j,w in enumerate(weights) if w<0]
    fixed=8.4*len(imgcols); rest=USABLE-fixed
    tw=sum(w for w in weights if w>0) or 1
    widths=[8.4 if w<0 else max(rest*w/tw,1.9) for w in weights]
    for j in range(ncol): t.columns[j].width=Cm(widths[j])
    for i,r in enumerate(allrows):
        row=t.add_row()
        for j in range(ncol):
            c=row.cells[j]; c.width=Cm(widths[j]); cell_fill(c,r[j] if j<len(r) else '',size)
            if any(hdr) and i==0:
                shade(c,'E4E8F5')
                for p in c.paragraphs:
                    for rn in p.runs: rn.bold=True
    doc.add_paragraph().paragraph_format.space_after=Pt(2)
i=0; para_buf=[]
def flush(): pass
while i<len(md):
    ln=md[i]
    if ln.startswith('::: portada'):
        i+=1; lines=[]
        while md[i].strip()!=':::': lines.append(md[i]); i+=1
        for k,t in enumerate(lines):
            p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run(t); r.bold=(k<2); r.font.size=Pt(15 if k==0 else 12 if k<2 else 11); r.font.color.rgb=RGBColor(0x2D,0x31,0x42)
        p=doc.add_paragraph(); p.paragraph_format.space_after=Pt(60)
        i+=1; continue
    if ln.strip()=='<!-- pagebreak -->':
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE); i+=1; continue
    if ln.startswith('# '):
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run(ln[2:]); r.bold=True; r.font.size=Pt(26); r.font.color.rgb=RGBColor(0x2E,0x44,0xAD); p.paragraph_format.space_after=Pt(14); i+=1; continue
    if ln.startswith('## '): doc.add_heading(ln[3:],level=1); i+=1; continue
    if ln.startswith('### '): doc.add_heading(ln[4:],level=2); i+=1; continue
    if ln.startswith('#### '): doc.add_heading(ln[5:],level=3); i+=1; continue
    if ln.lstrip().startswith('|') or (ln.startswith('> |')):
        rows=[]
        while i<len(md) and (md[i].lstrip().startswith('|') or md[i].startswith('> |')):
            rows.append(md[i].lstrip('> ').strip() if md[i].startswith('>') else md[i]); i+=1
        add_table(rows); continue
    m=re.fullmatch(r'!\[([^\]]*)\]\(([^)]+)\)',ln.strip())
    if m:
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next=True
        add_picture(p,m.group(2),USABLE)
        c=doc.add_paragraph(); c.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=c.add_run(m.group(1)); r.italic=True; r.font.size=Pt(9); i+=1; continue
    if ln.startswith('> '):
        p=doc.add_paragraph(); p.paragraph_format.left_indent=Cm(0.8); add_inline(p,ln[2:],10); i+=1; continue
    if ln.strip()=='>': i+=1; continue
    m=re.match(r'^(\s*)- (.*)',ln)
    if m:
        p=doc.add_paragraph(style='List Bullet'); add_inline(p,m.group(2)); p.paragraph_format.space_after=Pt(3); i+=1; continue
    m=re.match(r'^(\d+)\. (.*)',ln)
    if m:
        p=doc.add_paragraph(); p.paragraph_format.left_indent=Cm(0.9); p.paragraph_format.first_line_indent=Cm(-0.6); add_inline(p,m.group(1)+'. '+m.group(2)); p.paragraph_format.space_after=Pt(3); i+=1; continue
    if not ln.strip(): i+=1; continue
    p=doc.add_paragraph(); add_inline(p,ln.strip())
    if re.match(r'^Arica, Chile$',ln.strip()): p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    i+=1
doc.save(BASE/'informe-avance2.docx'); print('ok')
