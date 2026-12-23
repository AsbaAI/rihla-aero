/* Variables de dimensionnement. Aucune clé ni requête vers un fournisseur. */
'use strict';
const RihlaBudget = (() => {
  const inputs = {
    kiosks:[1,1,5000,"Nombre de bornes"], visits:[300,0,5000,"Sessions par jour et par borne"],
    days:[30,1,31,"Jours de service"], duration:[45,1,1800,"Durée d’une session (s)"],
    powerRate:[1.5,0,50,"Prix de l’électricité (MAD/kWh)"], fx:[10,0.01,100,"Conversion MAD pour 1 USD"],
    panel:[110,0,2000,"Écran en interaction (W)"], panelIdle:[77,0,2000,"Écran en attente (W)"],
    pc:[25,0,1000,"Calcul en interaction (W)"], pcIdle:[10,0,1000,"Calcul en attente (W)"],
    camera:[5,0,300,"Caméra et accessoires (W)"], share:[20,0,100,"Sessions avec modèle texte (%)"],
    calls:[1.5,1,30,"Appels moyens par session IA"], baseline:[3,1,30,"Appels par session systématique"],
    pin:[1000,1,1e6,"Tokens d’entrée par appel"], pout:[120,1,1e6,"Tokens de sortie par appel"],
    rateIn:[1,0,1000,"Entrée (USD par million)"], rateOut:[5,0,1000,"Sortie (USD par million)"],
    voice:[10,0,100,"Sessions vocales distantes (%)"], voiceSec:[30,0,1800,"Audio actif par session vocale (s)"],
    voiceRate:[0.05,0,20,"Prix de l’audio (USD/min)"], fixed:[0,0,1e7,"Autres frais mensuels du parc (MAD)"]
  };
  const defaults = Object.fromEntries(Object.entries(inputs).map(([k,[v]])=>[k,v]));
  const integers = new Set(['kiosks','visits','days','pin','pout']);
  function project(x) {
    for(const [key,[,lo,hi,name]] of Object.entries(inputs)){
      const v=x[key];
      if(!Number.isFinite(v)||v<lo||v>hi||integers.has(key)&&!Number.isInteger(v)) throw Error('Valeur à corriger pour « '+name+' ».');
    }
    if(x.duration*x.visits>86400) throw Error('Ces sessions dépassent 24 heures par jour et par borne. Réduisez le trafic ou la durée.');
    if(x.voice>x.share) throw Error('Les sessions vocales sont incluses dans les sessions IA. Réduisez leur part ou augmentez la part IA.');
    if(x.voice>0 && x.voiceSec>x.duration) throw Error('La voix ne peut pas dépasser la durée de la session.');
    const n=x.kiosks*x.visits*x.days, hours=x.kiosks*24*x.days, active=n*x.duration/3600;
    const screen=(active*x.panel+(hours-active)*x.panelIdle)/1000;
    const compute=(active*x.pc+(hours-active)*x.pcIdle)/1000;
    const camera=hours*x.camera/1000, tunedKwh=screen+compute+camera;
    const maxKwh=hours*(x.panel+x.pc+x.camera)/1000;
    function calc(kwh,calls,mins){
      const tokensIn=calls*x.pin,tokensOut=calls*x.pout;
      const text=(tokensIn*x.rateIn+tokensOut*x.rateOut)/1e6*x.fx;
      const voice=mins*x.voiceRate*x.fx,energy=kwh*x.powerRate;
      const sum=text+voice+energy+x.fixed;
      return {kwh,calls,mins,tokensIn,tokensOut,text,voice,energy,fixed:x.fixed,sum,unit:n?sum/n:null,perKiosk:sum/x.kiosks};
    }
    const mins=n*(x.voice/100)*x.voiceSec/60;
    const local=calc(tunedKwh,0,0), hybrid=calc(tunedKwh,n*(x.share/100)*x.calls,mins), full=calc(maxKwh,n*x.baseline,mins);
    return {sessions:n,hours,active,idle:hours-active,screen,compute,camera,local,hybrid,full,
      saving:full.sum-hybrid.sum, ratio:full.sum?(full.sum-hybrid.sum)/full.sum:null};
  }
  return {project,inputs,defaults,integers};
})();
if(typeof module!=='undefined') module.exports=RihlaBudget;
