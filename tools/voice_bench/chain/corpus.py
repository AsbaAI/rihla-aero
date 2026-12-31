"""Phrases de voyageurs dites par des voix de synthèse Piper, et un brouhaha de hall."""
import json
import numpy as np
import sherpa_onnx
import soundfile as sf
from scipy.signal import fftconvolve, resample_poly
from math import gcd
from pathlib import Path
O=Path(__file__).parent/"out"
(O/"w").mkdir(parents=True,exist_ok=True)
R=48000
V={"siwis":"vits-piper-fr_FR-siwis-medium/fr_FR-siwis-medium","tom":"vits-piper-fr_FR-tom-medium/fr_FR-tom-medium","upmc":"vits-piper-fr_FR-upmc-medium/fr_FR-upmc-medium","ar":"vits-piper-ar_JO-kareem-medium/ar_JO-kareem-medium","en":"vits-piper-en_US-amy-low/en_US-amy-low","es":"vits-piper-es_ES-davefx-medium/es_ES-davefx-medium"}
T={"fr":["Toilettes","Oui","Non","Où sont les toilettes ?","Vol RX 101","Je cherche la porte A 3","Salle de prière","Je voudrais un café","Pharmacie","Où est la pharmacie ?","C'est où l'embarquement ?","J'ai perdu ma valise","Quelle heure est-il ?","Je veux un taxi pour Casablanca","Est-ce que mon vol est en retard ?","Finalement non, je préfère un restaurant","Hôpital","Change de devises","Fumer une cigarette, c'est possible où ?","Sortie"],
"en":["Where are the toilets?","Flight RX 101","I am looking for the pharmacy"],
"es":["¿Dónde están los baños?","Busco la farmacia","Sí"],
"ar":["أين الحمام؟","أبحث عن الصيدلية","أين قاعة الصلاة؟"]}
def load(k):
    p=str(O/V[k]); d=str(Path(p).parent)
    return sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=p+".onnx",tokens=d+"/tokens.txt",data_dir=d+"/espeak-ng-data"),num_threads=2)))
out=[]
for lang,voices in {"fr":["siwis","tom"],"en":["en"],"es":["es"],"ar":["ar"]}.items():
    for v in voices:
        t=load(v)
        for i,text in enumerate(T[lang]):
            a=t.generate(text,sid=0,speed=1.0); x=np.array(a.samples,dtype=np.float32); r=a.sample_rate
            g=gcd(R,r); x=resample_poly(x,R//g,r//g); e=np.abs(x)>.004*np.max(np.abs(x))*2; s=np.argmax(e); f=len(x)-np.argmax(e[::-1]); x=x[max(0,s-240):f+240]; x=x/np.max(np.abs(x))*.6
            n=f"{lang}_{v}_{i}"; sf.write(O/f"w/{n}.wav",x,R); out.append(dict(id=n,lang=lang,text=text,dur=len(x)/R))
json.dump(out,open(O/"corpus.json","w",encoding="utf-8"),ensure_ascii=False)
print(len(out))
# Brouhaha : neuf voix mêlées et un souffle grave, dans la réverbération du hall.
rng=np.random.default_rng(1); N=R*12; y=np.zeros(N)
S=["Le train part demain matin.","Nous avons mangé avec les enfants.","Il faut appeler ta mère.","La valise bleue est dans la voiture.","On se retrouve devant la grande entrée."]
for v in ("siwis","upmc","tom"):
    t=load(v)
    for k in range(3):
        a=t.generate(" ".join(rng.permutation(S)),sid=0,speed=.9+.1*k); x=np.array(a.samples); g=gcd(R,a.sample_rate)
        x=np.tile(resample_poly(x,R//g,a.sample_rate//g),3)[:N]; y+=np.roll(x,int(rng.integers(N)))
n=int(.6*R); y=fftconvolve(y,np.exp(-np.arange(n)/(.12*R))*rng.standard_normal(n))[:N]; y/=np.std(y)
w=np.cumsum(rng.standard_normal(N)); w-=np.convolve(w,np.ones(2000)/2000,"same"); y+=w/np.std(w)*.5
sf.write(O/"hall.wav",(y/np.max(np.abs(y))).astype(np.float32),R)
