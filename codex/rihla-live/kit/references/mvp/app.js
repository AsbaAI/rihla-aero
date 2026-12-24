'use strict';
const $=id=>document.getElementById(id);
const paths={
  upload:'M12 16V3m-5 5 5-5 5 5M3 15v5h18v-5',
  check:'M4 12l5 5L20 6M3 4h6M3 8h3M15 20h6',
  arrow:'M4 12h16m-7-7 7 7-7 7',
  down:'m6 9 6 6 6-6', close:'M5 5l14 14M19 5 5 19',
  camera:'M3 6h12v12H3zM15 10l6-3v10l-6-3z',
  map:'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16',
  scan:'M3 8V3h5m8 0h5v5m0 8v5h-5M8 21H3v-5M5 12h14',
  person:'M12 11a4 4 0 1 0 0-8 4 4 0 1 0 0 8M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1',
  people:'M10 11a4 4 0 1 0 0-8 4 4 0 1 0 0 8M2 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1m-1-17a4 4 0 0 1 0 7m1 4q4 0 4 6',
  ticket:'M2 5h20v5a2 2 0 1 0 0 4v5H2v-5a2 2 0 1 0 0-4zM15 5v2m0 4v2m0 4v2M6 10h5M6 14h3',
  play:'M6 4 20 12 6 20z',pause:'M8 5v14M16 5v14',
  again:'M4 11a8 8 0 1 1 2 7m-2-7V4m0 7h7',
  list:'M9 5h12M9 12h12M9 19h12M3 5h1m-1 7h1m-1 7h1',
  sliders:'M3 7h8m4 0h6M3 17h3m4 0h11M13 9a2 2 0 1 0 0-4 2 2 0 1 0 0 4M8 19a2 2 0 1 0 0-4 2 2 0 1 0 0 4',
  info:'M12 22a10 10 0 1 1 0-20 10 10 0 1 1 0 20M12 11v6m0-10v.8',
  code:'m7 6-5 6 5 6m10-12 5 6-5 6M14 3l-4 18',
  idea:'M9 21h6m-6-4q0-2-2-4a7 7 0 1 1 10 0q-2 2-2 4zM12 17v-6m-2-1 2 2 2-2',
  clock:'M12 22a10 10 0 1 1 0-20 10 10 0 1 1 0 20M12 6v6l4 2',
  download:'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5'
};
const svg=name=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="'+(name==='play'?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>';
const icon=n=>'<i data-i="'+n+'">'+svg(n)+'</i>';
for(const el of document.querySelectorAll('[data-i]'))el.innerHTML=svg(el.dataset.i);
const esc=t=>String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const tabs=[...document.querySelectorAll('[data-clip]')];
const titles=['Accueil','Lecture du billet','Affluence','Clip local'];
const events={'presence.stable':'Présence stable devant la borne','corridor.busy':'Passage central chargé','ticket.read':'Code-barres lu','zone.clear':'Zone libérée'};
const titleOf={calibrating:'Étalonnage',motion:'Mouvement détecté',empty:'Zone libre',presence:'Présence stable',ticket:'Billet détecté',crowd:'Forte occupation'};
const video=$('movie'),overlay=$('analysis'),marks=overlay.getContext('2d');
const scratch=document.createElement('canvas');scratch.width=640;scratch.height=360;
const pixels=scratch.getContext('2d',{willReadFrequently:true});
const pack=window.RIHLA_MEDIA||null;
let index=0, detector, session, running=false,ended=false,hasStarted=false,frameId=null,seq=0,nextSample=0,lastSample=-1;
let invalidMedia=false,url='',showBoxes=true,lastSignals=null,verifying=false,results=[],lastFocus=null,trial=null;
const defaults=()=>({flight:'RX101',now:'15:00',gate:null});
let settings=defaults();
function minutes(s){if(!Number.isFinite(s))s=0;s=Math.max(0,Math.floor(s));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
function stamp(ms){return (ms/1000).toFixed(1).replace('.',',')+' s'}
function pct(n){return (n*100).toFixed(1).replace('.',',')+' %'}
function videoUrl(filename,ext){
  if(!pack)return 'fixtures/'+filename;
  const raw=atob(pack[filename]),buffer=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++)buffer[i]=raw.charCodeAt(i);
  url=URL.createObjectURL(new Blob([buffer],{type:'video/'+ext}));return url;
}
function resetAnalysis(){
  detector=RihlaVision.create({dwellMs:1200,crowdMs:1000});
  session=RihlaSession.create(settings);
  ended=hasStarted=false;lastSample=-1;nextSample=0;lastSignals=null;
  $('state').textContent='Prête à analyser';$('error').hidden=true;
  marks.clearRect(0,0,overlay.width,overlay.height);
  $('frames').textContent='0';$('area').textContent=$('peak').textContent='—';
  renderAll();
}
function load(indexWanted,file=null){
  pause();seq++;
  index=indexWanted;trial=file;invalidMedia=false;
  const local=index===3;
  if(url){URL.revokeObjectURL(url);url=''}
  tabs.forEach((el,k)=>el.setAttribute('aria-pressed',String(k===index)));
  $('cameraName').textContent=local?'Vidéo locale':index===2?'Couloir central':'Caméra B01';
  $('source').textContent=local?'Sur cet appareil':'Vidéo synthétique';
  video.muted=true;video.playsInline=true;
  if(local){
    $('coverImage').removeAttribute('src');video.removeAttribute('poster');url=URL.createObjectURL(file);video.src=url;
  }else{
    const prefix='0'+(index+1);
    const ext=video.canPlayType('video/mp4; codecs="avc1.42E01E"')?'mp4':'webm';
    video.poster=pack?'data:image/jpeg;base64,'+pack[prefix+'.jpg']:'fixtures/'+prefix+'.jpg';
    $('coverImage').src=video.poster;video.src=videoUrl(prefix+'.'+ext,ext);
  }
  video.load();
  resetAnalysis();
}
function renderPlayer(){
  const m=video.currentTime||0,d=video.duration||(index===3?0:8);
  $('pos').textContent=minutes(m)+' / '+minutes(d);
  $('progress').style.width=String(d?100*Math.min(1,m/d):0)+'%';
}
function renderAll(){
  renderPlayer();
  $('posterPlay').hidden=running||hasStarted||verifying;
  $('coverImage').hidden=running||hasStarted||verifying||index===3;
  $('play').innerHTML=icon(running?'pause':ended?'again':'play')+'<span>'+(running?'Pause':ended?'Rejouer':hasStarted?'Reprendre':'Lancer l’analyse')+'</span>';
  $('settingsLabel').textContent=session.state.requested+' · '+session.state.time;
  for(const el of [...tabs,$('settings'),$('import'),$('play'),$('restart'),$('meta'),$('about'),$('verify')])el.disabled=verifying;
  if(invalidMedia){$('play').disabled=true;$('posterPlay').hidden=true}
  renderEvents();renderResult();
}
function renderEvents(){
  const s=session.state;
  $('events').innerHTML=s.events.map(e=>'<li><time>'+stamp(e.atMs)+'</time>'+events[e.type]+(e.code?' · '+esc(e.code):'')+'</li>').join('')||
    '<li class="empty">'+(ended?'Aucun événement stable pendant ce clip.':hasStarted?'Observation du champ de la caméra…':'Lancez la vidéo pour observer les détections.')+'</li>';
}
function hint(title,txt,buttons='',warn=false){
  $('advice').className='advice'+(warn?' caution':'');
  $('advice').innerHTML='<h3>'+icon(warn?'clock':'idea')+esc(title)+'</h3><p>'+esc(txt)+'</p>'+(verifying?'':buttons);
}
function action(id,text,style='primary'){return '<button data-action="'+id+'" class="'+style+'">'+esc(text)+'</button>'}
function renderResult(){
  const s=session.state,p=s.plan,preview=!p&&!s.candidate;
  const draft=preview?RihlaRoute.plan({flight:s.requested,now:s.time,gate:s.gate}):p;
  const f=RihlaRoute.flights.find(f=>f.flight===s.requested);
  const show=draft?.ok?draft:null;
  const pending=s.candidate;
  const ticket=RihlaRoute.flights.find(f=>f.flight===pending);
  $('flight').innerHTML=pending?'<div><b>'+(ticket?ticket.city+' · '+ticket.flight:'Billet sans correspondance')+'</b><small>Lecture locale à confirmer</small></div><span class="gate">—</span>':
    '<div><b>'+esc(f.city)+' · '+esc(f.flight)+'</b><small>'+(preview?'Référence fictive':(show?show.terminal:'À vérifier'))+' · Embarquement '+esc(f.boarding)+'</small></div><div class="gate">'+(show?show.gate:'—')+'</div>';
  $('map').innerHTML=terminalMap(show,preview,s.busy);
  const metric=(name,v,cl='')=>'<div><span>'+name+'</span><strong class="'+cl+'">'+v+'</strong></div>';
  $('metrics').innerHTML=metric('Durée',show?show.minutes+' min':'—')+metric('Arrivée',show?show.arrival:'—')+metric('Marge nette',show?(show.margin>0?'+':'')+show.margin+' min':'—',show?show.margin>0?'positive':'negative':'');
  $('reference').textContent=pending?'Vol en attente':preview?'Tracé de référence':'Réserve de 20 min';
  $('steps').disabled=$('film').disabled=verifying||!show;
  if(pending){
    if(ticket)hint('Confirmer le billet','Le code lu correspond au vol '+ticket.flight+' vers '+ticket.city+'. Est-ce bien votre vol ?',action('confirm','Confirmer '+ticket.flight)+action('reject','Ignorer',''));
    else hint('Vol inconnu','Ce code ne correspond à aucun vol du programme fictif.',action('reject','Ignorer ce billet'),true);
  }else if(!p){
    if(draft&&!draft.ok)hint('Vérification nécessaire',draft.error,'',true);
    else if(ended)hint('Pas de déclenchement','Aucun événement ne justifie un guidage automatique. Vous pouvez demander le trajet de référence.',action('manual','Demander le trajet'));
    else hint('Vol de référence','Le programme fictif fournit le vol. La vidéo déclenche l’accueil, la lecture d’un billet ou le calcul d’un détour.');
  }else if(!p.ok)hint('Voir un agent',p.error,'',true);
  else {
    const name=p.via?'Itinéraire avec pause':({pause:'Bienvenue · Direction '+p.gate,urgent:'Horaire serré',direct:'Allez directement à la porte',detour:'Évitez le passage central'})[p.suggestion.kind];
    const extra=p.suggestion.via==='coffee'?action('coffee','Ajouter la pause'):p.via?action('direct','Retirer la pause'):'';
    hint(name,p.suggestion.text,extra,p.margin<=0||p.busy);
  }
}
function paintOverlay(sig){
  marks.clearRect(0,0,overlay.width,overlay.height);if(!showBoxes||!sig?.calibrated)return;
  marks.lineWidth=2;marks.strokeStyle='#f8ffffb0';marks.setLineDash([9,8]);marks.strokeRect(336,97,288,405);
  if(sig.box){
    const [x,y,w,h]=sig.box;marks.setLineDash([]);marks.strokeStyle='#00382e';marks.lineWidth=6;
    marks.strokeRect(x*960,y*540,w*960,h*540);marks.lineWidth=3;marks.strokeStyle=sig.state==='crowd'?'#ffce7b':'#c0ff87';
    marks.strokeRect(x*960,y*540,w*960,h*540);
  }
}
function decodeFrame(ms){
  if(video.readyState<2||ms<nextSample||ms<=lastSample)return;
  lastSample=ms;nextSample=(Math.floor(ms/100)+1)*100;
  // Letterbox pour les vidéos externes, sans déformation de leur code-barres.
  const k=Math.min(640/video.videoWidth,360/video.videoHeight);
  const w=video.videoWidth*k,h=video.videoHeight*k;
  pixels.fillStyle='#101a21';pixels.fillRect(0,0,640,360);
  pixels.drawImage(video,(640-w)/2,(360-h)/2,w,h);
  const rgba=pixels.getImageData(0,0,640,360).data;
  const signals=detector.push(rgba,640,360,ms);
  lastSignals=signals;session.observe(signals,ms);
  if(verifying&&session.state.candidate)session.act('confirm');
  if(signals.events.length){
    const id=seq,observed=session;
    // Laisser au lecteur de billet le temps de valider deux images avant d'afficher le vol par défaut.
    if(signals.events.some(e=>e.type==='presence.stable')&&!session.state.candidate&&!verifying){
      renderEvents();
      setTimeout(()=>{if(id===seq&&observed===session)renderAll()},320)
    }else renderAll()
  }
  $('area').textContent=pct(signals.coverage);$('peak').textContent=pct(session.state.peak);
  $('frames').textContent=session.state.frames;
  $('state').textContent=titleOf[signals.state]||'Analyse en cours';
  paintOverlay(signals);renderPlayer();
}
function watch(id){
  if(!running||id!==seq)return;
  try{decodeFrame(Math.round(video.currentTime*1000))}
  catch(e){fail('Décodage impossible. Utilisez la version autonome ou le serveur local.');return}
  frameId=requestAnimationFrame(()=>watch(id));
}
function pause(){
  if(running)$('state').textContent='En pause';
  running=false;video.pause();if(frameId!==null)cancelAnimationFrame(frameId);frameId=null;
  if(session)renderAll();
}
async function play(){
  if(invalidMedia)return;
  if(running){pause();return}
  if(ended){video.currentTime=0;resetAnalysis()}
  const id=seq;
  running=hasStarted=true;renderAll();
  $('state').textContent='Lecture en cours';
  try{
    await video.play();if(id!==seq||!running)return;
    watch(id);
  }catch(err){if(seq===id&&running)fail('Lecture indisponible. Ouvrez la démo dans un navigateur récent puis relancez.')}
}
function fail(message){
  pause();if(verifying)stopChecks();$('error').textContent=message;$('error').hidden=false;$('state').textContent='Analyse interrompue';
}
video.addEventListener('loadedmetadata',()=>{
  if(index===3&&(!Number.isFinite(video.duration)||video.duration<2||video.duration>60)){
    invalidMedia=true;fail('Le clip doit durer entre 2 et 60 secondes.');$('play').disabled=true;$('posterPlay').hidden=true;return
  }
  renderPlayer()
});
video.addEventListener('error',()=>fail('Vidéo illisible sur cet appareil. Essayez un autre format ou un navigateur récent.'));
video.addEventListener('ended',()=>{
  if(!running)return;
  pause();ended=true;paintOverlay(null);renderAll();
  $('state').textContent='Analyse terminée';
  if(verifying)finishCheck();
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&running){pause();if(verifying)stopChecks();$('state').textContent='En pause'}});

function popup(title,content,wide=false){
  if(running)pause();
  if($('cover').hidden)lastFocus=document.activeElement;
  $('popup').classList.toggle('wide',wide);
  $('modalTitle').textContent=title;$('body').innerHTML=content;
  $('cover').hidden=false;$('popup').scrollTop=0;$('close').focus();
}
function closePopup(){
  const film=$('walk');if(film?.__stopHall)film.__stopHall();
  $('cover').hidden=true;$('body').innerHTML='';
  if(lastFocus?.isConnected)lastFocus.focus();
}
$('close').onclick=closePopup;
$('cover').onclick=e=>{if(e.target===$('cover'))closePopup()};
document.addEventListener('keydown',e=>{
  if($('cover').hidden)return;
  if(e.key==='Escape')closePopup();
  if(e.key==='Tab'){
    const items=[...$('popup').querySelectorAll('button:not(:disabled),input,select,a[href]')];
    const a=items[0],b=items[items.length-1];
    if(e.shiftKey&&document.activeElement===a){b.focus();e.preventDefault()}
    else if(!e.shiftKey&&document.activeElement===b){a.focus();e.preventDefault()}
  }
});
function download(name,data){
  const a=document.createElement('a');
  const href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  a.download=name;a.href=href;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),5000);
}
function meta(){
  const log=session.report();
  popup('Métadonnées de la séquence','<p>Les événements proviennent des images. Le contexte réunit le vol fictif, le trajet et la suggestion. Ce banc ne transmet rien à un modèle distant.</p><pre>'+esc(JSON.stringify(log,null,2))+'</pre><button class="primary" id="download">'+icon('download')+'Exporter le JSON</button>');
  $('download').onclick=()=>download('rihla-sequence-'+(index+1)+'.json',log)
}
function steps(){
  const s=session.state,p=s.plan||RihlaRoute.plan({flight:s.requested,gate:s.gate,now:s.time});
  if(!p.ok)return;
  let txt='<p>'+p.flight+' · '+p.city+' · Porte '+p.gate+' · Embarquement à '+p.boarding+'</p>';
  for(const step of p.steps)txt+='<div class="entry"><time>'+step.at+'</time><b>'+step.label+'</b>'+(step.pauseMinutes?'<p>Arrivée à '+step.arrivedAt+' · 10 min de pause</p>':'')+'</div>';
  txt+='<p>Arrivée à '+p.arrival+'. La marge de '+p.margin+' min inclut une réserve de '+p.buffer+' min avant l’embarquement.</p>';
  if(p.busy)txt+='<p>Le scénario ajoute 12 min au passage central. Il faudrait '+p.comparison.centralMinutes+' min par le centre, contre '+p.comparison.bypassMinutes+' min par le couloir est.</p>';
  popup('Étapes du parcours',txt);
}
function hall(){
  const s=session.state,p=s.plan||RihlaRoute.plan({flight:s.requested,gate:s.gate,now:s.time});
  if(!p.ok)return;
  popup('Dernier segment · Porte '+p.gate,'<canvas id="walk" width="1120" height="490"></canvas><p>Illustration du hall après les formalités. Le plan de l’aéroport et les commerces sont fictifs.</p><button id="replayFilm">'+icon('again')+'Rejouer</button>',true);
  const run=()=>monterApercu($('walk'),p.gate,'fr');
  $('replayFilm').onclick=run;run();
}
function edit(){
  const s=session.state;
  const options=(items,current)=>items.map(([k,v])=>'<option value="'+k+'" '+(k===current?'selected':'')+'>'+v+'</option>').join('');
  popup('Données fictives','<p>Modifiez le vol de référence, l’heure de départ du trajet ou la porte. Ces réglages permettent de comparer plusieurs décisions sur les mêmes images.</p>'+
    '<form id="form"><label>Vol de référence<select id="f">'+options(RihlaRoute.flights.map(f=>[f.flight,f.flight+' · '+f.city+' · Embarquement '+f.boarding]),s.requested)+'</select></label>'+
    '<label>Heure à la borne<input type="time" id="t" value="'+s.time+'" required></label>'+
    '<label>Porte<select id="g">'+options([['','Selon le programme'],['A01','A01 · T1'],['A03','A03 · T1'],['B04','B04 · T2']],s.gate||'')+'</select></label>'+
    '<p>Le billet confirmé remplace le vol de référence. Le test des trois vidéos utilise toujours les valeurs initiales.</p>'+
    '<button class="primary" type="submit">Appliquer</button> <button id="base" type="button">Valeurs initiales</button></form>');
  $('base').onclick=()=>{$('f').value='RX101';$('t').value='15:00';$('g').value=''};
  $('form').onsubmit=e=>{
    e.preventDefault();settings={flight:$('f').value,now:$('t').value.slice(0,5),gate:$('g').value||null};
    if(settings.flight!==s.requested)session.act('flight',settings.flight);
    session.act('now',settings.now);session.act('gate',settings.gate);closePopup();renderAll();
  }
}
function about(){
  popup('Principe de la démonstration',
    '<h3>1 · Lire les images</h3><p>Le navigateur examine environ 10 images par seconde. Les 600 premières millisecondes servent de fond de référence. Le cadre pointillé montre la zone centrale. Le cadre de couleur entoure les pixels modifiés.</p>'+
    '<h3>2 · Déclencher une action</h3><p>Une occupation centrale stable pendant 1,2 s déclenche la demande fictive d’un voyageur. Deux lectures concordantes du Code 39 permettent de proposer un autre vol. La confirmation est manuelle, sauf dans la recette automatisée.</p>'+
    '<h3>3 · Guider dans le terminal</h3><p>Une occupation répartie sur les deux côtés pendant 1 s entraîne une pénalité fictive de 12 min sur le passage central. Le moteur compare les chemins, vérifie la marge et propose une pause si le temps le permet.</p>'+
    '<h3>Limites</h3><p>Le pourcentage indique la surface de l’image modifiée. Un objet peut suffire. La méthode ne compte ni n’identifie les personnes. Le trajet reste visible à la fin pour le débrief. Le cadre est fictif et ne doit pas servir à s’orienter dans un aéroport réel.</p>'+
    '<h3>Essayer son propre clip</h3><p>Utilisez une scène de test autorisée, de 2 à 60 s, avec caméra fixe, sans audio nécessaire et une première seconde entièrement vide. Le lecteur accepte les codes horizontaux d’essai du catalogue. Les images restent sur cet appareil.</p>')
}
function presentResults(){
  const passed=results.filter(x=>x.pass).length;
  const total=results.reduce((n,v)=>n+v.tests.length,0);
  const good=results.reduce((n,v)=>n+v.tests.filter(t=>t.pass).length,0);
  popup('Bilan des trois séquences','<p>'+good+' contrôles sur '+total+' validés · '+passed+' vidéos sur 3 conformes. Chaque fichier est décodé par ce navigateur. Le clic de confirmation du billet est simulé uniquement durant ce test.</p>'+
  results.map(r=>'<section class="entry"><strong class="'+(r.pass?'resultGood':'resultBad')+'">'+r.clip+' · '+titles[r.clip-1]+' · '+(r.pass?'Validé':'À revoir')+'</strong><p>'+r.report.frames+' images lues · Pic de '+pct(r.report.peak_coverage)+'</p>'+
  r.tests.map(t=>'<p class="'+(t.pass?'':'resultBad')+'">'+(t.pass?'✓ ':'✕ ')+esc(t.label)+'</p>').join('')+'</section>').join('')+
  '<p>Ce contrôle fonctionnel porte sur ces trois scènes synthétiques. Les temps d’observation peuvent varier selon le navigateur.</p><button id="saveAll" class="primary">'+icon('download')+'Exporter la recette</button>');
  $('saveAll').onclick=()=>download('rihla-recette.json',{schema:'rihla.batch.v1',confirmation_simulated:true,results});
}
function beginCheck(k){
  settings=defaults();load(k);
  $('benchName').textContent='Test automatique · '+(k+1)+' / 3 · '+titles[k];
  $('benchNote').textContent='Confirmation simulée du billet · Gardez la page visible.';
  play()
}
function stopChecks(){
  verifying=false;pause();$('bench').hidden=true;renderAll();
}
function finishCheck(){
  results.push(RihlaRecette.check(index,session.report()));
  if(index<2){beginCheck(index+1);return}
  stopChecks();
  const passed=results.filter(r=>r.pass).length;
  $('summary').hidden=false;$('score').textContent=passed+' / 3 séquences validées';
  $('summaryText').textContent='Le bilan contient les mesures et les décisions du dernier test.';
  presentResults();
}
$('verify').onclick=()=>{
  if(verifying)return;
  results=[];verifying=true;$('summary').hidden=true;$('bench').hidden=false;beginCheck(0);
};
$('results').onclick=presentResults;
$('abort').onclick=stopChecks;
$('file').onchange=e=>{
  const f=e.target.files[0];e.target.value='';if(!f)return;
  if(f.size>100*1024*1024||!/^video\/(mp4|webm|quicktime)$/.test(f.type)){
    popup('Fichier incompatible','<p>Choisissez un MP4, un WebM ou un MOV lisible par le navigateur, de moins de 100 Mo.</p>');return;
  }
  load(3,f);
};
$('import').onclick=()=>{
  popup('Essayer un clip local','<p>Choisissez une vidéo d’essai autorisée, à caméra fixe, dont la première seconde montre le décor vide. Durée de 2 à 60 secondes, 100 Mo au maximum.</p><p>Le traitement reste local. Le vol de référence est fictif. Seul le code-barres de test peut proposer de le remplacer.</p><button class="primary" id="pick">Choisir une vidéo</button>');
  $('pick').onclick=()=>{closePopup();$('file').click()};
};
$('settings').onclick=edit;$('meta').onclick=meta;$('steps').onclick=steps;$('film').onclick=hall;$('about').onclick=about;
tabs.forEach((b,k)=>b.onclick=()=>{if(!verifying)load(k)});
$('play').onclick=$('posterPlay').onclick=()=>{if(!verifying)play()};
$('restart').onclick=()=>{if(verifying)return;load(index,trial);play()};
$('boxes').onclick=()=>{showBoxes=!showBoxes;$('boxes').setAttribute('aria-pressed',String(showBoxes));paintOverlay(lastSignals)};
$('advice').onclick=e=>{const el=e.target.closest('[data-action]');if(el&&!verifying){session.act(el.dataset.action);renderAll()}};
window.addEventListener('pagehide',e=>{pause();if(!e.persisted&&url)URL.revokeObjectURL(url)});
load(0);

