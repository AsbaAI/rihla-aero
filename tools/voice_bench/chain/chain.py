"""Du micro au serveur : vraie borne, vraie liaison WebRTC, et un faux serveur qui garde le son reçu."""
import base64
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
os.environ["RIHLA_INTERACTIVE"]="1"
root=Path(__file__).resolve().parents[3]; sys.path[:0]=[str(root),str(root/"tests")]
from playwright.sync_api import sync_playwright
from browser_directions import demo
from browser_interactive import mock_realtime
from services.terminal import speech
import numpy as np
import soundfile as sf
A=Path(__file__).parent/"out"
INIT=(Path(__file__).parents[1]/"face.py").read_text().split('INIT="""')[1].split('"""')[0]
INIT="window.NRTC=window.RTCPeerConnection;\n"+INIT.replace("(Math.random()-.5)*.002","0")
AFTER="""
const base=window.RTCPeerConnection; window.turns=[]; window.ends=[];
window.RTCPeerConnection=class extends base{
 addTrack(track){ super.addTrack(track); (async()=>{ const a=new NRTC(),b=new NRTC(); a.onicecandidate=e=>e.candidate&&b.addIceCandidate(e.candidate); b.onicecandidate=e=>e.candidate&&a.addIceCandidate(e.candidate);
  b.ontrack=async({track})=>{ const s=new MediaStream([track]); const el=new Audio(); el.muted=true; el.srcObject=s; el.play().catch(()=>{}); const c=window.rc=new AudioContext({sampleRate:48000}); await c.resume(); const n=c.createScriptProcessor(1024,1,1); window.rec=[]; n.onaudioprocess=e=>{rec.push(new Float32Array(e.inputBuffer.getChannelData(0))); if(rec.length>1500) rec.shift();}; c.createMediaStreamSource(s).connect(n).connect(c.destination); window.linked=true; };
  a.addTrack(track,new MediaStream([track])); await a.setLocalDescription(await a.createOffer()); await b.setRemoteDescription(a.localDescription); await b.setLocalDescription(await b.createAnswer()); await a.setRemoteDescription(b.localDescription); })(); }
 createDataChannel(){ const ch=super.createDataChannel(); let n=0; ch.send=raw=>{const e=JSON.parse(raw); sent.push(e);
  // Même trajet réseau pour les commandes que pour le son : LAG ms de gigue ajoutés au canal.
  if(e.type==='input_audio_buffer.clear') setTimeout(()=>{window.rec=[];},CTRL);
  if(e.type==='input_audio_buffer.commit') setTimeout(()=>{ const id='u'+(++n), r=rec; window.rec=[]; let len=0; for(const x of r) len+=x.length; const o=new Int16Array(len); let k=0; for(const x of r) for(const v of x) o[k++]=Math.max(-32768,Math.min(32767,v*32767)); let s=''; const u=new Uint8Array(o.buffer); for(let i=0;i<u.length;i+=8192) s+=String.fromCharCode(...u.subarray(i,i+8192)); turns.push(btoa(s));
   emit('input_audio_buffer.committed',{item_id:id}); setTimeout(()=>emit('conversation.item.input_audio_transcription.completed',{item_id:id,transcript:'Comment allez-vous ?'}),120); },CTRL);
  if(e.type==='response.create'){const id='r'+(++n); queueMicrotask(()=>{emit('response.created',{response:{...e.response,id}});emit('output_audio_buffer.started',{response_id:id});emit('response.done',{response:{id,status:'completed',output:[1]}});setTimeout(()=>emit('output_audio_buffer.stopped',{response_id:id}),250);});}
 }; return ch; } };
window.noiseOn=g=>{const s=ac.createBufferSource(),q=ac.createGain(); s.buffer=buf.hall; s.loop=true; q.gain.value=g; s.connect(q).connect(dst); s.start(0,Math.random()*4);};
"""
B=dict(fps=30,lag=80,size=2.6,sway=3,still=False,gone=False,mouth=1,color='#4a1c26',dark=False,blink=False)
def b64(p): return base64.b64encode(Path(p).read_bytes()).decode()
def run(p,host,name,ids,gain,noise,ctrl=8):
    b=p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"),args=["--disable-webgl","--use-fake-ui-for-media-stream","--autoplay-policy=no-user-gesture-required","--disable-features=WebRtcHideLocalIpsWithMdns"])
    page=b.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
    clips={i:b64(A/f"w/{i}.wav") for i in ids}; clips["hall"]=b64(A/"hall.wav")
    page.add_init_script(INIT.replace("PARAMS",json.dumps(B)).replace("CLIPS",json.dumps(clips))); mock_realtime(page); page.add_init_script(AFTER.replace("CTRL",str(ctrl)))
    page.goto(host); page.wait_for_function("()=>window.buf&&buf.hall&&window.linked",timeout=40000)
    if noise: page.evaluate("g=>noiseOn(g)",noise)
    page.wait_for_timeout(9000); out=A/"rx"/name; out.mkdir(parents=True,exist_ok=True); n_ok=0
    for i in ids:
        try: page.wait_for_function("()=>['listening'].includes(document.querySelector('#mic').dataset.phase)",timeout=9000)
        except Exception: print("   pas à l'écoute avant",i,page.evaluate("document.querySelector('#mic').dataset.phase"),flush=True)
        page.wait_for_timeout(500); (out/f"{i}.wav").unlink(missing_ok=True)
        d=page.evaluate("([k,g])=>{turns=[];return say(k,g)}",[i,gain])
        try: page.wait_for_function("()=>turns.length",timeout=int(d*1000)+2600)
        except Exception: continue
        page.wait_for_timeout(500); tt=page.evaluate("turns"); n_ok+=1
        x=np.concatenate([np.frombuffer(base64.b64decode(t),dtype=np.int16) for t in tt]).astype(np.float32)/32768
        sf.write(out/f"{i}.wav",x,48000); (out/f"{i}.n").write_text(str(len(tt)))
    print(name,"tours reçus",n_ok,"/",len(ids),flush=True); b.close()
if __name__=="__main__":
    from services.main import app
    corpus=json.load(open(A/"corpus.json")); ids=[c["id"] for c in corpus]
    C={"proche":(.8,0),"faible":(.06,0),"hall":(.5,.12),"hall_fort":(.5,.3)}
    pre=os.getenv("PRE","")
    want=sys.argv[1:] or list(C)
    if os.getenv("N"): ids=ids[:int(os.getenv("N"))]
    with demo() as host, sync_playwright() as p, patch.object(speech,"available",return_value=True), patch.object(app.state,"protected",True), patch.dict(os.environ,OPENAI_API_KEY="test",RIHLA_PREVIEW_FOCUS="1",RIHLA_RECOGNITION="0"), patch("services.terminal.api.social_options",return_value=None):
        for n in want: run(p,host,pre+n,ids,*C[n],ctrl=int(os.getenv("CTRL","8")))
