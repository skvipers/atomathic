'use strict';
const tapeLab=(()=>{
  let bits=[1,0,0,0,0,0,0],cache;
  const arrows=['→','←'];
  const write=(id,value)=>$(id).textContent=value;
  const options=(n,min)=>Array.from({length:n},(_,i)=>'<option>'+ (i+min)+'</option>').join('');
  const key=edge=>edge.join('/');
  let routeBits=[1,0,0],ringStart=[1,0,0,0],inputs=Array(32).fill(0),resumeAt=0;
  const mask=new Set([44,45]);
  // Width two. Both neighbours coincide, and the parent reads the old child direction.
  function treeState(levels){
    return Array.from({length:2**levels-1},()=>({pos:0,d:0,b:[0,0]}));
  }
  function walk(nodes,signal=0){
    if(signal){
      let i=0;
      while(2*i+1<nodes.length)i=2*i+1+nodes[i].pos;
      nodes[i].d^=1;
    }
    for(let i=0;i<nodes.length;){
      const a=nodes[i],p=a.pos,j=2*i+1+p;
      a.d^=a.b[p]^(nodes[j]?.d??0);
      a.pos^=1;a.b[p]^=1;
      i=j;
    }
  }
  function arrivals(path){
    const level=path.length+1,cycle=2**level;
    const number=path.reduceRight((n,b)=>2*n+b,1);
    const left=treeState(level),right=treeState(level),rows=[];
    right[path.reduce((i,b)=>2*i+1+b,0)].d=1;
    for(let t=0;t<2*cycle;t++){
      rows.push([left[0].d,right[0].d]);
      walk(left);walk(right);
    }
    return {config:{mode:'arrival',path:path.slice()},number,cycle,rows,max:rows.length-1,focus:number-1,
      stops:[[0,'Старт'],[number-1,'Первое отличие'],[number,'Второе'],[number-1+cycle,'Повтор']]};
  }
  function decodeRun(changes){
    const left=treeState(6),right=treeState(6),sums=[0],rows=[];
    for(const n of changes){
      let i=0;
      for(let v=n;v>1;v>>=1)i=2*i+1+(v&1);
      right[i].d^=1;
    }
    for(let n=1;n<=63;n++){
      const delta=left[0].d^right[0].d;
      sums.push(sums[n-1]^delta);
      const prior=n-2**Math.floor(Math.log2(n));
      rows.push({delta,prior,bit:sums[n]^sums[prior]});
      walk(left);walk(right);
    }
    return {config:{mode:'decode',changes:[...changes]},rows,sums,max:62,focus:44,
      stops:[[0,'Корень'],[12,'№ 13'],[43,'№ 44'],[44,'№ 45'],[62,'№ 63']]};
  }
  function drawDecode(run,t){
    const {rows,sums,config}=run, n=t+1, {prior,bit,delta}=rows[t];
    const path=[...n.toString(2).slice(1)].reverse().join('')||'корень';
    const tiles=sums.map((z,i)=>'<div class="'+(i===n?'now ':i===prior?'decodeEarlier ':'')+
      (i&&rows[i-1].delta?'lit':'')+'"><small>'+i+'</small>'+z+'</div>').join('');
    $('tapeScene').innerHTML='<small>Номер показания и накопленный XOR · бирюзовый фон при Δ = 1</small>'+
      '<div class="arrivalGrid">'+tiles+'</div><p class="decodeFormula">Z('+n+') ⊕ Z('+prior+') = '+
      sums[n]+' ⊕ '+sums[prior]+' = '+bit+'</p>';
    Array.from($('decodeMask').children).forEach((el,i)=>el.setAttribute('aria-current',i===t));
    const count=rows.filter((row,i)=>row.bit===Number(config.changes.includes(i+1))).length;
    write('logicTitle','Восстановление по истории корня');
    write('logicTime','Показание № '+n);
    write('logicState','Изменено · '+config.changes.length+' из 63');
    write('logicLegend','Путь '+path+' · '+(bit?'стрелка изменена':'стрелка не изменена'));
    write('logicFinding','Разность сейчас · '+delta+'. Восстановленный бит · '+bit+'. Верно определено '+count+' из 63.');
    write('logicExplain','Обе ленты запущены с пустыми ячейками. Для вычисления бита достаточно первых '+n+' показаний. Сумма Z(0) всегда равна нулю.');
    write('logicSubtitle','Как прочитать одну стрелку');
    write('logicDetails','Убираем старшую единицу из '+n.toString(2)+'₂ и получаем '+prior+
      '. Берём XOR двух выделенных сумм. Это чётность отличий на показаниях от '+(prior+1)+' до '+n+' включительно.');
  }
  function damageMasks(j){
    // R756 for a unit error. Keep leaf parity separate from recovered directions.
    const n=64,before=Array(2*n).fill(0);
    for(let t=1;t<2*n;t++){
      const m=2**Math.floor(Math.log2(t));
      before[t]=Number(t>=j)^Number(t-m>=j);
    }
    const after=before.slice(),parity=before.slice();
    for(let m=n/2;m>=2;m/=2)for(let r=0;r<m;r++){
      parity[m+r]=parity[2*m+r]^parity[3*m+r];
      after[m+r]^=parity[m+r];
    }
    return {j,before,after};
  }
  function drawDamage(run,t){
    const {j,before,after}=run.rows[t],spatial=run.config.spatial;
    const count=a=>a.reduce((x,y)=>x+y,0);
    function map(bits,title){
      let html='<div class="damageMap"><strong>'+title+' · '+count(bits)+' из 127</strong>';
      for(let m=1;m<=64;m*=2){
        let cells='';
        for(let i=0;i<m;i++){
          const binary=m===1?'':i.toString(2).padStart(Math.log2(m),'0');
          const reversed=[...binary].reverse().join('');
          const number=m+(spatial?parseInt(reversed||'0',2):i);
          const path=(spatial?binary:reversed)||'корень';
          cells+='<i class="'+(bits[number]?'lit':'')+'" title="№ '+number+' · '+path+
            (bits[number]?' · ошибка':' · верно')+'"></i>';
        }
        html+='<div>'+(m===64?'Листья':'M = '+m)+'<span>'+cells+'</span>'+count(bits.slice(m,2*m))+'</div>';
      }
      return html+'</div>';
    }
    $('tapeScene').innerHTML=map(before,'До R757')+map(after,'После R757');
    write('logicTitle','Ошибка наблюдателя');
    write('logicTime','Сбой № '+j);
    write('logicState','Ошибок · '+count(before)+' → '+count(after));
    write('logicLegend','После поправки · стрелок '+count(after.slice(1,64))+' · листьев '+count(after.slice(64)));
    const binary=j.toString(2).padStart(7,'0');
    const peak=count(after)===84;
    write('logicFinding','Номер сбоя в двоичной записи · '+binary.slice(0,2)+' '+binary.slice(2,4)+' '+binary.slice(4)+
      (peak?' · максимум. Путь к первому повреждённому листу · '+[...binary.slice(1)].reverse().join('')+'.':'.')+
      ' Для максимума нужны начало 10, затем 01 или 10 и окончание от 010 до 110.');
    write('logicExplain','Шесть уровней стрелок и 64 листа. Все указатели начинают слева. Одно показание корня записано наоборот. Сама лента продолжает работать без сбоев.');
    write('logicSubtitle',spatial?'Слева направо по дереву':'В порядке первого проявления');
    write('logicDetails','R757 снимает с каждой стрелки, кроме корня, чётность листьев под ней. Если ошибочных листьев под стрелкой нечётное число, её оценка меняется. Наведите на ячейку, чтобы увидеть номер и путь.');
  }
  function thresholdRun(){
    const weights=Array.from({length:128},(_,j)=>damageMasks(j).after.reduce((a,b)=>a+b,0));
    const rows=Array.from({length:85},(_,i)=>{
      const t=i+1,cuts=new Set(),ranges=[];
      let start=0;
      for(let j=1;j<=128;j++){
        if((weights[j-1]>=t)===(weights[j%128]>=t))continue;
        cuts.add((j-1)%64+1);
        if(start){ranges.push([start,j-1]);start=0}
        else start=j;
      }
      return {t,ranges,leaves:[...cuts].sort((a,b)=>a-b),adaptive:Math.ceil(Math.log2(cuts.size+1))};
    });
    return {config:{mode:'threshold'},weights,rows,max:84,focus:64,
      stops:[[38,'30%'],[50,'40%'],[62,'63 бита'],[63,'50%'],[64,'65 битов'],[76,'60%'],[83,'Максимум']]};
  }
  function drawThreshold(run,t){
    const {weights}=run,{t:limit,ranges,leaves,adaptive}=run.rows[t];
    const intervals=ranges.map(([a,b])=>a===b?a:a+'–'+b).join(', ')||'нет';
    const bars=weights.map((w,j)=>'<rect x="'+(j*5)+'" y="'+(180-2*w)+'" width="4" height="'+(2*w)+
      '" fill="'+(w>=limit?'#61ecd1':'#465578')+'"><title>№ '+j+' · '+w+' битов</title></rect>').join('');
    const cells=Array.from({length:64},(_,i)=>'<span class="'+(leaves.includes(i+1)?'cut':'')+'">'+(i+1)+'</span>').join('');
    $('tapeScene').innerHTML='<div class="batchSummary">Номера сбоев, достигших порога · '+intervals+'</div>'+
      '<svg class="thresholdPlot" viewBox="0 0 640 205" role="img" aria-label="Ущерб по номеру сбоя. Порог '+limit+'">'+bars+
      '<path stroke="#ffb36b" stroke-width="2" d="M0 '+(180-2*limit)+'h640"/>'+
      '<g fill="currentColor" font-size="16"><text x="5" y="201">1</text><text x="313" y="201">64</text><text x="607" y="201">127</text></g></svg>'+
      '<small>Листья для проверки одним пакетом</small><div class="thresholdLeaves">'+cells+'</div>';
    write('logicTitle','Распознать порог ущерба');
    write('logicTime','Порог ≥ '+limit+' из 127');
    write('logicState','Доля · '+(100*limit/127).toFixed(2).replace('.',',')+'%');
    write('logicLegend','Сверок за один раунд · '+leaves.length+'   /   С обратной связью · '+adaptive);
    write('logicFinding',leaves.length?'Нужны листья '+leaves.join(', ')+'. Каждый из них отличает два соседних случая с разными ответами.':'Такой ущерб невозможен. Сверки не нужны.');
    write('logicExplain','Высота столбца показывает число неверных битов после R757. Бирюзовые столбцы достигают порога. Процентные отметки округлены вверх до целых битов.');
    write('logicSubtitle','Почему важны границы');
    write('logicDetails','На переходе от номера j−1 к j меняется ответ одного листа. Через 64 показания меняется тот же лист. Порог 63 бита пересекается на двух противоположных границах, которые проверяет один лист.');
  }
  function batchRun(limit,error){
    // R765, n=64. Only the first round asks which half contains the boundary.
    const plan=[[64],[8,7],[4,3,3],[3,2,2,2],[3,2,1,1,1],[2,1,1,1,1,1]][Math.min(limit,6)-1];
    const leaves=damageMasks(error).after.slice(64);
    let lo=1,hi=64,first,total=0;
    const rows=[{checks:[],total,low:1,high:128}];
    for(const k of plan){
      const start=first===undefined,width=hi-lo+1,groups=Math.min(width,k+Number(!start));
      const offsets=start?[0]:[];
      for(let i=1;i<groups;i++)offsets.push(lo-1+Math.floor(i*width/groups));
      const checks=offsets.map(s=>[s+1,leaves[s]]);
      if(start)first=checks[0][1];
      for(const [leaf,wrong] of checks){
        if(wrong===first)lo=leaf;
        else hi=Math.min(hi,leaf-1);
      }
      total+=checks.length;
      const base=first?0:64;
      rows.push({checks,total,low:base+lo,high:base+hi});
      if(lo===hi)break;
    }
    return {config:{mode:'batches',limit,error},plan,rows,max:rows.length-1,focus:1,
      stops:rows.map((_,i)=>[i,i?'Раунд '+i:'Старт'])};
  }
  function drawBatches(run,t){
    const row=run.rows[t],cells=Array(64).fill('');
    for(let i=1;i<=t;i++)for(const [leaf,wrong] of run.rows[i].checks){
      cells[leaf-1]=(wrong?'batchMiss':'batchMatch')+(i===t?' batchNew':'');
    }
    const span=row.high-row.low+1;
    const candidates=span===1?(row.low===128?'Запись верна':'Сбой № '+row.low):
      '№ '+row.low+'–'+Math.min(127,row.high)+(row.high===128?' или без сбоя':'');
    $('tapeScene').innerHTML='<div class="batchSummary">'+candidates+'</div><div class="arrivalGrid">'+
      cells.map((c,i)=>'<div class="'+c+'"><small>'+(i+1)+'</small>'+
        (!c?'·':c.startsWith('batchMiss')?'≠':'=')+'</div>').join('')+
      '</div><div class="batchSummary">Новых сверок · '+row.checks.length+' &nbsp; Всего · '+row.total+'</div>';
    write('logicTitle','Поиск ошибки по раундам');
    write('logicTime','Раунд '+t+' / '+run.max);
    write('logicState','Осталось вариантов · '+span);
    write('logicLegend','Листья 1–64 · = совпало · ≠ ошибка · рамка выделяет текущий пакет');
    write('logicFinding','План на худший случай · '+run.plan.join(' + ')+' = '+run.plan.reduce((a,b)=>a+b,0)+' сверок. В отдельных случаях поиск заканчивается раньше.');
    write('logicExplain','Вначале возможны 127 мест сбоя и чистая запись. Каждый пакет назначается до получения ответов. Номер сбоя известен только симулятору.');
    write('logicSubtitle','Как читать ответы');
    write('logicDetails','Ошибка на первом листе означает, что повреждено начало ряда. Иначе повреждён конец ряда или запись верна. Остальные сверки делят возможные положения границы на равные или почти равные группы.');
  }
  function driven(start,signals,loop){
    const m=start.length,nodes=treeState(Math.log2(m)+1),rows=[];
    function encode(i,prefix){
      nodes[i].d=prefix[0];
      if(prefix.length===1)return;
      for(let b=0;b<2;b++){
        const child=[];
        for(let j=b;j+1<prefix.length;j+=2)child.push(prefix[j]^prefix[j+1]^((j>>1)&1));
        encode(2*i+1+b,child);
      }
    }
    encode(0,Array.from({length:2*m-1},(_,i)=>i%2?0:start[i/2]));
    const ring=start.slice();
    for(let t=0;t<=signals.length;t++){
      const copy=nodes.map(a=>({...a,b:a.b.slice()})),decoded=[];
      for(let j=0;j<m;j++){decoded.push(copy[0].d);walk(copy);walk(copy)}
      if(decoded.join('')!==ring.join(''))throw Error('Расхождение на шаге '+t);
      const bit=loop?nodes[0].d:signals[t];
      rows.push({ring:ring.slice(),decoded,bit:t<signals.length?bit:null});
      if(t===signals.length)break;
      walk(nodes,bit);walk(nodes);
      ring[m/2]^=loop?ring[0]:signals[t];
      ring.push(ring.shift());
    }
    return {config:{mode:'driven',start:start.slice(),signals:signals.slice(),loop},rows,max:signals.length,
      stops:[[0,'Старт'],[m/2,'Пол-оборота'],[m,'Оборот'],[3*m/2,'Полтора оборота']]};
  }
  function drawArrival(run,t){
    const {number,cycle,rows}=run, path=run.config.path.join('');
    const start=Math.max(0,Math.min(rows.length-16,Math.floor((t-4)/8)*8));
    const tile=(pair,i)=>'<div class="'+(pair[0]!==pair[1]?'lit ':'')+(i+start===t?'now':'')+
      '"><small>'+(i+start+1)+'</small>'+arrows[pair[0]]+arrows[pair[1]]+'</div>';
    $('tapeScene').innerHTML='<small>Показание · исходная и изменённая стрелки корня</small><div class="arrivalGrid">'+
      rows.slice(start,start+16).map(tile).join('')+'</div><small>Бирюзовый фон отмечает различия</small>';
    write('logicTitle','Когда станет видна стрелка '+path);
    write('logicTime','Показание № '+(t+1));
    write('logicState','Прошло ходов · '+t);
    write('logicLegend',rows[t][0]===rows[t][1]?'Совпадение':'Расхождение');
    write('logicFinding','Различаются показания № '+number+' и '+(number+1)+'. Пара повторяется через '+cycle+' ходов.');
    write('logicExplain','В обеих лентах нулевые биты. В одной перед запуском развёрнута только стрелка по пути '+path+'.');
    write('logicSubtitle','Адрес читается справа налево');
    write('logicDetails','Разворачиваем '+path+', приписываем слева единицу и получаем 1'+
      [...path].reverse().join('')+'₂ = '+number+'. Первая развилка задаёт младший разряд.');
  }
  function drawDriven(run,t){
    const {rows,max,config}=run, r=rows[t], half=r.ring.length/2;
    const strip=a=>'<div class="drivenRow">'+a.map((b,i)=>'<b class="'+(i===half?'port':'')+'">'+b+'</b>').join('')+'</div>';
    $('tapeScene').innerHTML='<small>Кольцо · прямой расчёт</small>'+strip(r.ring)+
      '<small>Чтение вложенной ленты на копии без новых входов</small>'+strip(r.decoded)+
      '<small>Жёлтый — выход, бирюзовая рамка — вход</small>';
    $('drivenZero').disabled=$('drivenOne').disabled=t===max||config.loop;
    write('logicTitle','Кольцо внутри вложенной ленты');
    write('logicTime','Ход '+t+' / '+max);
    write('logicState','Шагов корня · '+2*t);
    write('logicLegend','Выход · '+r.decoded[0]+(r.bit===null?'':'   /   Следующий вход · '+r.bit));
    write('logicFinding',config.loop?'Выход подан на вход. Через '+3*half+' ходов состояние кольца повторится.':
      'Смена входа на ходе k впервые меняет выход на ходе k + '+half+'.');
    write('logicExplain','Единица переворачивает противоположный бит перед сдвигом влево. В дереве она разворачивает нижнюю стрелку на текущем пути. Два шага корня дают один ход кольца.');
    write('logicSubtitle','Входы до текущего хода');
    write('logicDetails',t?rows.slice(0,t).map(row=>row.bit).join(''):'Входов ещё не было.');
  }
  function simulate(model,config){
    const {mode,initial,pos,d,steer,feedback}=config;
    const {graph,heads,starts,stride}=model,n=initial.length,joint=!!starts;
    const q=[heads[pos][d]];
    const cells=new Map(),slots=new Map();
    heads.forEach((row,i)=>row.forEach((edge,j)=>cells.set(key(edge),[i,j])));
    if(joint){
      starts.forEach((row,i)=>row.forEach((pair,j)=>{
        pair.forEach((edge,b)=>slots.set(key(edge),[i,b]));
        q.push(pair[+['000','001','111'][i][j]]);
      }));
      q.push(['R0.1','R0.2'],['R1.2','R1.0'],['R2.0','R2.1']);
    }
    initial.forEach((b,i)=>q.push(model.bits[i][b]));
    const start=q.map(key),muted=new Set(),places=q.map(edge=>edge[1]);
    if(!steer){muted.add('W2.1');muted.add('W2.4')}
    if(!feedback){muted.add('input');muted.add('commit')}
    const counter=mode==='counter',rows=[],marks=[];
    const limit=counter?8*2**(n/2-1)-6:mode==='free'?4*n*(n-1):96;
    let offset=0,period=null;
    for(let step=0;step<=limit;step++){
      const [address,state]=cells.get(key(q[0]));
      const heading=counter?Number(state>=2):state;
      if(step)offset+=heading?-1:1;
      const word=model.bits.map((pair,i)=>pair.findIndex(e=>key(e)===key(q[q.length-n+i])));
      if(word.includes(-1))throw Error('Нарушена фаза записи');
      const words=[];
      if(joint)for(let i=0;i<3;i++){
        const triple=q.slice(1+i*3,4+i*3).map(e=>slots.get(key(e)));
        words[triple[0][0]]='ABC'[i]+' '+triple.map(x=>x[1]).join('');
      }
      const row={address,heading,word,offset,words,state};
      if(counter&&address===0&&state===0){
        row.value=parseInt(word.slice(0,-2).filter((_,i)=>i%2).reverse().join(''),2);
        marks.push([step,String(row.value)]);
      }
      rows.push(row);
      if(step&&q.every((e,j)=>key(e)===start[j])){period=step;break}
      if(step===limit)break;
      // The queue is advanced only by cyclic port order and local occupancy.
      for(let t=0;t<stride;t++)for(let j=0;j<q.length;j++){
        const [u,v]=q[j],ports=graph[v];
        places[j]=null;
        const hit=!muted.has(v)&&places.includes(v);
        const w=ports[(ports.indexOf(u)+(hit?-1:1)+ports.length)%ports.length];
        q[j]=[v,w];places[j]=w;
        if(joint&&/^O[012]$/.test(w))row.output=+w[1];
      }
    }
    const max=rows.length-1;
    if((counter||mode==='free')&&!period)throw Error('Не удалось подтвердить возврат');
    if(counter)marks[marks.length-1][1]='Возврат к 0';
    return {config,rows,max,period,stride,nodes:Object.keys(graph).length,pulses:q.length,focus:0,
      stops:counter?marks:[[0,'Старт'],[1,'Первый ход'],[Math.floor(max/2),'Середина'],[max,period?'Возврат':'Конец записи']]
        .filter(([t],i,a)=>a.findIndex(x=>x[0]===t)===i)};
  }
  // At width two the address alternates. Child i receives every other step.
  function nestedRows(depth,t,path,feedback=false){
    const rows=[];
    for(let i=0;i<depth;i++){
      const current=t%2, selected=path[i]??current;
      const visits=[Math.ceil(t/2),Math.floor(t/2)];
      let direction=Number(t%4===3);
      // Completed pairs of visits cancel the two identical child directions.
      if(feedback)for(let k=1,u=t;k<depth-i && u%2;k++){
        u=Math.floor(u/2);
        direction^=Number(u%4===3);
      }
      rows.push({t,current,selected,arrow:arrows[direction],bits:visits.map(n=>n%2)});
      t=visits[selected];
    }
    return rows;
  }
  function ternaryRows(t,path,feedback){
    const make=()=>({current:0,d:0,bits:[0,0,0],t:0});
    const root=make(), children=[make(),make(),make()];
    function advance(row,signal){
      row.d^=row.bits[row.current]^signal;
      row.bits[row.current]^=1;
      row.current=(row.current+(row.d?2:1))%3;
      row.t++;
    }
    for(let i=0;i<t;i++){
      const child=children[root.current];
      advance(root,feedback?child.d:0);
      advance(child,0);
    }
    const rows=[root,children[path[0]??root.current]];
    rows.forEach((r,j)=>{r.selected=path[j]??r.current;r.arrow=arrows[r.d]});
    return {rows,filled:children.reduce((s,r)=>s+r.bits.reduce((a,b)=>a+b,0),0)};
  }
  function drawNested(run,t){
    const {depth,path,max,feedback,width}=run, three=width===3;
    const {rows,filled}=three?ternaryRows(t,path,feedback):
      {rows:nestedRows(depth,t,path,feedback),filled:Math.min(t,max-t)};
    const scene=$('tapeScene');
    scene.innerHTML='<div class="nestedTable"><div><small>Уровень</small><small>Ячейки</small><small>Ходов</small></div>'+
      rows.map((r,j)=>'<div><span>'+(j+1)+'</span><div>'+r.bits.map((b,k)=>
        '<button type="button" data-level="'+j+'" data-cell="'+k+'" class="'+(b?'lit':'')+'" aria-label="Уровень '+(j+1)+', ячейка '+(k+1)+', бит '+b+'" aria-pressed="'+(k===r.selected)+'">'+
        (k===r.current?r.arrow+' ':'')+b+'</button>').join('')+'</div><span>'+r.t.toLocaleString('ru-RU')+'</span></div>').join('')+'</div>';
    for(const button of scene.querySelectorAll('button')){
      button.onclick=()=>{
        const level=+button.dataset.level, cell=+button.dataset.cell;
        run.path=rows.slice(0,level).map(r=>r.selected).concat(cell);
        drawNested(run,t);
        scene.querySelector('[data-level="'+level+'"][data-cell="'+cell+'"]').focus({preventScroll:true});
      };
    }
    $('nestedFollow').disabled=!path.length;
    $('nestedFollow').onclick=()=>{run.path=[];drawNested(run,t)};
    write('logicTitle','Лента внутри ячейки');
    write('logicTime','Шаг '+t+' / '+max);
    write('logicState','Единиц внизу · '+filled.toLocaleString('ru-RU')+' из '+(width**depth).toLocaleString('ru-RU'));
    write('logicLegend',path.length?'Ветка закреплена до уровня '+path.length:'Показан путь следующего обращения');
    write('logicFinding',t===max?'Все указатели и биты вернулись в начальное состояние.':
      three&&t===11?'Первое расхождение маршрутов. При включённой связи указатель в ячейке 3, при выключенной в ячейке 2.':
      !three&&t===max/2?'Внешняя лента снова выглядит пустой. Все нижние ячейки заполнены.':
      'Один шаг меняет ровно один нижний бит и видимую чётность по пути к нему.');
    write('logicExplain',feedback?'Если дочерний указатель до хода смотрит влево, родитель дополнительно разворачивается.':'Родитель читает только чётность своего поддерева.');
    write('logicSubtitle','Период верхней ленты и всей системы');
    const visible=three?(feedback?272:24):(feedback?max:4);
    write('logicDetails','Верхняя лента со стрелкой повторяется через '+visible.toLocaleString('ru-RU')+' шагов. Полный возврат занимает '+max.toLocaleString('ru-RU')+' шагов. '+
      (three?'Сравните шаг 11 с включённой и выключенной связью.':'Сосед слева и справа один и тот же. Сравните направление стрелки на шаге 7.'));
    if(!three&&feedback){
      const current=rows[0].arrow, shorter=nestedRows(depth-1,t,[],true)[0].arrow;
      write('logicLegend','Глубина '+(depth-1)+'  '+shorter+'     /     Глубина '+depth+'  '+current);
      write('logicFinding',t===max-1?'Впервые стрелки различаются. На предыдущих шагах обе ленты выглядели одинаково.':
        t===max?'Стрелки снова совпали. Вернитесь на один шаг назад.':
        'У двух пустых лент разной глубины стрелки пока совпадают. Нажмите «Первое отличие».');
      write('logicSubtitle','Как отличить глубину '+(depth-1)+' от '+depth);
      write('logicDetails','Длинный период — '+max.toLocaleString('ru-RU')+' шагов. Первый отсчёт сделан в момент 0. Для гарантированного ответа при неизвестном старте нужны все '+max.toLocaleString('ru-RU')+' отсчётов. Сравниваем только направление верхней стрелки.');
    }
  }
  async function setup(refresh){
    if(!$('tapeSize').options.length){
      $('tapeSize').innerHTML=options(11,2);$('tapeSize').value=bits.length;
      $('nestedDepth').innerHTML=options(19,2);$('nestedDepth').value='4';
      $('nestedWidth').onchange=()=>refresh();
      $('nestedSignal').onchange=()=>refresh(true);
      $('damageSpatial').onchange=()=>refresh(true);
      $('batchError').innerHTML='<option value="0">Без сбоя</option>'+options(127,1);
      $('batchError').value='86';
      $('batchRounds').onchange=$('batchError').onchange=()=>refresh();
      diagnosisLab.bind(refresh);
      tapeDepthLab.bind(refresh);
      $('decodeMask').onclick=e=>{
        const n=Number(e.target.dataset.number);
        if(!n)return;
        if(mask.has(n))mask.delete(n);else mask.add(n);
        refresh(true);$('decodeMask').children[n-1].focus({preventScroll:true});
      };
      $('decodeClear').onclick=()=>{mask.clear();refresh(true)};
      $('decodeExample').onclick=()=>{mask.clear();mask.add(44);mask.add(45);refresh()};
      $('arrivalLevel').onchange=()=>{
        routeBits=Array.from({length:+$('arrivalLevel').value-1},(_,i)=>routeBits[i]??0);
        refresh();
      };
      $('arrivalNumber').onchange=()=>{
        routeBits=routeBits.map((_,i)=>(+$('arrivalNumber').value>>i)&1);
        refresh();
      };
      $('drivenSize').onchange=()=>{
        ringStart=Array.from({length:+$('drivenSize').value},(_,i)=>ringStart[i]??0);
        inputs.fill(0);refresh();
      };
      $('drivenLoop').onchange=()=>refresh();
      $('drivenClear').onclick=()=>{inputs.fill(0);refresh()};
      ['drivenZero','drivenOne'].forEach((id,b)=>$(id).onclick=()=>{
        const t=+$('logicFrame').value;
        if(t<inputs.length){inputs[t]=b;resumeAt=t+1;refresh()}
      });
      for(const id of ['arrivalPath','drivenBits'])$(id).onclick=e=>{
        const i=e.target.dataset.index;
        if(i==null)return;
        (id==='arrivalPath'?routeBits:ringStart)[i]^=1;
        refresh();$(id).children[i].focus({preventScroll:true});
      };
      $('tapeMode').onchange=()=>{
        history.replaceState(null,'','#geometry/logic/tape/'+$('tapeMode').value);
        experimentMenu.show('geometry',location.hash.slice(1));
        refresh();
      };
      for(const id of ['tapeDir','tapePos','tapeSteer','tapeFeedback','tapeWidth','nestedDepth'])
        $(id).onchange=()=>refresh();
      $('tapeSize').onchange=()=>{bits=bits.concat(Array(12).fill(0)).slice(0,+$('tapeSize').value);refresh()};
      $('tapeClear').onclick=()=>{bits.fill(0);refresh()};
      $('tapeExample').onclick=()=>{bits.fill(0);bits[+$('tapePos').value-1]=1;refresh()};
      $('tapeBits').onclick=e=>{
        if(e.target.dataset.i===undefined)return;
        const i=+e.target.dataset.i;bits[i]^=1;refresh();
        $('tapeBits').children[i].focus({preventScroll:true});
      };
    }
    const mode=$('tapeMode').value,counter=mode==='counter';
    const n=counter?2*(+$('tapeWidth').value)+2:bits.length;
    $('tapeStart').hidden=counter||['nested','arrival','decode','damage','batches','threshold','frontier','mean','residues','noisy','pairs','access','memory','blocks','trap','driven'].includes(mode);
    $('nestedControls').hidden=mode!=='nested';
    $('arrivalControls').hidden=mode!=='arrival';
    $('decodeControls').hidden=mode!=='decode';
    $('damageControls').hidden=mode!=='damage';
    $('batchControls').hidden=mode!=='batches';
    $('thresholdControls').hidden=mode!=='threshold';
    $('frontierControls').hidden=mode!=='frontier';
    $('meanControls').hidden=mode!=='mean';
    $('residueControls').hidden=mode!=='residues';
    $('noisyControls').hidden=mode!=='noisy';
    $('pairControls').hidden=mode!=='pairs';
    $('accessControls').hidden=mode!=='access';
    $('scopeControls').hidden=mode!=='memory';
    $('blocksControls').hidden=mode!=='blocks';
    $('trapControls').hidden=mode!=='trap';
    $('drivenControls').hidden=mode!=='driven';
    $('tapeCounter').hidden=!counter;
    $('tapeLinks').hidden=mode!=='joint';
    const switches=a=>a.map((b,i)=>'<button type="button" data-index="'+i+'" aria-pressed="'+!!b+
      '" aria-label="Бит '+(i+1)+'">'+b+'</button>').join('');
    if(['frontier','mean','residues','noisy','pairs','access'].includes(mode))return diagnosisLab.setup(mode,damageMasks);
    if(['memory','blocks','trap'].includes(mode))return tapeDepthLab.setup(mode);
    if(mode==='threshold'){
      write('tapeHint','Ползунок задаёт порог от 1 до 85 битов. Максимально возможный ущерб — 84 из 127.');
      return thresholdRun();
    }
    if(mode==='batches'){
      write('tapeHint','Сравните один, два и шесть раундов при одном и том же сбое. Номера листьев даны в порядке посещения.');
      return batchRun(+$('batchRounds').value,+$('batchError').value);
    }
    if(mode==='damage'){
      write('tapeHint','Сравните № 1, 64, 86 и 127. В каждом опыте испорчен ровно один бит записи.');
      const rows=Array.from({length:127},(_,i)=>damageMasks(i+1));
      return {config:{mode,spatial:$('damageSpatial').checked},rows,max:126,focus:85,
        stops:[[0,'№ 1'],[31,'№ 32'],[63,'№ 64'],[85,'Пик · 86'],[126,'№ 127']]};
    }
    if(mode==='decode'){
      $('decodeMask').innerHTML=Array.from({length:63},(_,i)=>'<button type="button" data-number="'+(i+1)+
        '" aria-pressed="'+mask.has(i+1)+'">'+(i+1)+'</button>').join('');
      write('tapeHint','Шесть уровней. Показаны результаты двух прямых запусков с одинаковыми начальными положениями указателей.');
      return decodeRun(mask);
    }
    if(mode==='arrival'){
      const run=arrivals(routeBits);
      $('arrivalPath').innerHTML=switches(routeBits);
      $('arrivalNumber').innerHTML=options(run.cycle/2,run.cycle/2);
      $('arrivalNumber').value=run.number;
      write('tapeHint','Сравнение двух прямых запусков. Уровень корня — 1.');
      return run;
    }
    if(mode==='driven'){
      $('drivenBits').innerHTML=switches(ringStart);
      const run=driven(ringStart,inputs,$('drivenLoop').checked);
      run.focus=resumeAt;resumeAt=0;
      write('tapeHint','Оба расчёта получают одни и те же входы. Сверяем все ячейки после каждого хода.');
      return run;
    }
    const pos=Math.min(bits.length,+$('tapePos').value||1)-1;
    $('tapePos').innerHTML=options(bits.length,1);$('tapePos').value=pos+1;
    $('tapeBits').innerHTML=bits.map((b,i)=>'<button data-i="'+i+'" aria-label="Ячейка '+(i+1)+'" aria-pressed="'+!!b+'" class="'+(pos===i?'origin':'')+'">'+b+'</button>').join('');
    if(mode==='nested'){
      const width=+$('nestedWidth').value,feedback=$('nestedSignal').checked;
      const depth=width===3?2:+$('nestedDepth').value,max=width===3?(feedback?816:72):2**(depth+1);
      $('nestedLevels').hidden=width===3;
      write('tapeHint','Родитель видит 1, если под ячейкой нечётное число единиц. На старте все ленты пусты.');
      return {config:{mode},depth,width,feedback,path:[],focus:0,max,
        stops:width===3?[[0,'Старт'],[11,'Шаг 11'],[max/3,'Видимый период'],[max,'Полный возврат']]:
          [[0,'Старт'],[1,'Первый ход'],feedback?[max-1,'Первое отличие']:[7,'Шаг 7'],[max/2,'Все единицы'],[max,'Полный возврат']].sort((a,b)=>a[0]-b[0])};
    }
    write('tapeHint',counter?'Каждая пара хранит один разряд. Младший разряд слева. Последняя пара 11 отмечает край. Кнопки под схемой ведут к готовым числам.':
      mode==='absolute'?'Ноль ведёт вправо, единица влево. При входе слева бит сохраняется, при входе справа меняется.':
      mode==='joint'?'Сначала действует правило свободной ленты. Программа может ещё раз развернуть указатель. Отключайте связи по одной.':
      'На нуле указатель идёт прямо, на единице разворачивается. В обоих случаях он меняет бит. Края ленты соединены.');
    const config={mode,initial:counter?Array(n-2).fill(0).concat(1,1):bits.slice(),pos:counter?0:pos,d:counter?0:+$('tapeDir').value,steer:$('tapeSteer').checked,feedback:$('tapeFeedback').checked};
    if(cache?.mode!==mode||cache.n!==n)cache={mode,n,model:await request('tape',{mode,n})};
    return simulate(cache.model,config);
  }
  function draw(run,t){
    if(run.config.mode==='decode')return drawDecode(run,t);
    if(run.config.mode==='damage')return drawDamage(run,t);
    if(run.config.mode==='batches')return drawBatches(run,t);
    if(run.config.mode==='threshold')return drawThreshold(run,t);
    if(['frontier','mean','residues','noisy','pairs','access'].includes(run.config.mode))return diagnosisLab.draw(run,t);
    if(['memory','blocks','trap'].includes(run.config.mode))return tapeDepthLab.draw(run,t);
    if(run.config.mode==='arrival')return drawArrival(run,t);
    if(run.config.mode==='driven')return drawDriven(run,t);
    if(run.config.mode==='nested')return drawNested(run,t);
    const {rows,period,config,max}=run,{mode}=config;
    const row=rows[t],next=rows[t+1],n=row.word.length,joint=mode==='joint';
    const {address,word,heading,output}=row,b=word[address];
    const counter=mode==='counter';
    write('logicTitle',counter?'От нуля до '+(2**(n/2-1)-1)+' и обратно к нулю':joint?'Лента и три слова':mode==='free'?'Как указатель обходит кольцо':'Бит выбирает направление');
    write('logicTime','Шаг '+t+' / '+max);
    write('logicState',counter?(row.value!=null?'Число '+row.value:['Поиск разряда','Перенос','Возврат','Поиск края'][row.state]):'Смещение '+(row.offset>0?'+':'')+row.offset);
    const blocks=word.map((bit,i)=>'<div class="tCell '+(bit?'tOne ':'')+(i===address?'tActive':'')+'"><small>'+(i+1)+'</small><b>'+bit+'</b><strong>'+(i===address?arrows[heading]:'')+'</strong></div>').join('');
    const words=row.words.map(w=>'<b>'+w+'</b>').join('');
    const from=Math.min(Math.max(0,t-6),Math.max(0,max-12));
    let history='';
    for(let j=from;j<=Math.min(max,from+12);j++){
      const r=rows[j];
      history+='<div class="'+(j===t?'now':'')+'"><span>'+j+'</span>'+r.word.map((v,i)=>'<i class="'+(i===r.address?'ptr':v?'lit':'')+'">'+(i===r.address?arrows[r.heading]:'')+'</i>').join('')+'</div>';
    }
    $('tapeScene').innerHTML='<div class="tCells'+(counter?' paired':'')+'">'+blocks+'</div>'+(joint?'<div class="tWords">'+words+'</div>':'')+
      '<div class="tHistory">'+history+'</div><small>Шаги сверху вниз · бирюзовый бит равен 1 · стрелка указывает направление входа</small>';
    write('logicLegend',next?'Ячейка '+(address+1)+' · '+b+' → '+next.word[address]+' · ход '+arrows[next.heading]:
      period?'Вернулись все импульсы':'Записано '+max+' шагов');
    let note=next?(heading===next.heading?'Прямо':'Разворот')+'. Следующая ячейка '+(next.address+1)+'.':
      period?'Совпали все направленные рёбра в очереди.':'За это время полного возврата не было.';
    if(joint&&next){
      const target=next.words[0],old=row.words.find(w=>w[0]===target[0]);
      const mid=(parseInt(old.slice(2),2)^(4>>output)).toString(2).padStart(3,'0');
      note='Ответ '+output+' · '+old+' → '+mid+(config.feedback&&b?' → '+target.slice(2):'')+'. '+
        (config.steer&&output===2?'Программа добавила разворот. ':'')+note;
    }
    if(counter&&row.value!=null)note='Готово число '+row.value+' · '+row.value.toString(2).padStart(n/2-1,'0')+'₂. '+(next?'Указатель готов прибавить единицу.':'После переполнения восстановилась вся очередь.');
    write('logicFinding',note);
    write('logicExplain',run.nodes.toLocaleString('ru-RU')+' узлов · импульсов '+run.pulses+' · полных обходов очереди на шаг '+run.stride+'. '+(period?'Период в шагах — '+period+'.':'Показаны первые '+max+' шагов.'));
    write('logicSubtitle',counter?'Как работает перенос':joint?'Два переключения отменяют друг друга':mode==='free'?'Куда движется указатель за полный цикл':'Где хранится прошлое направление');
    write('logicDetails',counter?'Указатель обнуляет единицы подряд. Первый ноль меняет на единицу и возвращается к началу. Если все разряды были единицами, он встречает метку 11 и возвращается с нулевым числом. В этом цикле разных чисел — '+(run.stops.length-1)+'.':
      joint?'Начните с одной единицы под указателем. A даёт 0 и выбирает C. Программа меняет 111 на 011, а единица на ленте возвращает 111. Отключите «Единица меняет слово» и сравните ответ на втором шаге.':
      mode==='free'?'За '+max+' шагов указатель смещается на '+Math.abs(rows[max].offset)+' ячеек '+(rows[max].offset<0?'влево':'вправо')+'. В среднем это пол-ячейки за шаг. Поставьте все нули, затем одну единицу под указателем. Сравните направление сноса.':
      'Старый бит задаёт новый курс. Чтобы восстановить курс до хода, сравните записанный бит со старым. Совпадение означает движение вправо, различие — влево.');
  }
  return {setup,draw};
})();
