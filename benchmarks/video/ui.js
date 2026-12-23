const phases=[];
const pin=()=>Date.now()/1e3;
async function windowOf(name,fn){
 let start=pin(); const result=await fn(); phases.push({name,start,stop:pin(),result:result||null})
}
await qaSleep(1600);
await windowOf('idle',async()=>qaSleep(5500));
await windowOf('video',async()=>{
 $('verify').click();
 for(let i=0;verifying&&i<360;i++)await qaSleep(100);
 if(verifying||results.length!==3||results.some(x=>!x.pass))throw Error('Échec du contrôle de recette');
 return results.map(r=>({passed:r.pass,frames:r.report.frames}));
});
closePopup();
await qaSleep(500);
await windowOf('hall',async()=>{
 $('film').click();
 if(!$('walk')) throw Error('Échec du rendu 3D');
 await qaSleep(8900);
});
closePopup();
return {phases,agent:navigator.userAgent}
