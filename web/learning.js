'use strict';
const learningLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const labels={learn:'С повторными пробами',greedy:'Без повторных проб',personal:'Всегда личный вывод',relay:'Всегда пересказ'};
  const names=['пересказ','личный вывод'];
  const colors=['#5fe7c9','#ffb76f','#b7a3ff','#81b6ff'];
  let mean=true;
  async function setup(refresh){
    if(!$('lrCount').onchange){
      const demo=(count,before,after,split)=>{
        $('lrCount').value=count;$('lrBefore').value=before;$('lrAfter').value=after;
        $('lrSplit').value=split;$('lrSeed').value=1;refresh();
      };
      $('lrTrap').onclick=()=>demo(13,0,100,3);
      $('lrRise').onclick=()=>demo(128,10,90,64);
      $('lrDrop').onclick=()=>demo(128,90,10,64);
      $('lrStable').onclick=()=>demo(128,90,90,64);
      $('lrNext').onclick=()=>{$('lrSeed').value=(+$('lrSeed').value+1)%1000000;refresh(true)};
      for(const id of ['lrCount','lrBefore','lrAfter','lrSplit','lrSeed'])$(id).onchange=()=>refresh();
    }
    const count=+$('lrCount').value;
    $('lrSplit').max=count;
    const value=id=>{
      const el=$(id);
      el.value=Math.max(0,Math.min(+el.max,Math.trunc(+el.value)));
      return +el.value;
    };
    const split=value('lrSplit');
    const run=await request('learning',{before:value('lrBefore'),after:value('lrAfter'),split,count,seed:value('lrSeed')});
    const stops=[[0,'Старт'],[3,'Первые пробы']];
    if(split>3&&split<count)stops.push([split,'Граница']);
    if(count===13)stops.push([7,'Проба 7'],[11,'Проба 11']);
    stops.push([count,'Итог']);
    return {...run,focus:count,max:count,stops:stops.filter(([t],i,a)=>a.findIndex(z=>z[0]===t)===i).sort((a,b)=>a[0]-b[0])};
  }

  function draw(run,t){
    const row=run.runs.learn.trace[t-1],choice=row?.[0],history=row?.slice(1,4)||[0,0,0];
    const votes=history.reduce((a,b)=>a+b,0),nextForced=t<3||(t-2)%4===0;
    const next=Number(nextForced||votes>=2);
    const audit=i=>i<3||(i-2)%4===0;
    const fmt=v=>v.toLocaleString('ru-RU',{maximumFractionDigits:2});
    const series=Object.keys(labels),metric=mean?'mean':'errors';
    const peak=Math.max(1,...series.map(k=>run.runs[k][metric][run.count-1]));
    const x=i=>36+478*i/run.count,y=v=>155-140*v/peak;
    const plot=series.map((k,j)=>{
      const points=[[0,0],...run.runs[k][metric].slice(0,t).map((v,i)=>[i+1,v])];
      return '<polyline fill="none" stroke="'+colors[j]+'" stroke-width="'+(j===0?3:2)+'" '+
        (j>=2?'stroke-dasharray="'+(j===2?'8 4':'2 4')+'" ':'')+'points="'+points.map(([i,v])=>x(i)+','+y(v)).join(' ')+'"/>';
    }).reverse().join('');
    const svg='<svg viewBox="0 0 532 184" role="img" aria-label="Накопленные ошибки четырёх правил проверки">'+
      [0,.5,1].map(f=>'<path stroke="#35425c" d="M36 '+y(f*peak)+'H514"/><text x="30" text-anchor="end" y="'+(y(f*peak)+4)+'">'+Math.round(peak*f)+'</text>').join('')+
      (run.before!==run.after&&run.split>0&&run.split<run.max?'<path stroke="#a1aec4" stroke-dasharray="3 4" d="M'+x(run.split)+' 8V158"/>':'')+
      plot+[0,Math.floor(run.count/2),run.count].map(i=>'<text x="'+x(i)+'" text-anchor="middle" y="175">'+i+'</text>').join('')+'</svg>';
    const key=series.map((k,j)=>'<div><i style="background:'+colors[j]+'"></i>'+labels[k]+'<b>'+fmt(t?run.runs[k][metric][t-1]:0)+'</b></div>').join('');
    write('logicTitle','Как наблюдатель меняет выбор');
    write('logicTime','Раунд '+t+' / '+run.count);
    write('logicState',t?'Проверил '+names[choice]:'Память пуста');
    $('learnScene').innerHTML='<div class="lrHead"><span>Ошибки с начала серии</span><button class="small" id="lrMetric">'+
      (mean?'Показать эту серию':'Показать среднее')+'</button></div>'+svg+'<div class="lrKey">'+key+'</div>'+
      '<div class="expHint">'+(mean?'Математическое ожидание по всем возможным сериям':'Ошибки серии № '+run.seed)+
      (run.before!==run.after&&run.split>0&&run.split<run.max?' · пунктир отмечает смену риска':'')+'</div>';
    $('lrMetric').onclick=()=>{mean=!mean;draw(run,t)};
    const marks=history.map((v,i)=>'<b class="'+(i<3-t?'empty':v?'wrong':'right')+'">'+
      (i<3-t?'·':v?'×':'✓')+'</b>').join('');
    $('logicLegend').innerHTML='<div class="lrMemory">Память серии № '+run.seed+' '+marks+'</div>';
    const note=!t?'Первые три опыта проверяют личные выводы. Следующий выбор зависит от результатов.':
      (audit(t-1)?(t<=3?'Начальная проверка. ':'Плановая проба. '):'')+
      (row[4]?'Проверенное сообщение оказалось ошибочным. ':'Проверенное сообщение подтвердилось. ')+
      (choice?'Память обновлена. ':'Проверка пересказа ничего не говорит о риске личных выводов. ')+
      (t<run.count?'Далее — '+names[next]+(nextForced?' по расписанию.':'.'):
       'При продолжении следующим был бы '+names[next]+'.');
    write('logicFinding',note);
    write('logicExplain','Память хранит последние три проверки личных выводов. Два или три промаха (×) направляют следующий опыт на личный вывод. Иначе проверяется пересказ. Каждую четвёртую попытку после обучения граф принудительно проверяет личный вывод.');
    write('logicSubtitle','Решения в серии № '+run.seed);
    const chips=k=>run.runs[k].trace.map(([action],i)=>'<span class="'+(i>=t?'future':action?'self':'relay')+
      (i<t&&k==='learn'&&audit(i)?' forced':'')+'" title="Раунд '+(i+1)+'">'+(i<t?(action?'Л':'П'):'·')+'</span>').join('');
    const last=run.runs.learn.trace.slice(0,t).filter(v=>v[0]);
    const missed=last.filter(v=>v[4]).length;
    $('logicDetails').innerHTML=['learn','greedy'].map(k=>'<div class="lrLabel">'+labels[k]+' · ошибок '+(t?run.runs[k].errors[t-1]:0)+'</div><div class="lrSteps">'+chips(k)+'</div>').join('')+
      '<p>Л — проверен личный вывод, П — пересказ. Подчёркнуты плановые проверки. Ошибки пропущенного сообщения видны только нам.</p>'+
      '<p>С повторными пробами обнаружено '+missed+' ошибок в '+last.length+' проверках личных выводов'+(last.length?' ('+fmt(100*missed/last.length)+'%).':'.')+' Для решения используются только три последних результата.</p>'+
      '<p>Сайт рассчитывает переходы памяти по правилу графа. В графе проверены 13 раундов. Более длинные серии продолжают то же правило программно.</p>';
  }
  return {setup,draw};
})();