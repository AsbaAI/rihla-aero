/* Liaison perception → contexte → calcul. Aucune dépendance au scénario ou au nom du clip. */
(function(root,build){
  const api=build(typeof module!=='undefined'&&module.exports?require('./parcours.js'):root.RihlaRoute);
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.RihlaSession=api;
})(globalThis,function(route){
  'use strict';
  const KNOWN=new Set(['presence.stable','ticket.read','corridor.busy','zone.clear']);
  const flightExists=id=>route.flights.some(f=>f.flight===id);
  const ratio=x=>Number.isFinite(x)?Math.max(0,Math.min(1,Math.round(10000*x)/10000)):0;

  function create(options={}){
    const s={
      version:1,location:'B01',status:'waiting',events:[],actions:[],
      requested:options.flight||'RX101',time:options.now||'15:00',gate:options.gate||null,
      candidate:null,accepted:null,busy:false,present:false,cleared:false,via:null,
      evidence:null,plan:null,frames:0,peak:0,peakCenter:0,lastFrameMs:0
    };
    function update(){
      if(s.candidate){s.plan=null;s.status='confirm';return}
      if(!s.evidence){s.plan=null;s.status='waiting';return}
      const p=route.plan({flight:s.accepted||s.requested,now:s.time,gate:s.gate,busy:s.busy,via:s.via});
      s.plan=p;s.status=p.ok?'guided':'blocked';
      if(!p.ok||p.pauseSkipped)s.via=null;
    }
    function observe(frame,t){
      if(!Number.isFinite(t)||t<0||(s.frames&&t<=s.lastFrameMs))return;
      s.frames++;s.lastFrameMs=t;
      s.peak=Math.max(s.peak,ratio(frame.coverage));
      s.peakCenter=Math.max(s.peakCenter,ratio(frame.center));
      for(const ev of frame.events||[]){
        if(!KNOWN.has(ev.type)||!Number.isFinite(ev.atMs)||ev.atMs<0||ev.atMs>t+5)continue;
        const data={type:ev.type,atMs:Math.round(ev.atMs),coverage:ratio(ev.coverage),center:ratio(ev.center)};
        if(ev.type==='ticket.read'){
          // Un titre est une entrée non fiable. Conserver uniquement une référence de vol admissible.
          data.code=flightExists(ev.code)?ev.code:'INCONNU';
          if(!s.accepted){s.candidate=data.code;s.via=null}
        }
        if(ev.type==='presence.stable'){
          s.present=true;s.cleared=false;
          if(!s.evidence)s.evidence='presence.stable';
        }
        if(ev.type==='corridor.busy'){
          s.busy=true;s.cleared=false;s.via=null;
          if(!s.accepted)s.evidence='corridor.busy';
        }
        if(ev.type==='zone.clear'){
          // Fin de l'observation physique. La fiche d'essai reste visible pour le débrief.
          s.present=false;s.cleared=true;
        }
        s.events.push(data);
        update();
      }
    }
    function act(action,value){
      switch(action){
        case 'confirm':
          if(!s.candidate||!flightExists(s.candidate))return false;
          s.accepted=s.candidate;s.requested=s.accepted;s.candidate=null;
          s.evidence='ticket.confirmed';s.gate=null;s.via=null;break;
        case 'reject':
          if(!s.candidate)return false;
          s.candidate=null;
          if(!s.evidence)s.evidence='manual.request';
          break;
        case 'coffee':
          if(!s.plan?.ok||s.plan.suggestion.via!=='coffee'||s.busy)return false;
          s.via='coffee';break;
        case 'direct':s.via=null;break;
        case 'flight':
          if(!flightExists(value))return false;
          s.requested=value;s.gate=null;s.accepted=null;s.candidate=null;s.via=null;
          if(s.evidence==='ticket.confirmed')s.evidence='manual.request';
          break;
        case 'now':
          if(!/^([01]\d|2[0-3]):[0-5]\d$/.test(value))return false;
          s.time=value;break;
        case 'gate':
          if(value!==null&&!['A01','A03','B04'].includes(value))return false;
          s.gate=value;break;
        case 'manual':
          if(s.candidate)return false;
          if(!s.evidence)s.evidence='manual.request';break;
        default:return false;
      }
      s.actions.push({action,atMs:Math.round(s.lastFrameMs),value:value??null});update();return true;
    }
    function context(){
      const p=s.plan;
      return {schema:'rihla.context.v1',mode:'simulation',kiosk:s.location,
        state:s.status,
        evidence:s.candidate?'ticket.candidate':s.evidence,
        flight_source:s.candidate?'confirmation requise':s.accepted?'billet confirmé':'choix fictif',
        flight:s.candidate?null:s.requested,
        time_local:s.time,corridor_penalty_min:s.busy?12:0,
        journey:p?.ok?{gate:p.gate,terminal:p.terminal,arrival:p.arrival,boarding:p.boarding,
           duration_min:p.minutes,reserve_min:p.buffer,margin_min:p.margin,path:p.path}:null,
        suggestion:p?.ok?p.suggestion.text:null};
    }
    function report(){
      return JSON.parse(JSON.stringify({schema:'rihla.test.v1',frames:s.frames,duration_ms:s.lastFrameMs,
          peak_coverage:s.peak,peak_center:s.peakCenter,events:s.events,actions:s.actions,
          context:context(),result:s.plan}));
    }
    return {state:s,observe,act,context,report};
  }
  return {create};
});

