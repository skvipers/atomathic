'use strict';
const causesLab=(()=>{
  let run,ready=false,busy=false,timer,localSteps=[];
  const names={law:'Смена закона',move:'Перенос',queue:'Очередь',input:'Вход',control:'Без изменений'};
  const write=(id,value)=>$(id).textContent=value;
  const pair=()=>['law',run.other];
  function stop(){
    clearInterval(timer);timer=null;
    $('whyPlay').innerHTML=icon('play');$('whyPlay').title='Воспроизвести';
  }
  function draw(){
    if(!run||$('causesLab').hidden||$('geometry').hidden||$('whyReplay').hidden)return;
    const k=+$('whyFrame').value;
    write('whyStep','Передача '+(k+1)+' / '+run.samples.law.path.length);
    drawPulsePair($('whyMap'),$('whyMoves'),run,pair(),k);
  }
  function seek(k){$('whyFrame').value=k;draw()}
  function play(){
    if(!run||timer)return stop();
    const slider=$('whyFrame');
    if(slider.value===slider.max)seek(0);
    $('whyPlay').innerHTML=icon('pause');$('whyPlay').title='Пауза';
    timer=setInterval(()=>{seek(+slider.value+1);if(slider.value===slider.max)stop()},250);
  }
  function candidates(){
    if(!run)return;
    const length=+$('whyLength').value,selected=$('whySource').value;
    const target=run.samples[selected].bits.slice(0,length);
    const matches=[],unknown=[];
    $('whyList').innerHTML=Object.entries(names).map(([key,title])=>{
      const bits=run.samples[key].bits.slice(0,length);
      const n=Math.min(bits.length,target.length);
      const same=bits.slice(0,n)===target.slice(0,n);
      if(same)(n===length?matches:unknown).push(title);
      return '<div class="'+(same&&n===length?'match':'')+'"><b>'+title+'</b><code>'+(bits||'нет выходов')+'</code></div>';
    }).join('');
    write('whyMatch',(matches.length?'Подходят по записи — «'+matches.join('», «')+'». ':'')+
      (unknown.length?'Нехватка битов для сравнения у '+unknown.length+' из 5 вариантов.':'Сравнение относится к этим пяти вариантам и выбранной длине записи.'));
  }
  function traffic(item){
    if(!item)return '—';
    const [kind,p,u,w,hit]=item;
    return 'ABC'[p]+(kind==='in'?' из № '+(u+1):' в № '+(w+1)+' · '+hit);
  }
  function report(){
    const {samples:s,node,proof:p,other,first}=run;
    const path=s.law.path;
    $('whyFrame').max=path.length-1;
    localSteps=path.flatMap((_,i)=>pair().some(key=>s[key].path[i].slice(1,3).includes(node-1))?[i]:[]);
    $('whyLocal').disabled=!localSteps.length;
    write('whySwap','Перейти к узлу № '+(node===1?2:1));
    write('whyHeading','Наблюдатель № '+node+' · '+run.size+' узлов');
    write('whyRight',names[other]);
    write('whyStart',p?'Старт A, B, C по входным рёбрам '+s.control.state.map(([u,v])=>(u+1)+' → '+(v+1)).join(', ')+'. Слева отключаем повороты. Справа '+(other==='move'?'переносим A из № 15 в № 13.':'меняем порядок на C, B, A.') :
      'Два импульса на тройку. Вмешательство после 16 384 обходов, затем ещё 4 096. На карте первые 256 передач после вмешательства.');
    const n=Math.min(s.law.bits.length,s[other].bits.length);
    const same=!!p&&n>0&&!first;
    $('whyResult').querySelector('span').textContent=first?'Первое различие в бите № '+first:
      same?'Биты совпадают навсегда':n?'Совпали первые '+n+' битов':'Нет общей записи для сравнения';
    write('whyProof',p?'Периоды полных состояний в обходах очереди — '+p.periods.join(' и ')+'. Через '+path.length+
      ' передач оба мира возвращаются к своим начальным состояниям. '+(same?'За общий период все записанные биты совпали.':'С этого момента обе записи повторяются.') :
      'Здесь сравниваем до 256 местных выходов. Совпадение на таком отрезке не доказывает вечного совпадения.');
    $('whyWords').innerHTML=pair().map(key=>'<div><b>'+names[key]+'</b><div class="whyRibbon">'+
      ([...s[key].bits.slice(0,24)].map((bit,i)=>'<i class="bit'+bit+(i+1===first?' diff':'')+'">'+bit+'</i>').join('')||'нет выходов')+'</div></div>').join('');
    $('whyDetail').hidden=!p;
    if(p){
      const diff=p.firstTrafficDifference;
      write('whyTraffic','Сравнили каждую передачу за общий период. Для прихода видны имя импульса и сосед. При выходе известны имя, вход, выход и бит встречи. '+(diff?'Первое отличие на передаче № '+diff+'.':'Локальные журналы одинаковы, включая паузы.'));
      const [a,b]=p.local;
      $('whyLog').innerHTML='<b>Шаг</b><b>Смена закона</b><b>'+names[other]+'</b>'+a.map((item,i)=>item||b[i]?'<button class="small" data-step="'+i+'">'+(i+1)+'</button><span>'+traffic(item)+'</span><span>'+traffic(b[i])+'</span>':'').join('');
    }
    let clue=first?'В этом узле две причины дают разные записи.':'Паузы между местными событиями в биты не входят.';
    if(p&&node===1)clue=other==='move'?'Узел № 1 получает одинаковые импульсы в одни и те же моменты. Перейдите к узлу № 2 и сравните третий бит.':'Узел № 1 слышит одно и то же слово. Если добавить время, уже первая передача различает миры.';
    if(p&&node===2)clue='Для этой пары достаточно передать узлу № 1 один бит — результат выхода № '+first+' у его соседа. Слева это '+s.law.bits[first-1]+', справа '+s[other].bits[first-1]+'.';
    write('whyClue',clue);
    $('whyStatus').hidden=true;$('whyReplay').hidden=false;$('whyReport').hidden=false;$('whyAll').hidden=false;
    $('whySave').disabled=false;
    candidates();seek(p&&other==='move'?2:0);
  }
  function configure(){
    const trial=$('whyCase').value==='trial';
    $('whySettings').hidden=!trial;
    const max=trial?+$('whySize').value:27;
    $('whyNode').max=max;
    if(+$('whyNode').value>max)$('whyNode').value=max;
  }
  async function generate(){
    if(busy)return;
    busy=true;stop();
    const data={case:$('whyCase').value,node:+$('whyNode').value,size:+$('whySize').value,
      before:$('whyRule').value==='turn',reverse:$('whyOrder').value==='reverse',other:$('whyOther').value};
    const controls=[...$('whyForm').elements,$('whySwap')];controls.forEach(el=>el.disabled=true);
    $('whySave').disabled=true;$('whyStatus').hidden=false;write('whyStatus','Идёт сравнение…');
    $('whyReplay').hidden=true;$('whyReport').hidden=true;$('whyAll').hidden=true;
    try{run=await request('causes',data);report()}
    catch(e){run=null;write('whyStatus',e.message)}
    finally{busy=false;controls.forEach(el=>el.disabled=false)}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('whyCase').onchange=configure;$('whySize').onchange=configure;
    $('whyForm').onsubmit=e=>{e.preventDefault();generate()};
    $('whySwap').onclick=()=>{$('whyNode').value=run?.node===1?2:1;generate()};
    $('whyLength').onchange=candidates;$('whySource').onchange=candidates;
    $('whyPlay').onclick=play;$('whyReset').onclick=()=>{stop();seek(0)};
    $('whyFrame').oninput=()=>{stop();draw()};
    $('whyNext').onclick=()=>{stop();seek((+$('whyFrame').value+1)%run.samples.law.path.length)};
    $('whyLocal').onclick=()=>{stop();seek(localSteps.find(i=>i>+$('whyFrame').value)??localSteps[0])};
    $('whyLog').onclick=e=>{if(e.target.dataset.step!=null){stop();seek(+e.target.dataset.step);$('whyMap').scrollIntoView({block:'center'})}};
    $('whySave').onclick=()=>{
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      link.download=['causes',run.case,run.size,run.node,run.other,run.before?'turn':'free',run.reverse?'rev':'fwd'].join('-')+'.json';
      link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    };
    new ResizeObserver(draw).observe($('whyMap'));generate();
  }
  return {open,stop};
})();
