'use strict';
const fibonacciLab=(()=>{
  let cache,scale=1,showLast=false;
  const write=(id,value)=>$(id).textContent=value;
  const pair=(a,b)=>'('+a+', '+b+')';
  async function setup(refresh){
    if(!$('fibBits').onchange){
      for(const id of ['fibBits','fibA','fibB'])$(id).onchange=()=>refresh();
      $('fibObserver').onchange=()=>refresh(true);
      $('fibScale').onchange=()=>refresh();
      function preset(bits,a){
        $('fibBits').value=bits;
        $('fibA').value=$('fibB').value=a;
        $('fibObserver').innerHTML='';
        $('fibScale').value='sum';
        refresh();
      }
      $('fibDemo').onclick=()=>preset(5,1);
      $('fibEven').onclick=()=>preset(5,2);
      $('fibLong').onclick=()=>preset(8,1);
    }
    const bits=+$('fibBits').value,limit=2**bits-1,lap=2*bits;
    const [a,b]=['fibA','fibB'].map(id=>{
      const v=Math.max(0,Math.min(limit,Math.trunc(+$(id).value)));
      $(id).max=limit;$(id).value=v;
      return v;
    });
    const observer=$('fibObserver');
    const k=observer.options.length===bits?+observer.value:Math.max(1,bits-1);
    observer.innerHTML=Array.from({length:bits},(_,i)=>'<option value="'+(i+1)+'">'+(i+1)+(i===bits?' · все':'')+'</option>').join('');
    observer.value=k;
    const unit=$('fibScale').value==='head'?1:lap;
    const focus=cache&&cache.bits===bits&&cache.a===a&&cache.b===b&&scale!==unit?
      Math.floor(+$('logicFrame').value*scale/unit):0;
    scale=unit;
    if(!cache||cache.bits!==bits||cache.a!==a||cache.b!==b)cache=await request('fibonacci',{bits,a,b});
    const {rows,period,observers}=cache;
    const pairs=rows.filter((_,i)=>i%lap===0);
    const overflow=pairs.findIndex(([x,y])=>x+y>limit)+1;
    const stops=[[0,'Старт'],[overflow,'Переполнение'],[observers[k-1],'Повтор у наблюдателя'],
      [period/2,'Полцикла'],[period,'Возврат']].filter(([i],j,all)=>
        Number.isInteger(i)&&(j===0||i>0)&&(j===all.length-1||i<period)&&
        !all.slice(0,j).some(([p])=>i===p&&i!==period));
    return {...cache,unit,lap,k,focus,max:period*lap/unit,pairs,
      stops:stops.sort(([x],[y])=>x-y).map(([i,label])=>[i*lap/unit,label])};
  }

  function bitmap(run,index,seek){
    const {bits,k,pairs,period,lap,unit}=run,svg=$('fibMap');
    const count=pairs.length;
    const paths=Array.from({length:bits},(_,r)=>{
      const bit=bits-1-r;
      const path=pairs.map(([,v],j)=>v>>bit&1?'M'+j+' '+r+'h1v.9h-1Z':'').join('');
      return '<path fill="'+(bit<k?'#66ead1':'#868bad')+'" d="'+path+'"/>';
    });
    svg.setAttribute('viewBox','0 0 '+count+' '+bits);
    svg.style.height=(bits*17+10)+'px';
    svg.innerHTML=paths.join('')+'<line x1="'+(index+.5)+'" x2="'+(index+.5)+'" y1="0" y2="'+bits+
      '" stroke="#ffb360" stroke-width="3" vector-effect="non-scaling-stroke"/>';
    svg.onclick=e=>{
      const rect=svg.getBoundingClientRect();
      const j=Math.min(period,Math.max(0,Math.floor(count*(e.clientX-rect.left)/rect.width)));
      seek(j*lap/unit);
    };
  }

  function sensorView(sensor){
    const {minimum,pairs,signals,signal,decoded}=sensor;
    const length=minimum-(showLast?0:1);
    const examples=signals.map((s,i)=>'<div><b>'+pair(...pairs[i])+'</b><code>'+
      s.slice(0,-1)+'<em>'+(showLast?s.at(-1):'?')+'</em></code></div>').join('');
    return '<div id="fibSensor"><h2>Если виден только старший бит B</h2>'+
      '<p>Читаем один бит перед каждым сложением. По записи <code>'+signal+'</code> восстановлены оба начальных числа <b>'+pair(...decoded)+'</b>.</p>'+
      '<p>Минимум для гарантированного восстановления любой пары на этой ширине — '+minimum+
      (minimum===2||minimum===24?' отсчёта.':' отсчётов.')+
      (minimum<signal.length?' Общий алгоритм выше берёт с запасом.':'')+' Ниже две пары с самым долгим совпадением.</p>'+
      examples+'<div class="actions"><button id="fibReveal" class="small">'+
      (showLast?'Скрыть последний бит':'Показать последний бит')+'</button><span>'+
      (showLast?'Отсчёт '+length+' отличает пары':'Совпадений подряд · '+length)+'</span></div></div>';
  }

  function draw(run,t,seek){
    const {a,b,bits,k,period,unit,lap,rows,pairs}=run;
    const step=t*unit,index=Math.floor(step/lap),inside=step%lap;
    const [x,y,pos,head]=rows[step],mask=2**k-1,limit=2**bits;
    const [u,v]=pairs[index];
    const visible=run.observers[k-1],end=index===period;
    const detail=unit===1,done=!inside;
    const columns=Array.from({length:bits},(_,i)=>bits-1-i);
    const tracks=[x,y].map((value,r)=>{
      const cells=columns.map(i=>'<span class="'+(value>>i&1?'rBit ':'')+
        (detail&&pos===i?'rHere ':'')+(i>=k?'fibDim':'')+'">'+(value>>i&1)+'</span>').join('');
      return '<div class="rTrack"><b>'+'AB'[r]+'</b>'+cells+'<strong>'+value+'</strong></div>';
    }).join('');
    write('logicTitle','Две дорожки, одна последовательность');
    write('logicTime',(detail?'Ход ':'Сложение ')+t+' / '+run.max);
    write('logicState',detail?'Перенос · '+((head>>1)&1):'Модуль · '+limit);
    const low=pair(x&mask,y&mask);
    const direction=head<4?'← К старшим разрядам':'К младшим разрядам →';
    $('fibScene').innerHTML='<div class="rHeading">'+(detail?direction:'Пара '+pair(x,y))+'</div>'+tracks+
      '<div class="fibRead">Наблюдатель видит <b>'+low+'</b></div>'+
      '<div class="fibMapTitle">Биты B за цикл · младший внизу</div>'+
      '<svg id="fibMap" role="img" aria-label="История битов B после каждого сложения" preserveAspectRatio="none"></svg>'+
      '<div class="fibTicks"><span>0</span><span>Сложение '+index+'</span><span>'+period+'</span></div>';
    bitmap(run,index,seek);
    const sum=u+v;
    write('logicLegend',end?'Полный возврат':!done?'Столбец '+(pos+1)+' из '+bits:
      u+' + '+v+' = '+sum+(sum>=limit?' → '+pairs[index+1][1]:''));
    let finding;
    if(end)finding='Обе дорожки, указатель и все входные рёбра снова в начальном состоянии.';
    else if(!done)finding='Внутри сложения биты временно меняются. Карта показывает последнюю готовую пару '+pair(u,v)+'.';
    else if(index&&index%visible===0)finding='Для наблюдателя вернулась начальная пара '+low+'. На полной ленте сейчас '+pair(x,y)+'.';
    else if(index===period/2)finding='Половина цикла. Сравните '+pair(x,y)+' с началом '+pair(a,b)+'. Изменились только старшие биты.';
    else if(index&&pairs[index-1][0]+pairs[index-1][1]>=limit)finding='При переполнении сумма уменьшилась на '+limit+'. Старую пару можно восстановить по новой.';
    else finding='Сейчас A получает прежнее B, а B получает младшие разряды суммы. Нажмите на карту, чтобы перейти к другой паре.';
    write('logicFinding',finding);
    write('logicExplain','Бирюзовые единицы видны наблюдателю, серые скрыты. Оранжевая линия отмечает текущее сложение. Граф содержит '+run.nodes.toLocaleString('ru-RU')+' узлов и '+run.pulses+' импульсов.');
    write('logicSubtitle','Как часто возвращается начальная пара');
    $('logicDetails').innerHTML='<div class="fibPeriods"><div>Полная лента<b>'+period+'</b></div><div>Наблюдатель<b>'+visible+'</b></div></div>'+
      '<p>Периоды указаны в сложениях. Один проход туда и обратно занимает '+lap+' ходов указателя. Период наблюдателя измерен на границах готовых пар.</p>'+
      '<p>Попробуйте «1 и 1» и «2 и 2». Во втором опыте младший бит всегда нулевой на границах сложений. Длина цикла сокращается вдвое.</p>'+
      sensorView(run.sensor);
    $('fibReveal').onclick=()=>{
      showLast=!showLast;
      seek(t);
      $('fibReveal').focus({preventScroll:true});
    };
  }
  return {setup,draw};
})();
