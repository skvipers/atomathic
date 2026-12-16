'use strict';
const memoryLab=(()=>{
  let run,ready=false,busy=false;
  const fmt=n=>n.toLocaleString('ru-RU'),signed=n=>(n>0?'+':'')+fmt(n);
  const pct=(n,total)=>(n*100/total).toFixed(2).replace('.',',')+'%';
  const write=(id,value)=>$(id).textContent=value;

  function draw(){
    if(!run||$('memoryLab').hidden||$('geometry').hidden||$('memReplay').hidden)return;
    const dim=setup($('memPlot'));if(!dim)return;
    const {w,h,c}=dim,{bits,train,trace}=run;
    const x=i=>36+(w-56)*i/bits.length,y=d=>h-26-(h-64)*d/12;
    c.font='12px Segoe UI, sans-serif';c.textAlign='right';
    for(let d=0;d<=12;d+=2){
      c.fillStyle='#b9c3df';c.fillText(d,25,y(d)+4);
      c.fillStyle='#29324c';c.fillRect(36,y(d),w-56,1);
    }
    const cut=x(train);
    c.fillStyle='#50decb10';c.fillRect(cut,30,x(bits.length)-cut,h-48);
    c.fillStyle='#657392';c.fillRect(cut,30,1,h-48);
    c.textAlign='left';c.fillStyle='#c1b2fa';c.fillText('Обучение',36,18);
    c.textAlign='right';c.fillStyle='#5be5d2';c.fillText('Проверка',w-20,18);
    c.lineJoin='round';c.lineWidth=2.2;
    c.beginPath();c.moveTo(36,y(0));
    trace.forEach(({start,depth},i)=>{
      if(i)c.lineTo(x(start),y(trace[i-1].depth));
      c.lineTo(x(start),y(depth));
    });
    c.lineTo(w-20,y(trace.at(-1).depth));
    const gradient=c.createLinearGradient(36,0,w-20,0),ratio=train/bits.length;
    gradient.addColorStop(ratio,'#b495fc');gradient.addColorStop(ratio,'#4de1cb');
    c.strokeStyle=gradient;c.stroke();
    const k=+$('memFrame').value,d=trace[Math.floor(k/run.block)].depth;
    c.fillStyle='#ffbc74';c.fillRect(x(k),30,1,h-48);
    c.beginPath();c.arc(x(k),y(d),4.5,0,Math.PI*2);c.fill();
  }
  function seek(k){
    if(!run||!run.bits.length)return;
    $('memFrame').value=k;
    const {bits,predictions,trace,block,train}=run,index=Math.floor(k/block);
    const {depth:d,start,wins}=trace[index],previous=trace[index-1]?.depth;
    write('memPosition',(k<train?'Обучение':'Проверка')+' · событие '+fmt(k+1)+' из '+fmt(bits.length)+' · глубина '+d);
    const runnerUp=Math.max(...wins.filter((_,i)=>i!==d));
    const other=previous!==d?previous:wins.findIndex((v,i)=>v===runnerUp&&i!==d);
    write('memDecision',!index?'У всех по нулю попаданий. Узел начинает с глубины 0.':
      'Перед событием '+fmt(start+1)+' у глубины '+d+' было '+fmt(wins[d])+' попаданий, у глубины '+other+' — '+fmt(wins[other])+'.'+
      (wins[d]===wins[other]?' При равенстве выбрана меньшая.':''));
    write('memPast',d?bits.slice(Math.max(0,k-d),k):'—');
    write('memGuess',predictions[k]);write('memFact',bits[k]+(predictions[k]===bits[k]?' ✓':' ×'));
    $('memFact').style.color=predictions[k]===bits[k]?'#4ee1ca':'#ffb568';
    $('memPrev').disabled=k===0;$('memNext').disabled=k+1===bits.length;
    draw();
  }
  function report(){
    const {summary:s,certificate:cert,train,test,bits,trace}=run;
    write('memCaption','Узел № '+run.node+' из '+run.size+' · '+(run.scatter?'повороты':'насквозь'));
    $('memReplay').hidden=!bits.length;$('memReport').hidden=!s;
    $('memStatus').hidden=!!s;
    write('memStatus',bits.length?'В одной из двух частей нет событий. Сравнение недоступно.':'В этом узле не было выходов. Измените старт или номер узла.');
    $('memSave').disabled=false;
    if(!bits.length)return;
    $('memFrame').max=bits.length-1;
    $('memChange').disabled=trace.every(row=>row.depth===0);
    $('memTest').disabled=!test;
    seek(test?train:0);
    if(!s)return;
    const {wins,locked,best,correct,gain,switches}=s;
    write('memSplit','До проверки узел увидел '+fmt(train)+' событий. За следующие '+fmt(test)+' он дал '+fmt(correct)+' верных прогнозов. Обучение продолжалось.');
    write('memRate',pct(correct,test));write('memDelta',signed(gain));write('memSwitches',fmt(switches));
    const delta=correct-wins[locked];
    write('memFinding','Перед проверкой лидировала глубина '+locked+'. '+
      (delta?'С переключениями верных ответов оказалось на '+fmt(Math.abs(delta))+(delta>0?' больше':' меньше')+', чем при сохранении этой глубины.':'С переключениями и при сохранении этой глубины число попаданий одинаково.'));
    write('memMargin','Второй наблюдатель с начала записи ждёт перевеса минимум в '+run.margin+' попаданий. На проверке у него '+fmt(s.cautiousHits)+' верных ответов ('+pct(s.cautiousHits,test)+'). Число смен глубины — '+fmt(s.cautiousSwitches)+'.');
    const rows=[['С выбором',correct],...wins.map((n,d)=>['Глубина '+d,n])];
    $('memScores').innerHTML='<b>Прогноз</b><b>Точность</b><b>Попадания</b>'+rows.map(([name,n],i)=>
      '<span>'+name+'</span><span class="memBar '+(!i?'adaptive':i===best+1?'top':'')+'" style="--pct:'+100*n/test+'%">'+pct(n,test)+'</span><span>'+fmt(n)+'</span>').join('');
    const leaders=wins.flatMap((n,d)=>n===wins[best]?[d]:[]);
    write('memBest','Максимум среди фиксированных глубин на этой проверке — '+pct(wins[best],test)+'. '+
      (leaders.length>1?'Его достигли глубины ':'Его достигла глубина ')+leaders.join(', ')+'. Это известно только после проверки. Для всех глубин счётчики обновлялись одинаково.');
    $('memProof').hidden=!cert;$('memProof').open=!!cert;
    if(cert){
      const conflict=cert.conflict?'После '+cert.conflict+' возможны оба ответа. ':cert.depth?'Без предыдущих битов возможны оба ответа. ':'Бит всегда одинаков. ';
      write('memProofText','За полный цикл мира узел повторяет слово '+cert.word+'. '+conflict+
        'При глубине '+cert.depth+' все фазы уже дают однозначные продолжения. Это минимум для правила, которое видит только последние биты.');
      write('memRules',Object.entries(cert.rule).map(([k,v])=>(k||'∅')+' → '+v).join('   ·   '));
    }
  }
  async function generate(){
    if(busy)return;
    busy=true;
    const input={size:+$('memSize').value,node:+$('memNode').value,start:$('memStart').value,
      scatter:$('memRule').value==='turn',reverse:$('memOrder').value==='reverse',
      extension:$('memCheck').value==='extension',check:Number($('memCheck').value)||65536};
    const controls=[...$('memForm').elements,$('memControl')];
    controls.forEach(el=>el.disabled=true);
    $('memSave').disabled=true;
    $('memStatus').hidden=false;$('memReplay').hidden=true;$('memReport').hidden=true;
    write('memStatus','Наблюдатель учится…');write('memCaption','');
    try{run=await request('memory',input);report()}
    catch(e){run=null;write('memStatus',e.message)}
    finally{busy=false;controls.forEach(el=>el.disabled=false)}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('memForm').onsubmit=e=>{e.preventDefault();generate()};
    $('memSize').onchange=()=>{
      $('memNode').max=$('memSize').value;
      $('memNode').value=Math.min(+$('memNode').value,+$('memSize').value);
    };
    $('memControl').onclick=()=>{
      $('memForm').reset();$('memNode').max=27;$('memRule').value='free';generate();
    };
    $('memFrame').oninput=e=>seek(+e.target.value);
    $('memTest').onclick=()=>seek(run.train);
    $('memFirst').onclick=()=>seek(0);
    $('memNext').onclick=()=>seek(+$('memFrame').value+1);
    $('memPrev').onclick=()=>seek(+$('memFrame').value-1);
    $('memChange').onclick=()=>{
      const changes=run.trace.filter((row,i)=>i&&row.depth!==run.trace[i-1].depth);
      seek((changes.find(row=>row.start>+$('memFrame').value)||changes[0]).start);
    };
    $('memPlot').onclick=e=>{
      const fraction=(e.offsetX-36)/($('memPlot').clientWidth-56);
      seek(Math.max(0,Math.min(run.bits.length-1,Math.floor(fraction*run.bits.length))));
    };
    $('memSave').onclick=()=>{
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      link.download=['memory',run.size,run.node,run.start,run.scatter?'turn':'free',run.reverse?'rev':'fwd',run.warmup,run.check].join('-')+'.json';
      link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    };
    new ResizeObserver(draw).observe($('memPlot'));generate();
  }
  return {open};
})();
