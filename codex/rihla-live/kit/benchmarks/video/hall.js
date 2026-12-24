const phases=[];
await qaSleep(1800);
for (const gap of [27,60,60,27,27,60]){
 window.$minGap=gap;
 window.$paints=0;
 const start=Date.now()/1e3;
 $('film').click();
 if(!$('walk')) throw Error('Échec du rendu 3D');
 await qaSleep(8800);
 const stop=Date.now()/1e3;
 phases.push({name:'hall_'+gap,start,stop,result:{paints:window.$paints,fps:window.$paints/(stop-start)}})
 closePopup();
 await qaSleep(650);
}
return {phases,agent:navigator.userAgent}
