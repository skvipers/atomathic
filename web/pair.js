'use strict';
const pairLab=(()=>{
  let run,twin,world,selected=5,points=[],where=[],pairBusy=false,commonBusy=false,marks=[];
  const mint='#51e4c6',amber='#ffb667',lilac='#b399ff',white='#f5f7ff';
  const num=x=>x==null?'—':x.toLocaleString('ru-RU',{maximumFractionDigits:3});
  const bits=n=>n.toString(2).padStart(2,'0');
  function layout(canvas,data,raw=false){
    const dims=setup(canvas);
    if(!dims)return;
    const {w,h,c}=dims,D=data.height-1;
    const left=raw?Math.min(-D,...data.raw.map(([k,t])=>2*k-t)):-D;
    const right=raw?Math.max(D,...data.raw.map(([k,t])=>2*k-t)):D;
    const scale=Math.min((w-52)/(right-left),(h-48)/(D*Math.sqrt(3)));
    const xy=([x,t])=>[w/2+(x-t-(left+right)/2)*scale,h/2+(t-D/2)*Math.sqrt(3)*scale];
    const pos=data.cells.map(xy);
    c.lineJoin=c.lineCap='round';
    function line(ids,color,width){
      c.strokeStyle=color;c.lineWidth=width;c.beginPath();c.moveTo(...pos[ids[0]]);
      for(let i=1;i<ids.length;i++)c.lineTo(...pos[ids[i]]);
      c.stroke();
    }
    function dot(point,color,r=Math.min(4,scale*.6)){
      c.beginPath();c.arc(...point,r,0,Math.PI*2);c.fillStyle=color;c.fill();
    }
    function text(point,label,color){
      c.fillStyle=color;c.textAlign='center';c.textBaseline='middle';c.font='bold 12px Consolas, monospace';c.fillText(label,...point);
    }
    return {xy,pos,line,dot,text,scale};
  }
  function nearest(e,positions){
    let best=19,result=-1;
    positions.forEach(([x,y],i)=>{
      const d=Math.hypot(x-e.offsetX,y-e.offsetY);
      if(d<best){best=d;result=i}
    });
    return result;
  }
  function drawPair(){
    if(!run||$('pairLab').hidden||$('geometry').hidden)return;
    const view=layout($('pairMap'),run);
    if(!view)return;
    const {pos,line,dot,text}=view;
    points=pos;
    for(const edge of run.edges)line(edge,'#464d6a',1.4);
    pos.forEach(p=>dot(p,'#747f9f'));
    line(run.path,white,2.4);
    run.clocks.forEach(({loop,node},i)=>{
      const color=i?amber:mint;
      line(loop,color,3);
      dot(pos[node],color,10);text(pos[node],i?'B':'A','#101425');
    });
  }
  function row(){
    const k=+$('pairFrame').value;
    const [s,b,e]=run.messages[k];
    $('pairRound').textContent=(k+1)+' / '+run.messages.length+' · '+(k<run.rounds?'обучение':'проверка');
    $('pairFlow').textContent='A\u00a0'+s+' → B\u00a0'+b+' → A\u00a0'+e;
    $('pairLocal').textContent='В момент ответа B часы A показывали '+run.audit[k]+
      (twin?' в первом опыте и '+twin.audit[k]+' во втором.':'.')+
      (run.tracked[k]==null?'':' По последней сверке B оценил это показание как '+num(run.tracked[k])+'.');
    $('pairMarker').style.left=((k+.5)/run.messages.length*100)+'%';
  }
  function plot(){
    if(!run)return;
    const dims=setup($('pairPlot'));
    if(!dims)return;
    const {w,h,c}=dims;
    const series=[run.messages.map((m,i)=>m[1]-run.audit[i]),run.tracked.map((m,i)=>m==null?null:m-run.audit[i])];
    const cap=Math.max(1,...series.flat().map(Math.abs));
    c.fillStyle='#eeeafc';c.fillRect(0,0,w/2,h);
    c.strokeStyle='#bac1d1';c.beginPath();c.moveTo(0,h/2);c.lineTo(w,h/2);c.stroke();
    series.forEach((ys,j)=>{
      c.strokeStyle=j?'#078375':'#7850db';c.lineWidth=2;c.beginPath();
      ys.forEach((y,i)=>{if(y!==null)c.lineTo((i+.5)*w/ys.length,h/2-y*(h/2-5)/cap)});
      c.stroke();
    });
    $('pairScale').textContent='±'+num(cap)+' уд.';
  }
  function show(){
    const {clocks,model}=run;
    $('pairTitle').textContent='A № '+(clocks[0].node+1)+'    ·    B № '+(clocks[1].node+1);
    $('pairDistance').textContent='Путь в связях — '+(run.path.length-1);
    $('pairLoops').textContent=clocks.map((p,i)=>(i?'B':'A')+' · '+(p.loop.length-1)).join('     /     ');
    $('pairDetails').textContent=clocks.map((p,i)=>(i?'B':'A')+' получил по каналам '+p.counts.join(', ')+
      ' возвратов. Длины контуров по порядку — '+p.lengths.join(', ')+'.').join(' ');
    $('pairRate').textContent=num(model?.rate);
    $('pairExpected').textContent=num(run.target);
    $('pairMean').textContent=num(run.refreshed);
    $('pairReport').textContent=model?'На проверке средняя абсолютная ошибка в ударах A без поправки — '+num(run.raw)+
      ', после разовой сверки — '+num(run.adjusted)+', с обновлением после каждого ответа — '+num(run.refreshed)+'.':
      'Часы B не продвинулись за время обучения. Увеличьте число обменов.';
    $('twinNote').hidden=!twin;
    $('pairFrame').max=run.messages.length-1;$('pairFrame').value=run.rounds;
    $('pairSave').disabled=false;
    drawPair();plot();row();
  }
  function limits(){
    const n=+$('pairSize').value;
    for(const id of ['nodeA','nodeB'])$(id).max=n;
    if(+$('nodeA').value>n)$('nodeA').value=1;
    if(+$('nodeB').value>n)$('nodeB').value=n;
  }
  async function generate(preset){
    if(pairBusy)return;
    if(preset){
      const params=preset==='twins'?[81,1,81,16,42,'out']:[27,1,6,4,8,'fair'];
      ['pairSize','nodeA','nodeB','pairThreshold','pairSeed','pairMode'].forEach((id,i)=>$(id).value=params[i]);
      $('pairRounds').value=32;$('pairOffset').value=0;limits();
    }
    pairBusy=true;
    const data={size:+$('pairSize').value,a:+$('nodeA').value-1,b:+$('nodeB').value-1,
      seed:+$('pairSeed').value,mode:$('pairMode').value,rounds:+$('pairRounds').value,
      threshold:+$('pairThreshold').value,offset:+$('pairOffset').value};
    for(const el of $('pairForm').elements)el.disabled=true;
    try{
      const answer=await request(preset==='twins'?'twins':'pair',preset==='twins'?{}:data);
      run=answer.first||answer;twin=answer.second;show();
    }catch(e){notify(e.message)}
    finally{pairBusy=false;for(const el of $('pairForm').elements)el.disabled=false}
  }
  function drawWorld(){
    if(!world||$('sharedLab').hidden||$('geometry').hidden)return;
    const layer=$('sharedLayer').value,raw=layer==='raw';
    const view=layout($('sharedMap'),world,raw);
    if(!view)return;
    const {pos,xy,line,dot,scale,text}=view;
    where=pos;
    marks=[];
    $('sharedProof').hidden=layer!=='delta';
    $('sharedDelta').textContent=layer==='delta'?'Показать все связи':'Найти связи по различиям двух миров';
    if(raw){
      for(const [k,t,key] of world.raw){
        const p=xy([2*k,t]),color=world.rule.view[key]==='1'?mint:amber;
        if(scale>10)text(p,bits(key),color);else dot(p,color);
      }
    }else{
      for(const edge of world.edges){
        const horizontal=world.cells[edge[0]][1]===world.cells[edge[1]][1];
        if(layer==='all'||(layer==='tree'||layer==='delta')&&!horizontal)line(edge,horizontal?amber:lilac,2);
      }
      pos.forEach((p,i)=>{
        if(layer==='pascal'&&scale>16)text(p,String(binomial(world.cells[i])),mint);
        else dot(p,mint);
      });
      if(layer==='delta'){
        const index=new Map(world.cells.map(([x,t],i)=>[x+','+t,i]));
        let current;
        for(const [x,t] of world.marks){
          const a=index.get((x-1)+','+(t-1)),b=index.get((x+1)+','+(t-1));
          const mid=xy([x,t-1]);
          marks.push({mid,a,b});
          const hit=a===selected||b===selected;
          if(hit)current=[x,t];
          line([a,b],hit?white:amber,hit?4:1.6);
          dot(mid,hit?white:amber,Math.min(4,scale*.46));
        }
        $('sharedProof').textContent='Отдельная проверка с входом 1. Различий за '+world.height+' тактов — '+world.marks.length+
          '. Каждая оранжевая метка перенесена на строку назад. '+(current?
            'Для выбранного узла различие видно в клетке '+current[0]+' на такте '+current[1]+'.':
            'Здесь горизонтальной связи нет. Выберите конец оранжевого отрезка.');
      }
    }
    const p=pos[selected];
    if(p){
      const [x,t]=world.cells[selected],level=Math.log2(world.height);
      const key=world.raw.find(([k,j])=>j===t&&2*k===x)[2];
      $('sharedAddress').textContent='Узел № '+(selected+1)+' · адрес '+selected.toString(3).padStart(level,'0');
      $('sharedCell').textContent='Строка '+t+', столбец '+x/2+'. Число Паскаля — '+binomial([x,t])+
        '. В этом месте автомат даёт пару '+bits(key)+', наблюдатель видит 1.';
      const ctx=$('sharedMap').getContext('2d');
      ctx.strokeStyle=white;ctx.lineWidth=1.6;ctx.beginPath();ctx.arc(...p,layer==='pascal'||raw?12:8,0,2*Math.PI);ctx.stroke();
    }
    $('sharedLegend').textContent=({delta:'Оранжевые метки · различия на следующем такте',raw:'Зелёные пары видны · оранжевые скрыты · 00 пропущены',pascal:'Нечётные числа · при мелком масштабе показаны точками',
      tree:'Между строками · '+world.diagonal,all:'Между строками · '+world.diagonal+'    /    В строках · '+world.horizontal})[layer];
  }
  function binomial([x,t]){
    let n=1n;
    for(let i=1;i<=x/2;i++)n=n*BigInt(t+1-i)/BigInt(i);
    return n;
  }
  async function loadWorld(){
    if(commonBusy)return;
    commonBusy=true;
    $('sharedCode').disabled=$('sharedSize').disabled=true;
    try{
      world=await request('common',{size:+$('sharedSize').value,code:$('sharedCode').value});
      const {rule}=world;
      $('sharedCode').replaceChildren(...world.codes.map(code=>new Option(code,code,false,code===rule.code)));
      const active=[1,2,3].filter(i=>rule.view[i]==='1').map(bits);
      $('sharedRead').textContent='Единицу дают пары '+active.join(', ')+'. Старт — '+active[0]+'. XOR с '+
        (rule.side==='left'?'левым соседом.':'правым соседом. Рисунок отражён по горизонтали для сравнения.');
      $('sharedCheck').textContent='Проверка совпадений прошла. Узлов — '+world.size+', связей — '+world.edges.length+'.';
      $('sharedNode').max=world.size;
      selected=Math.min(selected,world.size-1);$('sharedNode').value=selected+1;
      drawWorld();
    }catch(e){notify(e.message)}
    finally{commonBusy=false;$('sharedCode').disabled=$('sharedSize').disabled=false}
  }
  function init(){
    $('pairForm').onsubmit=e=>{e.preventDefault();generate()};
    $('pairSize').onchange=limits;
    $('pairFrame').oninput=row;
    $('pairTwins').onclick=()=>generate('twins');
    $('pairNatural').onclick=()=>generate('natural');
    $('pairMap').onclick=e=>{
      if(!run||pairBusy)return;
      const i=nearest(e,points);
      if(i<0)return;
      const id=$('pairPick').value;
      $('pairSize').value=run.size;limits();
      $(id).value=i+1;$('pairForm').requestSubmit();
    };
    $('pairSave').onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(twin?{first:run,second:twin}:run)],{type:'application/json'}));
      a.download='clocks-'+(twin?'twins':run.mode+'-'+run.seed)+'.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    $('sharedSize').onchange=$('sharedCode').onchange=loadWorld;
    $('toPair').onclick=e=>{
      if(!world||pairBusy){e.preventDefault();return}
      $('pairSize').value=world.size;
      $('nodeA').value=selected+1;$('nodeB').value=selected===world.size-1?1:world.size;
      limits();run=null;twin=null;
    };
    $('sharedLayer').onchange=drawWorld;
    $('sharedDelta').onclick=()=>{
      $('sharedLayer').value=$('sharedLayer').value==='delta'?'all':'delta';drawWorld();
    };
    $('sharedNode').oninput=e=>{if(world&&e.target.checkValidity()){selected=+e.target.value-1;drawWorld()}};
    $('sharedMap').onclick=e=>{
      let i=nearest(e,where);
      const m=marks[nearest(e,marks.map(m=>m.mid))];
      if(m&&Math.hypot(m.mid[0]-e.offsetX,m.mid[1]-e.offsetY)<5)i=m.a;
      if(i>=0){selected=i;$('sharedNode').value=i+1;drawWorld()}
    };
    new ResizeObserver(drawPair).observe($('pairMap'));
    new ResizeObserver(plot).observe($('pairPlot'));
    new ResizeObserver(drawWorld).observe($('sharedMap'));
  }
  let ready=false;
  function open(tab){
    if(!ready){init();ready=true}
    if(tab===5){if(run)show();else generate()}
    else if(world)drawWorld();else loadWorld();
  }
  return {open};
})();
