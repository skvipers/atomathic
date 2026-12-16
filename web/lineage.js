'use strict';
const lineageLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const law=code=>code==='10'?'A + B':'B − A';
  const names=['I','II','III'];
  const policies={trust:'Доверие',origin:'По пометке',always:'Перепроверка'};
  let focus=50,lateRate=20;
  function budget(){
    const p=lateRate/100;
    write('lnPercent',lateRate+'%');
    $('lnBars').innerHTML=[['Без пометки',25+50*p],['Проверять пересказ',100*p],
      ['Проверять личный вывод',50]].map(([name,value])=>
      '<div>'+name+'<b>'+value.toLocaleString('ru-RU',{maximumFractionDigits:1})+
      '%</b></div><div class="lnTrack"><i style="width:'+value+'%"></i></div>').join('');
    write('lnRateNote',lateRate===50?'При 50% обе группы одинаково часто ошибаются.':
      lateRate<50?'При передаче без проверки ошибки встречаются чаще. Выгоднее проверять пересказы.':'При частой поздней смене проверенный вывод чаще оказывается неверным к началу третьего окна. Выгоднее проверять его.');
  }
  async function setup(refresh){
    if(!$('lnLaw').onchange){
      const demo=(a,b,change,audit,damage)=>{
        $('lnA').value=a;$('lnB').value=b;$('lnChange').value=change;
        $('lnLaw').value='plus';$('lnFault').value='';$('lnPolicy').value='origin';
        $('lnAudit').value=audit;$('lnDamage').value=damage;focus=50;refresh();
      };
      $('lnRescue').onclick=()=>demo(0,0,'early','no','');
      $('lnExpired').onclick=()=>demo(0,0,'late','yes','');
      $('lnBroken').onclick=()=>demo(2,0,'early','no','0');
      $('lnRead').onclick=()=>demo(1,3,'both','no','');
      for(const id of ['lnA','lnB','lnLaw','lnChange','lnFault','lnPos','lnAudit','lnDamage','lnPolicy'])
        $(id).onchange=()=>refresh(true);
    }
    const kind=$('lnFault').value,pos=+$('lnPos').value||48,n=kind==='low'?18:54;
    $('lnPos').parentElement.hidden=!kind;
    $('lnPos').innerHTML=Array.from({length:n},(_,i)=>'<option>'+(i+1)+'</option>').join('');
    $('lnPos').value=Math.min(n,pos);
    const change=$('lnChange').value,selected=$('lnPolicy').value,initial=focus;
    focus=null;
    const params={a:+$('lnA').value,b:+$('lnB').value,minus:$('lnLaw').value==='minus',
      change:change==='early'||change==='both',late:change==='late'||change==='both',
      damage:$('lnDamage').value===''?null:+$('lnDamage').value,audit:$('lnAudit').value==='yes',
      fault:kind?(kind==='low'?54:0)+Number($('lnPos').value)-1:null};
    const runs=await Promise.all(Object.keys(policies).map(policy=>request('lineage',{...params,policy})));
    const run=runs.find(x=>x.policy===selected);
    return {...run,comparison:runs.map(x=>[x.policy,x.probes[2],x.answers[2]]),max:54,focus:initial??50,
      stops:[[0,'Старт'],[18,'I → II'],[32,'Ответ II'],[36,'Пометка'],[46,'Выбор III'],[50,'Ответ III'],[54,'Итог']]};
  }

  function draw(run,t){
    const done=t>=50,post=t>=36,verified=run.post[4]==='1',broken=run.post[5]==='1';
    const truth=[run.minus,run.minus!==run.change,(run.minus!==run.change)!==run.late].map(m=>m?'01':'10');
    const correct=run.answers[2]===truth[2],probe=run.probes[2];
    const current=Math.max(0,Math.ceil(t/18)-1);
    write('logicTitle','Когда стоит повторить чужой опыт?');
    write('logicTime','Шаг '+t+' / 54');write('logicState','Лента ('+run.tape[t].join(', ')+')');
    const strip=(word,k,offset)=>'<div class="expSlots"><b>'+(offset?'B₀':'B₁')+'</b>'+
      [...word].map((bit,i)=>{
        const seen=t>k*18+i,bad=seen&&run.fault===offset+k*18+i;
        const vote=!offset&&t>=k*18+10&&run.probes[k]&&i>=11&&i<14;
        return '<span class="'+(!seen?'wait':bad?'fault':bit==='1'?'good':'')+(vote?' vote':'')+
          '" title="Отсчёт '+(k*18+i+1)+(bad?' · ошибка':'')+'">'+(seen?bit:'·')+'</span>';
      }).join('')+'</div>';
    $('lineScene').innerHTML=names.map((name,k)=>{
      const step=t-k*18,ready=step>=14;
      const desc=step<=0?'Ожидает':step<10?'Читает ленту':run.probes[k]?'Проводит опыт':run.blind[k]?'Доверяет':'Проверяет запись';
      const source=run.probes[k]?'Проверил опытом':run.blind[k]?'Принял на веру':'Проверил по записи';
      return '<div class="lnRow'+(k===current?' now':'')+'"><div class="lnHead"><b>'+name+'</b><span>'+
        (ready?source:desc)+'</span><strong class="'+(ready&&run.answers[k]!==truth[k]?'stale':'')+'">'+
        (ready?law(run.answers[k]):'—')+'</strong></div>'+strip(run.high.slice(k*18,k*18+18),k,0)+
        (k===0?strip(run.low,0,54):'')+'</div>';
    }).join('')+'<div class="lnMail">II → III　'+(!post?'Передача на шаге 36':
      '<code>'+run.post.slice(0,2)+' '+run.post.slice(2,4)+' '+run.post.slice(4)+'</code> · '+
      (verified?'проверил сам':'переслал без проверки')+(broken?' · сбой на входе II':''))+'</div>';
    write('logicLegend',done?'III · '+law(run.answers[2])+'　Факт · '+law(truth[2]):
      t>=46?(probe?'III проводит опыт':run.blind[2]?'III принимает ответ II':'III проверяет по записи'):
      'Наблюдатель '+names[current]+' · '+Math.max(0,t-current*18)+' из 18 шагов');
    const note=t<18?'Первый устанавливает закон и передаёт его вместе с чётностями A и B.':
      t<36?(run.damage!==null?'Код от первого повреждён. Второй должен установить действующий закон самостоятельно.':
        'Второй сравнивает унаследованный ответ со своими показаниями. На чётной паре они совместимы с обоими законами.'):
      t<46?'Третий получил ответ, две чётности и две пометки. Он не видит прежних записей и не знает, менялся ли закон.':
      !done?(probe?'Граф временно изменил A. Три подчёркнутых показания дают голоса за один из законов.':
        run.blind[2]?'По этой ленте невозможно проверить ответ без вмешательства. Третий доверился сообщению.':'Свежих показаний хватило. Опыт не нужен.'):
      !correct?(verified?'Второй проверил закон верно. Позже закон изменился. Третий доверился точной пометке и получил устаревший ответ.':
        'Второй переслал чужой вывод, третий принял его без проверки. Текущий закон другой.'):
      run.disagreement?(verified?'Третий обнаружил расхождение с проверенным ответом второго. Закон сменился после второй проверки.':
        'Третий исправил ответ. По его данным нельзя установить, перед кем сменился закон — перед II или перед III.'):
      !run.blind[2]?'По свежей записи третий подтвердил ответ без вмешательства.':
      probe?'Третий провёл опыт и подтвердил полученный ответ.':'Ответ верен. У третьего нет независимого подтверждения.';
    write('logicFinding',note);
    write('logicExplain','Оранжевый ответ расходится с фактом в своём окне. Это видим только мы. Пометки в конце сообщения показывают личную проверку и сбой на входе II.');
    write('logicSubtitle','Три решения на одном старте');
    $('logicDetails').innerHTML='<div class="lnModes">'+run.comparison.map(([p,test,answer])=>
      '<button class="small" data-policy="'+p+'" aria-pressed="'+(run.policy===p)+'">'+policies[p]+
      '<b>'+(done?law(answer):'—')+'</b><span>'+(!done?'Ответ на шаге 50':(test?'Опыт':'Без опыта')+' · '+(answer===truth[2]?'верно':'ошибка'))+'</span></button>').join('')+
      '</div><p>Меняется только правило третьего наблюдателя при нехватке данных. Показаны записи проверенных запусков графа. Сбои чтения выделены оранжевым.</p>'+
      '<hr><h2>Кого проверять при равных затратах?</h2>'+
      '<p>Отдельный расчёт для чётных стартов с исправным каналом. Вероятность смены перед II равна 50%. Второй независимо проверяет закон в половине случаев. Третий проводит опыт в половине случаев, в остальных принимает ответ.</p>'+
      '<label>Вероятность смены перед III · <b id="lnPercent"></b><input type="range" min="0" max="100" id="lnRate" value="'+lateRate+'"></label>'+
      '<p>Доля ошибочных ответов среди принятых без опыта</p><div id="lnBars"></div><p id="lnRateNote"></p>';
    $('lnRate').oninput=()=>{lateRate=+$('lnRate').value;budget()};
    budget();
    $('logicDetails').querySelectorAll('[data-policy]').forEach(button=>button.onclick=()=>{
      $('lnPolicy').value=button.dataset.policy;$('lnPolicy').onchange();
    });
  }
  return {setup,draw};
})();
