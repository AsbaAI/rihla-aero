"""Conversation complète avec du vrai son : voix de synthèse et écho du haut-parleur dans le micro.

Préparer les voix (espeak-ng, ffmpeg) : python tools/voice_bench/acoustic.py --voix
Lancer : RIHLA_BROWSER=/usr/bin/google-chrome python tools/voice_bench/acoustic.py [scénario…]
LOCAL=1 teste le repli Whisper au lieu de Realtime (les deux moteurs sont simulés).
"""
import base64
import json
import os
import subprocess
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
A = Path(__file__).with_name("out")
TEXT=dict(toilettes="Où sont les toilettes ?",pharmacie="Je cherche la pharmacie",cafe="Où est le café ?",merci="Comment allez-vous ?",borne="Bonjour, je suis Nouria. Je vais bien, merci.",
          longue="Bonjour, je cherche la porte d'embarquement pour le vol de Paris, et aussi une pharmacie s'il vous plaît")
if "--voix" in sys.argv:
    A.mkdir(exist_ok=True)
    for k, line in TEXT.items():
        if k == "borne":
            line += " Dites-moi ce que vous cherchez, je vous indique le chemin tout de suite."
        subprocess.run(["espeak-ng", "-v", "fr", "-s", "150", "-w", str(A / "raw.wav"), line], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(A / "raw.wav"), "-ar", "48000", "-ac", "1", str(A / f"{k}.wav")], check=True)
    sys.exit()
clips={k:base64.b64encode((A/f"{k}.wav").read_bytes()).decode() for k in TEXT}
MIC="""
window.manualSpeech=true; window.spoken=[]; window.echo=ECHO; window.recog=[]; window.TEXT=TEXTS;
const acquire=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
navigator.mediaDevices.getUserMedia=async c=>{
  const v=c.video?(await acquire({video:true})).getTracks():[];
  if(!c.audio) return new MediaStream(v);
  const a=window.ac=new AudioContext(); await a.resume(); window.dst=a.createMediaStreamDestination();
  window.buf={}; const C=CLIPS;
  for(const k in C) buf[k]=await a.decodeAudioData(Uint8Array.from(atob(C[k]),x=>x.charCodeAt(0)).buffer);
  const n=a.createBuffer(1,a.sampleRate*2,a.sampleRate),d=n.getChannelData(0); for(let i=0;i<d.length;i++) d[i]=(Math.random()-.5)*NOISE;
  const s=a.createBufferSource(); s.buffer=n; s.loop=true; s.connect(dst); s.start();
  window.streams=(window.streams||[]); streams.push(dst.stream); return new MediaStream([...v,...dst.stream.getTracks()]);
};
window.inject=(k,g)=>{const s=ac.createBufferSource(),v=ac.createGain(); s.buffer=buf[k]; v.gain.value=g; s.connect(v).connect(dst); s.start(); return s;};
window.sayIt=(k,g)=>{ window.next=k; spoken.push(k); inject(k,g); };
window.echoEnd=-9e9; window.log=[]; const T0=performance.now(); window.note=(...x)=>log.push([Math.round(performance.now()-T0),...x]);
"""
AFTER="""
const base=window.RTCPeerConnection;
window.RTCPeerConnection=class extends base{ createDataChannel(){ const ch=super.createDataChannel(); let n=0,play=null;
 ch.send=raw=>{const e=JSON.parse(raw); sent.push(e);
  if(e.type==='input_audio_buffer.commit'){ const id='u'+(++n), who=window.next; window.next=null; const t=who?TEXT[who]:(window.echoing||performance.now()-(window.echoEnd||-9e9)<1500?(window.lastLine||TEXT.borne).split(' ').slice(0,6).join(' '):'');
    note('commit',who||'(echo/bruit)'); setTimeout(()=>{emit('input_audio_buffer.committed',{item_id:id}); setTimeout(()=>{emit('conversation.item.input_audio_transcription.completed',{item_id:id,transcript:t}); note('texte',t);},350);},60);}
  if(e.type==='output_audio_buffer.clear'&&play){ note('voix borne coupee'); play.stop?.(); play=null; window.echoing=false; window.echoEnd=performance.now(); emit('output_audio_buffer.cleared',{response_id:play_id}); }
  if(e.type==='response.create'){ try{window.lastLine=JSON.parse(e.response.instructions.slice(e.response.instructions.indexOf('instructions. ')+14));}catch{} const id='r'+(++n); window.play_id=id; queueMicrotask(()=>{emit('response.created',{response:{...e.response,id}});
     setTimeout(()=>{ if(play_id!==id)return; emit('output_audio_buffer.started',{response_id:id}); note('borne parle'); emit('response.done',{response:{id,status:'completed',output:[1]}}); window.echoing=true;
       const s=inject('borne',echo); play=s; s.onended=()=>{ if(play!==s)return; play=null; window.echoing=false; window.echoEnd=performance.now(); note('borne finit'); emit('output_audio_buffer.stopped',{response_id:id}); }; },250);});}
 }; return ch; } };
new MutationObserver(m=>{for(const x of m) note('phase',x.target.dataset.phase||'-');}).observe(document,{subtree:true,attributes:true,attributeFilter:['data-phase']});
"""
LOCAL="""
const f0=window.fetch.bind(window);
window.fetch=async(u,o)=>{ const url=String(u.url||u); 
 if(url.includes('/v2/realtime')) return new Response(JSON.stringify({detail:'VOICE_NETWORK'}),{status:503,headers:{'content-type':'application/json'}});
 if(url.includes('transcribe')){ if(url.includes('partial=1')) return new Response('{"text":""}',{headers:{'content-type':'application/json'}});
   const who=window.next; window.next=null; const text=who?TEXT[who]:'et voila les choses du jour'; note('whisper',text); await new Promise(r=>setTimeout(r,1500)); return new Response(JSON.stringify({text}),{headers:{'content-type':'application/json'}}); }
 return f0(u,o); };
let cur; speechSynthesis.speak=i=>{ note('borne parle',i.text.slice(0,40)); window.echoing=true; i.onstart?.(); cur=inject('borne',echo); const me=cur; me.onended=()=>{ if(cur!==me)return; window.echoing=false; note('borne finit'); i.onend?.(); }; };
speechSynthesis.cancel=()=>{ if(window.echoing) note('voix borne coupee'); const c=cur; cur=null; window.echoing=false; try{c?.stop()}catch{} };
"""
def run(p,host,name,echo,gain,noise,steps):
    b=p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"),args=["--disable-webgl","--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream","--autoplay-policy=no-user-gesture-required"])
    page=b.new_page(viewport={"width":390,"height":844},reduced_motion="reduce"); errs=[]
    page.on("pageerror",lambda e:errs.append(str(e)))
    page.add_init_script(MIC.replace("ECHO",str(echo)).replace("TEXTS",json.dumps(TEXT)).replace("CLIPS",json.dumps(clips)).replace("NOISE",str(noise)))
    mock_realtime(page); page.add_init_script(AFTER+(LOCAL if os.getenv("LOCAL") else ""))
    page.goto(host)
    page.wait_for_function("()=>document.querySelector('#mic').dataset.phase==='listening'",timeout=30000)
    for s in steps:
        if isinstance(s,(int,float)): page.wait_for_timeout(s*1000)
        elif s=="answer": 
            try: page.wait_for_function("()=>window.echoing",timeout=9000)
            except Exception: page.evaluate("note('!! pas de reponse')")
        elif s=="idle":
            try: page.wait_for_function("()=>document.querySelector('#mic').dataset.phase==='listening'&&!window.echoing",timeout=25000)
            except Exception: page.evaluate("note('!! jamais en ecoute')")
        else: page.evaluate("([k,g])=>{note('PASSAGER',k);sayIt(k,g)}",[s,gain])
    print("\n#####",root,name); 
    for l in page.evaluate("log"): print("  ",*l)
    print("   capture:",page.locator("#capturedText").text_content(),"| statut:",page.locator("#voiceStatus").text_content(),"| mic",page.locator("#mic").get_attribute("aria-pressed"),errs)
    b.close()
if __name__=="__main__":
    want=sys.argv[1:]
    from services.main import app
    S={
     "calme":(0,.5,.002,["merci","answer","idle",.6,"toilettes",9,]),
     "silence15":(0,.5,.002,[15,"merci","answer","idle"]),
     "couper":(0,.5,.002,["merci","answer",.8,"toilettes",7]),
     "echo_faible":(.03,.5,.002,["merci","answer","idle",.6,"toilettes",7]),
     "echo_moyen":(.1,.5,.002,["merci","answer","idle",.6,"toilettes",7]),
     "echo_fort":(.3,.5,.002,["merci","answer","idle",.6,"toilettes",7]),
     "echo_couper":(.3,.5,.002,["merci","answer",1,"toilettes","idle",.5,"cafe",6]),
     "voix_faible":(.03,.08,.002,["merci","answer","idle",.6,"toilettes",7]),
    }
    with demo() as host, sync_playwright() as p, patch.object(speech,"available",return_value=True), patch.object(app.state,"protected",True), patch.dict(os.environ,OPENAI_API_KEY="test",RIHLA_PREVIEW_FOCUS="0"), patch("services.terminal.api.social_options",return_value=None):
        for k in want or S:
            try: run(p,host,k,*S[k])
            except Exception as e: print("\n#####",root,k,"EXC",str(e)[:400])
