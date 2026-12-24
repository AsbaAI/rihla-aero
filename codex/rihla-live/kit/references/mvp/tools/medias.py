"""Génère les variantes WebM et les affiches des vidéos déjà fournies."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
for name in ('01','02','03'):
    v=ROOT/'fixtures'/name
    args=['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(v.with_suffix('.mp4'))]
    subprocess.run(args+['-ss','4','-frames:v','1','-q:v','3',str(v.with_suffix('.jpg'))],check=True)
    subprocess.run(args+['-an','-c:v','libvpx-vp9','-crf','26','-b:v','0','-row-mt','1','-threads','4','-speed','4','-pix_fmt','yuv420p',str(v.with_suffix('.webm'))],check=True)
