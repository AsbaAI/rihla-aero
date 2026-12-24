/* Oracles employés après analyse seulement. Ne participe pas aux décisions. */
(function(root){
  'use strict';
  function check(index,r){
    const events=r.events.map(e=>e.type);
    const p=r.result;
    const tests=[];
    const add=(label,value)=>tests.push({label,pass:Boolean(value)});
    add('Lecture depuis le fond vide jusqu’à la fin',r.frames>=35&&r.duration_ms>=7400);
    add('Zone libérée à la fin',events[events.length-1]==='zone.clear');
    if(index===0){
      add('Un seul accueil, sans billet ni affluence',events.join('|')==='presence.stable|zone.clear');
      add('Séoul · A03 · 30 min',p?.ok&&p.flight==='RX101'&&p.gate==='A03'&&p.minutes===30&&p.path.includes('B02'));
      add('Pause proposée · 55 min de marge',p?.ok&&p.suggestion.via==='coffee'&&p.margin===55);
    }else if(index===1){
      add('Billet RX102 décodé après présence',events.join('|')==='presence.stable|ticket.read|zone.clear'&&r.events[1]?.code==='RX102');
      add('Confirmation du billet consignée',r.actions.some(a=>a.action==='confirm')&&r.context.flight_source==='billet confirmé');
      add('Paris · A01 · 29 min',p?.ok&&p.flight==='RX102'&&p.gate==='A01'&&p.minutes===29);
      add('Trajet direct · 7 min avant embarquement',p?.ok&&p.suggestion.kind==='direct'&&p.etaToBoarding===7&&p.margin===-13);
    }else if(index===2){
      add('Large occupation sans accueil individuel',events.join('|')==='corridor.busy|zone.clear');
      add('Même porte A03, passage central évité',p?.ok&&p.gate==='A03'&&p.path.includes('east')&&!p.path.includes('B02'));
      add('36 min au lieu de 42 · 6 min gagnées',p?.ok&&p.suggestion.kind==='detour'&&p.minutes===36&&p.comparison.centralMinutes===42&&p.comparison.savedMinutes===6);
    }else throw Error('Vidéo de recette inconnue');
    return {clip:index+1,pass:tests.every(t=>t.pass),tests,report:r};
  }
  if(typeof module!=='undefined'&&module.exports)module.exports={check};else root.RihlaRecette={check};
})(globalThis);

