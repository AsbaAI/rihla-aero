"""Assemble le calculateur autonome sans serveur ni CDN."""
import sys
from pathlib import Path

if __name__=="__main__":
    folder=Path(__file__).parent
    def read(filename):
        return (folder/filename).read_text(encoding="utf-8")
    html=read("index.html").replace('<link rel="stylesheet" href="style.css">','<style>'+read('style.css')+'</style>')
    for name in ("model.js","app.js"):
        html=html.replace(f'<script src="{name}"></script>',"<script>"+read(name)+"</script>")
    html=html.replace('<a id="back" href="/">','<a id="back" hidden href="/">')
    Path(sys.argv[1]).write_text(html,encoding="utf-8")
