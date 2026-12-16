'use strict';
const readerLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const pair=p=>'('+p.join(', ')+')';
  let preset=null;

  async function setup(refresh,windows){
    const select=$('readerMode'),width=$('readerBits'),fault=$('readerFault');
    if(!select.onchange){
      function demo(mode,bits,a,b,pos){
        select.value=mode;
        $('readerA').value=a;$('readerB').value=b;
        preset={bits,pos};
        $('readerShort').checked=mode==='flip';
        $('readerHint').checked=false;
        refresh();
      }
      $('readerGraph').onclick=()=>demo('reader',2,3,1,6);
      $('readerLimit').onclick=()=>demo('flip',8,45,117,7);
      $('readerGap').onclick=()=>demo('delete',5,1,1,1);
      for(const id of ['readerBits','readerMode','readerA','readerB','readerFault','readerShort','readerHint'])
        $(id).onchange=()=>refresh();
    }
    const mode=select.value,internal=mode==='reader',gap=mode==='delete',lost=gap||mode==='known';
    const maxBits=internal?3:8;
    const bits=Math.min(maxBits,preset?.bits||+width.value||2);
    width.innerHTML=Array.from({length:maxBits},(_,i)=>'<option>'+(i+1)+'</option>').join('');
    width.value=bits;
    $('readerShort').parentElement.hidden=mode!=='flip';
    $('readerHint').parentElement.hidden=!gap;
    const short=mode==='flip'&&$('readerShort').checked,hint=gap&&$('readerHint').checked;
    const row=windows[bits-1];
    const count=lost?(gap?2*row.clean.length:row.detect.length):row.correct.length-Number(short);
    const pos=Math.max(lost?1:0,Math.min(count,preset?.pos??(fault.options.length?+fault.value:6)));
    preset=null;
    fault.innerHTML=(lost?'':'<option value="0">Без ошибки</option>')+
      Array.from({length:count},(_,i)=>'<option value="'+(i+1)+'">Отсчёт '+(i+1)+'</option>').join('');
    fault.value=pos;
    const [a,b]=['readerA','readerB'].map(id=>{
      const elem=$(id);
      elem.max=2**bits-1;
      elem.value=Math.min(+elem.max,Math.max(0,Math.trunc(+elem.value)));
      return +elem.value;
    });
    write('readerHelp',internal?'На ленте один бит B копируется за сложение. Импульс сбоя меняет копию. Декодер внутри графа выдаёт пару и исправленную запись.':
      gap?'У пропуска нет отметки времени. Включите подсказку о половине записи и сравните возможные пары.':
      lost?'Номер пропуска известен. На месте потерянного бита стоит вопросительный знак.':
      'Алгоритм получает только биты и ширину ленты. Попробуйте «33 или 34» и верните последний отсчёт.');
    const run=await request('fib_reader',{bits,a,b,mode,fault:pos?pos-1:null,short,hint});
    run.max=count;run.focus=count;
    run.stops=[[0,'Старт']];
    if(pos&&pos<count)run.stops.push([pos,lost?'Пропуск':'Сбой']);
    run.stops.push([count,'Ответ']);
    return run;
  }

  function strip(label,word,t,mark=-1,good=false){
    const cells=[...word].map((c,i)=>{
      const active=i<t;
      const cls=!active?'wait':i===mark?'fault':good?'good':'';
      return '<span class="'+cls+'" title="Отсчёт '+(i+1)+'">'+(active?c:'·')+'</span>';
    }).join('');
    return '<div class="readLabel">'+label+'</div><div class="readCells">'+cells+'</div>';
  }

  function draw(run,t){
    const {mode,signal,received,corrected,candidates,stats,fault,hint,max,limits}=run;
    const done=t===max,gap=mode==='delete',lost=gap||mode==='known';
    const changed=fault!=null&&t>fault;
    const incoming=mode==='known'?received.slice(0,fault)+'?'+received.slice(fault):received;
    const visible=t-Number(gap&&changed);
    write('logicTitle',stats?'Наблюдатель внутри графа':'Восстановление по одному биту B');
    write('logicTime','Отсчёт '+t+' / '+max);
    write('logicState',done?(candidates.length===1?'Пара найдена':'Есть варианты'):'Идёт запись');
    const alarm=done&&run.alarm&&stats?' · сработал сигнал ошибки':'';
    $('readerScene').innerHTML=strip('Источник · для сравнения',signal,t)+
      strip((gap?'Получено без отметки':'Принято')+alarm,incoming,visible,gap?-1:fault)+
      (done&&!corrected?'<div class="readLabel">Единственной расшифровки нет</div>':
        strip('Восстановлено',corrected||signal,done?max:0,-1,true));
    const unique=candidates.length===1;
    write('logicLegend',done?(unique?'Начало '+pair(candidates[0].pair):'Возможных пар · '+candidates.length):
      changed?(lost?'Пропущен отсчёт':'Изменена копия бита'):'Собираем запись');
    let note='Ответ появится после последнего отсчёта.';
    if(done){
      if(!unique)note=gap?'Две разные пары объясняют запись. Сообщите, в какой половине пропуск.':
        'Эту запись можно получить из разных пар, изменив один бит. Верните последний отсчёт.';
      else if(fault===null)note='Сигнал согласован с лентой. Ошибки нет.';
      else if(lost)note='Исходная история восстановлена.'+(candidates[0].places.length>1?' Точное место пропуска остаётся неизвестным.':'');
      else note='Исправлен отсчёт '+(candidates[0].places[0]+1)+'. Восстановлены оба начальных числа.';
    }
    write('logicFinding',note);
    write('logicExplain',stats?stats.nodes.toLocaleString('ru-RU')+' узлов · импульсов '+stats.pulses+
      ' · обходов очереди '+stats.sweeps+'. '+(stats.matched?'Рёбра ленты совпали с контрольным запуском.':'Лента изменилась.'):
      'Внешняя проверка. '+(gap&&hint?'Подсказка декодеру — '+(fault<max/2?'первая':'вторая')+' половина записи.':
        gap?'Декодер знает длину исходной записи.':lost?'Декодер знает точное место пропуска.':'Место инверсии скрыто от декодера.'));
    write('logicSubtitle','Какие начала подходят');
    const cards=candidates.map(c=>'<div><b>'+pair(c.pair)+'</b><span>'+
      (c.places[0]===null?'Без ошибки':(lost?'Пропуск':'Инверсия')+' · '+c.places.map(i=>i+1).join(', '))+'</span></div>').join('');
    $('logicDetails').innerHTML='<div id="readPairs">'+(done?cards:'Ожидание конца записи')+'</div>'+
      '<p>Минимум отсчётов для этой ширины ленты</p><div id="readLimits">'+
      ['Чистая запись','Обнаружить сбой','Исправить сбой'].map((s,i)=>'<div>'+s+'<b>'+[limits.clean,limits.detect,limits.correct][i]+'</b></div>').join('')+'</div>'+
      '<p>Порог обнаружения также достаточен для заполнения одного известного пропуска. '+
      (stats?'Граф рассчитан на одно окно. При новом опыте его память снова пуста.':'При неизвестном месте удаления применяются другие условия.')+'</p>';
  }
  return {setup,draw};
})();
