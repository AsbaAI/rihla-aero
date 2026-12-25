/* NourIA • vision locale du banc. Une instance par séquence, sans réseau.
   L'entrée est un tableau RGBA, jamais un identifiant de scénario. */
(function (root) {
  'use strict';

  const COLS=160, ROWS=90, SIZE=COLS*ROWS;
  const CALIBRATION_MS=600, CLEAR_MS=400, MAX_GAP_MS=550;
  const round=x=>Math.round(x*10000)/10000;
  // Code 39. Largeur relative des neuf éléments alternés de chaque symbole.
  const alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ*';
  const symbols=new Map([
    '111331311','311311113','113311113','313311111','111331113','311331111',
    '113331111','111311313','311311311','113311311','311113113','113113113',
    '313113111','111133113','311133111','113133111','111113313','311113311',
    '113113311','111133311','311111133','113111133','313111131','111131133',
    '311131131','113131131','111111333','311111331','113111331','111131331',
    '331111113','133111113','333111111','131131113','331131111','133131111',
    '131131311'
  ].map((s,i)=>[s,alphabet[i]]));

  function readLine(runs) {
    // Un run blanc d'indice pair précède toujours une barre d'indice impair.
    for(let start=1;start+69<runs.length;start+=2) {
      if(runs[start-1]<6)continue;
      let width=0;
      for(let k=0;k<9;k++)width+=runs[start+k];
      const unit=width/15;
      if(unit<1.35 || runs[start-1]<5*unit)continue;
      let code='';
      for(let i=start;i+9<runs.length && i<=start+70;i+=10){
        let pattern='';
        for(let j=0;j<9;j++){
          const r=runs[i+j]/unit;
          if(Math.abs(r-1)<=.62)pattern+='1';
          else if(Math.abs(r-3)<=.84)pattern+='3';
          else break;
        }
        const c=symbols.get(pattern);
        if(!c || (i===start && c!=='*'))break;
        if(c==='*' && i>start) {
          if(runs[i+9]>=5*unit && /^[A-Z]{2}[0-9]{3,4}$/.test(code))return code;
          break;
        }
        if(Math.abs(runs[i+9]/unit-1)>.62)break;
        if(i>start)code+=c;
      }
    }
    return null;
  }

  function readCard(data,w,h){
    // Deux lignes indépendantes doivent être d'accord avant le vote temporel.
    let previous=null;
    for(let y=Math.floor(h*.12);y<h*.94;y+=Math.max(1,Math.floor(h/60))){
      let dark=false, start=0;
      const runs=[];
      for(let x=0,p=y*w*4;x<w;x++,p+=4){
        const ink=data[p]+2*data[p+1]+data[p+2]<510;
        if(ink!==dark){runs.push(x-start);dark=ink;start=x}
      }
      runs.push(w-start);
      const code=readLine(runs);
      if(code && code===previous)return code;
      previous=code;
    }
    return null;
  }

  function sample(data,w,h,out) {
    for(let y=0,j=0;y<ROWS;y++){
      const offset=Math.floor((y+.5)*h/ROWS)*w;
      for(let x=0;x<COLS;x++){
        const p=4*(offset+Math.floor((x+.5)*w/COLS));
        out[j++]=data[p];out[j++]=data[p+1];out[j++]=data[p+2];
      }
    }
  }

  function measure(pixels,background,mask,hist) {
    // Médiane des écarts par canal pour corriger le décalage global d'éclairage.
    const offset=[0,0,0],gain=[1,1,1];
    for(let k=0;k<3;k++){
      hist.fill(0);
      for(let i=k;i<SIZE*3;i+=3)hist[255+pixels[i]-background[i]]++;
      let count=0;
      for(let v=0;v<511;v++){
        count+=hist[v];
        if(count>=SIZE/2){offset[k]=v-255;break}
      }
      // Une baisse d’exposition uniforme multiplie souvent les intensités.
      // Appliquer un gain uniquement si au moins 85 % du canal le confirment.
      hist.fill(0);
      let usable=0;
      for(let i=k;i<SIZE*3;i+=3){
        if(background[i]<32 || pixels[i]>252)continue;
        hist[Math.min(510,Math.round(255*pixels[i]/background[i]))]++;
        usable++;
      }
      if(usable<SIZE*.4)continue;
      count=0;
      for(let v=0;v<511;v++){
        count+=hist[v];
        if(count<usable/2)continue;
        const factor=v/255;
        if(Math.abs(factor-1)<.08 || factor<.3 || factor>1.9)break;
        let consistent=0;
        for(let i=k;i<SIZE*3;i+=3){
          if(Math.abs(pixels[i]-Math.min(255,factor*background[i]))<10)consistent++;
        }
        if(consistent>=SIZE*.85){gain[k]=factor;offset[k]=0}
        break;
      }
    }
    for(let i=0,p=0;i<SIZE;i++,p+=3){
      let delta=0;
      for(let k=0;k<3;k++){
        const expected=Math.min(255,Math.max(0,gain[k]*background[p+k]+offset[k]));
        delta+=Math.abs(pixels[p+k]-expected);
      }
      mask[i]=delta>=85?1:0;
    }
    let total=0,mid=0,left=0,right=0,sx=0,x0=COLS,y0=ROWS,x1=-1,y1=-1;
    // Un pixel isolé peut être un résidu de compression. Il faut trois voisins.
    for(let y=1;y<ROWS-1;y++){
      for(let x=1,i=y*COLS+1;x<COLS-1;x++,i++){
        if(!mask[i])continue;
        if(mask[i-1]+mask[i+1]+mask[i-COLS]+mask[i+COLS]+mask[i-COLS-1]+
            mask[i-COLS+1]+mask[i+COLS-1]+mask[i+COLS+1]<3)continue;
        if(x>=56&&x<104&&y>=16&&y<84)mid++;
        if(x<26)left++;
        if(x>=134)right++;
        x0=Math.min(x0,x);x1=Math.max(x1,x);
        y0=Math.min(y0,y);y1=Math.max(y1,y);
        total++;sx+=x+.5;
      }
    }
    const coverage=total/SIZE, center=mid/(48*68);
    const box=coverage<.008?null:[x0/COLS,y0/ROWS,(x1-x0+1)/COLS,(y1-y0+1)/ROWS];
    return {coverage,center,box,centroid:total?sx/(total*COLS):0,
            spread:left>=115 && right>=115 && coverage>=.12};
  }

  function create({dwellMs=1200,crowdMs=1000}={}) {
    for(const t of [dwellMs,crowdMs]){
      if(!Number.isFinite(t)||t<0)throw new RangeError('Durée invalide');
    }
    const pixels=new Uint8Array(SIZE*3),background=new Uint8Array(SIZE*3);
    const mask=new Uint8Array(SIZE),hist=new Uint16Array(511);
    let first=null,last=null,frames=0,ready=false;
    let entered=null,anchor=0,large=null,vacant=null,candidate=null;
    let busy=false,greeted=false,code=null;

    function resetWindows(){
      entered=large=vacant=candidate=null;
    }
    function push(data,w,h,t){
      if(!Number.isInteger(w)||!Number.isInteger(h)||w<=0||h<=0||
          !data||data.length!==w*h*4||data.BYTES_PER_ELEMENT!==1)
        throw new TypeError('Image RGBA 8 bits attendue');
      if(!Number.isFinite(t)||t<0||(last!==null&&t<last))
        throw new RangeError('Horodatage vidéo invalide ou décroissant');
      const previous=last;
      if(first===null)first=t;
      last=t;
      if(previous!==null && t-previous>MAX_GAP_MS)resetWindows();
      sample(data,w,h,pixels);
      if(!ready){
        if(t-first<CALIBRATION_MS||!frames){
          if(previous!==t){
            frames++;
            for(let i=0;i<pixels.length;i++)
              background[i]=Math.round(background[i]+(pixels[i]-background[i])/frames);
          }
          return {calibrated:false,coverage:0,center:0,box:null,code:null,state:'calibrating',events:[]};
        }
        ready=true;
      }
      const current=measure(pixels,background,mask,hist);
      const coverage=round(current.coverage),center=round(current.center);
      const events=[];
      const emit=(type,extra={})=>events.push({type,atMs:Math.round(t),coverage,center,...extra});
      if(!current.box){
        if(vacant===null)vacant=t;
        entered=large=candidate=null;
        if(t-vacant>=CLEAR_MS && (busy||greeted||code)){
          emit('zone.clear');
          busy=greeted=false;code=null;
        }
      } else {
        vacant=null;
        if(current.spread) {
          if(large===null)large=t;
          entered=candidate=null;
          if(!busy && t-large>=crowdMs){
            busy=true;code=null;
            emit('corridor.busy');
          }
        } else if(!busy) {
          large=null;
          const central=center>=.08 && current.centroid>=.28 && current.centroid<=.72;
          if(central){
            if(entered===null || Math.abs(current.centroid-anchor)>.11){
              entered=t;anchor=current.centroid;
            }
            if(!greeted && t-entered>=dwellMs){
              greeted=true;
              emit('presence.stable');
            }
            // Le lecteur reste inactif avant une présence stable et après validation.
            if(greeted && !code && previous!==t){
              const seen=readCard(data,w,h);
              if(seen && candidate===seen){
                code=seen;
                emit('ticket.read',{code});
              }
              candidate=seen;
            }
          }else entered=candidate=null;
        }
      }
      const state=busy?'crowd':code?'ticket':greeted?'presence':current.box?'motion':'empty';
      return {calibrated:true,coverage,center,box:current.box,code,state,events};
    }
    return Object.freeze({push});
  }

  const api=Object.freeze({create});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.RihlaVision=api;
})(globalThis);
