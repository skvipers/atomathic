'use strict';
const relayLab=(()=>{
  let models,model,frames,mode,timer,points,edges,stops;
  const color=i=>i<3?'#5decce':'#ffb666';
  const name=i=>(i<3?'A':'B')+(1+i%3);
  const number=n=>n.toLocaleString('ru-RU');
  const write=(id,value)=>$(id).textContent=value;
  function simulate(){
    const cfg=model.cases[mode], state=model.start.slice();
    const reader=mode==='together'&&model.reader;
    let bits=reader?.history||'';
    $('relayReader').hidden=!reader;
    frames=[null];
    for(let t=1;t<=model.end;t++){
      const i=(t-1)%6,[u,v]=state[i], ports=model.ports[v];
      const positions=state.map(x=>x[1]);
      const own=positions.some((x,j)=>x===v&&j!==i&&(i<3)===(j<3));
      const other=positions.some((x,j)=>x===v&&(i<3)!==(j<3));
      const linked=t!==(cfg.skip||0)&&t<=(cfg.cut??Infinity);
      const hit=own||(linked&&other);
      const w=ports[(ports.indexOf(u)+(hit?-1:1)+ports.length)%ports.length];
      if(reader&&v===0)bits=(bits+Number(hit)).slice(-reader.pattern.length);
      frames.push({state:state.slice(),positions,u,v,w,i,hit,other,own,linked,bits});
      state[i]=[v,w];
    }
  }
  function point(v,n){
    const triangle=[[200,26],[28,324],[372,324]];
    let x=0,y=0,k=1;
    for(let r=1;r<n;r*=3){
      const [a,b]=triangle[v%3];
      x+=k*a;y+=k*b;k*=2;v=Math.floor(v/3);
    }
    return [x/(k-1),y/(k-1)];
  }
  function line(a,b,stroke,width,attrs=''){
    return '<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'" stroke="'+stroke+'" stroke-width="'+width+'" '+attrs+'/>';
  }
  function paint({state,positions,u,v,w,i}){
    const ink=color(i);
    const [x,y]=points[v],[a,b]=points[w],scale=20/Math.hypot(a-x,b-y);
    const dx=(a-x)*scale,dy=(b-y)*scale;
    let svg='<defs><marker id="relayArrow" markerWidth="3" markerHeight="3" refX="2.7" refY="1.5" orient="auto"><path d="M0 0 L3 1.5 L0 3Z" fill="'+ink+'"/></marker></defs>'+edges;
    if(u!==w)svg+=line(points[u],points[v],ink,2,'stroke-dasharray="3 4" opacity=".7"');
    points.forEach(([cx,cy],id)=>{
      const members=[0,1,2,3,4,5].filter(j=>positions[j]===id);
      const radius=members.length?17:11;
      svg+='<circle cx="'+cx+'" cy="'+cy+'" r="'+radius+'" fill="#1c253e" stroke="'+(id===v?ink:'#647099')+'" stroke-width="'+(id===v?2.5:1)+'"/>';
      svg+='<text x="'+cx+'" y="'+(cy+4)+'" text-anchor="middle" fill="#e1e6ff" font-size="12">'+(id+1)+'</text>';
      members.forEach((j,k)=>{
        const angle=2*Math.PI*k/members.length-Math.PI/2;
        svg+='<circle cx="'+(cx+16*Math.cos(angle))+'" cy="'+(cy+16*Math.sin(angle))+'" r="5" stroke="#151b30" stroke-width="1.5" fill="'+color(j)+'"/>';
      });
    });
    $('relayMap').innerHTML=svg+line([x+dx,y+dy],[a-dx,b-dy],ink,3.8,'marker-end="url(#relayArrow)"');
    $('relayQueue').innerHTML=state.map(([from,to],j)=>'<div class="'+(j===i?'current':'')+'" style="--pulse:'+color(j)+'">'+name(j)+'<b>'+(from+1)+'→'+(to+1)+'</b></div>').join('');
  }
  function draw(){
    const t=+$('relayFrame').value, f=frames[t], {i,u,v,w,hit,own,other,linked}=f;
    const train=model.cases[mode].ticks.find(([start])=>t>=start&&t<start+3);
    paint(f);
    write('relayTime','Ход '+number(t)+' / '+number(model.end));
    write('relayState',train?(train[1]==='AB'?'Смешанная серия':'Тик '+train[1])+' · '+(t-train[0]+1)+' из 3':
      (other&&!own&&linked?'Контакт A и B':linked?'Общая сеть':'Связь отключена'));
    write('relayAction',name(i)+' · '+(u+1)+' → '+(v+1)+' → '+(w+1));
    write('relayLink',other&&!own?(linked?(model.ports[v].length===2?'В углу оба поворота совпадают.':'Другой цвет меняет поворот.'):'Импульс другого цвета не влияет на поворот.'):
      hit?'Встреча со своим импульсом.':'Одиночный выход.');
    $('relayPrev').disabled=t===1;$('relayNext').disabled=t===model.end;
    if(!$('relayReader').hidden){
      const match=f.bits===model.reader.pattern;
      $('relayBits').innerHTML=[...f.bits].map(bit=>'<span class="bit'+bit+'">'+bit+'</span>').join('');
      write('relayMatch',match?(v===0?'Узел распознал серию':'Последний выход дал отметку'):'Нет совпадения с '+model.reader.pattern);
    }
    $('relayLab').querySelectorAll('[data-move]').forEach(button=>button.setAttribute('aria-pressed',+button.dataset.move===t));
  }
  function stop(){
    if(!timer)return;
    clearTimeout(timer);timer=null;
    $('relayPlay').innerHTML=icon('play');$('relayPlay').setAttribute('aria-label','Воспроизвести');
  }
  function seek(t){stop();$('relayFrame').value=t;draw()}
  function play(){
    if(timer)return stop();
    if(+$('relayFrame').value===model.end)seek(1);
    $('relayPlay').innerHTML=icon('pause');$('relayPlay').setAttribute('aria-label','Пауза');
    function advance(){
      const slider=$('relayFrame'), t=+slider.value;
      const next=stops.find(k=>k>t)||model.end;
      const fast=model.size===9&&t>82&&next-t>5;
      slider.stepUp(fast?Math.min(next-t-5,160):1);draw();
      if(+slider.value===model.end)stop();
      else timer=setTimeout(advance,fast?40:260);
    }
    timer=setTimeout(advance,300);
  }
  function choose(reset){
    stop();
    model=models.find(x=>x.size===+$('relaySize').value);
    const small=model.size===9, skip=model.cases.skip.skip;
    mode=$('relayMode').value;
    $('relayMode').options[2].textContent='Пропустить встречу на ходу '+skip;
    $('relayMode').options[3].textContent='Разделить после хода '+model.cut;
    $('relayFrame').max=model.end;
    if(reset)$('relayFrame').value=small?1:4;
    points=model.ports.map((_,i)=>point(i,model.size));
    edges=model.ports.map((row,i)=>row.filter(j=>j>i).map(j=>line(points[i],points[j],'#48547b',2)).join('')).join('');
    const jumps=small?[1,9,78,mode==='skip'?7540:mode==='split'?16036:8407,15234,20482]:[1,4,10,14,24,30,64];
    stops=[...new Set([...jumps,...model.cases[mode].ticks.map(x=>x[0])])].sort((a,b)=>a-b);
    $('relaySteps').innerHTML=jumps.map(t=>'<button class="small" data-move="'+t+'">'+(t===1?'Старт':'Ход '+number(t))+'</button>').join('');
    const info=small?{
      together:'На ходу 20 482 собственные импульсы B повторяют стартовую серию A. Ещё через 20 481 ход роли снова поменяются.',
      apart:'В отдельной сети B возвращается в исходное состояние за 27 своих ходов. Собственных тройных серий у B нет.',
      skip:'Без встречи на ходу 78 прежний обмен ролями к ходу 20 482 исчезает. У B возникает другая серия на ходу 7 540.',
      split:'После 78-го хода B продолжает без A. Первый тик в отдельной очереди приходится на 1 370-й собственный ход. Период очереди B равен 9 912.'
    }:{
      together:'На ходах 64–66 все три импульса B переходят из узла 14 в узел 15. До этого A и B изменили повороты друг друга на пяти ходах.',
      apart:'В изоляции B проходит полный цикл из 146 262 собственных ходов без единой тройной серии из угла.',
      skip:'На ходу 4 импульс B1 игнорирует A и идёт из узла 3 в узел 1 вместо узла 2. Серии на ходах 64–66 больше нет.',
      split:'С хода 31 цвета не влияют друг на друга. Серия B на ходах 64–66 сохраняется. В отдельной очереди B она повторяется через 74 152 собственных хода.'
    };
    write('relayResult',info[mode]);
    write('relayNote',small?'Перейдите на ход 20 482. Сравните с первым ходом. Смотрите на цвета в каждом узле и на входы импульсов.':
      'Сравните ход 4 с пропуском встречи и без него, затем перейдите к ходу 64. Режим можно менять без перемотки.');
    simulate();draw();
  }
  function load(data){
    models=data;
    $('relayLab').hidden=false;$('relayJump').disabled=false;
    $('relayJump').onclick=()=>$('relayLab').scrollIntoView({block:'center'});
    $('relaySize').onchange=()=>choose(true);
    $('relayMode').onchange=()=>choose(false);
    $('relayFrame').oninput=()=>{stop();draw()};
    $('relayPrev').onclick=()=>seek(+$('relayFrame').value-1);
    $('relayNext').onclick=()=>seek(+$('relayFrame').value+1);
    $('relayPlay').onclick=play;
    $('relaySteps').onclick=$('relayReader').onclick=e=>{if(e.target.dataset.move)seek(+e.target.dataset.move)};
    choose(true);
  }
  return {load,stop};
})();
