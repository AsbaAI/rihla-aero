"""Part de la voix transmise quand un visage simulé parle devant la vraie détection locale.

Préparer les voix avec acoustic.py --voix, puis RIHLA_BROWSER=… python tools/voice_bench/face.py
"""
import base64
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
os.environ["RIHLA_INTERACTIVE"]="1"
root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(root / "tests")]
from playwright.sync_api import sync_playwright
from browser_directions import demo
from browser_interactive import mock_realtime
from services.terminal import speech
O = Path(__file__).with_name("out")
clips={k:base64.b64encode((O/f"{k}.wav").read_bytes()).decode() for k in ("toilettes","pharmacie","longue")}
INIT="""
window.manualSpeech=true; window.P=PARAMS; window.kept=0; window.packets=0; window.modes=[];
{const Base=AudioWorkletNode; window.AudioWorkletNode=class extends Base{constructor(c,n,o){super(c,n,o); if(n==='rihla-voice') this.port.addEventListener('message',({data})=>{const s=data.samples||data; let e=0; for(const x of s) e+=x*x; const r=Math.sqrt(e/s.length); packets++; if(r>.004){kept++; }});}};}
navigator.mediaDevices.getUserMedia=async c=>{
 const img=new Image(); img.src='/portrait/01.webp'; await img.decode();
 const cv=document.createElement('canvas'); cv.width=960; cv.height=540; const x=cv.getContext('2d');
 const v=cv.captureStream(P.fps); const a=window.ac=new AudioContext(); await a.resume(); const d=window.dst=a.createMediaStreamDestination(); window.buf={}; const C=CLIPS;
 for(const k in C) buf[k]=await a.decodeAudioData(Uint8Array.from(atob(C[k]),q=>q.charCodeAt(0)).buffer);
 const n=a.createBuffer(1,a.sampleRate*2,a.sampleRate),b=n.getChannelData(0); for(let i=0;i<b.length;i++) b[i]=(Math.random()-.5)*.002; const ns=a.createBufferSource(); ns.buffer=n; ns.loop=true; ns.connect(d); ns.start();
 const an=window.an=a.createAnalyser(); an.fftSize=1024; const g=new Float32Array(1024); let open=0; const hist=[];
 const t0=performance.now();
 const draw=()=>{ if(!v.active) return; an.getFloatTimeDomainData(g); let e=0; for(const q of g) e+=q*q; const target=Math.min(1,Math.sqrt(e/1024)*7);
  open+= (target-open)*.45; const now=performance.now(); hist.push([now,open]); while(hist.length>2&&hist[1][0]<now-P.lag) hist.shift(); const o=P.still?0:hist[0][1];
  const t=(now-t0)/1000, s=P.size, W=224*s, H=280*s, ox=480-114*s+Math.sin(t*1.3)*P.sway, oy=270-80*s+Math.sin(t*.9)*P.sway*.6; window.t=t;
  x.fillStyle='#8a8f96'; x.fillRect(0,0,960,540); if(!P.gone&&!window.gone&&!(P.blink&&window.sayAt&&performance.now()-sayAt>300&&performance.now()-sayAt<1300)){ x.drawImage(img,ox,oy,W,H);
   if(o>.08&&P.mouth){ x.fillStyle=P.color; x.beginPath(); x.ellipse(ox+114*s,oy+94*s,8*s,Math.max(.5,o*4.5*P.mouth)*s,0,0,7); x.fill(); } } if(P.dark){ x.fillStyle='rgba(0,0,0,.6)'; x.fillRect(0,0,960,540); } };
 setInterval(draw,1000/P.fps); draw();
 const out=[]; if(c.video) out.push(...v.getTracks()); if(c.audio) out.push(...d.stream.getTracks()); return new MediaStream(out); };
window.say=(k,g=.5)=>{window.sayAt=performance.now();const s=ac.createBufferSource(),q=ac.createGain(); s.buffer=buf[k]; q.gain.value=g; s.connect(q); q.connect(dst); s.connect(an); s.start(); return s.buffer.duration;};
"""
AFTER="""
const base=window.RTCPeerConnection; window.commits=0;
window.RTCPeerConnection=class extends base{ createDataChannel(){ const ch=super.createDataChannel(),old=ch.send; let n=0; ch.send=raw=>{const e=JSON.parse(raw); sent.push(e); if(e.type==='input_audio_buffer.commit'){ commits++; const id='u'+(++n); setTimeout(()=>{emit('input_audio_buffer.committed',{item_id:id}); setTimeout(()=>emit('conversation.item.input_audio_transcription.completed',{item_id:id,transcript:'Comment allez-vous ?'}),200);},50); }
 if(e.type==='response.create'){const id='r'+(++n); queueMicrotask(()=>{emit('response.created',{response:{...e.response,id}});emit('output_audio_buffer.started',{response_id:id});emit('response.done',{response:{id,status:'completed',output:[1]}});setTimeout(()=>emit('output_audio_buffer.stopped',{response_id:id}),300);});} }; return ch; } };
"""
B=dict(fps=30,lag=80,size=2.6,sway=3,still=False,gone=False,mouth=1,color='#4a1c26',dark=False,blink=False)
CASES={"idéal":{}, "webcam 15 i/s":dict(fps=15), "retard vidéo 200 ms":dict(lag=200),"tête mobile":dict(sway=14),"~1,5 m":dict(size=1.45),"bouche discrète":dict(mouth=.5,color="#9a5a55"),"faible lumière":dict(dark=True,mouth=.7,color="#7a3a3c"),"lèvres cachées/barbe":dict(still=True),"visage perdu 1 s":dict(blink=True),"~1,3 m":dict(size=1.6),"personne":dict(gone=True)}
def run(p,host,name,par,focus):
    b=p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"),args=["--disable-webgl","--use-fake-ui-for-media-stream","--autoplay-policy=no-user-gesture-required"])
    page=b.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
    page.add_init_script(INIT.replace("PARAMS",json.dumps({**B,**par})).replace("CLIPS",json.dumps(clips))); mock_realtime(page); page.add_init_script(AFTER)
    with patch.dict(os.environ,RIHLA_PREVIEW_FOCUS="1" if focus else "0"):
        page.goto(host); page.wait_for_function("()=>document.querySelector('#mic').dataset.phase==='listening'",timeout=30000); page.wait_for_timeout(3000)
        st=page.locator("#voiceStatus").text_content(); res=[]
        for k in ("toilettes","pharmacie","longue"):
            page.evaluate("k=>{kept=0;commits=0;window.dur=say(k)}",k); page.wait_for_timeout(int(page.evaluate("dur")*1000)+900)
            res.append((page.evaluate("kept*.02"),page.evaluate("commits")))
            
            try: page.wait_for_function("()=>document.querySelector('#mic').dataset.phase==='listening'",timeout=8000)
            except Exception: res[-1]=(res[-1][0],-1)
            page.wait_for_timeout(2200)
        if os.getenv("SHOT"): page.screenshot(path=f"/tmp/face_{name[:5]}.png")
    b.close(); return st,res
if __name__=="__main__":
    from services.main import app
    with demo() as host, sync_playwright() as p, patch.object(speech,"available",return_value=True), patch.object(app.state,"protected",True), patch.dict(os.environ,OPENAI_API_KEY="test"), patch("services.terminal.api.social_options",return_value=None):
        ref=run(p,host,"ref",{},False); print("sans filtre",ref,flush=True)
        for n,c in CASES.items():
            if len(sys.argv)>1 and not any(a in n for a in sys.argv[1:]): continue
            try:
                st,r=run(p,host,n,c,True); print(f"{n:24}", " ".join(f"{100*a/max(.02,q):4.0f}% ({'compris' if m>0 else 'RIEN'})" for (a,m),(q,_) in zip(r,ref[1])),"|",st,flush=True)
            except Exception as e: print(n,"EXC",str(e)[:200],flush=True)
