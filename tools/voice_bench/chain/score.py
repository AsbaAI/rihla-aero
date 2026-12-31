"""Compare le son reçu par le serveur avec la phrase dite : début, fin et erreurs de lecture."""
import json
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import correlate
from asr import asr, cer
A=Path(__file__).parent/"out"; C=json.load(open(A/"corpus.json"))
cachef=A/"ref.json"; ref=json.load(open(cachef)) if cachef.exists() else {}
def head(clip,rx,r=48000):
    # décalage du clip dans l'enregistrement : négatif = début de phrase absent
    c=correlate(rx,clip,"full",method="fft"); lag=np.argmax(np.abs(c))-(len(clip)-1); return lag/r, (len(rx)-lag-len(clip))/r
for d in sys.argv[1:]:
    v=[];b=[];H=[];T=[];miss=[]
    for c in C:
        clip,r=sf.read(A/f"w/{c['id']}.wav",dtype="float32")
        if c["id"] not in ref: ref[c["id"]]=asr(np.pad(clip,(14400,14400)),r,c["lang"]); json.dump(ref,open(cachef,"w"),ensure_ascii=False)
        f=A/"rx"/d/f"{c['id']}.wav"
        if not f.exists(): miss.append(c["id"]); v.append(1); b.append(cer(c["text"],ref[c["id"]])); continue
        x,_=sf.read(f,dtype="float32"); h=asr(x,r,c["lang"]); e=cer(c["text"],h); v.append(e); b.append(cer(c["text"],ref[c["id"]])); a,z=head(clip,x); H.append(a); T.append(z)
        if e>b[-1]+.05 or a<0 or z<0: print(f"   {c['id']:14} début {a*1000:5.0f} fin {z*1000:5.0f} ms niv {np.max(np.abs(x)):.2f} | {c['text']} | {h} (réf {ref[c['id']]})")
    print(f"== {d}: CER {np.mean(v)*100:.1f}% (référence {np.mean(b)*100:.1f}%) phrases exactes {sum(e<.05 for e in v)}/{len(v)} (réf {sum(e<.05 for e in b)}), perdues {miss}, marge début méd {np.median(H)*1000:.0f} min {min(H)*1000:.0f}, coupées au début {sum(h<-.01 for h in H)}, à la fin {sum(t<-.01 for t in T)}")
