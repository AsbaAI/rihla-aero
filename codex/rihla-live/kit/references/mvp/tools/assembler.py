"""Fabrique la démo autonome depuis les sources, sans aucun accès réseau."""
from pathlib import Path
import json, base64, re, sys
ROOT=Path(__file__).resolve().parents[1]

def data(f):
    return base64.b64encode((ROOT/f).read_bytes()).decode('ascii')
def source(f):
    return (ROOT/f).read_text(encoding='utf-8')

def build(out):
    html=source('index.html')
    css=source('ui.css')
    for f in ('bold.ttf','dm.ttf'):
        css=css.replace(f,'data:font/ttf;base64,'+data(f))
    html=html.replace('"rihla.svg"', '"data:image/svg+xml;base64,'+data('rihla.svg')+'"')
    html=html.replace('<link rel="stylesheet" href="ui.css">','<style>'+css+'</style>')
    html=html.replace('<head>',"""<head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src blob: data:; connect-src 'none'; base-uri 'none'; form-action 'none'">""")
    assets={n+'.'+ext:data('fixtures/'+n+'.'+ext) for n in ['01','02','03'] for ext in ['jpg','mp4','webm']}
    html=html.replace('<!-- BUNDLE -->','<script>window.RIHLA_MEDIA='+json.dumps(assets,separators=(',',':'))+';</script>')
    html=re.sub(r'<script src="([^"]+)"></script>',lambda m:'<script>\n'+source(m.group(1))+'\n</script>',html)
    html+='\n<!-- '+source('OFL.txt').replace('--','–')+' -->'
    out.write_text(html,encoding='utf-8')
    return out

if __name__=='__main__':
    print(build(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'Rihla_MVP.html'))

