'use strict';
const by=id=>document.getElementById(id);
const ref=RihlaBudget;
const names=Object.keys(ref.inputs);
const fmt=(x,k=2)=>x==null?'—':x.toLocaleString("fr-FR",{minimumFractionDigits:k,maximumFractionDigits:k});
const money=(x,k=2)=>x==null?'—':fmt(x,k)+' MAD';
const txt=(id,v)=>{by(id).textContent=v};
if(location.protocol==='file:') by('back').hidden=true;
names.forEach((key,i)=>{
  const [val,min,max,name]=ref.inputs[key];
  const label=document.createElement('label');
  const input=document.createElement('input');
  label.textContent=name;
  Object.assign(input,{id:'field-'+key,type:'number',min,max,step:ref.integers.has(key)?'1':'any',value:val,required:true});
  input.defaultValue=val;
  label.append(input); by(i<6?'base':i<11?'power':i<18?'agent':'audio').append(label);
});
let last=null;
function compute(){
  const data=Object.fromEntries(names.map(k=>[k,by('field-'+k).valueAsNumber]));
  let r;
  try{
    r=ref.project(data);
  }catch(e){
    last=null;txt('error',e.message);by('error').hidden=false;
    by('valid').hidden=true;by('save').disabled=true;return;
  }
  last={version:1,currency:'MAD',scope:'projection, simulation',hypotheses:data,projection:r};
  by('error').hidden=true;by('valid').hidden=false;by('save').disabled=false;
  const h=r.hybrid;
  txt('total',money(h.sum));txt('per',money(h.perKiosk));txt('unit',money(h.unit,4));
  txt('traffic',fmt(data.kiosks,0)+' borne'+(data.kiosks===1?'':'s')+' · '+fmt(r.sessions,0)+' sessions · '+fmt(data.days,0)+' jours');
  const groups=[['Local tactile',r.local],['Hybride à la demande',h],['Appels systématiques',r.full]];
  const max=Math.max(...groups.map(x=>x[1].sum))||1;
  by('bars').textContent='';
  for(const [name,p] of groups){
    const title=document.createElement('div'), val=document.createElement('strong');
    title.className='barhead';title.textContent=name;val.textContent=money(p.sum);title.append(val);
    const bar=document.createElement('div');bar.className='track';bar.setAttribute('aria-hidden','true');
    for(const cost of [p.energy,p.text,p.voice,p.fixed]){
      const i=document.createElement('i');i.style.width=100*cost/max+'%';bar.append(i);
    }
    by('bars').append(title,bar);
  }
  const diff=Math.abs(r.saving)<0.005?'Coûts comparables':(r.saving>0?'Économie estimée de ':'Surcoût estimé de ')+money(Math.abs(r.saving))+(r.ratio===null?'':' ('+fmt(Math.abs(r.ratio)*100,1)+' %)');
  txt('impact',diff+' en hybride par rapport aux appels systématiques.');
  by('breakdown').textContent='';
  for(const [title,qty,value] of [
    ['Écran',fmt(r.screen)+' kWh',r.screen*data.powerRate],
    ['Ordinateur',fmt(r.compute)+' kWh',r.compute*data.powerRate],
    ['Caméra et accessoires',fmt(r.camera)+' kWh',r.camera*data.powerRate],
    ['Modèle texte',fmt(h.calls,h.calls%1?1:0)+' appels',h.text],
    ['Voix distante',fmt(h.mins,1)+' min',h.voice],
    ['Autres frais du parc','Forfait',h.fixed]
  ]){
    const row=by('breakdown').insertRow();
    for(const s of [title,qty,fmt(value)])row.insertCell().textContent=s;
  }
  txt('hint',fmt(h.kwh)+' kWh pour le parc. Chaque borne est en interaction '+fmt(r.active/data.kiosks/data.days,2)+' h par jour. Le texte représente '+fmt(h.tokensIn,0)+' tokens en entrée et '+fmt(h.tokensOut,0)+' en sortie.');
}
by('assumptions').onsubmit=e=>e.preventDefault();
by('assumptions').oninput=compute;
by('reset').onclick=()=>{by('assumptions').reset();compute()};
by('save').onclick=()=>{
  if(!last)return;
  const file=URL.createObjectURL(new Blob([JSON.stringify(last,null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=file;link.download='NourIA_projection.json';
  link.click();setTimeout(()=>URL.revokeObjectURL(file),3000);
};
compute();
