'use strict';
const packetLab=(()=>{
  let dataset,row,points,baseMap,index=0,lap=0,timer,approach;
  const format=n=>n.toLocaleString('ru-RU');
  const label=(x,y,text,color='#c4cce1',size=14)=>
    '<text x="'+x+'" y="'+y+'" text-anchor="middle" fill="'+color+'" font-size="'+size+'">'+text+'</text>';
  const circle=([x,y],r,color,stroke='none')=>
    '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+color+'" stroke="'+stroke+'" stroke-width="2"/>';
  const line=([x,y],[a,b],color,width,extra='')=>
    '<line x1="'+x+'" y1="'+y+'" x2="'+a+'" y2="'+b+'" stroke="'+color+'" stroke-width="'+width+'" '+extra+'/>';
  function point(v,n){
    const vertices=[[160,20],[23,257],[297,257]];
    let x=0,y=0,weight=1;
    for(let i=1;i<n;i*=3){
      const [a,b]=vertices[v%3];
      x+=weight*a;y+=weight*b;
      weight*=2;v=Math.floor(v/3);
    }
    return [x/(weight-1),y/(weight-1)];
  }
  function stop(){
    if(!timer)return;
    clearTimeout(timer);timer=null;
    $('packetPlay').innerHTML=icon('play');
    $('packetPlay').setAttribute('aria-label','Проиграть фрагмент');
  }
  function draw(){
    const position=+$('packetFrame').value, e=row.events[index];
    const frames=approach||e.frames, k=position-(frames.length-19);
    const q=frames[position], v=q[0][1], w=frames[position+1][2][1];
    const hit=q.slice(1).some(x=>x[1]===v);
    const ids=[e.corner,e.source,e.destination];
    const zoom=[[160,58],[67,213],[253,213]];
    const count=id=>q.filter(x=>x[1]===id).length;
    let map=baseMap+circle(points[e.corner],12,'#8e78fa40','#a899ff');
    for(const id of new Set(q.map(x=>x[1])))map+=circle(points[id],6,'#49e1c4');
    $('packetMap').innerHTML=map+line(points[v],points[w],'#ffb468',3)+circle(points[w],4,'#ffb468');
    let z='<defs><marker id="pktArrow" markerWidth="4" markerHeight="4" refX="3.5" refY="2" orient="auto"><path d="M0 0 L4 2 L0 4Z" fill="#ffb468"/></marker></defs>';
    zoom.forEach((pt,i)=>{z+=line(pt,zoom[(i+1)%3],'#536080',2)});
    if(ids.includes(v)&&ids.includes(w)){
      const [x,y]=zoom[ids.indexOf(v)], [a,b]=zoom[ids.indexOf(w)];
      const dx=(a-x)*.21,dy=(b-y)*.21;
      z+=line([x+dx,y+dy],[a-dx,b-dy],'#ffb468',4,'marker-end="url(#pktArrow)"');
    }
    ids.forEach((id,i)=>{
      const [x,y]=zoom[i], n=count(id);
      z+=circle([x,y],30,n?'#143d43':'#1c243c',n?'#49e1c4':'#697493');
      for(let j=0;j<n;j++)z+=circle([x+(j-(n-1)/2)*15,y],6,'#52e5c4');
      z+=label(x,y+(i===0?-39:52),'№ '+(id+1));
    });
    const outside=q.filter(x=>!ids.includes(x[1])).length;
    if(outside)z+=label(160,184,'Вне тройки · '+outside,'#a4afd3',12);
    $('packetZoom').innerHTML=z;
    $('packetAt').textContent='Угол № '+(e.corner+1)+' · тик № '+(lap+1);
    $('packetMove').textContent=k===6?'Тик':(k<6?'До тика · '+(6-k):'После тика · '+(k-6));
    $('packetEvent').textContent='№ '+(v+1)+' → № '+(w+1)+'  ·  '+(hit?'Встреча':'Одиночный выход')+
      (k>=6&&k<=8?'  ·  '+(k-5)+' из 3':'');
    $('packetGap').textContent='Между тиками — '+format(row.gap)+' ходов. Полный оборот — '+format(row.period)+
      (row.events.length===1?'. Сигнал остаётся в углу № '+(e.corner+1):'. Углы по порядку — '+row.events.map(x=>x.corner+1).join(' → '))+'.';
    $('packetPattern').textContent='Ко второму выходу угол слышит '+e.word+
      '. За оборот во всех углах совпадений с 100011 — '+row.matches+'. Тиков выбранного направления — '+row.events.length+'.';
    $('packetStep').disabled=k===17;
  }
  function select(){
    stop();index=0;lap=0;approach=null;
    $('packetOrigin').hidden=true;$('packetFrame').max=17;
    row=dataset.sizes.find(r=>r.size===+$('packetSize').value&&r.direction===+$('packetSign').value);
    points=Array.from({length:row.size},(_,v)=>point(v,row.size));
    baseMap=dataset.edges[row.size].map(([a,b])=>line(points[a],points[b],'#4c567c',1.4)).join('')+
      points.map(pt=>circle(pt,row.size===27?4:2.4,'#818db4')).join('');
    $('packetFrame').value=6;draw();
  }
  function spread(){
    $('packetSize').value='27';$('packetSign').value='1';select();
    const {start,delay}=dataset.census.separated.find(x=>x.corner===0);
    approach=[start];
    for(let i=0;i<delay+12;i++){
      const [[u,v],a,b]=approach[i], ports=dataset.ports[v];
      const direction=(a[1]===v||b[1]===v)?-1:1;
      const w=ports[(ports.indexOf(u)+direction+ports.length)%ports.length];
      approach.push([a,b,[v,w]]);
    }
    $('packetFrame').max=delay+11;$('packetFrame').value=0;
    $('packetOrigin').hidden=false;draw();
  }
  function load(data){
    dataset=data;
    $('packetLab').hidden=false;$('packetJump').disabled=false;
    $('packetJump').onclick=()=>$('packetLab').scrollIntoView({block:'center'});
    $('packetSize').onchange=$('packetSign').onchange=select;
    $('packetSpread').onclick=spread;
    $('packetFocus').onclick=()=>{stop();$('packetFrame').value=+$('packetFrame').max-11;draw()};
    $('packetFrame').oninput=()=>{stop();draw()};
    $('packetStep').onclick=()=>{stop();$('packetFrame').stepUp();draw()};
    $('packetNext').onclick=()=>{
      stop();
      if(approach&&+$('packetFrame').value<approach.length-13){$('packetFocus').click();return}
      approach=null;$('packetOrigin').hidden=true;$('packetFrame').max=17;
      lap++;index=lap%row.events.length;$('packetFrame').value=6;draw();
    };
    $('packetPlay').onclick=()=>{
      if(timer)return stop();
      const slider=$('packetFrame');
      if(slider.value===slider.max)slider.value=0;
      draw();$('packetPlay').innerHTML=icon('pause');
      $('packetPlay').setAttribute('aria-label','Пауза');
      function advance(){
        const remaining=+slider.max-17-(+slider.value);
        slider.stepUp(remaining>0?Math.min(50,remaining):1);draw();
        if(slider.value===slider.max)stop();
        else timer=setTimeout(advance,remaining>50?50:490);
      }
      timer=setTimeout(advance,approach?50:490);
    };
    select();
  }
  return {load,stop};
})();
