'use strict';
const causalLab=(()=>{
  let run, ready=false, busy=false, timer, selected=0, coords=[], rows, seed, phaseToken=0, descendants;
  const max=xs=>Math.max(...xs);
  const mean=xs=>(xs.reduce((a,b)=>a+b)/xs.length).toFixed(2);
  function paint(id,parent,labels,level){
    const canvas=$(id),dim=setup(canvas);
    if(!dim||!run)return;
    const {w,h,c}=dim,D=max(run.best.concat(run.cells.map(p=>p[1])));
    const scale=Math.min(w-32,(h-32)*2/Math.sqrt(3))/(2*D);
    const points=run.cells.map(([x,t])=>[w/2+(x-t)*scale,h/2+(t-D/2)*Math.sqrt(3)*scale]);
    coords[id]=points;
    const size=Math.max(1.4,Math.min(5,scale*.65));
    for(const lit of [false,true]){
      c.strokeStyle=lit?'#48e2c6':'#ac96ff';
      c.lineWidth=1;
      c.globalAlpha=run.topology==='control'?.24:.74;
      c.beginPath();
      for(let v=1;v<run.size;v++){
        if((labels[v]<=level)!==lit)continue;
        c.moveTo(...points[parent[v]]);c.lineTo(...points[v]);
      }
      c.stroke();c.globalAlpha=1;
      c.fillStyle=lit?'#56efd4':'#ac96ff';c.beginPath();
      points.forEach(([x,y],v)=>{
        if((labels[v]<=level)===lit){
          c.moveTo(x+size,y);c.arc(x,y,size,0,Math.PI*2);
        }
      });
      c.fill();
    }
    c.beginPath();c.moveTo(...points[selected]);
    for(let i=selected;i!==0;i=parent[i])c.lineTo(...points[parent[i]]);
    c.strokeStyle='#ffae62';c.lineWidth=2;c.stroke();
    for(const v of [0,selected]){
      c.beginPath();c.arc(...points[v],size+2,0,Math.PI*2);c.fillStyle=v?'#ffae62':'#fff';c.fill();
    }
  }
  function draw(){
    if(!run||$('timeless').hidden||$('geometry').hidden)return;
    const level=+$('causalDepth').value;
    $('depthValue').textContent=level+' / '+max(run.depth);
    $('pulseCount').textContent=run.depth.filter(d=>d<=level).length+' / '+run.size;
    $('pathCount').textContent=run.best.filter(d=>d<=level).length+' / '+run.size;
    $('routeInfo').textContent='Узел № '+(selected+1)+' · длины '+run.depth[selected]+' и '+run.best[selected];
    const rank=run.arrivals.indexOf(selected);
    $('arrivalInfo').textContent='Узел № '+(selected+1)+' в журнале активаций занимает место '+(rank+1)+
      '. Одно и то же дерево первых передач допускает для него места от '+(run.depth[selected]+1)+
      ' до '+(run.size-descendants[selected])+'.'+(run.topology==='live'?' На момент активации выполнено делений — '+run.splitsBeforeArrival[rank]+'.':'');
    paint('pulseGraph',run.parent,run.depth,level);
    paint('pathGraph',run.via,run.best,level);
  }
  function show(){
    const a=run.depth,b=run.best;
    descendants=new Int32Array(run.size);
    for(let i=run.size-1;i>0;i--){
      const v=run.arrivals[i];
      descendants[run.parent[v]]+=1+descendants[v];
    }
    $('causalDepth').max=max(a);$('causalDepth').value=Math.ceil(max(b)*.7);
    $('causalTitle').textContent=run.size+' частиц · '+({live:'в процессе роста',assembled:'готовая сеть',control:'связи перемешаны'})[run.topology];
    $('causalSource').textContent='Источник № 1';
    $('assemblyInfo').textContent=run.topology==='live'?
      'До первой передачи импульса выполнено делений — '+run.firstAfter+' из '+run.splits.length+'.':
      'Сеть собрана до запуска сигнала. В контроле используются фиксированные перестановки для каждого размера сети.';
    const rank=[['Самая длинная цепочка',max(a),max(b)],['Средняя глубина',mean(a),mean(b)],['Узлов с обходом',run.detours,0]];
    $('causalStats').innerHTML=rank.map(([name,v,w])=>`<tr><td>${name}</td><td>${v}</td><td>${w}</td></tr>`).join('');
    const independent=1-a.reduce((x,y)=>x+y,0)/(run.size*(run.size-1)/2);
    $('causalResult').textContent='В дереве первых передач '+(100*independent).toFixed(1)+'% пар узлов не лежат на одной цепочке предков. Их взаимный порядок по этому дереву не определён.';
    $('causalExplanation').textContent='Принято улучшений маршрутов — '+fmt(run.corrections)+'. Все итоговые длины совпали с независимым расчётом кратчайших путей.'+
      (run.topology==='control'?'':' Они также равны номерам строк 033-130 для тех же узлов.');
    longest();
  }
  function longest(){
    if(!run)return;
    selected=run.depth.reduce((i,x,j)=>x-run.best[j]>run.depth[i]-run.best[i]?j:i,0);
    if(!run.detours)selected=run.depth.indexOf(max(run.depth));
    draw();
  }
  function stop(){
    clearInterval(timer);timer=null;
    $('causalPlay').innerHTML=icon('play')+'Показать';
  }
  function play(){
    if(timer){stop();return}
    if(!run||busy)return;
    const slider=$('causalDepth');
    if(slider.value===slider.max)slider.value=0;
    $('causalPlay').innerHTML=icon('pause')+'Пауза';
    draw();
    timer=setInterval(()=>{
      slider.stepUp();draw();
      if(slider.value===slider.max)stop();
    },Math.max(20,Math.min(300,6000/+slider.max)));
  }
  async function generate(){
    if(busy)return;
    stop();busy=true;
    const data={size:+$('causalSize').value,seed:+$('causalSeed').value,order:$('causalOrder').value,topology:$('causalMode').value};
    for(const el of $('causalForm').elements)el.disabled=true;
    try{
      run=await request('causal',data);show();$('saveCausal').disabled=false;
    }catch(e){notify(e.message)}
    finally{busy=false;for(const el of $('causalForm').elements)el.disabled=false}
  }
  function renderPhases(){
    if(!rows)return;
    function accepts(mode,x){return mode==='all'||x%2===Number(mode==='odd')}
    const time=$('phaseTime').value,space=$('phaseSpace').value;
    let observed=0,different=0,first=null,html='';
    rows.forEach(([a,b],t)=>{
      if(!accepts(time,t))return;
      observed++;
      let diff=false,left='',right='';
      const width=Math.max(12,seed.length+2*t);
      for(let x=0;x<width;x++){
        if(!accepts(space,x))continue;
        const mismatch=a[x]!==b[x];
        if(mismatch){diff=true;if(first===null)first=t}
        if(observed<=8){
          left+=mismatch?'<mark>'+a[x]+'</mark>':a[x];
          right+=mismatch?'<mark>'+b[x]+'</mark>':b[x];
        }
      }
      if(diff)different++;
      if(observed<=8)html+=`<tr><td>${t}</td><td>${left}</td><td>${right}</td></tr>`;
    });
    $('phaseRows').innerHTML=html;
    const theorem=space==='even'?' Чётные позиции совпадают при любом общем двоичном старте для всех тактов.':
      seed==='111'?' Для старта 111 различия возникают ровно на нечётных тактах.':
      seed==='1'?' Для старта 1 различия возникают на положительных чётных тактах.':'';
    $('causalPhaseResult').textContent='Вход '+seed+'. Среди '+observed+' наблюдаемых строк до такта 256 различаются '+different+
      (different?' (впервые на такте '+first+').':'.')+theorem;
  }
  async function compare(){
    const token=++phaseToken,word=$('phaseSeed').value;
    try{
      const data=await request('causal-phases',{seed:word,ticks:256});
      if(token!==phaseToken)return;
      seed=word;rows=data;renderPhases();
    }catch(e){notify(e.message)}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('causalForm').onsubmit=e=>{e.preventDefault();generate()};
    $('anotherOrder').onclick=()=>{
      $('causalOrder').value='random';
      $('causalSeed').value=Math.floor(Math.random()*2147483648);
      $('causalForm').requestSubmit();
    };
    $('causalPlay').onclick=play;
    $('longChain').onclick=longest;
    $('causalDepth').oninput=()=>{stop();draw()};
    $('saveCausal').onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      a.download='causal-'+run.size+'-'+run.order+'-'+run.topology+'-'+run.seed+'.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    for(const id of ['pulseGraph','pathGraph']){
      new ResizeObserver(draw).observe($(id));
      $(id).onclick=e=>{
        if(!coords[id])return;
        let best=Infinity;
        coords[id].forEach(([x,y],i)=>{
          const d=(x-e.offsetX)**2+(y-e.offsetY)**2;
          if(d<best){selected=i;best=d}
        });draw();
      };
    }
    $('phaseForm').onsubmit=e=>{e.preventDefault();compare()};
    $('phaseTime').onchange=$('phaseSpace').onchange=renderPhases;
    generate();compare();
  }
  return {open,stop};
})();
