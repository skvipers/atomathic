'use strict';
const researcherLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const pair=p=>'('+p.join(', ')+')';
  const law=minus=>minus?'B − A':'A + B';
  let focus=10;
  async function setup(refresh){
    if(!$('expLaw').onchange){
      $('expPos').innerHTML=Array.from({length:18},(_,i)=>'<option>'+(i+1)+'</option>').join('');
      const demo=(a,b,minus,fault,pos,t)=>{
        $('expA').value=a;$('expB').value=b;$('expLaw').value=minus?'minus':'plus';
        $('expFault').value=fault;$('expPos').value=pos;focus=t;refresh();
      };
      $('expActive').onclick=()=>demo(0,0,true,'',1,10);
      $('expPassive').onclick=()=>demo(1,3,false,'',1,10);
      $('expEarly').onclick=()=>demo(2,0,false,'low',4,10);
      $('expLate').onclick=()=>demo(0,0,true,'high',12,14);
      for(const id of ['expLaw','expA','expB','expFault','expPos'])
        $(id).onchange=()=>refresh(true);
    }
    const kind=$('expFault').value;
    $('expPos').parentElement.hidden=!kind;
    const fault=kind?(kind==='high'?0:18)+Number($('expPos').value)-1:null;
    const initial=focus;focus=null;
    const run=await request('researcher',{a:+$('expA').value,b:+$('expB').value,
      minus:$('expLaw').value==='minus',fault});
    return {...run,focus:initial??10,max:18,stops:[[0,'Старт'],[10,'Решение'],[11,'Ход ленты'],
      [14,'Ответ'],[17,'Проверка'],[18,'Память']]};
  }

  function chart(frames,t){
    const y=v=>109-v*29;
    const point=(i,v)=>(18+26*i)+','+y(v);
    function line(key,cls){
      const xy=frames.slice(0,t+1).map((f,i)=>point(i,f[key][1])).join(' ');
      return '<polyline class="'+cls+'" points="'+xy+'"/>';
    }
    return '<svg viewBox="0 0 504 134" role="img" aria-label="Значения B после каждого перехода. Сплошная линия показывает ленту, пунктирная — ход без опыта.">'+
      [0,1,2,3].map(v=>'<text x="0" y="'+(y(v)+4)+'">'+v+'</text><path d="M18 '+y(v)+'h468"/>').join('')+
      [0,5,10,14,18].map(i=>'<text text-anchor="middle" x="'+(18+26*i)+'" y="130">'+i+'</text>').join('')+
      line('tape','expLive')+line('reference','expRef')+
      frames.slice(0,t+1).map((f,i)=>'<circle cx="'+(18+26*i)+'" cy="'+y(f.tape[1])+'" r="'+(t===i?5:3)+'"><title>Шаг '+i+' · B = '+f.tape[1]+'</title></circle>').join('')+'</svg>';
  }

  function draw(run,t){
    const f=run.frames[t],known=t>=10,active=known&&f.active,answer=f.law?law(f.law==='minus'):'—';
    const passive=known&&!active;
    const phase=!known?'Наблюдение':passive?'Без опыта':t===10?'Нужен опыт':t<=16?'Идёт опыт':'Лента восстановлена';
    write('logicTitle','Может ли граф сам выяснить закон?');
    write('logicTime','Шаг '+t+' / 18');write('logicState',phase);
    const bits=(key,offset)=>[...run[key]].map((bit,i)=>{
      const bad=i<t&&run.fault===i+offset,vote=active&&!offset&&i>=11&&i<14;
      return '<span class="'+(i>=t?'wait':bad?'fault':bit==='1'?'good':'')+(vote?' vote':'')+
        '" title="Отсчёт '+(i+1)+(bad?' · ошибка':'')+'">'+(i<t?bit:'·')+'</span>';
    }).join('');
    $('expScene').innerHTML='<div class="expKeys"><span>Лента '+pair(f.tape)+'</span><span>Без опыта '+pair(f.reference)+'</span></div>'+
      chart(run.frames,t)+'<div class="expSlots"><b>B₁</b>'+bits('high',0)+'<b>B₀</b>'+bits('low',18)+'</div>'+
      '<div class="expHint">Запись B до каждого перехода'+(run.fault!==null&&t>run.fault%18?' · оранжевый бит искажён':'')+'</div>';
    write('logicLegend',f.law?'В памяти · '+answer:passive?'По записи · '+law(f.passive):active?'Два закона совместимы':'Собрано '+t+' из 10 отсчётов');
    const note=!known?'Граф собирает показания. Десять отсчётов позволяют выбрать действие даже при одной ошибке.':
      passive?'Показания объясняет только один закон. Граф оставляет переключатели выключенными. Лента движется без вмешательства.':
      t===10?'Два закона дают одинаковую траекторию. Граф отправил импульс к переключателю младшего бита A. Сделайте ещё один шаг.':
      t<14?'Граф изменил A. Подчёркнутые показания старшего бита B дадут три голоса за закон. Для ответа хватит двух верных.':
      t<=16?'Ответ уже записан. Перед переходом 17 тот же импульс повторно переключит младший бит A.':
      'Лента вернулась на траекторию без опыта. Два выходных разряда хранят ответ, обе записи показаний остались в графе.';
    write('logicFinding',note);
    write('logicExplain','Точки показывают B после перехода. Две строки ниже — показания до перехода. Прокрутка меняет только просмотр готового запуска.');
    write('logicSubtitle','Что хранит граф');
    const cards=[['Начальная пара',known?pair(f.start):'—'],['Решение',known?(active?'Провести опыт':'Наблюдать'):'—'],['Ответ',answer]];
    let info='<div class="expCards">'+cards.map(([k,v])=>'<div>'+k+'<strong>'+v+'</strong></div>').join('')+'</div>';
    if(active&&t>=12){
      const x=f.start[0]>>1,y=f.start[1]>>1,plus=[x,y,x^y^1];
      info+='<p>Голоса по отсчётам 12–14</p><div class="witTags">'+plus.map((bit,i)=>
        '<b>'+(12+i)+' · '+(t<12+i?'—':law(+run.high[11+i]!==bit))+'</b>').join('')+'</div>';
    }
    $('logicDetails').innerHTML=info+'<p>'+run.nodes.toLocaleString('ru-RU')+' узла · '+run.pulses+
      ' импульс'+(run.pulses===51?'':'а')+' · '+run.tick+' обходов на переход. Оба числа двухбитные. Закон остаётся постоянным все 18 шагов.</p>';
  }
  return {setup,draw};
})();
