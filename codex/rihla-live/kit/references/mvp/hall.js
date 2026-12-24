// Maquette fictive. Projection perspective de surfaces 3D sur une toile 1120 × 490.
function monterApercu(canvas, gate='', lang='fr') {
  if (!canvas || !canvas.isConnected) return;
  if (canvas.__stopHall) canvas.__stopHall();
  // En venant des formalités, les portes 01 à 03 sont à gauche de la galerie.
  // On reflète la géométrie, puis on applique les textes dans le sens de lecture.
  const departure=typeof gate==='string' && /^[AB]0[1-6]$/.test(gate);
  if(!departure)return;
  const left=departure && Number(gate[2])<=3, flip=left?-1:1;
  const locale=Math.max(0,['fr','en','ar','ary'].indexOf(lang)),rtl=locale>=2;
  const tr=(fr,en,ar,ary)=>[fr,en,ar,ary][locale];
  const num=rtl?'\u2066'+gate+'\u2069':gate;
  const label=tr('Porte ','Gate ','بوابة ','باب ')+num;
  const caption=[
    tr('Suivez les flèches au sol','Follow the floor arrows','اتبعوا الأسهم على الأرض','تبعو السهام اللي فالأرض'),
    left?tr('Tournez à gauche','Turn left','انعطفوا يسارًا','دورو على اليسار'):tr('Tournez à droite','Turn right','انعطفوا يمينًا','دورو على اليمين'),
    tr('Continuez tout droit','Continue straight ahead','تابعوا السير إلى الأمام','كملو نيشان'),
    tr('Porte '+num+' en vue','Gate '+num+' in sight','أمامكم بوابة '+num,'قدامكم الباب '+num)
  ];
  const demo=tr('DÉMO  /  HALL FICTIF','DEMO  /  SAMPLE HALL','عرض تجريبي  •  بهو افتراضي','تجربة  •  قاعة افتراضية');
  canvas.setAttribute('role','img');
  canvas.setAttribute('aria-label',[demo,label,...caption].join(' · '));
  canvas.lang=lang==='ary'?'ary-MA':['fr','en','ar'][locale];
  const ctx=canvas.getContext('2d'), W=1120,H=490, F=735, pi=Math.PI;
  let frame=0, ended=false, last=0, start, camX,camZ,eye,cs,sn,cy,glow;
  canvas.__stopHall=function(){ended=true;cancelAnimationFrame(frame)};
  if(canvas.width!==W)canvas.width=W;
  if(canvas.height!==H)canvas.height=H;
  const g=(a,b,stops)=>{const v=ctx.createLinearGradient(0,a,0,b);stops.forEach((s,i)=>v.addColorStop(i/(stops.length-1),s));return v};
  const ceiling=g(0,310,['#b9b4a6','#e9dec9','#e6d7bb']);
  const sky=g(60,329,['#69b6dc','#a2d6e7','#f5ead0','#b49679']);
  const floor=g(264,490,['#c2bbaa','#dad4c5','#bfb6a4']);
  function plane(points,color){
    let src=[],out=[],l=true,r=true,a=true,b=true;
    for(let i=0;i<points.length;i++){
      const p=points[i],x=p[0]-camX,z=p[2]-camZ,u=x*cs-z*sn,v=x*sn+z*cs,y=p[1]-eye;
      src.push([u,y,v]);
      if(F*u>=-560*v)l=false;if(F*u<=560*v)r=false;
      if(F*y<=cy*v)a=false;if(F*y>=(cy-H)*v)b=false;
    }
    if(l||r||a||b)return;
    let p=src[src.length-1];
    for(const q of src){
      if((q[2]>.15)!==(p[2]>.15)){const t=(.15-p[2])/(q[2]-p[2]);out.push([p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]),.15])}
      if(q[2]>.15)out.push(q);p=q;
    }
    if(out.length<3)return;
    ctx.beginPath();
    for(const p of out)ctx.lineTo(560+flip*F*p[0]/p[2],cy-F*p[1]/p[2]);
    ctx.closePath();ctx.fillStyle=color;ctx.fill();
  }
  function project(p){
    const x=p[0]-camX,z=p[2]-camZ,v=x*sn+z*cs;
    return v>.18?[560+flip*F*(x*cs-z*sn)/v,cy-F*(p[1]-eye)/v,v]:null;
  }
  const ground=[],roof=[],walls=[],objects=[];
  function batch(list,x,z){
    const draws=[];list.push({x,z,draws});
    return (p,col)=>draws.push([p,col]);
  }
  function flat(q,x,z,x2,z2,y,c){q([[x,y,z],[x2,y,z],[x2,y,z2],[x,y,z2]],c)}
  const G=batch(ground,0,0),C=batch(roof,0,0);
  flat(G,-8,-3,43,40,0,floor);
  for(let x=-6;x<=40;x+=1.5)flat(G,x,0,x+.012,35,0,'#968e7e');
  for(let z=0;z<=35;z+=1.5)flat(G,-6,z,40,z+.012,0,'#9d9483');
  for(let k=0;k<2;k++){
    const tr=(x,y,z)=>k?[z,y,29-x]:[x,y,z];
    const f=(q,x,z,X,Z,y,c)=>q([tr(x,y,z),tr(X,y,z),tr(X,y,Z),tr(x,y,Z)],c);
    const from=k?6:0,to=k?40:35;
    f(C,-6.2,from,6.2,to,6.3,ceiling);
    for(let x=-6;x<6;x+=.6)f(C,x,from,x+.018,to,6.29,'#998974');
    for(let z=from;z<to;z+=4){
      f(C,-6,z,6,z+.32,6.23,'#a67249');
      f(C,-6,z+.04,6,z+.25,6.21,'#d5a271');
      for(let x=-4;x<=4;x+=2)f(C,x,z+.6,x+.09,z+3.68,6.2,'#fffdf4');
      G([tr(-6,.01,z),tr(1,.01,z-3),tr(1,.01,z-.4),tr(-6,.01,z+2.7)],'#fff7d449');
    }
    for(let x of [-4.7,-4.5,4.5,4.7])f(C,x,from,x+.08,to,6.18,'#fffbe9');
    for(let x of [-3.9,3.9])f(G,x,from,x+.055,k?40:23,.01,'#9a795a');
  }
  function path(s,offset=0){
    const turn=Math.max(0,Math.min(pi/2,(s-24)/5)),extra=Math.max(0,s-24-5*pi/2);
    return [5-(5-offset)*Math.cos(turn)+extra,0.03,Math.min(s,24)+(5-offset)*Math.sin(turn)];
  }
  for(let s=2;s<66.3;s+=.5)G([path(s,-.60),path(s,.60),path(s+.51,.60),path(s+.51,-.60)],'#007c695a');
  for(let s=3;s<65.9;s+=2.8)G([path(s,-.49),path(s+.67),path(s,.49),path(s+.24,.49),path(s+.91),path(s+.24,-.49)],'#fbfff6');
  const names=['PARFUMS','CAFÉ','PHARMACIE','SOUVENIRS','LIBRAIRIE','CHANGE'];
  function facade(x,z,dx,dz,nx,nz,w,style,index){
    const q=batch(walls,x+w*dx/2,z+w*dz/2);
    const pt=(u,y,d=0)=>[x+dx*u+nx*d,y,z+dz*u+nz*d];
    function rect(l,b,r,t,col,d=0){q([pt(l,b,d),pt(r,b,d),pt(r,t,d),pt(l,t,d)],col)}
    function beam(l,b,r,t,width,col){q([pt(l,b),pt(l+width,b),pt(r+width,t),pt(r,t)],col)}
    rect(-.02,-.1,w+.02,6.43,'#e8d7ba');
    if(style==='glass'){
      rect(.06,.28,w-.06,5.96,sky);
      for(let i=0;i<6;i++){
        const h=.9+.35*Math.sin(index*6+i*5);
        rect(w*i/6,.3,w*(i+1)/6,h,'#9dabb2');
        rect(w*i/6+.1,.5,w*(i+1)/6-.1,h-.1,'#c4c2b7');
      }
      for(let k=1;k<4;k++)rect(k*w/4-.028,.2,k*w/4+.028,5.96,'#426367');
      for(let y of [.3,1.1,3.45,5.84])rect(.04,y,w-.04,y+.055,'#506b6c');
      for(let i=0;i<4;i++){
        let l=w*i/4,r=l+w/4;
        beam(l,3.5,r,5.84,.034,'#a2683c');beam(l,5.84,r,3.5,.034,'#a2683c');
        beam(l,4.67,(l+r)/2,5.84,.034,'#a2683c');beam(l,4.67,(l+r)/2,3.5,.034,'#a2683c');
        beam(r,4.67,(l+r)/2,5.84,.034,'#a2683c');beam(r,4.67,(l+r)/2,3.5,.034,'#a2683c');
      }
    }else{
      const head=style==='exit'?label:names[index%names.length];
      rect(.07,.03,w-.07,4.18,'#19383a');
      rect(.14,.06,w-.14,3.25,'#4a6461');
      for(let k=0;k<5;k++){
        let l=.18+k*(w-.36)/5,r=l+(w-.36)/5;
        rect(l,.11,r-.04,3.17,k===2?'#243f43':k%2?'#71918e':'#648280');
        if(k!==2 && style!=='exit'){
          rect(l+.09,.43,r-.12,1.01,'#be925b');
          for(let a=0;a<3;a++){
            rect(l+.07,1.16+.43*a,r-.08,1.22+.43*a,'#f4da99');
            rect(l+.17,1.22+.43*a,r-.17,1.42+.43*a,a===1?'#b97050':'#d5b881');
          }
        }
      }
      rect(.08,3.26,w-.08,4.14,index===2?'#006b58':'#14383b');
      rect(.06,3.23,w-.06,3.28,'#ffd989');
      for(let a=.15;a<w;a+=.22)rect(a,4.18,a+.07,6.22,'#b68c60');
      if(style==='exit' && departure){
        // Seuil, baies, portes vitrées et repères de la zone d'embarquement.
        rect(.11,.15,w-.11,3.2,'#153d43');
        for(let j=0;j<8;j++){
          const l=.18+j*1.46;
          rect(l,.21,l+1.39,3.13,j===3||j===4?'#72b7b1':'#86bac5');
          rect(l,.25,l+1.39,.92,'#849b9f');
          rect(l,1.18,l+1.39,1.27,'#effbee');
          beam(l+.03,1.33,l+.73,3.08,.32,'#ffffff29');
        }
        rect(5.86,.18,6.03,3.2,'#153d43');
        for(const l of [3.24,7.46]){
          rect(l,.13,l+1.19,3.16,'#123337');
          rect(l+.045,2.05,l+1.145,3.09,'#ffda48');
          q({a:pt(l+.05,2.89),b:pt(l+1.14,2.89),bottom:pt(l+.05,2.27),plate:true},null);
          for(let j=0;j<5;j++)rect(l+.1,.4+.24*j,l+1.09,.43+.24*j,'#316966');
        }
      }
      q({a:pt(.12,4.12),b:pt(w-.12,4.12),bottom:pt(.12,3.27),head,shop:true,exit:style==='exit'},null);
    }
    for(let x of [0,w-.16])rect(x,0,x+.16,6.33,'#a48055');
    rect(0,0,w,.12,'#395354');
  }
  for(let i=0;i<7;i++)facade(-6,i*5,0,1,1,0,5,'glass',i);
  for(let i=0;i<4;i++)facade(6,(i+1)*5.75,0,-1,-1,0,5.75,'shop',i);
  for(let i=0;i<8;i++)facade(-6+i*5.75,35,1,0,0,-1,5.75,'glass',i);
  for(let i=0;i<6;i++)facade(40-i*(34/6),23,-1,0,0,1,34/6,'shop',i);
  facade(40,35,0,-1,-1,0,12,'exit',0);
  function sign(x,z,rot,right,w){
    const q=batch(objects,x,z),pt=(a,y)=>rot?[x,y,z-a]:[x+a,y,z];
    for(let l of [-w*.37,w*.37])q([pt(l,5.14),pt(l+.055,5.14),pt(l+.055,6.33),pt(l,6.33)],'#193535');
    q([pt(-w/2,5.18),pt(w/2,5.18),pt(w/2,3.15),pt(-w/2,3.15)],'#102c32');
    q({a:pt(-w/2+.06,5.12),b:pt(w/2-.06,5.12),bottom:pt(-w/2+.06,3.23),right},null);
  }
  sign(0,21,0,true,7.4);sign(19,29,1,false,7.4);
  if(!departure)sign(35,29,1,false,8.1);
  const way=batch(objects,0,34.92);
  way([[-1.82,1.22,34.9],[4.82,1.22,34.9],[4.82,3.02,34.9],[-1.82,3.02,34.9]],'#102c32');
  way({a:[-1.75,2.95,34.86],b:[4.75,2.95,34.86],bottom:[-1.75,1.29,34.86],right:true},null);
  // Rendre la référence latine à part pour les moteurs qui inversent le code
  // de porte dans les textures arabes, même en présence des isolats Unicode.
  function legend(t,text,x,y,w){
    if(!rtl||!departure||!text.endsWith(num)){t.fillText(text,x,y,w);return}
    const ar=text.slice(0,-num.length).trim(),space=t.measureText(' ').width;
    const a=t.measureText(ar).width,b=t.measureText(gate).width;
    t.save();t.translate(x,y);t.scale(Math.min(1,w/(a+b+space)),1);
    t.direction='rtl';t.fillText(ar,(b+space)/2,0);
    t.direction='ltr';t.fillText(gate,-(a+space)/2,0);t.restore();
  }
  function paintPanel(o) {
    const A=project(left?o.b:o.a),B=project(left?o.a:o.b),C=project(left?[o.b[0],o.bottom[1],o.b[2]]:o.bottom);
    if(!A||!B||!C || B[0]-A[0]<14 || B[0]<0 || A[0]>W)return;
    if(!o.texture){
      const el=o.texture=document.createElement('canvas');
      const t=el.getContext('2d');el.width=1080;el.height=o.plate?604:o.shop?162:248;
      const ink='#102c32';
      if(o.plate){
        t.fillStyle=ink;t.textAlign='center';t.font='bold 515px Arial,sans-serif';
        t.fillText(gate,540,482,1030);
      }else if(o.shop){
        if(o.exit&&departure)t.direction=rtl?'rtl':'ltr';
        t.font='bold 95px Arial, sans-serif';t.fillStyle='#fff9e4';t.textAlign='center';
        t.translate(540,116);if(o.exit)t.scale(.57,1);
        legend(t,o.head,0,0,o.exit?1690:984);
      }else{
        t.fillStyle='#ffda48';t.fillRect(0,0,1080,248);
        t.strokeStyle=ink;t.fillStyle=ink;t.lineWidth=13;t.lineJoin='round';
        if(departure){
          t.save();t.translate(122,123);t.rotate(flip*.61);
          t.beginPath();t.moveTo(-12,-30);t.bezierCurveTo(-17,-123,17,-123,12,-30);
          for(const [x,y] of [[92,17],[92,37],[11,13],[8,65],[35,84],[35,95],[0,86],[-35,95],[-35,84],[-8,65],[-11,13],[-92,37],[-92,17]])t.lineTo(x,y);
          t.closePath();t.fill();t.restore();
        }else{
          t.strokeRect(41,51,137,115);t.fillRect(53,63,113,53);t.fillRect(102,60,13,59);
          t.beginPath();t.moveTo(69,166);t.lineTo(40,204);t.moveTo(149,166);t.lineTo(178,204);t.stroke();
          for(let x of [75,144]){ t.beginPath();t.arc(x,140,9,0,2*pi);t.fill() }
        }
        t.direction=rtl?'rtl':'ltr';t.textAlign='center';
        t.font='bold '+(departure?134:112)+'px Arial,sans-serif';legend(t,label,534,166,598);
        t.save();t.translate(958,124);t.rotate(o.right?(left?pi:0):-pi/2);t.lineWidth=26;t.beginPath();t.moveTo(-70,0);t.lineTo(66,0);t.moveTo(0,-67);t.lineTo(67,0);t.lineTo(0,67);t.stroke();t.restore();
      }
    }
    const im=o.texture,h1=C[1]-A[1],h2=h1*A[2]/B[2];
    ctx.save();
    if(Math.abs(A[2]-B[2])<.05){
      ctx.drawImage(im,A[0],A[1],B[0]-A[0],h1);
    }else{
      const count=40;
      const pos=u=>u*B[2]/(A[2]+u*(B[2]-A[2]));
      for(let j=0;j<count;j++){
        const u=pos(j/count),r=pos((j+1)/count),x=A[0]+(B[0]-A[0])*u,x2=A[0]+(B[0]-A[0])*r;
        if(x2<0||x>W)continue;
        ctx.drawImage(im,im.width*j/count,0,im.width/count,im.height,x,A[1]+(B[1]-A[1])*u,x2-x+.7,h1+(h2-h1)*u);
      }
    }
    // Liseré lumineux sur le panneau, dans le plan de ses quatre coins.
    if(!o.shop||o.exit){
      ctx.beginPath();ctx.moveTo(A[0],A[1]);ctx.lineTo(B[0],B[1]);
      ctx.lineTo(B[0],B[1]+h2);ctx.lineTo(A[0],A[1]+h1);ctx.closePath();
      ctx.strokeStyle='#d7ff89';ctx.globalAlpha=.34+.62*glow;
      ctx.lineWidth=Math.max(2,Math.min(5,(h1+h2)*.02));
      ctx.shadowColor='#edff83';ctx.shadowBlur=5+9*glow;ctx.stroke();
    }
    ctx.restore();
  }
  function draw(list,sort){
    if(sort)list.sort((a,b)=>(b.x-a.x)*sn+(b.z-a.z)*cs);
    for(const part of list){
      if(list===objects&&((part.x>0&&sn<.64)||(part.x===0&&part.z<30&&sn>.02)))continue;
      for(const [p,c] of part.draws){if(c)plane(p,c);else paintPanel(p)}
    }
  }
  function paint(progress){
    const t=progress, ratio=t<.09?t*t/.18:t>.91?.91-(1-t)*(1-t)/.18:t-.045;
    const s=3+ratio/.91*(24+5*pi/2+(departure?25:19)-3),loc=path(s);
    glow=.5-.5*Math.cos(progress*14*pi);
    camX=loc[0];camZ=loc[2];eye=1.68+.018*Math.sin(s*4)*Math.sin(pi*t);
    const h=Math.min(pi/2,Math.max(0,(s-24)/5));
    sn=Math.sin(h);cs=Math.cos(h);cy=272+17*t-71*Math.max(0,1-Math.abs(s-28)/7);
    ctx.fillStyle=sky;ctx.fillRect(0,0,W,H);
    draw(ground);draw(roof);draw(walls,true);draw(objects,true);
    const text=caption[progress>.91?3:s<19?0:s<31.85?1:2];
    ctx.save();
    ctx.direction=rtl?'rtl':'ltr';ctx.textAlign='center';
    ctx.fillStyle='rgba(16,44,50,.91)';ctx.fillRect(23,418,388,52);
    ctx.fillStyle='#c1f885';ctx.fillRect(23,466,388*progress,4);
    ctx.fillStyle='#ffffff';ctx.font='bold 23px Arial, sans-serif';legend(ctx,text,217,452,344);
    ctx.fillStyle='#102c32';ctx.fillRect(894,20,203,33);ctx.fillStyle='#c1f885';ctx.font='bold 16px Arial,sans-serif';ctx.fillText(demo,995,43,180);
    ctx.restore();
  }
  function step(now){
    if(ended||!canvas.isConnected)return;
    if(start==null)start=now;
    const t=Math.min(1,(now-start)/12000);
    if(!t||t===1||now-last>27){paint(t);last=now}
    if(t<1)frame=requestAnimationFrame(step);
  }
  paint(0);frame=requestAnimationFrame(step);
  return canvas.__stopHall;
}
