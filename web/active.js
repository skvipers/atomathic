'use strict';
const activeLab=(()=>{
  let run,ready=false,busy=false,timer,compare=false;
  const keys=['law','move'],titles=['Смена закона','Перенос'];
  const write=(id,value)=>$(id).textContent=value;
  const chosen=new Set();
  function stop(){
    packetLab.stop();
    relayLab.stop();
    clearInterval(timer);timer=null;
    $('actPlay').innerHTML=icon('play');$('actPlay').title='Воспроизвести';
  }
  function draw(){
    if(!run||$('activeLab').hidden||$('geometry').hidden||$('actReplay').hidden)return;
    const k=+$('actFrame').value,offset=k+1-run.trigger;
    if(compare){
      const frames=keys.map(key=>run.trigger+run.samples[key].answerAt-1);
      write('actStep','Выход № '+run.first+' после действия');
      drawPulsePair($('actMap'),$('actMoves'),run,keys,frames);
      write('actKey','Слева ход № '+(frames[0]+1)+', справа № '+(frames[1]+1)+'. Сравниваем выходы по порядку.');
      $('actBits').querySelectorAll('button').forEach(b=>b.classList.toggle('now',b.classList.contains('diff')));
      return;
    }
    write('actStep','Ход '+(k+1)+' / '+run.samples.law.path.length);
    drawPulsePair($('actMap'),$('actMoves'),run,keys,k);
    const labels={pass:'Без вмешательства',hold:'Импульс остаётся в узле',reflect:'Импульс отправлен обратно'};
    write('actKey',offset===0?labels[run.action]:offset<0?'До выбранного хода осталось '+(-offset):'После выбранного хода прошло '+offset);
    $('actBits').querySelectorAll('button').forEach(b=>b.classList.toggle('now',+b.dataset.frame===k));
  }
  function seek(k){compare=false;$('actFrame').value=k;draw()}
  function play(){
    if(timer||!run)return stop();
    const slider=$('actFrame');
    if(slider.value===slider.max)seek(0);
    $('actPlay').innerHTML=icon('pause');$('actPlay').title='Пауза';
    timer=setInterval(()=>{seek(+slider.value+1);if(slider.value===slider.max)stop()},180);
  }
  const hints={
    original:['Попробуйте обойтись пятью узлами.',
      'Без узлов 11, 14 и 17 часть стартов совпадёт с контролем. Из узлов 2, 5 и 8 нужны любые два, чтобы покрыть все рёбра треугольника.'],
    single:['Каждый старт меняет один вход в отдельной тройке. Какой столбец можно пропустить?',
      'Каждая строка отличается от контроля ровно в одном месте. Пропустим этот узел и потеряем возможность различить два старта.'],
    cascade:['В узле 7 первый импульс пришёл от 9 вместо 8. Столбцы идут в порядке выходов. Посмотрите, как далеко разошлись последствия.',
      'Изменились семь показаний. Любое из них отличает эти два старта. Число изменённых входов и число затронутых узлов могут сильно различаться.'],
    double:['В каждом старте меняются два входа. Включите отличия от контроля и переключитесь на «Перенаправление». Выбор столбцов сохранится.',
      'Каждая строка после контроля отмечает два конца ребра. Пропущенные вершины не должны быть соединены ребром или иметь общего соседа.'],
    switch:['Один импульс меняет маршрут. Один узел теряет встречу, другой её получает. Сравните отличия с режимом «Тройки · два входа».',
      'После вычитания контроля по модулю два получается та же таблица различий, что при двух изменениях в тройках. Любой выбор столбцов даёт те же совпадающие пары.']
  };
  const scenario=key=>key==='original'?run.cover:run.coverCases[key];
  let current='original';
  function cover(){
    const {nodes,observations,solution,size}=scenario(current);
    write('coverHint','Узлов в сети — '+size+'. '+hints[current][0]);
    write('coverWhy',hints[current][1]);
    $('coverTable').style.setProperty('--columns',nodes.length);
    const delta=$('coverDelta').checked;
    const signatures=observations.map(row=>row.filter((_,i)=>chosen.has(nodes[i])).join(''));
    const matches=signatures.findIndex((key,i)=>signatures.indexOf(key)!==i);
    const count=new Set(signatures).size;
    $('coverTable').innerHTML='<b>Старт</b>'+nodes.map(v=>'<button aria-pressed="'+chosen.has(v)+'" data-node="'+v+'" aria-label="Узел '+(v+1)+'">'+(v+1)+'</button>').join('')+
      observations.map((row,j)=>'<b>'+j+'</b>'+row.map((bit,i)=>'<span class="'+(chosen.has(nodes[i])?'marked':'')+'">'+(delta?bit^observations[0][i]:bit)+'</span>').join('')).join('');
    const message=matches<0?'Все старты различимы. '+(chosen.size===solution.length?'Это минимум.':'Есть решение с меньшим числом узлов.'):
      'Пока совпадают старты '+signatures.indexOf(signatures[matches])+' и '+matches+'.';
    write('coverResult','Выбрано узлов — '+chosen.size+'. Разных записей — '+count+' из '+observations.length+'. '+message);
  }
  let sweep=3;
  function horizon(){
    const key=$('hzCase').value, solo=key==='solo', mark=$('hzMark').checked;
    const {history,routes}=run.horizon[key], frame=history[sweep-1];
    const solution=mark?frame.marked:frame.solution;
    const view=$('hzView').value;
    const nodes=solo?[0,1,2,3]:view==='inside'?[1]:view==='outer'?[3,6]:solution||[1,2];
    $('hzChoice').hidden=solo;
    $('hzSteps').innerHTML='Обход '+history.map(({rounds:r})=>
      '<button data-round="'+r+'" aria-pressed="'+(sweep===r)+'">'+r+'</button>').join('');
    const rows=frame.records.map((rec,j)=>nodes.map(v=>{
      const word=rec[v], cut=sweep>1?history[sweep-2].records[j][v].length:0;
      return mark?word.slice(0,cut)+'|'+word.slice(cut):word;
    }));
    const keys=rows.map(row=>row.join('/'));
    const count=new Set(keys).size;
    const grid=$('hzGrid');
    grid.style.setProperty('--columns',nodes.length);
    grid.innerHTML='<b>Старт</b>'+nodes.map(v=>'<b>№ '+(v+1)+'</b>').join('')+
      rows.map((row,j)=>{
        const same=keys.indexOf(keys[j])!==keys.lastIndexOf(keys[j]);
        return '<b>'+j+'</b>'+row.map(word=>'<span class="'+(same?'same':'')+'">'+
          (word||'∅').replace('|','<i>|</i>')+'</span>').join('');
      }).join('');
    write('hzKey',(mark?'Черта отделяет последний обход. ':'∅ означает пустой журнал. ')+
      'Оранжевым выделены совпадающие строки.');
    write('hzResult','Разных записей — '+count+' из '+rows.length+'. '+(solution?
      'Минимум по всей сети — '+solution.length+'.':'Даже всех 27 узлов недостаточно.'));
    write('hzHint',solo?'Сравните обходы 2, 3 и 4. На третьем включите отметку и посмотрите, где появилась разница.':
      'Сравните узлы 4 и 7 после первого и второго обходов. Затем выберите узел 2 и сравните пятый с шестым. На шестом включите отметку.');
    write('hzExplanation',solo?
      routes.map((path,i)=>'Старт '+i+' проходит узлы '+path.slice(0,sweep).map(v=>v+1).join(' → ')+'.').join(' ')+
      ' Показаны узлы выхода. У остальных журнал пуст.':
      'Импульсы выходят из узлов 1, 3 и 2. В контроле они пришли от 2, 1 и 3. Остальные старты перебирают все замены одного входа. За два обхода два внешних узла различают все шесть вариантов. В узле 2 после шестого обхода старты 1 и 3 дают одно слово 1100, но к концу пятого его длины были 4 и 3.');
  }
  function beat(){
    const cycle=run.selfTime.cycles[+$('beatOrbit').value];
    const step=$('beatStep'), m=cycle.bits.length;
    step.max=4*m;
    const n=+step.value, word=cycle.bits.repeat(4);
    // The local rule only reads the prefix. The replay uses the gaps separately.
    const border=[], ticks=[];
    let period;
    for(let i=0;i<word.length;i++){
      let j=border[i-1]||0;
      while(j&&word[j]!==word[i])j=border[j-1];
      if(i&&word[j]===word[i])j++;
      border.push(j);
      const p=i+1-j;
      if(i+1===n)period=p;
      if(i+1>=2*p&&(i+1)%p===0)ticks.push(i+1);
    }
    const now=ticks.includes(n), next=ticks.find(t=>t>n);
    $('beatPlus').disabled=n===4*m;
    $('beatNext').disabled=!next;
    $('beatNext').onclick=()=>{step.value=next;beat()};
    $('beatStable').onclick=()=>{step.value=2*m;beat()};
    $('beatStats').innerHTML='<span>Выходов <b>'+n+'</b></span><span>Период <b>'+period+'</b></span><span>'+(now?'Тик':'Слушает')+'</span>';
    const early=ticks.filter(t=>t<2*m&&t<=n).length;
    write('beatAudit',n<2*m?'Проверка снаружи. Ранних тиков — '+early+'. Ползунок меняет число местных выходов. Нажмите «К устойчивому ритму», затем «К тику».':
      'Проверка снаружи. Устойчивых тиков — '+(Math.floor(n/m)-1)+'. Между ними проходит '+cycle.gaps.reduce((a,b)=>a+b,0).toLocaleString('ru-RU')+' ходов сети. Сам узел видит только биты. Ранних тиков — '+early+'.');
  }
  function phase(){
    const data=run.selfTime, key=$('phaseCase').value, pair=key==='pair';
    const cycles=pair?data.pair:data.cycles;
    const [orbit,event]=pair?[0,cycles[0].bits.length-1]:data.witness.cases[+key];
    const depth=+$('phaseDepth').value;
    const history=bits=>bits.repeat(Math.ceil(depth/bits.length)).slice(-depth)+bits;
    const word=history(cycles[orbit].bits).slice(event+1,event+1+depth);
    const gaps=new Set();
    let matches=0;
    for(const cycle of cycles){
      const text=history(cycle.bits);
      cycle.gaps.forEach((gap,i)=>{
        if(text.startsWith(word,i+1)){matches++;gaps.add(gap)}
      });
    }
    write('phaseCount',depth);
    $('phaseLess').disabled=depth===1;$('phaseMore').disabled=depth===data.depth;
    $('phaseBits').innerHTML=[...word].map(bit=>'<span class="bit'+bit+'">'+bit+'</span>').join('');
    const values=[...gaps].sort((a,b)=>a-b);
    const summary=values.length<=10?values.join(', '):values.length+' вариантов от '+values[0]+' до '+values.at(-1);
    write('phaseResult','Совпавших позиций — '+matches+'. '+(values.length===1?
      'Точный интервал в ходах — '+values[0]+'.':'Возможные интервалы в ходах — '+summary+'.'));
    write('phaseWhy',pair?'В обоих циклах повторяется 100000000. Даже вся история не различает их. После последнего нуля до следующего выхода остаётся 7 или 8 ходов.':
      'Сравните А и Б при длине '+(data.depth-1)+', затем добавьте один более ранний бит. Посмотрите на начало записи слева.');
  }
  function signal(){
    const p=run.selfTime.protocol, mode=$('signalMode').value;
    const snap=mode==='snapshot', alone=mode==='alone';
    const logs=snap?p.snapshot:p[mode].code;
    const headers=snap?['Старт','Узел 2','Бит','Доставка']:['Старт','Узел 2','Бит','Ход ответа'];
    $('signalTable').innerHTML=headers.map(h=>'<b>'+h+'</b>').join('')+logs.map((word,i)=>{
      const bit=snap?p.first[i]:alone?'—':p.assisted.parity[i];
      const time=snap?p.first_arrival[i]:alone?p.alone.local_ready[i]:p.assisted.finished[i];
      return '<b>'+i+'</b><span>'+word+'</span><span>'+bit+'</span><span>'+time+'</span>';
    }).join('');
    write('signalResult',snap?'На 18-м ходу старты 1 и 3 дают одинаковое слово 1100. Первый бит узла 3 различает их. Он доставлен во всех стартах на третьем ходу.':
      'Последний ответ на ходу № '+Math.max(...(alone?p.alone.local_ready:p.assisted.finished))+'. '+
      (alone?'Узел ждёт, пока начало его записи останется возможным только у одного старта.':
        'Узел 3 передаёт 1, если первые два бита различаются, иначе 0. Узел 2 ждёт сообщение и достаточное начало своего журнала.'));
  }
  function report(){
    const {samples:s,first,timed,trigger}=run;
    $('actFrame').max=s.law.path.length-1;
    $('actAnswer').disabled=!first;
    write('actTitle',first?'Ответ на выходе № '+first:'Записи совпадают навсегда');
    write('actFinding',first?'Считаем только выходы после действия. На выходе № '+first+' слева получаем '+s.law.bits[first-1]+', справа '+s.move.bits[first-1]+'. Нажмите на бит, чтобы увидеть его на схеме.':
      'Проверили полные циклы обеих ветвей. В этом варианте ни биты встреч, ни точные моменты входов и выходов не различают миры.');
    $('actBits').innerHTML=keys.map((key,j)=>{
      const sample=s[key];
      const bits=[...sample.bits].map((bit,i)=>{
        const t=sample.times[i];
        if(!t)return '<span class="bit'+bit+'">'+bit+'</span>';
        return '<button class="bit'+bit+(i+1===first?' diff':'')+'" data-frame="'+(trigger+t-1)+'" title="Выход № '+(i+1)+' · ход '+(trigger+t)+'">'+bit+'</button>';
      }).join('');
      return '<div><b>'+titles[j]+'</b><div class="actRibbon">'+bits+'</div></div>';
    }).join('');
    write('actClock',timed?'С точными часами первое различие видно на ходе № '+timed+' после действия. Для ответа по битам часы не нужны. Нажмите «К ответу», чтобы сравнить один и тот же по счёту выход.':
      'Общий ход выбран по местным событиям. Паузы между ними не передают дополнительной информации в этом опыте.');
    write('actPeriod','После выбранного действия периоды в обходах очереди — '+s.law.period+' и '+s.move.period+'. На экране показано начало траекторий. Вывод сделан по циклам.');
    $('actReplay').hidden=false;$('actStatus').hidden=true;$('actReport').hidden=false;$('coverLab').hidden=false;
    $('actSave').disabled=false;$('actJump').disabled=false;
    $('horizonJump').disabled=false;$('horizonLab').hidden=false;
    $('phaseJump').disabled=false;$('phaseLab').hidden=false;
    packetLab.load(run.packets);
    relayLab.load(run.relays);
    $('phaseDepth').max=run.selfTime.depth;beat();phase();signal();
    horizon();cover();seek(trigger-1);
  }
  async function generate(){
    if(busy)return;
    busy=true;stop();
    const controls=[...$('actForm').elements,$('actJump'),$('horizonJump'),$('phaseJump'),$('packetJump'),$('relayJump'),$('actSave')];
    controls.forEach(el=>el.disabled=true);
    $('actStatus').hidden=false;$('actReplay').hidden=true;$('actReport').hidden=true;
    write('actStatus','Идёт расчёт…');
    try{run=await request('active',{action:$('actAction').value,event:+$('actEvent').value});report()}
    catch(e){run=null;$('coverLab').hidden=true;$('horizonLab').hidden=true;$('phaseLab').hidden=true;write('actStatus',e.message)}
    finally{busy=false;for(const el of $('actForm').elements)el.disabled=false}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('actForm').onsubmit=e=>{e.preventDefault();generate()};
    $('actPlay').onclick=play;$('actFrame').oninput=()=>{stop();compare=false;draw()};
    $('actTrigger').onclick=()=>{stop();seek(run.trigger-1)};
    $('actNext').onclick=()=>{stop();seek((+$('actFrame').value+1)%run.samples.law.path.length)};
    $('actAnswer').onclick=()=>{
      stop();compare=true;$('actFrame').value=run.trigger+run.samples.law.answerAt-1;draw();
    };
    $('actBits').onclick=e=>{if(e.target.dataset.frame!=null){stop();seek(+e.target.dataset.frame)}};
    $('actJump').onclick=()=>$('coverLab').scrollIntoView({block:'center'});
    $('horizonJump').onclick=()=>$('horizonLab').scrollIntoView({block:'center'});
    $('phaseJump').onclick=()=>$('phaseLab').scrollIntoView({block:'center'});
    $('beatOrbit').onchange=$('beatReset').onclick=()=>{$('beatStep').value=1;beat()};
    $('beatStep').oninput=beat;
    $('beatPlus').onclick=()=>{$('beatStep').stepUp();beat()};
    $('phaseCase').onchange=$('phaseDepth').oninput=phase;
    $('phaseLess').onclick=()=>{$('phaseDepth').stepDown();phase()};
    $('phaseMore').onclick=()=>{$('phaseDepth').stepUp();phase()};
    $('signalMode').onchange=signal;
    $('hzCase').onchange=()=>{
      sweep=$('hzCase').value==='solo'?3:2;
      $('hzView').value='outer';$('hzMark').checked=false;horizon();
    };
    $('hzView').onchange=$('hzMark').onchange=horizon;
    $('hzSteps').onclick=e=>{
      if(!e.target.dataset.round)return;
      sweep=+e.target.dataset.round;horizon();
      $('hzSteps').querySelector('[aria-pressed=true]').focus({preventScroll:true});
    };
    $('coverDelta').onchange=cover;
    $('coverCase').onchange=e=>{
      const next=e.target.value;
      const keep=[current,next].every(key=>key==='double'||key==='switch');
      const selected=scenario(current).nodes.map(v=>chosen.has(v));
      chosen.clear();current=next;
      if(keep)scenario(current).nodes.forEach((v,i)=>{if(selected[i])chosen.add(v)});
      cover();
    };
    $('coverTable').onclick=e=>{
      if(e.target.dataset.node==null)return;
      const v=+e.target.dataset.node;
      if(chosen.has(v))chosen.delete(v);else chosen.add(v);
      cover();$('coverTable').querySelector('[data-node="'+v+'"]').focus({preventScroll:true});
    };
    $('coverReset').onclick=()=>{chosen.clear();cover()};
    $('coverSolve').onclick=()=>{chosen.clear();scenario(current).solution.forEach(v=>chosen.add(v));cover()};
    $('actSave').onclick=()=>{
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      link.download='active-'+run.action+'-'+run.event+'.json';
      link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    };
    new ResizeObserver(draw).observe($('actMap'));generate();
  }
  return {open,stop};
})();
