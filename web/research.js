'use strict';
const researchLab=(()=>{
  let movement,race,study,timer,inited=false,moveBusy=false,raceBusy=false;
  const colors=['#ffb566','#4ee1ca','#b698fc'];
  const names={shared:'Общая очередь',separate:'Раздельно',dummy:'На месте'};
  const n=(v,d=3)=>v==null?'—':v.toLocaleString('ru-RU',{maximumFractionDigits:d});
  const letter=i=>'ABC'[i];
  const save=(data,name)=>{
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));
    a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  function stop(){
    clearInterval(timer);timer=null;
    $('movePlay').innerHTML=icon('play');$('movePlay').title='Воспроизвести';
  }
  function drawMotion(){
    if(!movement||$('geometry').hidden||$('motionLab').hidden)return;
    const dim=setup($('moveMap'));if(!dim)return;
    const {w,h,c}=dim,mode=$('moveMode').value;
    const start=movement.route[0],k=+$('moveFrame').value;
    const [event,node,home,away,ref,count,steps]=k?movement.runs[mode].trace[k-1]:['start',start,start,start,0,0,0];
    $('moveStatus').textContent=({start:'Старт',ref:'Домашний импульс',clock:'Импульс в пути',move:'Переход',wait:'Пустая операция'})[event]+' · узел № '+(node+1);
    $('homeTicks').textContent=ref;$('awayTicks').textContent=count;
    $('moveStep').textContent=(mode==='dummy'?'Пропуски':'Шаги')+' · '+steps+' / '+(movement.route.length-1);
    const scale=Math.min((w-42)/14,(h-40)/7/Math.sqrt(3));
    const pos=movement.cells.map(([x,t])=>[w/2+(x-t)*scale,h/2+(t-3.5)*Math.sqrt(3)*scale]);
    const line=(path,color,width)=>{
      c.lineJoin=c.lineCap='round';c.lineWidth=width;c.strokeStyle=color;c.beginPath();
      path.forEach((v,i)=>i?c.lineTo(...pos[v]):c.moveTo(...pos[v]));c.stroke();
    };
    const dot=(v,r,color,ring=false)=>{
      c.beginPath();c.arc(...pos[v],r,0,Math.PI*2);
      if(ring){c.strokeStyle=color;c.lineWidth=2;c.stroke()}else{c.fillStyle=color;c.fill()}
    };
    movement.edges.forEach(edge=>line(edge,'#475375',1.6));
    line(movement.route,'#a18ae0',2.4);
    if(steps&&mode!=='dummy')line(movement.route.slice(0,steps+1),'#fff',3);
    pos.forEach((_,i)=>dot(i,3.8,'#8e98b8'));
    line(movement.loops[start],colors[1],3);
    c.setLineDash([5,4]);line(movement.loops[node],colors[0],3);c.setLineDash([]);
    dot(start,12,colors[1],true);dot(node,9,colors[0],true);
    dot(home,6,colors[1]);dot(away,4,colors[0]);
  }
  function resetPlayback(){
    if(!movement)return;
    stop();const s=$('moveFrame');
    s.max=movement.runs[$('moveMode').value].trace.length;s.value=Math.ceil(+s.max/2);drawMotion();
  }
  async function move(){
    if(moveBusy)return;
    moveBusy=true;stop();
    const data={p:+$('motionProb').value,laps:+$('motionLaps').value,channel:+$('motionChannel').value,
      seed:+$('motionSeed').value,reverse:!!+$('motionReverse').value};
    for(const el of $('motionForm').elements)el.disabled=true;
    try{
      movement=await request('motion',data);
      const {runs,limit}=movement;
      $('moveHeadline').textContent='Кругов — '+movement.laps+'. Пройдено связей — '+runs.shared.moves+'. В контроле на месте столько же пустых действий.';
      $('moveResults').innerHTML=Object.entries(runs).map(([m,r])=>'<tr><td>'+names[m]+'</td><td>'+r.home+'</td><td>'+r.beats+'</td><td>'+n(r.ratio)+'</td></tr>').join('');
      $('moveResult').textContent='При большом числе кругов ожидаем '+n(limit)+' в общей очереди и 1 при раздельном обслуживании. '+
        (JSON.stringify(runs.shared.meetings)===JSON.stringify(runs.dummy.meetings)?'С неподвижным контролем совпали все сверки.':'Показания разошлись.');
      $('motionSave').disabled=false;resetPlayback();series();
    }catch(e){notify(e.message)}
    finally{moveBusy=false;for(const el of $('motionForm').elements)el.disabled=false}
  }
  function series(){
    if(!study)return;
    $('moveSeries').innerHTML=study.motion.rows.map(r=>'<div class="moveSample '+(movement?.p===r.p?'active':'')+'"><b>'+r.p+'%</b><div>'+
      ['shared','separate'].map(m=>'<div><span style="width:'+r.pooled[m]*85+'%"></span><small>'+n(r.pooled[m])+'</small></div>').join('')+'</div></div>').join('');
  }
  function play(){
    if(timer){stop();return}
    if(!movement||moveBusy)return;
    const s=$('moveFrame');s.value=0;drawMotion();
    $('movePlay').innerHTML=icon('pause');$('movePlay').title='Пауза';
    timer=setInterval(()=>{
      s.stepUp(Math.ceil(+s.max/400));drawMotion();if(s.value===s.max)stop();
    },Math.min(450,Math.max(28,9500/+s.max)));
  }
  function drawRace(){
    if(!race||$('raceLab').hidden||$('geometry').hidden)return;
    const dim=setup($('racePlot'));if(!dim)return;
    const {w,h,c}=dim,chosen=race.chosen;
    const k=+$('raceFrame').value,last=+$('raceFrame').max;
    const events=race.events.slice(0,last),top=Math.max(...events[last-1].slice(2));
    const x=i=>30+(w-74)*i/last,y=v=>h-29-(h-48)*v/top;
    const counts=events[k-1].slice(2);
    $('raceStatus').textContent='Возврат № '+k+' · '+counts.join(' / ');
    const from=Math.min(Math.max(k-9,0),last-17);
    $('raceTape').replaceChildren(...events.slice(from,from+17).map(([i],j)=>{
      const tag=document.createElement('button');tag.textContent=letter(i);tag.style.color=colors[i];
      tag.className=from+j+1===k?'active':'';tag.title='Возврат № '+(from+j+1);
      tag.onclick=()=>{$('raceFrame').value=from+j+1;drawRace()};return tag;
    }));
    c.font='11px Segoe UI';c.textAlign='right';
    for(let i=0;i<=4;i++){
      const v=Math.round(i*top/4);c.fillStyle='#353b54';c.fillRect(x(0),y(v),w-74,1);
      c.fillStyle='#a6b0ca';c.fillText(v,23,y(v)+4);
    }
    c.fillStyle='#ffffff0a';c.fillRect(x(chosen),10,x(last)-x(chosen),h-39);
    c.fillStyle='#c2b9ec';c.textAlign='center';c.fillText('выбор',x(chosen),h-8);c.fillRect(x(chosen),10,1,h-34);
    const labels=[];
    colors.forEach((color,i)=>{
      c.beginPath();c.moveTo(x(0),y(0));
      events.forEach((event,j)=>{c.lineTo(x(j+1),y(event[i+2]))});
      c.strokeStyle=color;c.lineWidth=2.3;c.stroke();
      labels.push({i,y:y(events[last-1][i+2])});
    });
    let bottom=0;
    for(const label of labels.sort((a,b)=>a.y-b.y)){
      bottom=Math.max(label.y,bottom+15);c.fillStyle=colors[label.i];c.fillText(letter(label.i),w-22,bottom+4);
    }
    c.fillStyle='#fff';c.fillRect(x(k),10,1,h-38);
    counts.forEach((v,i)=>{
      c.fillStyle=colors[i];c.beginPath();c.arc(x(k),y(v),4,0,Math.PI*2);c.fill();
    });
  }
  function noise(){
    if(!study)return;
    const block=+$('noiseBlock').value;
    $('noiseRows').innerHTML=study.race.seed7.map(row=>{
      const r=row.noise.find(s=>s.block===block);
      return '<tr><td>×'+row.weight+'</td><td>'+r.means.map(v=>n(v)).join(' / ')+'</td><td>'+r.estimate.map(v=>n(v,2)).join(' / ')+'</td></tr>';
    }).join('');
    const v=study.race.validation;
    const ranges=v.medians.map((_,i)=>{
      const xs=v.estimates.map(row=>row[i]);
      return letter(i)+' '+n(Math.min(...xs),2)+'–'+n(Math.max(...xs),2);
    });
    $('noiseResult').textContent='Истинные длины — 6 / 3 / 12. В 32 отдельных продолжениях с двойным весом и блоками по 8 медианы оценок — '+v.medians.map(x=>n(x,2)).join(' / ')+'. Разброс от минимума до максимума — '+ranges.join(', ')+'.';
  }
  function describeRace(){
    if(!race)return;
    const {chosen,counts,threshold,winner,weight,samples,events}=race;
    const loss=events.findIndex((e,i)=>i>=chosen&&Math.max(...e.slice(2))>e[winner+2]);
    $('raceChoice').textContent='На возврате № '+chosen+' счёт '+counts.join(' / ')+'. Выбран '+letter(winner)+'. '+
      (loss<0?'До конца записи его никто не обогнал.':'Его впервые обгоняют после выбора на возврате № '+(loss+1)+'.');
    const risk=study?.race.risks[threshold-1];
    $('raceRisk').textContent=risk?'Риск выбрать длинный контур при таком пороге — '+n(risk.probability*100,5)+' %. В 4 096 запусках таких выборов — '+(risk.observed[0]+risk.observed[2])+'.':'Риск подсчитан для порогов от 1 до 16.';
    const weights=[1,1,1];weights[winner]=weight;
    const limits=[2*weights[0]/weights[2],4*weights[1]/weights[2]];
    $('raceFate').textContent='Ожидаемое среднее число возвратов за оборот C после выбора — A × '+n(limits[0])+', B × '+n(limits[1])+'.';
    $('raceCounts').textContent='Получилось     '+[0,1].map(i=>letter(i)+' × '+n(samples.reduce((s,p)=>s+p[i],0)/samples.length)).join('     /     ');
    document.querySelectorAll('#raceThresholds button').forEach(b=>b.classList.toggle('active',+b.value===threshold));
  }
  async function raceRun(preset){
    if(raceBusy)return;
    if(preset){
      ['raceSeed','raceK','raceWeight'].forEach((id,i)=>$(id).value=preset[i]);
    }
    raceBusy=true;
    const data={threshold:+$('raceK').value,seed:+$('raceSeed').value,weight:+$('raceWeight').value};
    for(const el of $('raceForm').elements)el.disabled=true;
    try{
      race=await request('race',data);
      $('raceFrame').max=Math.max(40,race.chosen+20);
      $('raceFrame').value=race.chosen;
      $('raceSave').disabled=false;drawRace();describeRace();
    }catch(e){notify(e.message)}
    finally{raceBusy=false;for(const el of $('raceForm').elements)el.disabled=false}
  }
  function init(){
    $('motionForm').onsubmit=e=>{e.preventDefault();move()};
    $('raceForm').onsubmit=e=>{e.preventDefault();raceRun()};
    $('moveMode').onchange=resetPlayback;
    $('movePlay').onclick=play;
    $('moveFrame').oninput=()=>{stop();drawMotion()};
    $('raceFrame').oninput=drawRace;
    $('raceNext').onclick=()=>{$('raceFrame').stepUp();drawRace()};
    $('raceBack').onclick=()=>{$('raceFrame').stepDown();drawRace()};
    $('raceChosen').onclick=()=>{if(race){$('raceFrame').value=race.chosen;drawRace()}};
    $('raceClassic').onclick=()=>raceRun([7,4,1]);
    $('raceLate').onclick=()=>raceRun([33262,16,1]);
    $('raceBalance').onclick=()=>raceRun([7,4,2]);
    for(const k of [2,3,4,5,8,16,32,64]){
      const btn=document.createElement('button');btn.textContent=k;btn.value=k;
      btn.onclick=()=>{if(!raceBusy){$('raceK').value=k;$('raceForm').requestSubmit()}};
      $('raceThresholds').append(btn);
    }
    $('noiseBlock').onchange=noise;
    $('motionSave').onclick=()=>save(movement,'motion-'+movement.seed);
    $('raceSave').onclick=()=>save(race,'race-'+race.seed);
    new ResizeObserver(drawMotion).observe($('moveMap'));
    new ResizeObserver(drawRace).observe($('racePlot'));
  }
  function open(tab){
    if(!inited){init();inited=true}
    if(!study)request('clock-study').then(data=>{study=data;series();noise();describeRace()}).catch(e=>notify(e.message));
    if(tab===7){if(movement)drawMotion();else move()}
    else if(race)drawRace();else raceRun();
  }
  return {open,stop};
})();
