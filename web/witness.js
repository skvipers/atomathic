'use strict';
const witnessLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const labels={normal:'Без изменений',left:'Ошибка I',right:'Ошибка II',common:'Общий сбой',law:'Вычитание B − A'};
  const label=key=>labels[key]||'Инверсия '+key[0]+' · бит '+key.slice(1);
  const pair=p=>'('+p.join(', ')+')';
  let preset='left',focus=5;
  async function setup(refresh){
    if(!$('witMode').onchange){
      const demo=(mode,n,a,b,event,t,pos=1)=>{
        $('witMode').value=mode;$('witBits').value=n;
        $('witA').value=a;$('witB').value=b;$('witPos').value=pos;
        preset=event;focus=t;refresh();
      };
      $('witJoint').onclick=()=>demo('joint',2,0,0,'left',5,5);
      $('witLaw').onclick=()=>demo('same',2,1,1,'law',6);
      $('witCommon').onclick=()=>demo('same',2,1,1,'common',1);
      $('witSlow').onclick=()=>demo('solo',8,0,77,'A1',17);
      $('witProbe').onclick=()=>demo('same',2,0,0,'law',6);
      for(const id of ['witA','witB','witBits','witMode','witEvent','witPos'])
        $(id).onchange=()=>refresh();
    }
    const mode=$('witMode').value,joint=mode==='joint',solo=mode==='solo';
    $('witBits').disabled=joint;
    if(joint)$('witBits').value=2;
    const bits=+$('witBits').value;
    const [a,b]=['witA','witB'].map(id=>{
      const el=$(id);el.max=2**bits-1;
      el.value=Math.max(0,Math.min(+el.max,Math.trunc(+el.value)));
      return +el.value;
    });
    const choices=['normal','left'];
    if(!solo)choices.push('right');
    if(!joint){
      if(!solo)choices.push('common');
      choices.push('law');
      for(const k of ['A','B'])for(let j=0;j<bits;j++)choices.push(k+j);
    }
    const selected=preset||$('witEvent').value;
    const event=choices.includes(selected)?selected:'left';
    $('witEvent').innerHTML=choices.map(k=>'<option value="'+k+'">'+label(k)+'</option>').join('');
    $('witEvent').value=event;
    $('witPos').parentElement.hidden=!['left','right','common'].includes(event);
    const pos=+$('witPos').value-1;
    const initial=focus;
    preset=focus=null;
    write('witHelp',joint?'Начальные числа скрыты от графа. В одном канале может измениться один бит. Прочитайте пять отсчётов, затем откройте шестой.':
      'Чистая предыстория задаёт ожидаемую пару. В начале опыта можно изменить один бит ленты или заменить A + B на B − A. Бит 0 — младший.');
    const run=await request('witness',{bits,a,b,mode,event,pos});
    const max=run.left.length;
    const stops=[[1,'Начало']];
    if(joint)stops.push([5,'Пять отсчётов']);
    else {
      const first=run.candidates.findIndex((r,i)=>r.length===1&&r[0]===event&&i>0)+1;
      if(first>1&&first<max)stops.push([first,'Различили']);
      if(first!==6)stops.push([6,'Шесть отсчётов']);
    }
    stops.push([max,joint?'Ответ графа':'Итог']);
    return {...run,config:{a,b,event,pos},max,focus:initial??max,stops:stops.sort((x,y)=>x[0]-y[0])};
  }

  function strip(name,word,t,ref){
    return '<div class="readLabel">'+name+'</div><div class="witBits">'+[...word].map((c,i)=>
      '<span class="'+(i>=t?'wait':ref&&ref[i]!==c?'fault':c==='1'?'good':'')+
      '" title="Отсчёт '+(i+1)+'">'+(i<t?c:'·')+'</span>').join('')+'</div>';
  }

  // Separate controlled trial starting at the same pair as the passive one.
  function probe(bits,[a,b],minus){
    const q=2**(bits-2),mask=4*q-1;
    let x=a^q,y=b,word='';
    for(let i=0;i<6;i++){
      [x,y]=[y,(minus?y-x:y+x)&mask];
      word+=y>>(bits-1);
    }
    return {word,restored:[x^q,y]};
  }

  function showProbe(run){
    const {bits,before,config}=run;
    const plus=probe(bits,before,false),minus=probe(bits,before,true);
    const actual=config.event==='law'?minus:plus;
    const answer=actual.word[0]===plus.word[0]?'сложение':'вычитание';
    $('witTrial').innerHTML='<p>Отдельный опыт без ошибок чтения. Начинаем с '+pair(before)+
      ', переключаем бит '+(bits-2)+' в A и читаем старший бит B после каждого перехода.</p>'+
      '<div class="witForecast"><span>Если A + B</span><code>'+plus.word+'</code>'+
      '<span>Если B − A</span><code>'+minus.word+'</code>'+
      '<strong>Датчик</strong><code>'+actual.word+'</code></div>'+
      '<p>Первое показание '+actual.word[0]+' означает '+answer+'. Через шесть переходов переключаем тот же бит ещё раз. Получаем '+
      pair(actual.restored)+' — туда же пришла бы лента без вмешательства. Опыт рассчитан вне графа.</p>';
  }

  function draw(run,t,seek){
    const {mode,left,right,ref,expected,candidates,stats,max,verdict}=run;
    const joint=mode==='joint',mixed=mode==='mixed',solo=mode==='solo',done=t===max;
    const matches=t===6&&run.diagnostic?run.diagnostic:t?candidates[t-1]:[],single=matches.length===1;
    const hidden=matches.includes('law')&&matches.some(k=>/^[AB]/.test(k));
    const canProbe=matches.length===2&&matches.includes('law')&&matches.includes('normal')&&
      run.before.every(v=>v%(2**(run.bits-1))===0);
    const diff=joint?right:ref;
    write('logicTitle',joint?'Кто ошибся при чтении ленты?':'Что объясняет показания?');
    write('logicTime','Отсчёт '+t+' / '+max);
    write('logicState',joint?'Два канала':'Ожидалось '+pair(run.before));
    let html=strip('I · старший бит B',left,t,diff);
    if(!solo)html+=strip('II · '+(mixed?'соседний бит B':'старший бит B'),right,t,joint?left:expected);
    html+='<div class="witNote">Оранжевым отмечены '+(joint?'расхождения каналов':'отличия от прогноза по предыстории')+'</div>';
    $('witScene').innerHTML=html;
    write('logicLegend',!t?'Ожидаем показания':joint&&done?label(verdict.channel)+' · '+pair(verdict.pair):
      single?label(matches[0]):'Осталось версий · '+matches.length);
    let note=t?'По этим данным пока подходят несколько версий.':'Запустите опыт или выберите число отсчётов.';
    if(joint&&done)note='Граф восстановил начальную пару '+pair(verdict.pair)+'. '+(verdict.channel==='normal'?'Сбоев нет.':
      'Ошибка в канале '+(verdict.channel==='left'?'I':'II')+', отсчёт '+(left.split('').findIndex((c,i)=>c!==right[i])+1)+'.');
    else if(joint&&matches.includes('left')&&matches.includes('right'))note='Датчики расходятся. Обе записи ещё могут быть верными по отдельности. Продвиньтесь на шаг.';
    else if(hidden&&matches.length===2&&candidates[max-1].length===2)
      note='Эти версии совпадают по старшему биту навсегда. '+(solo?'Добавьте второй датчик на соседнем разряде.':'Переключите второй датчик на соседний разряд.');
    else if(canProbe)note='На этой траектории оба закона дают одинаковые состояния. Попробуйте временно изменить один бит A.';
    else if(single)note=matches[0]==='normal'?'Пока всё согласуется с обычной лентой.':'В заданной модели осталась одна причина. '+label(matches[0])+'.';
    else if(!joint&&matches.includes('common'))note='Оба показания могут быть испорчены одновременно. Их согласия недостаточно.';
    write('logicFinding',note);
    write('logicExplain',joint?'В графе '+run.nodes.toLocaleString('ru-RU')+' узлов. Его ответ готов после шестого отсчёта. Промежуточные версии проверяет внешний алгоритм.':
      (run.nodes?'На шестом отсчёте версии выдаёт граф с заданной ожидаемой парой. Остальные моменты рассчитаны внешним алгоритмом. ':'Версии сравнивает внешний алгоритм. ')+
      'Наблюдатели видят только свои биты. Гипотеза об изменении ленты относится к моменту перед первым отсчётом.');
    write('logicSubtitle',run.diagnostic&&t===6?'Какие версии выдал граф':'Подходящие версии');
    const tags=matches.map(k=>'<b>'+label(k)+'</b>').join('');
    const explanation=joint?'Если ошибиться может только один датчик, нужно проверить, какая из двух записей допустима. Для двухбитной ленты двум датчикам хватает шести отсчётов. Одному для гарантированного исправления нужно одиннадцать.':
      'При обычном сложении инверсия любого бита ленты обязательно изменит показания первого датчика. Первое отличие появится не позднее отсчёта № '+stats.first+', второе — не позднее № '+stats.second+'.';
    $('logicDetails').innerHTML='<div class="witTags">'+(tags||'Нет данных')+'</div>'+
      (joint?'':'<p>Предыстория старшего бита B · <code>'+run.history+'</code></p>')+
      '<p>'+explanation+'</p>'+
      (canProbe?'<div id="witTrial" aria-live="polite"><button id="witPulse" class="small">Временно изменить бит A</button></div>':'')+
      (!joint&&!solo?'<button id="witSwitch" class="small">'+(mixed?'Оба читают старший бит':'II читает соседний бит')+'</button>':'');
    if(canProbe)$('witPulse').onclick=()=>showProbe(run);
    if($('witSwitch'))$('witSwitch').onclick=()=>{
      $('witMode').value=mixed?'same':'mixed';focus=t;
      $('witMode').onchange();
    };
  }
  return {setup,draw};
})();
