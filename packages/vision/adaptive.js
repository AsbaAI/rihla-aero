'use strict';
/* Un adaptateur par caméra et par époque. L'horloge est celle de la vidéo.
   Un capteur de couloir ne peut pas ouvrir une session de voyageur. */
const Vision = require('./vision.js');
function createSampler(role) {
  if (!['kiosk','corridor'].includes(role)) throw TypeError('Source inconnue');
  const detector=Vision.create();
  let lastId=-1, lastTime=-1, next=0, count=0;
  const allowed=role==='kiosk'?['presence.stable','ticket.read','zone.clear']:['corridor.busy','zone.clear'];
  function sample(rgba,w,h,ms,frameId){
    if (!Number.isSafeInteger(frameId)||frameId<=lastId||!Number.isFinite(ms)||ms<=lastTime||ms<0) return [];
    lastId=frameId;
    lastTime=ms;
    if(ms<next)return [];
    if(w*9!==h*16) throw RangeError('Seul le cadrage de laboratoire 16/9 est pris en charge');
    const result=detector.push(rgba,w,h,ms);
    next=ms+(result.state==='empty'?500:100);
    count++;
    return result.events.filter(e=>allowed.includes(e.type));
  }
  return {sample,get count(){return count}};
}
module.exports={createSampler};
