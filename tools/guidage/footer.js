const view=document.createElement('canvas'), ctxOut=view.getContext('2d',{alpha:false});
view.width=1152; view.height=648;
const raw=document.createElement('canvas');
const W=1152, H=648, dark='#063d46', amber='#ffce69', white='#fafffa', lightGreen='#9cecd2';
function text(x,y,txt,font,color=white,align='left'){
    ctxOut.textAlign=align;ctxOut.fillStyle=color;ctxOut.font=font+' Arial, sans-serif';ctxOut.fillText(txt,x,y);
}
function fill(x,y,w,h,col,r=0) {
    const c=ctxOut;
    c.beginPath();c.roundRect(x,y,w,h,r);c.fillStyle=col;c.fill();
}
function line(pts,col,width) {
    const c=ctxOut;c.beginPath();
    for(const [x,y] of pts) c.lineTo(x,y);
    c.lineCap='round';c.lineJoin='round';c.lineWidth=width;c.strokeStyle=col;c.stroke();
}
function direction(x,y,turn) {
    ctxOut.save();ctxOut.translate(x,y);
    if(turn==='ok') line([[-14,1],[-4,10],[14,-10]],dark,6);
    else {
        if(turn==='left')ctxOut.scale(-1,1);
        if(turn==='straight')ctxOut.rotate(-Math.PI/2);
        line([[-15,0],[14,0]],dark,5.5);
        line([[3,-12],[15,0],[3,12]],dark,5.5);
    }
    ctxOut.restore();
}
function nodeLabel(id) {
   return namesById[id]?.[0] || 'Porte '+id.slice(5);
}
let data, durations, scenes, zone;
function setRoute(route) {
    data=route;
    zone=route.destination==='node.checkin';
    namesById["node.checkin"][0]=zone?'Zone 1':'Formalités';
    durations=route.legs.length===6 ? [29,29,30,30,30,44] : route.legs.length===4 ? [43,42,46,61] : route.legs.length===3 ? [58,58,76] : route.legs.length===2 ? [84,108] : [192];
    scenes=route.legs.map(leg=>renderLeg(raw,leg,'fr'));
}
function paint(i) {
    const c=ctxOut;
    let step=0, k=i;
    while(k>=durations[step])k-=durations[step++];
    const d=durations[step],last=step===data.legs.length-1,leg=data.legs[step];
    const art=leg.turn==='straight';
    const end=last && (k>=d-15);
    const pos=Math.min(1,k/(d-1-(last?12:0)));
    // Reserve time for both the first directional sign and the final destination.
    const camera=art ? 0.05+0.95*pos : (pos<0.44 ? .095+.369*(pos/.44) : .464+.536*((pos-.44)/.56));
    scenes[step](camera);
    fill(0,0,W,H,dark);c.drawImage(raw,0,50,W,504);
    text(25,34,"RIHLA","bold 23px",lightGreen);
    fill(122,14,2,23,'#6b9998');
    text(146,34,data.kiosk,"bold 23px");
    line([[206,25],[235,25]],lightGreen,2.5);line([[228,18],[235,25],[228,32]],lightGreen,2.5);
    text(255,34,zone?"Zone 1  ·  Formalités":nodeLabel(data.destination),"bold 23px");
    text(W-23,32,"SIMULATION","bold 18px",lightGreen,"right");
    fill(0,553,W,95,dark);
    fill(23,568,56,56,end?lightGreen:amber,15);
    direction(51,596,end?'ok':camera>.518?'straight':leg.turn);
    const title=(zone && last)?'Zone 1  ·  Formalités':nodeLabel(leg.to);
    text(98,608,title,"bold 34px");
    const n=data.legs.length;
    text(W-26,606,String(step+1)+" / "+n,"bold 26px",lightGreen,"right");
    const gap=5, len=(W-gap*(n-1))/n;
    for(let j=0;j<n;j++){
      const x=j*(len+gap);
      fill(x,H-8,len,8,"#3a6968");
      fill(x,H-8,j<step?len:j===step?len*(k+1)/d:0,8,amber);
    }
    return view.toDataURL("image/jpeg",.917);
}
