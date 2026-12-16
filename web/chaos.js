'use strict';
function drawPulsePair(canvas,labels,run,modes,frame){
  const dim=setup(canvas);if(!dim)return;
  const {c,w,h}=dim,d=Math.max(...run.cells.map(p=>p[1]));
  const scale=Math.min((w/2-26)/(2*d),(h-30)/(Math.sqrt(3)*d)),r=Math.min(6,scale*.53);
  labels.replaceChildren();
  modes.forEach((mode,j)=>{
    const k=Array.isArray(frame)?frame[j]:frame;
    const points=run.cells.map(([x,t])=>[w*(1+2*j)/4+(x-t)*scale,h/2+(t-d/2)*Math.sqrt(3)*scale]);
    const path=run.samples[mode].path,[u,v,z,hit]=path[k],pop=Array(run.size).fill(0);
    for(const [,b] of run.samples[mode].state)pop[b]++;
    for(let i=0;i<k;i++){pop[path[i][1]]--;pop[path[i][2]]++}
    function line(a,b,color,width){
      c.beginPath();c.moveTo(...points[a]);c.lineTo(...points[b]);c.lineWidth=width;c.strokeStyle=color;c.stroke();
    }
    function dot(a,rad,color,ring=false){
      c.beginPath();c.arc(...points[a],rad,0,Math.PI*2);
      if(ring){c.strokeStyle=color;c.lineWidth=1.6;c.stroke()}else{c.fillStyle=color;c.fill()}
    }
    run.ports.forEach((row,a)=>row.forEach(b=>{if(a<b)line(a,b,'#3b4669',1.25)}));
    line(u,v,'#a991fa',r*.68);line(v,z,'#fff',r*.68);
    pop.forEach((n,a)=>{
      dot(a,n?r:r*.65,n>1?'#ffb568':n?'#4ee1ca':'#596484');
      if(n>1&&r>=5){c.fillStyle='#101425';c.textAlign='center';c.font='bold 10px sans-serif';c.fillText(n,points[a][0],points[a][1]+3)}
    });
    dot(run.node-1,r+3,'white',true);dot(v,r+1.6,'#b698ff',true);
    const label=document.createElement('span');
    label.textContent=v===z?'Задержка в № '+(v+1):[u+1,v+1,z+1].join(' → ')+(hit?' · встреча':'');
    labels.append(label);
  });
}

const collisionLab=(()=>{
  let run,ready=false,busy=false,timer;
  const num=n=>n.toLocaleString('ru-RU'),pct=x=>(100*x).toFixed(2).replace('.',',')+'%';
  const modes=['free','scatter'],names=['Насквозь','С поворотом'];
  function stop(){
    clearInterval(timer);timer=null;
    $('chaosPlay').innerHTML=icon('play');$('chaosPlay').title='Воспроизвести';
  }
  function draw(){
    if(!run||$('chaosLab').hidden||$('geometry').hidden)return;
    const k=+$('chaosFrame').value;
    $('chaosStep').textContent='Передача '+(k+1)+' / 512';
    const samples=Object.fromEntries(modes.map(key=>[key,{state:run.pulses,path:run[key].path}]));
    drawPulsePair($('chaosMap'),$('chaosMoves'),{...run,samples},modes,k);
  }
  function seek(k){$('chaosFrame').value=k;draw()}
  function play(){
    if(timer||!run)return stop();
    if(+$('chaosFrame').value===511)seek(0);
    $('chaosPlay').innerHTML=icon('pause');$('chaosPlay').title='Пауза';
    timer=setInterval(()=>{const k=+$('chaosFrame').value+1;seek(k);if(k>=511)stop()},220);
  }
  function report(){
    const pair=modes.map(m=>run[m]),scores=pair.map(x=>x.score);
    $('chaosHeading').textContent=run.size+' узлов · импульсов '+run.pulses.length+' · узел № '+run.node;
    $('chaosStreams').innerHTML=pair.map(({bits,period,localPeriod},i)=>{
      const cells=[...bits.slice(0,256)].map(b=>'<i class="bit'+b+'"></i>').join('');
      return '<div><b>'+names[i]+'</b><p>'+num(bits.length)+' бит</p><div class="chaosBits">'+cells+'</div><p>'+
        (period?'Мир повторился через '+num(period)+' обх.':'За '+num(run.rounds)+' обх. мир не повторился.')+
        (localPeriod?' Период записи в битах — '+num(localPeriod)+'.':'')+'</p></div>';
    }).join('');
    $('chaosCycles').textContent='Показано до 256 первых битов. Оранжевый означает встречу, бирюзовый — одиночный выход. Мир повторился, если совпали позиции и входы всех импульсов в начале обхода.';
    const training=run.rounds===131072?'Учим правило на первых 65 536 обходах. Проверяем на следующих 65 536.':'Учим правило на первой половине каждой записи. Проверяем на второй.';
    $('chaosSplit').textContent=training+' Число проверок по мирам — '+scores.map(s=>s?num(s.test):'нет данных').join(' и ')+'.';
    const rows=['Постоянный бит','Память 1 бит','Память 4 бита','Память 8 бит','Поиск повтора'];
    $('chaosScores').innerHTML='<b>Прогноз</b><b>Насквозь</b><b>С поворотом</b>'+rows.map((name,i)=>'<span>'+name+'</span>'+scores.map(s=>{
      if(!s)return '<span>—</span>';
      const ratio=s.wins[i]/s.test;
      return '<span class="chaosBar" style="--win:'+100*ratio+'%">'+pct(ratio)+'</span>';
    }).join('')).join('');
    const s=scores[1],b=run.scatter.bits;
    $('chaosResult').textContent=s?'При поворотах память в четыре бита дала '+num(s.wins[2])+' верных прогнозов из '+num(s.test)+'. Разница с постоянным прогнозом в числе попаданий — '+(s.wins[2]-s.wins[0])+'.':'С поворотами записано слишком мало битов.';
    if(scores.includes(null))$('chaosResult').textContent+=' Прочерк означает, что узел записал меньше 32 битов.';
    const rules=s?s.rule.flatMap((bit,i)=>bit?[i.toString(2).padStart(4,'0')]:[]):[];
    $('chaosRule').textContent=s?(rules.length?'При поворотах предсказываем встречу после '+rules.join(', '):'При поворотах всегда предсказываем одиночный выход')+'. Выбранный сдвиг — '+s.lag+'.':'';
    $('chaosTheory').textContent='Если независимо и равновероятно разместить импульсы на направленных рёбрах, при выходе из этого узла шанс встречи равен '+pct(run.expected)+'. В одной записи с поворотами за весь опыт '+(b.length?'доля встреч равна '+pct((b.split('1').length-1)/b.length):'выходов нет')+'. Отдельная траектория может отличаться от среднего по всем стартам.';
    $('chaosSave').disabled=false;
    seek(0);
  }
  async function generate(){
    if(busy)return;
    busy=true;stop();
    const data={size:+$('chaosSize').value,start:$('chaosStart').value,node:+$('chaosNode').value,rounds:+$('chaosRounds').value};
    const controls=[...$('chaosForm').elements,$('chaosABC')];
    controls.forEach(el=>el.disabled=true);
    try{run=await request('chaos',data);report()}
    catch(e){notify(e.message)}
    finally{busy=false;controls.forEach(el=>el.disabled=false)}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('chaosSize').onchange=()=>{
      $('chaosNode').max=$('chaosSize').value;
      $('chaosNode').value=Math.min(+$('chaosNode').value,+$('chaosSize').value);
    };
    $('chaosABC').onclick=()=>{
      $('chaosForm').reset();$('chaosNode').max=27;$('chaosStart').value='abc';generate();
    };
    $('chaosForm').onsubmit=e=>{e.preventDefault();generate()};
    $('chaosPlay').onclick=play;
    $('chaosReset').onclick=()=>{stop();seek(0)};
    $('chaosFrame').oninput=()=>{stop();draw()};
    $('chaosNext').onclick=()=>{stop();seek((+$('chaosFrame').value+1)%512)};
    $('chaosHit').onclick=()=>{
      if(!run)return;
      stop();
      const path=run.scatter.path,k=+$('chaosFrame').value;
      for(let i=1;i<=path.length;i++){
        const j=(k+i)%path.length;
        if(path[j][3])return seek(j);
      }
      notify('На первых 512 передачах встреч нет.');
    };
    $('chaosSave').onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      a.download=['chaos',run.size,run.start,run.node,run.rounds].join('-')+'.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    new ResizeObserver(draw).observe($('chaosMap'));generate();
  }
  return {open,stop};
})();
