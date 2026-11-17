import re, sys, pathlib, subprocess, tempfile, shutil
src=pathlib.Path(sys.argv[1]).resolve(); scale=float(sys.argv[2]) if len(sys.argv)>2 else 2
t=src.read_text()
svg=re.search(r'<svg .*?</svg>',t,re.S).group(0)
vb=re.search(r'viewBox="0 0 (\d+) (\d+)"',svg); W,H=int(vb.group(1)),int(vb.group(2))
svg=re.sub(r'<svg ',f'<svg width="{int(W*scale)}" height="{int(H*scale)}" ',svg,count=1)
m=re.search(r'<link href="(https://fonts[^"]+)"',t); fonts=m.group(1) if m else None
linkTag=f'{linkTag}' if fonts else ''
wrap=f'<!doctype html><html><head><meta charset="utf-8">{linkTag}<style>html,body{{margin:0;padding:0;background:#f5f5f5}}svg{{display:block}}</style></head><body>{svg}</body></html>'
tmp=pathlib.Path(tempfile.mkdtemp()); f=tmp/'w.html'; f.write_text(wrap)
prof=tmp/'prof'; prof.mkdir()
(prof/'user.js').write_text(f'user_pref("layout.css.devPixelsPerPx","{scale}");')
out=src.with_suffix('.png')
r=subprocess.run(['firefox','--headless','--profile',str(prof),'--screenshot',str(out),f'--window-size={int(W*scale)},{int(H*scale)}',f'file://{f}'],capture_output=True,text=True,timeout=120)
print(r.stdout[-200:],r.stderr[-200:])
shutil.rmtree(tmp,ignore_errors=True)
