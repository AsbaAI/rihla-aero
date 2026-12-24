/* Schéma du terminal dérivé du graphe du calculateur. Coordonnées fictives. */
function terminalMap(route,preview=false,busy=false){
  const nodes=RihlaRoute.nodes,edges=RihlaRoute.edges;
  const xy=id=>[nodes[id].x*5.4,nodes[id].y*2.68+4];
  const has=id=>route?.path.includes(id);
  const arc=(a,b)=>'M'+xy(a).join(',')+'L'+xy(b).join(',');
  const path=route?.ok?route.path.map(xy).map(p=>p.join(',')).join(' '):'';
  let g='<svg viewBox="0 0 540 276" role="img" aria-label="Plan fictif de la borne aux portes d’embarquement">';
  g+='<defs><pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r=".8" fill="#c1d4c9"/></pattern></defs><rect width="540" height="276" fill="url(#dots)"/>';
  g+='<path d="M21 6H243V43H335V8H500V88H369L321 113V134H466V210L343 262H195L71 208V135H219V113L166 92H21Z" fill="#e2ece5" fill-opacity=".82" stroke="#d5e4d9" stroke-width="1.5"/>';
  const lines=edges.map(([a,b])=>arc(a,b)).join('');
  g+='<path d="'+lines+'" stroke="#cbdcd3" stroke-width="20" fill="none" stroke-linecap="round"/><path d="'+lines+'" stroke="white" stroke-width="16" fill="none" stroke-linecap="round"/>';
  if(busy)g+='<path stroke="#df9262" stroke-width="5" d="'+arc('B01','B02')+arc('B02','checkin')+'" stroke-dasharray="4 6" fill="none"/>';
  const stroke=preview?'#669985':'#008265';
  if(path)g+='<polyline points="'+path+'" stroke="'+stroke+'" fill="none" stroke-width="'+(preview?'5':'7')+'" stroke-linecap="round" stroke-linejoin="round" '+(preview?'stroke-dasharray="8 8"':'')+'/>';
  if(route?.ok&&!preview)for(let i=1;i<route.path.length;i++){
    const [x,y]=xy(route.path[i-1]),[X,Y]=xy(route.path[i]),angle=Math.atan2(Y-y,X-x)*180/Math.PI;
    g+='<path d="M-3 -4 L2 0 -3 4" fill="none" stroke="#cdff9a" transform="translate('+((x+X)/2)+' '+((y+Y)/2)+') rotate('+angle+')" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>';
  }
  function label(t,x,y,w,mode='plain'){
    const style=mode==='active'?['#0b3737','#fff']:mode==='busy'?['#fff0da','#823807']:mode==='here'?['#c3f68f','#112e2c']:['#f9fcfa','#435f5b'];
    g+='<g transform="translate('+x+','+y+')"><rect x="-'+(w/2)+'" y="-12.5" width="'+w+'" height="25" rx="8" fill="'+style[0]+'"/><text y="5" text-anchor="middle" font-weight="700" font-size="14" fill="'+style[1]+'">'+t+'</text></g>';
  }
  for(const id of Object.keys(nodes)){
    const [x,y]=xy(id),active=has(id);
    if(['A01','A03','B04'].includes(id)){label(id,x,y,60,active?'active':'plain');continue}
    if(id==='B01'){label('B01 · Accueil',x,y+2,116,'here');continue}
    const color=busy&&id==='B02'?'#d27639':active?stroke:'#91aaa0';
    g+='<circle cx="'+x+'" cy="'+y+'" r="'+(active?7:5)+'" fill="'+color+'" stroke="white" stroke-width="2"/>';
    let name=nodes[id].label;
    const mode=active&&!preview?'active':'plain';
    if(id==='B02')label(busy?'Centre +12 min':name,x+75,y,125,busy?'busy':mode);
    if(id==='coffee')label(name,x-43,y,58,mode);
    if(id==='east')label(name,x+45,y+2,91,mode);
    if(id==='checkin')label(name,x-61,y,95,mode);
    if(id==='hallA')label(name,x-54,y+3,83,mode);
    if(id==='hallB')label(name,x+54,y+3,83,mode);
  }
  return g+'</svg>';
}
