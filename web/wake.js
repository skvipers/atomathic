'use strict';
const wakeLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const phases=[0,1,2], colors=['#ffc478','#a6afff','#ff98b8'];
  function simulate(graph,word,solo){
    const q=[...word].map(b=>['I'+b,'G']);
    phases.forEach((p,k)=>q.push(['R'+k+'.'+(p+2)%3,'R'+k+'.'+p]));
    const names=[...'ABC'.slice(0,word.length),'W0','W1','W2'];
    const n=q.length,max=30*n,frames=[q.slice()],moves=[],outputs=[];
    for(let t=1;t<=max;t++){
      const i=(t-1)%n,[u,v]=q[i],row=graph[v];
      const hit=!solo&&q.some((e,j)=>i!==j&&e[1]===v);
      const w=row[(row.indexOf(u)+(hit?-1:1)+row.length)%row.length];
      q[i]=[v,w];frames.push(q.slice());
      const move={t,name:names[i],u,v,w,hit};
      moves.push(move);
      if(w.startsWith('O'))outputs.push(move);
    }
    const stops=[[0,'Старт']];
    if(word.length===3&&!solo)stops.push([7,'Сравнить x'],[19,'Тройка'],[31,'Сравнить y'],[43,'Метка']);
    const first=outputs.find(m=>m.t<=15*n),late=outputs.find(m=>m.t>15*n);
    if(first)stops.push([first.t,'Выход']);
    stops.push([15*n,'15 обходов']);
    if(late)stops.push([late.t,'Эхо']);
    return {word,solo,phases:phases.slice(),moves,outputs,frames,n,max,stops,focus:first?.t??late?.t??15*n};
  }
  function setup(data,refresh){
    const picker=$('wakeWord'),order=$('wakeOrder'),reading=$('wakeMode').selectedIndex===1;
    if(!picker.options.length){
      for(const word of [...new Set(data.readings.map(r=>r.word)),'00','01','10','11','0','1',''])
        picker.add(new Option(word||'Нет импульсов',word));
      picker.value='110';
      for(const name of new Set(data.readings.map(r=>r.order)))order.add(new Option(name,name));
      $('wakePhases').innerHTML=phases.map((_,k)=>'<div class="logicOptions"><b>W'+k+'</b>'+
        [0,1,2].map(p=>'<button class="small" data-k="'+k+'" data-p="'+p+'">'+p+'</button>').join('')+'</div>').join('');
    }
    for(const o of picker.options)o.hidden=reading&&o.value.length<3;
    if(reading&&picker.value.length<3)picker.value='110';
    $('wakeSwap').hidden=!reading;$('wakeRings').hidden=reading;
    for(const id of ['wakeMode','wakeWord','wakeSolo','wakeOrder'])$(id).onchange=()=>refresh();
    $('wakePhases').querySelectorAll('button').forEach(b=>{
      const k=+b.dataset.k,p=+b.dataset.p;
      b.setAttribute('aria-pressed',phases[k]===p);
      b.setAttribute('aria-label','Зонд '+k+', фаза '+p);
      b.onclick=()=>{phases[k]=p;refresh()};
    });
    $('wakeEcho').onclick=()=>{
      const e=data.earliest['1R'];
      picker.value=e.word;phases.splice(0,3,...e.phases);$('wakeSolo').checked=false;refresh();
    };
    if(reading){
      const row=data.readings.find(r=>r.word===picker.value&&r.order===order.value);
      write('logicTitle','Два местных счётчика');
      write('wakeHelp','Переставьте A, B и C после хода 36. Позиции зондов K и S сохраняются. Считаем все выходы из узлов 2 и 3 за следующие пять ходов.');
      write('logicSubtitle','Почему хватает одного прохода');
      $('logicDetails').innerHTML='<p>Каждый импульс ходит ровно один раз. Вновь прибывший не успевает уйти ещё раз. Поэтому число выходов равно начальной занятости узла. Два выхода означают единицу соответствующего разряда.</p><p>Все 48 вариантов дали верный результат. Прежнее чтение младшего бита в узле 9 на ходу 53 совпало в 31 случае. Попробуйте 001 и порядок BAC.</p>';
      return {row,max:5,focus:5,stops:[[0,'Ход 36'],[1,'Ход 37'],[5,'Ход 41']]};
    }
    write('logicTitle','Как сумма выпускает зонд');
    write('wakeHelp','Первая цифра задаёт образец. Каждая из двух следующих добавляет единицу, если отличается от него. Бирюзовые точки — зонды, оранжевая — первый импульс A. Схема показывает места встреч и выходы.');
    write('logicSubtitle','Что происходит после ответа');
    $('logicDetails').innerHTML='<p>Вход 110 даёт 1. Измените фазу W1 и посмотрите, на каком ходу он выходит. Все '+data.triples+' полных запусков выбрали верный зонд. В '+data.short+' опытах с коротким или пустым вводом за 15 обходов не вышел ни один.</p><p>Дальше возможны отражения. Нажмите «Показать ложный запуск» и отступите на ход. Единственный входной импульс возвращается к кольцу и выпускает W0. Это первый ложный выход, на 26-м обходе. Установка рассчитана на один запуск.</p>';
    return simulate(data.graph,picker.value,$('wakeSolo').checked);
  }
  function counters(row,t){
    const steps=row.edges.slice(0,t),counts=[1,2].map(v=>steps.filter(e=>e[0]===v).length);
    write('logicTime','Ход '+(36+t)+' / 41');
    write('logicState','Порядок '+row.order);
    $('wakeScene').innerHTML='<div class="wakeCounts">'+counts.map((c,i)=>'<div>Узел '+(i+2)+'<strong>'+c+'</strong>'+(i?'Перенос':'Младший бит')+'</div>').join('')+'</div><div class="wakeEdges">'+row.edges.map(([a,b],i)=>'<span class="'+(i<t?'seen':'')+'">'+(i<t?(a+1)+'→'+(b+1):'·')+'</span>').join('')+'</div>';
    write('logicLegend',t===5?'Ответ '+(Number(counts[0]===2)+2*(counts[1]===2)):'Переходов '+t+' из 5');
    write('logicFinding',t===5?'Младший бит '+Number(counts[0]===2)+' · перенос '+Number(counts[1]===2):'Пока очередь не прошла целиком, показания могут измениться.');
    write('logicExplain','Для сравнения, на ходу 53 прежний датчик показывает младший бит '+row.late+'. '+(row.late===row.value%2?'Он совпадает с ожидаемым.':'В этом порядке позднее чтение ошибается.'));
  }
  function draw(run,t){
    if(run.row)return counters(run.row,t);
    const q=run.frames[t],m=run.moves[t-1],sweep=Math.ceil(t/run.n);
    const signals=run.outputs.filter(o=>o.t<=t),last=signals.at(-1);
    const late=last&&last.t>run.n*15;
    write('logicState','Обход '+sweep+' / 30');
    let svg='<svg viewBox="0 0 360 207" role="img" aria-label="Маршрут первого импульса и три кольца ожидания">';
    const label=(x,y,s,c='#c6d0ef',size=11)=>'<text x="'+x+'" y="'+y+'" text-anchor="middle" fill="'+c+'" font-size="'+size+'">'+s+'</text>';
    const dot=(x,y,r,c)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>';
    const path=(d,c='#444f70')=>'<path d="'+d+'" stroke="'+c+'" fill="none" stroke-width="2"/>';
    const hops=run.moves.slice(0,t).filter(e=>e.name==='A');
    svg+=path('M35 27H325');
    ['Вход','x ≠ r','Тройка','y ≠ r','Метка'].forEach((s,i)=>{
      const x=35+i*72.5,ok=i===0?run.word.length>0:i===4?hops[7]?.w.startsWith('R'):hops[i===1?1:i===2?3:5]?.v.startsWith(['','H','J','Y'][i])&&(i!==3||hops[5].u.startsWith('P'));
      const event=hops[i===1?1:5];
      svg+=dot(x,27,6,ok?colors[0]:'#505a79')+label(x,13,s);
      if(ok&&(i===1||i===3))svg+=label(x,47,Number(!event.hit),colors[0],13);
    });
    for(let k=0;k<3;k++){
      const x=60+k*120,points=[[x,71],[x+33,127],[x-33,127]],pos=q[run.word.length+k][1];
      const out=signals.filter(e=>e.w==='O'+k).at(-1),shade=out?(out.t>15*run.n?'#ff998c':'#52e5c4'):'#35405e';
      svg+=path('M'+x+' 71l33 56h-66Z')+label(x,112,'W'+k,'#eff3ff',13);
      points.forEach(([a,b],i)=>{
        const id='R'+k+'.'+i;
        svg+=dot(a,b,7,'#525e80');
        if(pos===id)svg+=dot(a,b,7,'#52e5c4');
        for(let j=0;j<run.word.length;j++)if(q[j][1]===id)svg+=dot(a+6,b-5,5,colors[j]);
      });
      svg+=path('M'+x+' 134v17',shade)+'<rect x="'+(x-43)+'" y="151" width="86" height="44" rx="9" fill="'+shade+'"/>';
      svg+=label(x,170,'Выход '+k,out?'#101627':'#c6d0ef',12)+label(x,186,out?out.name+' · '+out.t:'—',out?'#101627':'#c6d0ef');
    }
    $('wakeScene').innerHTML=svg+'</svg>';
    write('logicLegend',m?m.name+' · '+m.v+' → '+m.w:'Начало движения');
    write('logicFinding',late?(last.v.startsWith('R')?'Ложный запуск. '+last.name+' вышел с кольца на ходу '+last.t+'.':'Отражение со стороны выходной ветви. Повторного выпуска на этом ходу нет.'):last?'На ходу '+last.t+' вышел зонд '+last.name+'. Ответ '+last.w[1]+'.':sweep>=15?'В рабочем окне выхода нет.':'Зонды ждут сигнала.');
    write('logicExplain',run.solo?'Встречи отключены. Каждый импульс идёт как одиночный.':sweep>15?'После 15 обходов следим за отражениями. Красным отмечены поздние приходы.':'Один обход даёт каждому импульсу один ход. Вершина кольца обозначает фазу 0, справа фаза 1, слева фаза 2.');
  }
  return {setup,draw};
})();
