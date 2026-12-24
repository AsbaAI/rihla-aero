/* Diagnostic local. Usage : node vision.cjs > vision-results.json */
'use strict';
const path=require('node:path'),{spawnSync}=require('node:child_process'),{performance}=require('node:perf_hooks');
const root=path.resolve(__dirname,'../..');
const Vision=require(path.join(root,'packages/vision/vision.js'));
const frames=[];
const W=640,H=360,stride=W*H*4;
for(const n of ['01','02','03']){
 const ff=spawnSync('ffmpeg',['-v','error','-nostdin','-i',path.join(root,'fixtures','videos',n+'.mp4'),'-vf','fps=10,scale=640:360','-pix_fmt','rgba','-f','rawvideo','pipe:1'],{maxBuffer:100*1024*1024});
 if(ff.status!==0||ff.stdout.length!==80*stride)throw Error(ff.error||String(ff.stderr)||'Nb images invalide');
 frames.push(Array.from({length:80},(_,n)=>ff.stdout.subarray(stride*n,stride*(n+1))));
}
const expected=[['presence.stable','zone.clear'],['presence.stable','ticket.read RX102','zone.clear'],['corridor.busy','zone.clear']];
const profile=[{step:1,name:'10'},{step:2,name:'5'},{step:5,name:'2'},{step:5,name:'2->10',adaptive:true}];
function test(pr,offset=0,measure=true){
 let count=0,seq=[],dur=[];
 const cpu=process.cpuUsage();
 for(const clip of frames){
  const sensor=Vision.create(),events=[];
  let step=pr.step;
  for(let i=offset;i<clip.length;i+=step){
    const f=clip[i],start=measure?performance.now():0;
    const obs=sensor.push(f,W,H,100*i);
    if(measure)dur.push(performance.now()-start);
    if(pr.adaptive)step=obs.state==='empty'?5:1;
    for(const e of obs.events)events.push([e.type+(e.code?' '+e.code:''),e.atMs]);
    count++;
  }
  seq.push(events);
 }
 const dt=process.cpuUsage(cpu);
 const pass=seq.map((s,i)=>JSON.stringify(s.map(a=>a[0]))===JSON.stringify(expected[i]));
 return {dur,count,seq,pass,cpu_ms:(dt.system+dt.user)/1e3}
}
const runs=25,summary=[];
function percentile(a,r){return +a.sort((a,b)=>a-b)[Math.ceil(a.length*r)-1].toFixed(3)}
for(let i=0;i<4;i++)for(const p of profile)test(p);
const timings=profile.map(()=>[]);
for(let i=0;i<runs;i++)for(let j=0;j<profile.length;j++){
 const k=(i+j)%profile.length;timings[k].push(test(profile[k]));
}
for(let k=0;k<profile.length;k++){
 const pr=profile[k],trials=timings[k],samples=trials.flatMap(t=>t.dur);
 const variants=Array.from({length:pr.step},(_,i)=>{let a=test(pr,i,false);return {offset_ms:i*100,seq:a.seq,passed:a.pass,count:a.count}});
 const cpu_ms_median=percentile(trials.map(x=>x.cpu_ms),.5);
 summary.push({fps:pr.name,samples_per_24s:trials[0].count,cpu_ms_median,wall_per_frame_ms_p95:percentile(samples,.95),equivalent_one_core_percent:+(cpu_ms_median/240).toFixed(3),variants})
}
console.log(JSON.stringify({node:process.version,source:'3 × 8 s MP4; pré-décodage FFmpeg 640x360 RGBA, 10 Hz',runs,summary},null,2));
