'use strict';
const inheritanceLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const law=code=>code==='10'?'A + B':code==='01'?'B − A':'—';
  let focus=32;
  async function setup(refresh){
    if(!$('ihLaw').onchange){
      const demo=(a,b,audit,damage)=>{
        $('ihLaw').value='plus';$('ihA').value=a;$('ihB').value=b;
        $('ihChange').value='yes';$('ihAudit').value=audit;
        $('ihDamage').value=damage;$('ihFault').value='';
        focus=32;refresh();
      };
      $('ihTrust').onclick=()=>demo(0,0,'no','');
      $('ihTest').onclick=()=>demo(0,0,'yes','');
      $('ihVisible').onclick=()=>demo(1,3,'no','');
      $('ihBroken').onclick=()=>demo(0,0,'no','0');
      for(const id of ['ihLaw','ihA','ihB','ihChange','ihAudit','ihFault','ihPos','ihDamage'])
        $(id).onchange=()=>refresh(true);
    }
    const kind=$('ihFault').value,pos=+$('ihPos').value||30,n=kind==='low'?18:36;
    $('ihPos').parentElement.hidden=!kind;
    $('ihPos').innerHTML=Array.from({length:n},(_,i)=>'<option>'+(i+1)+'</option>').join('');
    $('ihPos').value=Math.min(pos,n);
    const fault=kind?(kind==='low'?36:0)+Number($('ihPos').value)-1:null;
    const initial=focus;focus=null;
    const run=await request('inheritance',{a:+$('ihA').value,b:+$('ihB').value,
      minus:$('ihLaw').value==='minus',change:$('ihChange').value==='yes',
      audit:$('ihAudit').value==='yes',fault,
      damage:$('ihDamage').value===''?null:+$('ihDamage').value});
    return {...run,focus:initial??32,max:36,stops:[[0,'Старт'],[14,'Ответ I'],[18,'Передача'],
      [19,'Новый ход'],[28,'Решение II'],[32,'Ответ II'],[36,'Итог']]};
  }

  function draw(run,t){
    const f=run.frames[t],sent=t>=18,known=t>=28,done=t>=32;
    const code=f.mail.slice(0,2),bad=sent&&law(code)==='—';
    const trust=known&&f.blind&&!f.retry;
    const truth=run.minus!==run.change?'01':'10',stale=done&&f.answer!==truth;
    const label=!sent?'Исследует I':t===18?'Передача':!known?'Наблюдает II':
      !done?(f.retry?'Проверка опытом':trust?'Доверие':'Проверка по записи'):
      trust?'Принято на веру':f.invalid?'Повреждение':f.changed?'Смена обнаружена':'Подтверждено';
    write('logicTitle','Когда пора перепроверить знание?');
    write('logicTime','Шаг '+t+' / 36');write('logicState',label);
    const card=(name,value)=>'<div>'+name+'<strong>'+value+'</strong></div>';
    const part=(s,start,offset,active)=>[...s].map((bit,i)=>{
      const seen=t>start+i,err=seen&&run.fault===offset+i;
      return '<span class="'+(!seen?'wait':err?'fault':bit==='1'?'good':'')+
        (active&&i>=11&&i<14?' vote':'')+'" title="Отсчёт '+(start+i+1)+(err?' · ошибка':'')+'">'+
        (seen?bit:'·')+'</span>';
    }).join('');
    const post=sent?'<em class="'+(bad?'ihBad':'')+'">'+code+'</em> '+f.mail.slice(2):'· · · ·';
    $('inheritScene').innerHTML='<div class="ihRoute">'+card('I · закон',law(f.old))+
      '<span>→</span>'+card('Сообщение',post)+'<span>→</span>'+card('II · закон',law(f.answer))+'</div>'+
      '<div class="readLabel">I · шаги 1–18</div><div class="expSlots"><b>B₁</b>'+
      part(run.high.slice(0,18),0,0,f.first)+'<b>B₀</b>'+part(run.low,0,36,false)+'</div>'+
      '<div class="readLabel">II · шаги 19–36</div><div class="expSlots"><b>B₁</b>'+
      part(run.high.slice(18),18,18,f.retry)+'</div>'+
      '<div class="expHint">Лента ('+f.tape.join(', ')+') · '+(sent?'в сообщении сначала закон, затем чётность A и B':'передача на шаге 18')+'</div>';
    write('logicLegend',done?'Ответ II · '+law(f.answer)+'　Факт · '+law(truth):
      known?(f.retry?'Проверяем закон опытом':trust?'Принимаем ответ I':'Закон виден по записи'):
      sent?(bad?'Код повреждён':'Получено · '+law(code)):t>=14?'Первый выяснил закон':'Первый изучает ленту');
    const finding=!sent?'Первый наблюдатель восстанавливает старт и выясняет закон. К концу своего окна он оставит второму четыре бита.':
      !known?(bad?'Вместо 10 или 01 пришло '+code+'. Старый ответ потерян. Второй наблюдатель всё ещё может установить действующий закон.':
        'Второй наблюдатель знает чётность исходных чисел. Он проверит закон по десяти новым показаниям старшего бита B.'):
      !done?(f.retry?'Оба закона объясняют запись. Второй наблюдатель временно переключает младший бит A.':
        trust?'Здесь оба закона дают одни и те же показания. Второй принимает полученный ответ без опыта.':
        'Чётности и свежих показаний достаточно. Переключать бит A не требуется.'):
      stale?'Закон сменился, но даже полная лента выглядит по-прежнему. Мы видим, что ответ устарел. Второй наблюдатель этого не знает. Включите проверку, сохранив тот же старт.':
      f.invalid?'Действующий закон установлен. По повреждённому сообщению нельзя узнать, менялся ли он.':
      f.changed?(f.retry?'Повторный опыт выявил скрытую смену закона.':'Свежие показания опровергли старый закон. Повторный опыт не понадобился.'):
      trust?'Ответ верен, хотя у второго наблюдателя нет независимого подтверждения.':'Проверка подтвердила переданный закон.';
    write('logicFinding',finding);
    write('logicExplain','Факт виден только нам. Два наблюдателя работают в одной очереди. Подчёркнуты три чтения после вмешательства, оранжевым отмечена ошибка.');
    write('logicSubtitle','Решения наблюдателей');
    const explain=f.retry?(t<35?'Второе переключение вернёт ленту на её траекторию перед переходом 35.':'Лента вернулась на траекторию. Оба ответа сохранены.'):'Второй читает один разряд. Первую запись он не видит.';
    $('logicDetails').innerHTML='<div class="expCards">'+card('Первый',t<10?'—':f.first?'Провести опыт':'Читать')+
      card('Второй',!known?'—':f.retry?'Повторить опыт':trust?'Довериться':'Проверить запись')+
      card('Канал',!sent?'—':bad?'Сбой':'Код принят')+'</div><p>'+explain+'</p>'+
      (known&&f.blind&&!bad?'<button class="small" id="ihSwitch">'+(run.audit?'Довериться сообщению':'Перепроверить опытом')+'</button>':'');
    if($('ihSwitch'))$('ihSwitch').onclick=()=>{
      $('ihAudit').value=run.audit?'no':'yes';$('ihAudit').onchange();
    };
  }
  return {setup,draw};
})();
