'use strict';
const clockLab=(()=>{
  let run,points=[],timer,ready=false,busy=false;
  const mint='#51e4c6', orange='#ffae62', violet='#b79bff';
  const num=n=>n.toLocaleString('ru-RU',{maximumFractionDigits:2});
  const symbol=i=>'ABC'[i];
  const length=i=>run.paths[i].length-1;
  function paint(positions,colors){
    const canvas=$('clockMap'), dim=setup(canvas);
    if(!dim)return;
    const {w,h,c}=dim, height=Math.max(...run.cells.map(p=>p[1]));
    const scale=Math.min(w-32,(h-32)*2/Math.sqrt(3))/(2*height);
    points=run.cells.map(([x,t])=>[w/2+(x-t)*scale,h/2+(t-height/2)*Math.sqrt(3)*scale]);
    c.lineJoin='round';c.lineCap='round';
    c.strokeStyle='#424766';c.lineWidth=1.3;c.beginPath();
    for(const [a,b] of run.edges){c.moveTo(...points[a]);c.lineTo(...points[b])}
    c.stroke();c.fillStyle='#777ba0';
    for(const p of points){
      c.beginPath();c.arc(...p,Math.min(3,scale*.46),0,2*Math.PI);c.fill();
    }
    const order=run.paths.map((_,i)=>i).sort((a,b)=>length(b)-length(a));
    const radius=Math.min(62,w*.147,h*.19);
    if(scale*2<radius*.72){
      // Magnify the observer's immediate neighbourhood in the empty corner.
      c.save();
      c.translate(radius+2,radius+2);
      c.beginPath();c.arc(0,0,radius,0,Math.PI*2);
      c.fillStyle='#1b2036';c.fill();
      c.strokeStyle='#424766';c.stroke();c.clip();
      const center=points[run.node];
      const local=v=>points[v].map((x,j)=>(x-center[j])*radius*.64/(2*scale));
      for(const i of order){
        const path=run.paths[i];
        c.strokeStyle=colors[i];c.lineWidth=2;c.beginPath();c.moveTo(0,0);
        for(const v of path.slice(1))c.lineTo(...local(v));
        c.stroke();
        c.fillStyle=colors[i];c.beginPath();
        c.arc(...local(path[positions[i]%length(i)]),4.5,0,2*Math.PI);c.fill();
      }
      c.strokeStyle='white';c.lineWidth=1.5;
      c.beginPath();c.arc(0,0,7,0,2*Math.PI);c.stroke();
      c.restore();
      c.fillStyle='#bbc3e2';c.textAlign='center';c.font='11px Segoe UI, sans-serif';
      c.fillText('Узел № '+(run.node+1),radius+2,2*radius+18);
    }
    for(const i of order){
      const path=run.paths[i];
      c.beginPath();c.moveTo(...points[run.node]);
      for(const v of path.slice(1))c.lineTo(...points[v]);
      c.strokeStyle=colors[i];c.lineWidth=2.3;c.globalAlpha=.78;c.stroke();
    }
    c.globalAlpha=1;
    const dot=(v,r,color)=>{
      c.beginPath();c.arc(...points[v],r,0,Math.PI*2);c.fillStyle=color;c.fill();
    };
    for(const i of order){
      const v=run.paths[i][positions[i]%length(i)];
      c.shadowColor=colors[i];c.shadowBlur=10;
      dot(v,5,colors[i]);c.shadowBlur=0;
    }
    c.beginPath();c.arc(...points[run.node],8,0,Math.PI*2);c.strokeStyle='white';c.lineWidth=1.7;c.stroke();
    dot(run.node,2.4,'white');
  }
  function draw(){
    if(!run||$('clockLab').hidden||$('geometry').hidden)return;
    const step=+$('clockFrame').value,known=step>=run.learned;
    const positions=run.paths.map(()=>0), arrivals=[];
    let beats=0;
    for(let k=0;k<step;k++){
      const i=run.trace[k];
      if(++positions[i]%length(i)===0){
        arrivals.push(i);
        if(k>=run.started&&i===run.clock)beats++;
      }
    }
    $('clockPhase').textContent=!known?'Поиск повторений':step<run.started?'Ожидание зонда':step<run.trace.length?'Идёт отсчёт':'Замер завершён';
    $('clockBeats').textContent=step<run.started?'—':beats;
    const colors=positions.map((_,i)=>known?(i===run.clock?mint:i===run.probe?orange:violet):[violet,'#84bcff','#e89ddb'][i]);
    $('clockPorts').replaceChildren(...positions.map((hops,i)=>{
      const row=document.createElement('div'), label=document.createElement('span');
      label.style.color=colors[i];
      label.textContent=symbol(i)+' · '+(!known?'Канал':i===run.clock?'Часы':i===run.probe?'Зонд':'Ещё один');
      row.append(label,String(Math.floor(hops/length(i))));
      return row;
    }));
    $('clockTape').replaceChildren(...arrivals.slice(-12).map(i=>{
      const tag=document.createElement('span');tag.textContent=symbol(i);tag.style.color=colors[i];return tag;
    }));
    paint(positions,colors);
  }
  function report(){
    $('clockStepC').hidden=run.paths.length<3;
    const a=run.readings,avg=a.reduce((s,n)=>s+n,0)/a.length;
    const ref=length(run.clock),probe=length(run.probe);
    const target=probe/ref*({slow:.5,fast:2}[run.mode]||1);
    $('clockTitle').textContent='Узел № '+(run.node+1)+' · первый замер';
    const stats=[['Среднее',num(avg)],['Мин. – макс.',Math.min(...a)+' – '+Math.max(...a)],['За много оборотов',num(target)]];
    $('clockStats').replaceChildren(...stats.map(([name,value])=>{
      const item=document.createElement('div'),b=document.createElement('b');
      b.textContent=value;item.append(name,b);return item;
    }));
    const max=Math.max(1,target,...a);
    $('clockBars').replaceChildren(...a.map((v,i)=>{
      const bar=document.createElement('div');
      bar.style.height=Math.max(1,100*v/max)+'%';
      bar.title='Замер № '+(i+1)+' · '+v;
      return bar;
    }));
    $('clockBars').style.setProperty('--level',100*target/max+'%');
    $('clockBars').setAttribute('aria-label','Удары по замерам: '+a.join(', '));
    const example=run.node===5&&run.size===27&&run.mode==='random'&&run.seed===7;
    $('clockHint').textContent=ref>Math.min(...run.paths.map((_,i)=>length(i)))?
      'Есть контур короче выбранного. Попробуйте увеличить порог наблюдения.':
      example?'Теперь выбран самый короткий контур. При пороге 4 лидировал другой.':
      'Всегда ли наблюдатель выбирает самый короткий контур?';
    $('clockMistake').textContent=example&&run.threshold===4?'Ждать 16 возвратов':'Пример ошибки';
    const labels={random:'Равные шансы',queue:'По очереди',fast:'Приоритет часов',slow:'Приоритет зонда'};
    $('clockResult').textContent=labels[run.mode]+'. Число замеров — '+a.length+'. При выборе часов число возвращений по каналам — '+
      run.counts.map((v,i)=>symbol(i)+' × '+v).join(', ')+'. Внешняя проверка даёт длины контуров часов и зонда '+ref+' и '+probe+
      '. Пунктир показывает предел среднего с учётом порядка доставки.'+
      (run.paths.length===2&&ref===3?' Здесь отношение длин равно расстоянию между углами сети ('+probe/ref+').':'');
    $('clockFrame').max=run.trace.length;
    seek(run.trace.length);
  }
  function stop(){
    clearInterval(timer);timer=null;
    $('clockPlay').innerHTML=icon('play');$('clockPlay').title='Воспроизвести';
  }
  function seek(k){stop();$('clockFrame').value=k;draw()}
  function play(){
    if(timer){stop();return}
    if(!run||busy)return;
    const slider=$('clockFrame');
    if(+slider.value===run.trace.length)seek(0);
    $('clockPlay').innerHTML=icon('pause');$('clockPlay').title='Пауза';
    timer=setInterval(()=>{
      slider.stepUp(Math.ceil(run.trace.length/420));draw();
      if(slider.value===slider.max)stop();
    },Math.max(24,Math.min(180,8500/run.trace.length)));
  }
  async function generate(){
    if(busy)return;
    busy=true;stop();
    const data={size:+$('clockSize').value,node:+$('clockNode').value-1,seed:+$('clockSeed').value,
      mode:$('clockMode').value,samples:+$('clockSamples').value,threshold:+$('clockThreshold').value};
    for(const el of $('clockForm').elements)el.disabled=true;
    try{
      run=await request('clock',data);report();$('clockSave').disabled=false;
    }catch(e){notify(e.message)}
    finally{busy=false;for(const el of $('clockForm').elements)el.disabled=false}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('clockForm').onsubmit=e=>{e.preventDefault();generate()};
    $('clockSize').onchange=()=>{
      $('clockNode').max=$('clockSize').value;
      if(+$('clockNode').value>+$('clockSize').value)$('clockNode').value=1;
    };
    $('clockPlay').onclick=play;
    $('clockReset').onclick=()=>seek(0);
    $('clockEnd').onclick=()=>run&&seek(run.trace.length);
    $('clockStart').onclick=()=>run&&seek(run.started);
    $('clockStepC').onclick=()=>{
      if(!run)return;
      const next=run.trace.indexOf(2,+$('clockFrame').value);
      seek(next<0?run.trace.indexOf(2)+1:next+1);
    };
    $('clockFrame').oninput=e=>seek(e.target.value);
    $('clockShuffle').onclick=()=>{
      if($('clockMode').value==='queue')$('clockMode').value='random';
      $('clockSeed').value=Math.floor(Math.random()*2147483648);
      $('clockForm').requestSubmit();
    };
    $('clockCorner').onclick=()=>{
      if(busy)return;
      $('clockNode').value=1;$('clockForm').requestSubmit();
    };
    $('clockMistake').onclick=()=>{
      if(busy)return;
      const longer=run&&run.node===5&&run.size===27&&run.mode==='random'&&run.seed===7&&run.threshold===4;
      $('clockSize').value=27;$('clockNode').max=27;$('clockNode').value=6;
      $('clockThreshold').value=longer?16:4;
      $('clockSeed').value=7;$('clockMode').value='random';
      $('clockForm').requestSubmit();
    };
    $('clockMap').onclick=e=>{
      if(!run||busy||!points.length)return;
      let best=Infinity,index=0;
      points.forEach(([x,y],i)=>{
        const d=Math.hypot(e.offsetX-x,e.offsetY-y);
        if(d<best){best=d;index=i}
      });
      if(best>18)return;
      $('clockSize').value=run.size;$('clockNode').max=run.size;
      $('clockNode').value=index+1;$('clockForm').requestSubmit();
    };
    $('clockSave').onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      a.download='clock-'+run.size+'-'+(run.node+1)+'-'+run.mode+'-'+run.seed+'-'+run.threshold+'.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    new ResizeObserver(draw).observe($('clockMap'));
    generate();
  }
  return {open,stop};
})();
