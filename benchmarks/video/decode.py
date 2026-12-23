"""Mesures FFmpeg séparées, Linux ou macOS. Python 3. Aucun fichier vidéo créé."""
from pathlib import Path
import subprocess,sys,json,statistics,resource
root=Path(__file__).resolve().parents[2]
def cpu():
 r=resource.getrusage(resource.RUSAGE_CHILDREN)
 return r.ru_utime+r.ru_stime
def bench(hz):
 start=cpu()
 for n in ['01','02','03']:
    subprocess.run(['ffmpeg','-nostdin','-v','error','-threads','1','-filter_threads','1','-i',str(root/'fixtures'/'videos'/(n+'.mp4')),'-an','-vf',f'fps={hz},scale=640:360,format=rgba','-f','null','-'],check=True)
 return round(cpu()-start,4)
runs={str(f):[] for f in (2,5,10)}
bench(10)
for row in [[2,5,10],[10,5,2],[5,2,10],[5,10,2],[2,10,5]]:
 for hz in row:runs[str(hz)].append(bench(hz))
print(json.dumps(dict(cpu_seconds_24s=runs,median={hz:statistics.median(a) for hz,a in runs.items()}),indent=2))
