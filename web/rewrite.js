'use strict';
const rewriteLab=(()=>{
  const phases=[0,1,2], write=(id,value)=>$(id).textContent=value;
  const sameEdge=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  const equal=(q,p)=>q.every((edge,i)=>sameEdge(edge,p[i]));
  const station=v=>v.startsWith('X')||/^W[012]\.0$/.test(v);
  // Reverse a sweep from its endpoint, without reading any earlier frames.
  function sweep(graph,q,mute,back=false){
    for(let n=0;n<q.length;n++){
      const j=back?q.length-1-n:n,[u,v]=back?[q[j][1],q[j][0]]:q[j],row=graph[v];
      const hit=!(mute&&station(v))&&q.some((e,i)=>i!==j&&e[1]===v);
      const w=row[(row.indexOf(u)+(hit!==back?-1:1)+row.length)%row.length];
      q[j]=back?[w,v]:[v,w];
    }
  }
  function simulate(data,words,phase,mute){
    const {graph,starts,stride}=data;
    const q=words.flatMap((word,j)=>[...word].map((b,i)=>starts[j][i][+b]));
    phase.forEach((p,k)=>q.push(['R'+k+'.'+(p+2)%3,'R'+k+'.'+p]));
    const begin=q.slice(),steps=[];
    function read(j){
      const offset=starts[j][0].some(edge=>sameEdge(q[0],edge))?0:3;
      return starts[j].map((options,i)=>{
        const k=options.findIndex(edge=>sameEdge(edge,q[offset+i]));
        if(k<0)throw Error('Слово не вернулось на вход');
        return k;
      }).join('');
    }
    do{
      const current=read(0),waiting=read(1),base=steps.length*stride;
      let probe,release;
      for(let t=1;t<=stride;t++){
        sweep(graph,q,mute);
        for(let k=0;k<3;k++)if(q[k+6][1].startsWith('O')){probe=k;release=base+t}
      }
      const after=read(0);
      steps.push({current,waiting,after,probe,release,base});
      if(steps.length>64)throw Error('Не найден возврат очереди');
    }while(!equal(q,begin));
    const max=steps.length*stride,half=steps.length/2,first=steps[0];
    const stops=[[0,'Старт'],[first.release,'Зонд'],[first.release+5,'Запись'],[stride,'Второе слово']];
    if(!mute){
      stops.push([5*stride,'5 ответов'],[6*stride,half===6?'6 ответов · инверсия':'6 ответов']);
      if(half!==6)stops.push([half*stride,'Инверсия']);
    }
    stops.push([max,'Возврат']);
    const end=begin.slice();
    for(let i=0;i<stride;i++)sweep(graph,end,mute);
    const reverse=end.slice();
    for(let i=0;i<stride;i++)sweep(graph,reverse,mute,true);
    return {words,phase,mute,stride,steps,max,begin,end,restored:equal(begin,reverse),
            stops:stops.filter(([t],i)=>!stops.slice(0,i).some(([s])=>s===t)),focus:first.release+5};
  }
  let forecast;
  function setup(data,refresh){
    const first=$('rewriteFirst'),second=$('rewriteSecond'),mute=$('rewriteMute');
    forecast=data.observer.forecast;
    if(!first.options.length){
      for(const w of new Set(data.observer.rows.map(row=>row.words[0]))){
        for(const picker of [first,second])picker.add(new Option(w,w));
      }
      $('rewritePhases').innerHTML=phases.map((_,k)=>'<div class="logicOptions"><b>W'+k+'</b>'+
        [0,1,2].map(p=>'<button class="small" data-k="'+k+'" data-p="'+p+'">'+p+'</button>').join('')+'</div>').join('');
    }
    for(const input of [first,second,mute])input.onchange=()=>refresh();
    $('rewritePhases').querySelectorAll('button').forEach(b=>{
      const k=+b.dataset.k,p=+b.dataset.p;
      b.setAttribute('aria-pressed',phases[k]===p);
      b.setAttribute('aria-label','Зонд '+k+', фаза '+p);
      b.onclick=()=>{phases[k]=p;refresh()};
    });
    function preset(a,b,focus){
      first.value=a;second.value=b;mute.checked=false;phases.splice(0,3,0,1,2);
      refresh();
      if(focus)$('logicStops').querySelector('[data-t="'+focus+'"]').click();
    }
    $('rewriteDemo').onclick=()=>preset('000','000');
    $('rewriteA').onclick=()=>preset('010','000',210);
    $('rewriteB').onclick=()=>preset('010','011',210);
    const run=simulate(data,[first.value,second.value],phases.slice(),mute.checked);
    write('logicTitle','Ответ меняет следующее слово');
    write('logicSubtitle','Сколько нужно увидеть, чтобы предсказать ответ?');
    $('logicDetails').innerHTML='<p>Выберите «Опыт А» и «Опыт Б». Первые пять выходов совпадут. Нажмите «6 ответов» и сравните продолжение. При включённой записи шести выходов всегда хватает для точного прогноза. У каждой такой истории четыре возможные начальные пары слов.</p>'+
      '<p>Зонд W0 меняет операцию, W1 и W2 переключают одну из цифр данных. В контроле отключены только встречи записи. Сеть и начальные слова сохраняются.</p>'+
      '<p>Проверка обратимости первой операции · '+(run.restored?'восстановлены все девять исходных рёбер.':'исходные рёбра не совпали.')+' Обратный расчёт использует конечную очередь и порядок портов.</p>';
    return run;
  }
  function draw(run,t,seek){
    const {steps,stride,mute,max}=run;
    const finished=t===max,i=finished?0:Math.floor(t/stride),s=steps[i];
    const seen=steps.filter(step=>step.release<=t).map(step=>step.probe).join('');
    const active=!finished&&t>=s.release,done=active&&t>=s.release+5,bit=s.probe;
    const now=done?s.after:s.waiting;
    const bits=(word,accent)=>'<div class="rwBits">'+[...word].map((b,j)=>'<b class="'+(accent&&j===bit?'rwTarget':'')+'">'+b+'</b>').join('')+'</div>';
    const op=word=>word[0]==='0'?'Считаем единицы':'Считаем нули';
    write('logicState',finished?'Цикл завершён':'Операция '+(i+1)+' / '+steps.length);
    let html='<div class="rwFlow"><div>Сейчас'+bits(s.current,false)+'<small>'+op(s.current)+'</small></div>'+
      '<div class="rwProbe"><b>'+(active?'W'+bit:'…')+'</b><span>→</span></div>'+
      '<div>Следом'+bits(now,active&&!mute)+'<small>'+op(now)+'</small></div></div>';
    html+='<div class="rwLine">'+(finished?'Исходная пара восстановлена':!active?'Ожидание выхода':mute?'Запись отключена':done?
      'Было '+s.waiting+' → стало '+s.after:'Зонд идёт к разряду '+(bit+1))+'</div>';
    const width=steps.length===2?2:steps.length/2;
    html+='<div class="rwHistory" style="--cells:'+width+'">'+steps.map((step,j)=>
      '<button data-j="'+j+'" class="'+(step.release<=t?'rwSeen ':'')+(!finished&&j===i?'rwHere':'')+'" aria-label="Перейти к ответу '+(j+1)+'">'+(step.release<=t?step.probe:'·')+'</button>').join('')+'</div>';
    $('rewriteScene').innerHTML=html;
    $('rewriteScene').onclick=e=>{if(e.target.dataset.j!=null)seek(steps[+e.target.dataset.j].release+5)};
    const tails=Object.keys(forecast).filter(key=>key.endsWith(seen.slice(-6)));
    const guess=[...new Set(tails.map(key=>forecast[key]))].sort();
    write('logicLegend',mute?'Контроль без записи':t===max?'Девять рёбер совпали':
      guess.length===1?'Следующий ответ · '+guess[0]:'Возможны · '+guess.join(', '));
    write('logicFinding',t===max?'Полный возврат через '+steps.length+' операций. Начальная пара '+run.words.join(' и ')+'.':
      mute?'При отключённой записи оба слова сохраняются.':
      t===max/2?'Видимые ответы начинают повторяться. Все шесть битов начальной пары инвертированы.':
      !active?'Ждём ответ для '+s.current+'.':done?'Зонд W'+bit+' изменил '+['операцию','первую цифру данных','вторую цифру данных'][bit]+' следующего слова.':
      'Выход W'+bit+' на обходе '+s.release+'. Через пять обходов будет видна запись.');
    write('logicExplain',mute?'Проверяем ту же программу без влияния зондов на запись.':
      'Прогноз учитывает только видимые ответы. Нажмите ячейку, чтобы перейти к соответствующей записи.');
  }
  return {setup,draw,simulate};
})();
