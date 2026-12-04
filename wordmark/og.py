import subprocess
COL={'lime':('#E8F5BB','mono'),'citron':('#DDEB96','mono'),'ink':('#232323','reverse'),'sea':('#C8E0D9','primary')}
jobs=[]
for k in 'ABC':
  for name,(bg,mode) in COL.items():
    tex = '' if name=='ink' else '<div style="position:absolute;inset:0;background:url(file:///home/claude/kanpai/assets/tex/tex-silk.jpg) center/cover;mix-blend-mode:soft-light;opacity:{.3 if name=="citron" else .55}"></div>'
    glow = 'transparent' if name in ('citron','lime') else 'radial-gradient(ellipse at 50% 55%,rgba(255,255,255,.08),rgba(0,0,0,.25) 90%)' if name=='ink' else 'radial-gradient(ellipse at 50% 50%,rgba(255,255,255,.25),rgba(255,255,255,0) 70%)'
    foot_c = 'rgba(250,249,246,.6)' if name=='ink' else 'rgba(35,35,35,.6)'
    html=f'''<body style="margin:0;width:1200px;height:630px;overflow:hidden;background:{bg};position:relative;display:grid;place-items:center;font-family:'IBM Plex Mono',ui-monospace,monospace">
{tex}<div style="position:absolute;inset:0;background:{glow}"></div>
<img src="file:///home/claude/kanpai/wordmark/out/{k}/kanpai-lockup-horizontal-{mode}.svg" style="position:relative;width:620px">
<div style="position:absolute;bottom:44px;left:0;right:0;text-align:center;font-size:20px;letter-spacing:.14em;color:{foot_c}">KANPAI.EVENTS</div></body>'''
    open(f'/tmp/og-{k}-{name}.html','w').write(html)
    jobs.append(subprocess.Popen(['python3','snap.py',f'file:///tmp/og-{k}-{name}.html',f'out/og-{k}-{name}.png','1200','630']))
[j.wait() for j in jobs]
