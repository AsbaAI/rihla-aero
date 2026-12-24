'use strict';
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const vision=require('../vision.js');
const root=path.resolve(__dirname,'..');
const W=640,H=360;
let units=0;
function test(fn){fn();units++}

function rectangle(frame,x,y,width,height,shade){
  for(let j=y;j<y+height;j++)for(let i=x;i<x+width;i++){
    const p=4*(j*W+i);
    frame[p]=frame[p+1]=frame[p+2]=shade;frame[p+3]=255;
  }
  return frame;
}
const blank=rectangle(new Uint8ClampedArray(W*H*4),0,0,W,H,91);
const bright=rectangle(blank.slice(),0,0,W,H,172);
const center=rectangle(blank.slice(),264,70,112,245,183);
const edge=rectangle(blank.slice(),0,70,112,245,183);
const spread=rectangle(blank.slice(),45,105,550,154,196);
const codes={
  '*':'131131311',R:'311111331',X:'131131113',
  '0':'111331311','1':'311311113','2':'113311113','3':'313311111'
};
function boardingPass(ref){
  const frame=rectangle(center.slice(),115,146,410,166,251);
  const bits=Array.from('*'+ref+'*',c=>codes[c]).join('1');
  let x=205;
  for(let i=0;i<bits.length;i++){
    const w=Number(bits[i])*2;
    if(i%2===0)rectangle(frame,x,230,w,50,12);
    x+=w;
  }
  return frame;
}
const cardA=boardingPass('RX102');
const cardB=boardingPass('RX103');
function run(sequence,options){
  const sensor=vision.create(options),events=[],samples=[];
  let time=0;
  for(const [frame,n,period=100] of sequence){
    for(let i=0;i<n;i++){
      const observation=sensor.push(frame,W,H,time);
      samples.push(observation);
      events.push(...observation.events);
      time+=period;
    }
  }
  return {samples,events,types:events.map(x=>x.type)};
}
function unitTests(){
  test(()=>{
    const web={};
    vm.runInNewContext(fs.readFileSync(path.join(root,'vision.js'),'utf8'),web);
    assert.equal(typeof web.RihlaVision.create,'function');
    const sample=web.RihlaVision.create().push(blank,W,H,0);
    assert.equal(sample.state,'calibrating');
  });
  test(()=>{
    const {samples,events}=run([[blank,80]]);
    assert.equal(samples[5].calibrated,false);
    assert.equal(samples[6].calibrated,true);
    assert.equal(samples.at(-1).box,null);
    assert.deepEqual(events,[]);
  });
  test(()=>assert.deepEqual(run([[blank,10],[bright,30],[blank,10]]).types,[]));
  test(()=>{
    const patterned=blank.slice();
    for(let i=0;i<8;i++)rectangle(patterned,i*W/8,0,W/8,H,40+30*i);
    const darker=patterned.map((value,i)=>i%4===3?255:value*.5);
    const {types,samples}=run([[patterned,10],[darker,25],[patterned,10]]);
    assert.deepEqual(types,[]);
    assert.equal(samples[20].state,'empty');
  });
  test(()=>assert.deepEqual(run([[blank,10],[edge,30],[blank,10]]).types,[]));
  test(()=>assert.deepEqual(run([[blank,10],[center,9],[blank,10]]).types,[]));
  test(()=>{
    const {events,types,samples}=run([[blank,10],[center,26],[blank,10]]);
    assert.deepEqual(types,['presence.stable','zone.clear']);
    assert.equal(events[0].atMs,2200);
    assert.equal(events[1].atMs,4000);
    assert.ok(events[0].center>events[0].coverage);
    assert.equal(samples.at(-1).state,'empty');
  });
  test(()=>{
    const {types}=run([[blank,10],[center,18],[blank,2],[center,21],[blank,10]]);
    assert.deepEqual(types,['presence.stable','zone.clear']);
  });
  test(()=>{
    const {types}=run([[blank,10],[center,18],[blank,10],[center,18],[blank,10]]);
    assert.deepEqual(types,['presence.stable','zone.clear','presence.stable','zone.clear']);
  });
  test(()=>{
    const {types}=run([[blank,10],[spread,22],[center,22],[blank,10]]);
    assert.deepEqual(types,['corridor.busy','zone.clear']);
  });
  test(()=>{
    const {types}=run([[blank,10],[spread,5],[blank,10]]);
    assert.deepEqual(types,[]);
  });
  test(()=>{
    const {types}=run([[blank,10],[center,15],[cardA,1],[center,2],[cardA,1],[blank,10]]);
    assert.deepEqual(types,['presence.stable','zone.clear']);
  });
  test(()=>{
    const {types}=run([[blank,10],[center,15],[cardA,1],[cardB,1],[blank,10]]);
    assert.deepEqual(types,['presence.stable','zone.clear']);
  });
  test(()=>{
    const {types,events}=run([[blank,10],[center,15],[cardA,16],[center,2],[cardA,6],[blank,10]]);
    assert.deepEqual(types,['presence.stable','ticket.read','zone.clear']);
    assert.equal(events[1].code,'RX102');
    assert.equal(events[1].atMs,2600);
  });
  test(()=>{
    const {events}=run([[blank,10],[cardB,25],[blank,10]]);
    assert.equal(events[1].code,'RX103');
  });
  test(()=>{
    const {types}=run([[blank,10],[center,10],[blank,10]],{dwellMs:650});
    assert.deepEqual(types,['presence.stable','zone.clear']);
  });
  test(()=>{
    const {types}=run([[blank,12],[center,5],[center,1,1250],[center,10],[blank,10]]);
    assert.deepEqual(types,[]);
  });
  test(()=>{
    const sensor=vision.create({dwellMs:0});
    sensor.push(blank,W,H,0);
    sensor.push(cardA,W,H,800);
    assert.equal(sensor.push(cardA,W,H,800).code,null);
    assert.equal(sensor.push(cardA,W,H,900).code,'RX102');
  });
  test(()=>{
    assert.throws(()=>vision.create({crowdMs:-10}),RangeError);
    const sensor=vision.create();
    assert.throws(()=>sensor.push(blank,W,H-1,0),TypeError);
    sensor.push(blank,W,H,105);
    assert.throws(()=>sensor.push(blank,W,H,100),RangeError);
    assert.throws(()=>sensor.push(blank,W,H,NaN),RangeError);
  });
  console.log('Vision · '+units+' tests unitaires réussis.');
}

async function verifyClip(id,width,height,expected){
  const format=process.argv.includes('--webm')?'webm':'mp4';
  const source=path.join(root,'fixtures',id+'.'+format);
  const processVideo=spawn('ffmpeg',['-nostdin','-v','error','-i',source,'-vf',
    'fps=10,scale='+width+':'+height,'-pix_fmt','rgba','-f','rawvideo','pipe:1'],
    {stdio:['ignore','pipe','inherit']});
  const exit=once(processVideo,'close');
  const sensor=vision.create(),control=vision.create(),masked=vision.create();
  const events=[],maskedEvents=[],frame=Buffer.alloc(width*height*4);
  let offset=0,n=0,first,obs,peak=0;
  for await (const data of processVideo.stdout){
    let p=0;
    while(p<data.length){
      const portion=Math.min(data.length-p,frame.length-offset);
      data.copy(frame,offset,p,p+portion);offset+=portion;p+=portion;
      if(offset!==frame.length)continue;
      if(!first)first=Buffer.from(frame);
      const t=n*100;
      obs=sensor.push(frame,width,height,t);
      // Contre-épreuve, mêmes horodatages mais champ toujours vide.
      assert.equal(control.push(first,width,height,t).events.length,0);
      if(id==='02'){
        // Masquer une bande verticale au milieu du code, y compris durant le calibrage.
        // Le même clip doit toujours produire la présence, sans lecture de numéro.
        for(let y=0;y<height;y++){
          const begin=4*(y*width+Math.floor(width*.47));
          frame.fill(255,begin,begin+4*Math.floor(width*.06));
        }
        maskedEvents.push(...masked.push(frame,width,height,t).events);
      }
      assert.ok(obs.coverage>=0&&obs.coverage<=1&&obs.center>=0&&obs.center<=1);
      if(obs.box){
        const [x,y,w,h]=obs.box;
        assert.ok(x>=0&&x+w<=1&&y>=0&&y+h<=1);
      }
      events.push(...obs.events);
      peak=Math.max(peak,obs.coverage);
      n++;offset=0;
    }
  }
  const [exitCode]=await exit;
  assert.equal(exitCode,0,'Décodage FFmpeg');
  assert.equal(offset,0);
  assert.ok(n>0);
  console.log(id+'.'+format+' · '+width+'×'+height+' · '+n+' images · maximum '+(100*peak).toFixed(1)+
    ' % · '+events.map(e=>e.type+(e.code?' '+e.code:'')+' @ '+e.atMs+' ms').join(', '));
  assert.deepEqual(events.map(e=>e.type),expected);
  const doc=events.find(e=>e.type==='ticket.read');
  if(doc)assert.equal(doc.code,'RX102');
  if(id==='02')assert.deepEqual(maskedEvents.map(e=>e.type),['presence.stable','zone.clear']);
  assert.equal(obs.state,'empty');
  assert.equal(obs.code,null);
}

async function suite(){
  unitTests();
  if(process.argv.includes('--unit'))return;
  for(const w of (process.argv.includes('--hd')?[640,960]:[640])){
    await verifyClip('01',w,w*9/16,['presence.stable','zone.clear']);
    await verifyClip('02',w,w*9/16,['presence.stable','ticket.read','zone.clear']);
    await verifyClip('03',w,w*9/16,['corridor.busy','zone.clear']);
  }
}
suite().catch(e=>{console.error(e);process.exitCode=1});
