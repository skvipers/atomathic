'use strict';
const logicLab=(()=>{
  let data,loading=false,tab=0,timer,run;
  const operands=[3,2], inputs=[1,0];
  const routes=experimentMenu.keys('geometry/logic');
  let generation=0;
  const fmt=n=>n.toLocaleString('ru-RU');
  const write=(id,value)=>$(id).textContent=value;
  const frame=()=>+$('logicFrame').value;
  const controls=(id,labels,values,count,action)=>{
    $(id).innerHTML=labels.map((label,i)=>'<div class="logicLabel">'+label+'</div><div class="logicOptions">'+
      Array.from({length:count},(_,n)=>'<button data-index="'+i+'" data-num="'+n+'" aria-pressed="'+(values[i]===n)+'">'+n+'</button>').join('')+'</div>').join('');
    $(id).onclick=e=>{
      const b=e.target;
      if(b.dataset.num==null)return;
      values[+b.dataset.index]=+b.dataset.num;
      action();
      $(id).querySelector('[data-index="'+b.dataset.index+'"][data-num="'+b.dataset.num+'"]').focus({preventScroll:true});
    };
  };
  function stop(){
    clearInterval(timer);timer=null;
    $('logicPlay').innerHTML=icon('play');$('logicPlay').setAttribute('aria-label','Воспроизвести');
  }
  function seek(t){stop();$('logicFrame').value=t;draw()}
  function play(){
    if(timer)return stop();
    if(frame()===run.max)seek(0);
    $('logicPlay').innerHTML=icon('pause');$('logicPlay').setAttribute('aria-label','Пауза');
    timer=setInterval(()=>{
      const k=frame(),next=run.stops.find(([n])=>n>k)?.[0]??run.max;
      const step=['memory','trap'].includes(run.config?.mode)?run.stride:tab>=9?1:Math.ceil(run.max/160);
      $('logicFrame').value=Math.min(next,k+step);draw();
      if(frame()===run.max)stop();
    },tab===0?55:tab===5?125:tab===6?195:tab===9?500:tab>=10?320:tab>=7?105:280);
  }
  function point(v){
    let x=0,y=0;
    for(let s=1;v;s*=2,v=Math.floor(v/3)){
      const digit=v%3;
      x+=s*(digit===1?-1:digit===2?1:0);
      if(digit)y+=s*Math.sqrt(3);
    }
    return [x,y];
  }
  function add(){
    const width=+$('sumWidth').value,limit=1<<width;
    operands.forEach((v,i)=>operands[i]=Math.min(v,limit-1));
    controls('sumOperands',['Первое число','Второе число'],operands,limit,()=>setup(true));
    const {rows,nodes,receivers,roots}=data.circuits[width-1], counts=new Int32Array(nodes);
    const bits=Array.from({length:2*width},(_,i)=>(operands[i%2]>>(i>>1))&1);
    rows.forEach(([v])=>counts[v]++);
    // Each row contains an occupied vertex and its permitted exits.
    const moves=rows.map(([v,index,...exits])=>{
      const hit=--counts[v]>0,bit=index===null?0:bits[index];
      const w=exits[2*bit+Number(hit)];
      counts[w]++;return [v,w,hit];
    });
    const output=receivers.map(v=>Number(counts[v]>0));
    const stops=[[0,'Старт']],parts=[];
    let first=0;
    for(const [i,dest] of receivers.entries()){
      const end=rows.findIndex(row=>row[0]===roots[i])+1;
      const coords=new Map();
      for(let j=first;j<end;j++){
        const [v,w]=moves[j];coords.set(v,point(v));coords.set(w,point(w));
      }
      coords.set(dest,point(dest));
      const points=[...coords.values()], xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
      const cx=(Math.min(...xs)+Math.max(...xs))/2, top=Math.min(...ys);
      const scale=Math.min(260/(Math.max(...xs)-Math.min(...xs)),216/(Math.max(...ys)-top));
      for(const [id,[x,y]] of coords)coords.set(id,[150+(x-cx)*scale,23+(y-top)*scale]);
      parts.push({first,end,coords,dest});
      stops.push([end,'Вес '+(1<<i)]);first=end;
    }
    write('sumCost',fmt(nodes)+' узлов в сети. За обход каждый из '+fmt(rows.length)+' импульсов делает один ход.');
    write('logicTitle','Как сеть складывает числа');
    write('logicSubtitle','Как прочитать ответ');
    $('logicDetails').innerHTML='<p>У каждого разряда есть отдельный узел. Если к концу обхода туда пришёл импульс, читаем 1. Пустой узел даёт 0. Слева показан старший разряд.</p><p>Каждый рисунок увеличивает одну область общей сети. Видны выбранные пути. Бирюзовый цвет отмечает пройденные рёбра, оранжевый — последний ход. Каждый следующий участок вычисляет свой разряд из тех же входных битов. Участок старшего разряда заново строит нужный перенос.</p>';
    $('sumMaps').innerHTML=parts.map((_,i)=>'<div><canvas width="600" height="520"></canvas><b></b><small></small></div>').join('');
    return {max:rows.length,stops,parts,moves,output};
  }
  function drawSum(t){
    const {moves,parts,output}=run;
    parts.forEach(({first,end,coords,dest},i)=>{
      const box=$('sumMaps').children[parts.length-i-1];
      const ctx=box.querySelector('canvas').getContext('2d');
      ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,300,260);
      ctx.lineCap='round';ctx.lineWidth=parts.length===3?1.4:3;
      for(let j=first;j<end;j++){
        const [v,w]=moves[j];
        ctx.strokeStyle=j>=t?'#354262':j===t-1?'#ffb666':'#52e5c4';
        ctx.beginPath();ctx.moveTo(...coords.get(v));ctx.lineTo(...coords.get(w));ctx.stroke();
        if(j===t-1){ctx.fillStyle='#ffb666';ctx.beginPath();ctx.arc(...coords.get(w),4,0,Math.PI*2);ctx.fill()}
      }
      ctx.fillStyle=t>=end&&output[i]?'#52e5c4':'#1f2944';ctx.strokeStyle='#e1e8ff';ctx.lineWidth=2;
      ctx.beginPath();ctx.arc(...coords.get(dest),6,0,Math.PI*2);ctx.fill();ctx.stroke();
      box.querySelector('b').textContent=t<end?'·':output[i];
      box.querySelector('small').innerHTML='Вес '+(1<<i)+'<br>№ '+fmt(dest+1);
    });
    const answer=output.reduce((v,b,i)=>v+(b<<i),0);
    write('logicState',t===run.max?'Обход завершён':'Считаем разряды');
    write('logicLegend',operands.join(' + ')+' = '+(t===run.max?answer:'…'));
    write('logicFinding',t===run.max?'На выходе '+[...output].reverse().join('')+'₂. В десятичной записи это '+answer+'.':'Ходы идут от младшего разряда к старшему.');
    const m=moves[t-1];
    write('logicExplain',m?'Ход '+fmt(t)+' · '+fmt(m[0]+1)+' → '+fmt(m[1]+1)+(m[2]?'. В узле оставался другой импульс.':'. Узел опустел.'):'Нажмите воспроизведение или выберите момент готовности разряда.');
  }
  function chain(){
    const kind=$('chainKind').selectedIndex,one=kind===0,cut=one?$('chainCut').selectedIndex:0;
    controls('chainInputs',one?['Вход A']:['Вход X','Вход Y'],inputs,2,()=>setup(true));
    $('chainCutLabel').hidden=!one;
    $('chainCut').disabled=inputs[0]===0;
    if(!inputs[0])$('chainCut').selectedIndex=0;
    const c=data.cascade,bits=inputs.slice(0,one?1:2);
    const row=cut&&inputs[0]?(cut===6?c.direct:c.cuts[cut-1]):c.cases.find(x=>x.invert===(kind===2)&&x.bits.join()===bits.join());
    const n=row.start.length;
    write('logicTitle',one?'Может ли A запустить ещё пять часов?':'Два источника и один выход');
    write('chainHelp',one?'У A меняется только вход третьего импульса. Выберите 1, чтобы по очереди убрать влияние соседних групп.':'В режиме ИЛИ-НЕ меняется только вход E3. Вместо 5 → 6 берём 8 → 6.');
    write('logicSubtitle','Что показывают числа');
    $('logicDetails').innerHTML='<p>У каждой группы три импульса. Число под буквой — фаза, которую имела бы эта тройка при отделении прямо сейчас. На цикле из 9 912 ходов группа выдаёт угловые серии. Прочерк означает цикл без таких серий.</p><p>На границе первого обхода сравните входы 0 и 1. Затем перейдите к выходу. Пока связь сохраняется, фазы могут меняться. Для результата считаем три перехода F подряд по ребру 5 → 6 в конце второго обхода.</p>';
    return {row,max:2*n,n,labels:one?'ABCDEF':'XYBCDEF',stops:[[0,'Старт'],[n,'Один обход'],[2*n-3,'Перед выходом'],[2*n,'Выход']]};
  }
  function sync(){
    write('logicTitle','Совпадут ли три очереди?');
    write('logicSubtitle','Проверка точного совпадения');
    $('logicDetails').innerHTML='<p>После 32 обходов у каждой группы одни и те же три входа в том же порядке. Изолированная A приходит ровно в это состояние.</p><p class="mono">7 → 3 · 6 → 4 · 7 → 8</p><p>Если в этот момент разделить тройки, их дальнейшие траектории будут совпадать. Если оставить вместе, на следующем обходе фазы разойдутся.</p>';
    return {max:33,stops:[[0,'Старт'],[31,'31'],[32,'32'],[33,'33']]};
  }
  function drawGroups(t){
    let phases,labels;
    if(tab===1){
      const {row,n}=run;labels=[...run.labels];phases=row.phases[t];
      const m=row.events[t-1],i=(t-1)%n;
      write('logicLegend',t?labels[Math.floor(i/3)]+(1+i%3)+' · '+m.slice(0,3).map(v=>v+1).join(' → '):'Начальные входы');
      write('logicState','На часовом цикле · '+phases.filter(p=>p!==null).length+' из '+phases.length);
      write('logicFinding',t===run.max?(row.tick?'Выход 1. Все три импульса F прошли из 5 в 6.':'Выход 0. Только два импульса F прошли из 5 в 6.'):t===n?'Первый обход завершён. Сейчас можно сравнить фазы.':'Дойдите до конца второго обхода, чтобы прочитать выход.');
      write('logicExplain',t>n?'Во втором обходе все связи включены.':row.ignore?'Убрано влияние '+labels[row.ignore[0]]+' на '+labels[row.ignore[1]]+'. Остальные контакты сохранены.':'Все группы в общей очереди. Каждая делает три хода подряд.');
    }else{
      const r=data.cascade.sync.rows[t];phases=[...r.phase,r.alone];labels=['A','B','C','Эталон'];
      write('logicLegend',t===32?'A = B = C = эталон':'Фазы после обхода');
      write('logicState',t===32?'Точное совпадение':'Общая сеть');
      write('logicFinding',t===32?'Совпали все девять входов по тройкам и фаза исходных часов.':'Сравните последнюю колонку с каждой из первых трёх.');
      write('logicExplain','Эталон движется отдельно с тем же числом собственных ходов, что и A.');
    }
    $('logicGroups').innerHTML=labels.map((s,i)=>'<div class="'+(phases[i]!==null?'lit ':'')+(tab===1&&t&&Math.floor(((t-1)%run.n)/3)===i?'now':'')+'">'+s+'<b>'+(phases[i]??'—')+'</b></div>').join('');
  }
  function draw(){
    const t=frame();
    write('logicTime',(tab===9?'Операция ':tab===2||tab>=6?'Обход ':'Ход ')+fmt(t)+' / '+fmt(run.max));
    $('logicPrev').disabled=t===0;$('logicNext').disabled=t===run.max;
    $('logicStops').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.t===t));
    if(tab===18)learningLab.draw(run,t);
    else if(tab===17)lineageLab.draw(run,t);
    else if(tab===16)inheritanceLab.draw(run,t);
    else if(tab===15)researcherLab.draw(run,t);
    else if(tab===14)witnessLab.draw(run,t,seek);
    else if(tab===13)readerLab.draw(run,t);
    else if(tab===12)fibonacciLab.draw(run,t,seek);
    else if(tab===11)rippleLab.draw(run,t,seek);
    else if(tab===10)tapeLab.draw(run,t);
    else if(tab===9)fusedLab.draw(run,t);
    else if(tab===8)branchLab.draw(run,t,seek);
    else if(tab===7)rewriteLab.draw(run,t,seek);
    else if(tab===6)replayLab.draw(run,t);
    else if(tab===5)wakeLab.draw(run,t);
    else if(tab===4)readoutLab.draw(run,t);
    else if(tab===3)assemblyLab.draw(run,t);
    else if(tab===0)drawSum(t);else drawGroups(t);
  }
  async function setup(preserve=false){
    stop();
    const token=++generation;
    const old=frame();
    ['sumSettings','chainSettings','syncSettings','assemblySettings','readSettings','wakeSettings','replaySettings','rewriteSettings','branchSettings','fusedSettings','tapeSettings','rippleSettings','fibSettings','readerSettings','witSettings','expSettings','inheritSettings','lineSettings','learnSettings'].forEach((id,i)=>$(id).hidden=i!==tab);
    $('sumMaps').hidden=tab!==0;$('logicGroups').hidden=tab!==1&&tab!==2;
    $('readScene').hidden=tab!==4;
    $('wakeScene').hidden=tab!==5;
    $('replayScene').hidden=tab!==6;
    $('rewriteScene').hidden=tab!==7;
    $('branchScene').hidden=tab!==8;
    $('fusedScene').hidden=tab!==9;
    $('tapeScene').hidden=tab!==10;
    $('rippleScene').hidden=tab!==11;
    $('fibScene').hidden=tab!==12;
    $('readerScene').hidden=tab!==13;
    $('witScene').hidden=tab!==14;
    $('expScene').hidden=tab!==15;
    $('inheritScene').hidden=tab!==16;
    $('lineScene').hidden=tab!==17;
    $('learnScene').hidden=tab!==18;
    $('asmScene').hidden=tab!==3;
    const experiments=[add,chain,sync,()=>assemblyLab.setup(data.assembly,setup),
      ()=>readoutLab.setup(data,setup),()=>wakeLab.setup(data.wake,setup),()=>replayLab.setup(data.replay,setup),
      ()=>rewriteLab.setup(data.rewrite,setup),()=>branchLab.setup(data.branch,setup),
      ()=>fusedLab.setup(data.fused,setup)];
    const view=$('logicBody').querySelector('.view');
    view.hidden=$('logicSave').disabled=tab>=10;
    $('logicStatus').hidden=tab<10;
    if(tab>=10){
      write('logicStatus','Собираем ленту…');
      try{
        const result=await [tapeLab,rippleLab,fibonacciLab,readerLab,witnessLab,researcherLab,inheritanceLab,lineageLab,learningLab][tab-10].setup(setup,data.errorWindows);
        if(token!==generation)return;
        run=result;
        view.hidden=$('logicSave').disabled=false;
        $('logicStatus').hidden=true;
      }catch(e){if(token===generation)write('logicStatus',e.message);return}
    }else run=experiments[tab]();
    $('logicFrame').max=run.max;
    $('logicStops').innerHTML=run.stops.map(([t,label])=>'<button class="small" data-t="'+t+'">'+label+'</button>').join('');
    seek(preserve?old:tab===1?run.n:tab===2?32:run.focus??run.max);
  }
  async function open(){
    const path=location.hash.split('/');
    tab=Math.max(0,routes.indexOf(path[2]||''));
    if(path[2]==='tape'&&[...$('tapeMode').options].some(o=>o.value===path[3]))
      $('tapeMode').value=path[3];
    if(data){setup();return}
    if(loading)return;
    loading=true;
    try{
      data=await request('logic',{});
      $('logicBody').hidden=false;$('logicStatus').hidden=true;
      $('sumWidth').onchange=$('chainKind').onchange=()=>setup();
      $('chainCut').onchange=()=>setup(true);
      $('logicFrame').oninput=()=>seek(frame());
      $('logicPlay').onclick=play;
      $('logicPrev').onclick=()=>seek(frame()-1);$('logicNext').onclick=()=>seek(frame()+1);
      $('logicStops').onclick=e=>{if(e.target.dataset.t!=null)seek(+e.target.dataset.t)};
      $('logicSave').onclick=()=>{
        const a=document.createElement('a');
        const result=tab===0?{operands,moves:run.moves,output:run.output}:tab===1?run.row:tab>=3?run:data.cascade.sync;
        a.href=URL.createObjectURL(new Blob([JSON.stringify(result)],{type:'application/json'}));
        a.download=(routes[tab]||'sum')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
      };
      setup();
    }catch(e){data=null;$('logicStatus').hidden=false;write('logicStatus',e.message)}
    finally{loading=false}
  }
  return {open,stop};
})();
