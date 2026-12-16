'use strict';
const listeningLab=(()=>{
  let run,mode=0,busy=false,timer,ready=false;
  const colors=['#ffb566','#4ee1ca','#b698fc'];
  const num=n=>n==null?'—':n.toLocaleString('ru-RU',{maximumFractionDigits:2});
  const $buttons=()=>[...$('listenModes').children];
  function stop(){
    clearInterval(timer);timer=null;
    $('listenPlay').innerHTML=icon('play');$('listenPlay').title='Воспроизвести';
  }
  function seek(k){
    stop();$('listenFrame').value=k;draw();
  }
  function view(i){
    mode=i;
    $buttons().forEach((b,j)=>b.classList.toggle('active',i===j));
    if(!run)return;
    $('listenFrame').max=i===2?run.shells.length-1:run.passive.steps[23];
    $('listenNext').textContent=i===2?'Следующий слой':'Следующий шаг C';
    seek(i===2?0:run.passive.steps[3]);
  }
  function draw(){
    if(!run||$('listenLab').hidden||$('geometry').hidden)return;
    const dim=setup($('listenMap'));if(!dim)return;
    const {w,h,c}=dim,k=+$('listenFrame').value;
    const D=Math.max(...run.cells.map(p=>p[1])),zoom=mode===0;
    const scale=Math.min((w-40)/(zoom?14:2*D),(h-38)/(Math.sqrt(3)*(zoom?7:D)));
    const points=run.cells.map(([x,t])=>[w/2+(x-t)*scale,h/2+(t-(zoom?7:D)/2)*Math.sqrt(3)*scale]);
    const line=(ids,color,width)=>{
      c.lineCap=c.lineJoin='round';c.lineWidth=width;c.strokeStyle=color;c.beginPath();
      ids.forEach((v,i)=>i?c.lineTo(...points[v]):c.moveTo(...points[v]));c.stroke();
    };
    const dot=(id,r,color,ring=false)=>{
      c.beginPath();c.arc(...points[id],r,0,Math.PI*2);
      if(ring){c.strokeStyle=color;c.lineWidth=2;c.stroke()}else{c.fillStyle=color;c.fill()}
    };
    const wave=mode===2;
    const visible=v=>!zoom||run.cells[v][1]<=7;
    for(const [a,b] of run.edges){
      if(visible(a)&&visible(b))line([a,b],wave&&Math.max(run.depth[a],run.depth[b])<=k?'#427e85':'#3e4660',1.45);
    }
    const size=Math.max(1.3,Math.min(4,scale*.5));
    points.forEach((_,v)=>{
      if(visible(v))dot(v,size,wave&&run.depth[v]<=k?(run.depth[v]===k?colors[0]:colors[1]):'#687293');
    });
    if(wave){
      $('listenHeading').textContent='Ответы из слоя '+k;
      $('listenTally').textContent='Найдено '+run.shells.slice(0,k+1).reduce((a,b)=>a+b,0)+' / '+run.size;
      $('listenCaption').textContent=k?'Новых ответов — '+run.shells[k]:'Узел № 6 отправляет первый запрос';
    }else{
      const positions=run.paths.map(()=>0);
      for(const token of run.passive.trace.slice(0,k))positions['ABC'.indexOf(token)]++;
      const path=run.paths[2],i=positions[2]%12;
      if(zoom){
        line(path,colors[2],2.7);
        if(i)line(path.slice(0,i+1),colors[1],3);
        for(const v of path.slice(1)){
          dot(v,10,v===path[i]?colors[1]:'#373051');
          c.fillStyle=v===path[i]?'#101425':'#fff';c.font='bold 11px Segoe UI';c.textAlign='center';c.textBaseline='middle';
          c.fillText(v+1,...points[v]);
        }
        dot(path[i],13,colors[1],true);
      }else{
        run.paths.forEach((p,j)=>line(p,colors[j],2.4));
        run.paths.forEach((p,j)=>dot(p[positions[j]%(p.length-1)],5,colors[j]));
      }
      $('listenHeading').textContent=zoom?'Маршрут C · фрагмент сети':'Три контура · вся сеть';
      $('listenTally').textContent='Передача '+k+' / '+$('listenFrame').max;
      $('listenCaption').textContent=(k?'Ход '+run.passive.trace[k-1]:'Старт')+'   ·   C в узле № '+(path[i]+1)+'   ·   пройдено связей '+positions[2];
    }
    dot(5,zoom?15:8,'#fff',true);
    [...$('listenRibbon').children].forEach((b,i)=>b.classList.toggle('active',!wave&&i===k-1));
  }
  function play(){
    if(timer){stop();return}
    if(!run||busy)return;
    const s=$('listenFrame');
    if(s.value===s.max)seek(0);
    $('listenPlay').title='Пауза';$('listenPlay').innerHTML=icon('pause');
    timer=setInterval(()=>{s.stepUp();draw();if(s.value===s.max)stop()},mode===2?200:250);
  }
  function report(){
    const {steps,word,trace}=run.passive;
    $('listenRibbon').replaceChildren(...Array.from(trace.slice(0,steps[11]),(v,i)=>{
      const b=document.createElement('button');b.textContent=v;b.title='Передача № '+(i+1);
      b.style.color=colors['ABC'.indexOf(v)];
      b.onclick=()=>{if(mode===2)view(0);seek(i+1)};return b;
    }));
    $('listenRoute').textContent='Маршрут по номерам узлов — '+run.paths[2].map(x=>x+1).join(' → ')+'.';
    $('listenGaps').textContent='Первая петля C. Номера передач — '+steps.slice(0,12).join(', ')+'. Нажмите любую букву, чтобы перейти к этому событию.';
    $('listenCompare').textContent='Три маршрута охватывают '+run.covered+' узлов. Первые '+word.length+' возвратов идентичны для сетей размером '+run.matches.join(', ')+'.';
    $('listenWord').textContent=word;
    const pattern='BABBABC';
    const mismatch=[...word].findIndex((v,i)=>v!==pattern[i%pattern.length]);
    $('listenLaw').textContent='При строгом порядке A → B → C узел слышал бы повтор '+pattern+'. '+
      (mismatch<0?'Эта запись совместима с правилом. Конечная запись не доказывает его единственность.':
        'Уже возврат № '+(mismatch+1)+' исключает такой порядок. Вместо '+pattern[mismatch%pattern.length]+' пришёл '+word[mismatch]+'.');
    $('listenBits').replaceChildren(...Array.from(run.bits.slice(0,128),v=>{
      const tag=document.createElement('span');tag.style.background=v==='0'?'#d58838':'#7652da';tag.title=v==='0'?'0 · A':'1 · C';return tag;
    }));
    const won=run.bits.split('1').length-1;
    $('listenCoin').textContent='За '+num(run.bits.length)+' гонок A (0) выиграл '+num(run.bits.length-won)+', C (1) — '+num(won)+' ('+num(won/run.bits.length*100)+' %). Показаны первые 128 результатов.';
    const visits=run.walk.split('X').length-1;
    $('listenEstimate').textContent=num(run.estimate);
    $('listenTotal').textContent=num(run.echo.split('+').length);
    $('listenRadius').textContent=run.shells.length-1;
    $('listenWalk').textContent='Удары B — '+num(run.beats)+', возвраты X — '+num(visits)+'. '+
      (visits?'Оценка размера — 3 × '+num(run.beats)+' / '+num(visits)+' ≈ '+num(run.estimate)+'.':'Пока недостаточно данных для оценки.');
    $('listenEcho').textContent=run.echo;
    $('listenBars').replaceChildren(...run.shells.map((v,i)=>{
      const b=document.createElement('button');b.title='Расстояние '+i+' · узлов '+v;b.setAttribute('aria-label',b.title);
      b.style.height=100*v/Math.max(...run.shells)+'%';b.onclick=()=>{view(2);seek(i);$('listenModes').scrollIntoView({block:'start'})};
      return b;
    }));
    const samples=[],volumes=[];
    for(let d=1;d<run.shells.length;d*=2){
      const pop=run.shells.slice(0,d+1).reduce((a,b)=>a+b,0);
      volumes.push(pop);
      samples.push(d+' → '+pop);
    }
    const ratio=volumes.at(-1)/volumes.at(-2);
    $('listenGrowth').textContent='Радиус → число узлов в пределах радиуса. '+samples.join(' · ')+
      '. При последнем удвоении радиуса показатель роста log₂(V(2r)/V(r)) равен '+num(Math.log2(ratio))+
      '. Это оценка на одном масштабе. Один конечный профиль не задаёт размерность однозначно.';
    $('listenSave').disabled=false;
    view(mode);
  }
  async function generate(){
    if(busy)return;
    stop();busy=true;
    const data={size:+$('listenSize').value,order:$('listenOrder').value,seed:+$('listenSeed').value,beats:+$('listenBeats').value};
    for(const el of $('listenForm').elements)el.disabled=true;
    try{run=await request('listen',data);report()}
    catch(e){notify(e.message)}
    finally{busy=false;for(const el of $('listenForm').elements)el.disabled=false}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('listenPlay').onclick=play;
    $('listenReset').onclick=()=>seek(0);
    $('listenFrame').oninput=e=>seek(e.target.value);
    $('listenNext').onclick=()=>{
      if(!run)return;
      const s=$('listenFrame');
      seek(s.value===s.max?0:mode===2?+s.value+1:run.passive.steps.find(x=>x>+s.value));
    };
    $buttons().forEach((b,i)=>b.onclick=()=>view(i));
    $('listenWave').onclick=()=>{if(run){view(2);$('listenModes').scrollIntoView({block:'start'});play()}};
    $('listenForm').onsubmit=e=>{e.preventDefault();generate()};
    $('listenOther').onclick=()=>{$('listenSeed').value=Math.floor(Math.random()*2147483648);$('listenForm').requestSubmit()};
    $('listenSave').onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      a.download='listen-'+run.size+'-'+run.seed+'-'+run.order+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    $('listenForks').innerHTML=[false,true].map(on=>'<svg viewBox="0 0 170 105" role="img" aria-label="'+(on?'С перемычкой':'Без перемычки')+'"><path stroke="#7367ab" d="M27 52H79L135 21M79 52L135 83" fill="none" stroke-width="2"/>'+(on?'<path stroke="#da812d" d="M135 21V83" stroke-width="3"/>':'')+[[27,52,1],[79,52,28],[135,21,29],[135,83,30]].map(([x,y,i])=>'<circle fill="#edeafd" cx="'+x+'" cy="'+y+'" r="14"/><text x="'+x+'" y="'+(y+4)+'" font-size="12" text-anchor="middle" fill="#5032b1">'+i+'</text>').join('')+'</svg>').join('');
    new ResizeObserver(draw).observe($('listenMap'));generate();
  }
  return {open,stop};
})();
