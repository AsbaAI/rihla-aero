// Test de la chaîne locale. Uniquement les 3 clips du laboratoire.
'use strict';
const path=require('node:path'),{spawnSync}=require('node:child_process');
const {createSampler}=require('../packages/vision/adaptive');
const assert=require('node:assert/strict');
const W=640,H=360,step=W*H*4;
const scenes=['01','02','03'].map((n,i)=>{
  const role=i===2?'corridor':'kiosk';
  const decoder=spawnSync('ffmpeg',['-v','error','-nostdin','-i',path.join(__dirname,'../fixtures/videos',n+'.mp4'),'-vf','fps=10,scale=640:360','-pix_fmt','rgba','-f','rawvideo','pipe:1'],{maxBuffer:100*1024*1024});
  if(decoder.status!==0)throw Error(String(decoder.error||decoder.stderr));
  assert.equal(decoder.stdout.length,80*step);
  const sampler=createSampler(role), events=[];
  for(let f=0;f<80;f++){
    const pix=decoder.stdout.subarray(f*step,(f+1)*step);
    events.push(...sampler.sample(pix,W,H,100*f,f));
    assert.deepEqual(sampler.sample(pix,W,H,100*f+1,f),[]);
  }
  return {clip:n,role,frames:sampler.count,events};
});
assert.throws(()=>createSampler('camera'));
assert.throws(()=>createSampler('kiosk').sample(new Uint8Array(4),1,1,0,1),RangeError);
console.log(JSON.stringify(scenes));
