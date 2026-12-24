/* Rejeu des fichiers encodés, du décodage à la suggestion, sur CPU local. */
'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const Vision=require('../vision.js'), Session=require('../session.js'), Recette=require('../recette.js');

function analyse(file){
  const decoded=spawnSync('ffmpeg',['-nostdin','-loglevel','error','-i',file,'-vf','fps=10,scale=640:360','-pix_fmt','rgba','-f','rawvideo','pipe:1'],{maxBuffer:160*1024*1024});
  if(decoded.status!==0)throw Error(decoded.error?.message||String(decoded.stderr));
  const size=640*360*4;
  const sample=decoded.stdout;
  assert.equal(sample.length,80*size);
  function run(freeze=false) {
    const cam=Vision.create({dwellMs:1200,crowdMs:1000}), session=Session.create();
    for(let t=0;t<80;t++){
      const pos=freeze?0:t*size;
      const signals=cam.push(sample.subarray(pos,pos+size),640,360,t*100);
      session.observe(signals,t*100);
      if(session.state.candidate){
        assert.equal(session.context().journey,null,'Un candidat ne peut produire une instruction');
        assert.equal(session.state.status,'confirm');
        assert.equal(session.act('confirm'),true);
      }
    }
    return session;
  }
  // Contrôle négatif : la première image du même fichier est répétée.
  const empty=run(true).report();
  assert.deepEqual(empty.events,[]);
  assert.equal(empty.result,null);
  return run();
}

const proof={format:'rihla.validation.v1',site:'CMN fictif',size:[640,360],fps:10,
  note:'Un clic simulé confirme le billet après lecture. Chaque flux est également testé en répétant uniquement la première image.',
  results:[]};
for(const ext of ['mp4','webm']){
  const results=[];
  for(const index of [0,1,2]){
    const filename='0'+(index+1)+'.'+ext;
    const s=analyse(path.join(__dirname,'../fixtures',filename));
    const result=Recette.check(index,s.report());
    console.log(filename,result.pass?'OK':'ÉCHEC',s.state.frames,'images',s.state.events.map(e=>e.type+'@'+e.atMs).join(' '),s.state.plan?.path.join(' → '),s.state.plan?.minutes+' min');
    if(!result.pass)console.log(result.tests.filter(t=>!t.pass));
    assert(result.pass);
    if(index===0){
      assert(s.act('coffee'));assert.equal(s.state.plan.margin,37);assert.equal(s.state.plan.minutes,48);
      assert(s.act('direct'));assert(s.act('gate','B04'));assert.equal(s.state.plan.gate,'B04');
      assert(s.act('now','16:45'));assert.equal(s.context().journey,null);
    }
    results.push({filename,negative_control:'pass',...result});
  }
  proof.results.push(...results);
}
if(process.argv.includes('--export'))fs.writeFileSync(path.join(__dirname,'../docs/preuve.json'),JSON.stringify(proof,null,2)+'\n');
