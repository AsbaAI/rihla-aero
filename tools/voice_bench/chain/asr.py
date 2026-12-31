"""Whisper Small local : lit ce que le serveur a reçu. Erreur en caractères (CER)."""
import sherpa_onnx, re, unicodedata
from pathlib import Path
D=str(Path(__file__).parent/"out/sherpa-onnx-whisper-small/small-")
_r={}
def asr(x,rate,lang):
    if lang not in _r: _r[lang]=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=D+"encoder.int8.onnx",decoder=D+"decoder.int8.onnx",tokens=D+"tokens.txt",language=lang,task="transcribe",num_threads=2,tail_paddings=1500)
    s=_r[lang].create_stream(); s.accept_waveform(rate,x.astype("float32")); _r[lang].decode_stream(s); return s.result.text.strip()
def norm(t):
    t="".join(c for c in unicodedata.normalize("NFKD",t.lower()) if not unicodedata.combining(c)); return re.sub(r"[^\w]+"," ",t).split()
def dist(a,b):
    p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1): q.append(min(p[j]+1,q[-1]+1,p[j-1]+(x!=y)))
        p=q
    return p[-1]
def cer(ref,h): a="".join(norm(ref)); b="".join(norm(h)); return min(1,dist(a,b)/max(1,len(a)))
