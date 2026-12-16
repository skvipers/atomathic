'use strict';
const branchLab=(()=>{
  const phases=[2,0,1],colors=['#64e5c4','#ffbf80','#a4baff'];
  const write=(id,value)=>$(id).textContent=value;
  const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  function simulate(model,words,phase,mute){
    const {graph,starts,stride}=model;
    const q=words.flatMap((w,j)=>[...w].map((b,i)=>starts[j][i][+b]));
    phase.forEach((p,k)=>q.push(['R'+k+'.'+(p+2)%3,'R'+k+'.'+p]));
    const begin=q.slice(),steps=[];
    // Identify each word by its physical slots, even for equal bit patterns.
    function addresses(){
      return starts.map(row=>{
        const j=words.findIndex((w,k)=>[...w].every((b,i)=>same(row[i][+b],q[3*k+i])));
        if(j<0)throw Error('Нарушена целостность слова');
        return j;
      });
    }
    do{
      const before=addresses(),hits=[],base=steps.length*stride,phase0=q[9][1].slice(-1);
      let probe,release;
      for(let t=1;t<=stride;t++){
        for(let i=0;i<q.length;i++){
          const [u,v]=q[i],row=graph[v],station=v.startsWith('W0.');
          const hit=!(mute&&station)&&q.some((edge,j)=>j!==i&&edge[1]===v);
          const w=row[(row.indexOf(u)+(hit?-1:1)+row.length)%row.length];
          if(hit&&station)hits.push({t:base+t,word:Math.floor(i/3),bit:i%3,node:v});
          if(w.startsWith('O')){probe=i-9;release=base+t}
          q[i]=[v,w];
        }
      }
      steps.push({base,before,after:addresses(),hits,probe,release,phase0});
      if(steps.length>18)throw Error('Не найдено возвращение очереди');
    }while(!q.every((edge,i)=>same(edge,begin[i])));
    const max=stride*steps.length,first=steps[0];
    const stops=[[0,'Старт'],[first.release,'Ответ'],[stride-1,'Выбор'],[stride,'Следующее слово'],[max,'Возврат']];
    if(first.hits.length)stops.splice(2,0,[first.hits[5].t,'6 контактов']);
    const path=steps.map(s=>'ABC'[s.before[0]]).join('');
    return {words,phase,mute,steps,path,max,stride,stops,focus:stride-1};
  }
  function setup(data,refresh){
    const mode=$('branchMode'),mute=$('branchMute');
    if(!$('branchWords').children.length){
      $('branchWords').innerHTML=[...'ABC'].map(s=>'<label>'+s+'<select id="branch'+s+'"></select></label>').join('');
      for(const [j,id] of [...'ABC'].entries()){
        const picker=$('branch'+id);
        for(let i=0;i<8;i++){const w=i.toString(2).padStart(3,'0');picker.add(new Option(w,w))}
        picker.value=['000','001','011'][j];
      }
      $('branchPhases').innerHTML=phases.map((_,k)=>'<div class="logicOptions"><b>W'+k+'</b>'+
        [0,1,2].map(p=>'<button class="small" data-k="'+k+'" data-p="'+p+'">'+p+'</button>').join('')+'</div>').join('');
    }
    const pickers=[...'ABC'].map(id=>$('branch'+id));
    for(const input of [mode,mute,...pickers])input.onchange=()=>refresh();
    $('branchPhases').querySelectorAll('button').forEach(b=>{
      const k=+b.dataset.k,p=+b.dataset.p;
      b.setAttribute('aria-pressed',phases[k]===p);
      b.setAttribute('aria-label','Зонд '+k+', фаза '+p);
      b.onclick=()=>{phases[k]=p;refresh()};
    });
    function preset(gated,words){
      mode.selectedIndex=gated;mute.checked=false;phases.splice(0,3,2,0,1);
      pickers.forEach((picker,i)=>picker.value=words[i]);refresh();
      $('logicStops').lastElementChild.click();
    }
    $('branchTrap').onclick=()=>preset(0,['000','001','111']);
    $('branchRescue').onclick=()=>preset(1,['000','001','111']);
    $('branchEqual').onclick=()=>preset(0,['000','000','000']);
    const gated=mode.selectedIndex===1;
    const run=simulate(gated?data.gated:data.plain,pickers.map(p=>p.value),phases.slice(),mute.checked);
    write('logicTitle','Кто выполнится следующим?');
    write('logicSubtitle','Почему слово B может ждать вечно');
    $('logicDetails').innerHTML='<p>Выберите «Пропустить B». При нуле два ожидающих слова меняются местами. И A, и C дают ноль, поэтому они выбирают друг друга. B остаётся в сети. Даже у трёх одинаковых слов адреса различаются.</p>'+
      '<p>«Вернуть B» сохраняет те же слова и начальные фазы. Во второй сети переход разрешён при начальной фазе 2 зонда W0. За 67 обходов фаза сдвигается на один шаг. Условный переход возможен раз в три операции.</p>'+
      '<p>На схеме показан порядок выполнения. Нажмите букву внизу, чтобы посмотреть переход. Метки A, B и C следуют за исходными тройками импульсов.</p>';
    return run;
  }
  function draw(run,t,seek){
    const {steps,words,stride,mute,max,path}=run;
    const index=Math.min(steps.length-1,Math.floor(t/stride)),s=steps[index];
    const label=j=>'ABC'[j],answered=t>=s.release,done=t===max;
    const count=s.hits.filter(h=>h.t<=t).length;
    const decided=answered&&(s.hits.length===0||count===12);
    const swap=s.before[2]===s.after[0];
    const rule=mute?'Контроль':stride===66?'При нуле':'При нуле и фазе 2';
    write('logicState',done?'Цикл завершён':'Операция '+(index+1)+' / '+steps.length);
    let svg='<svg viewBox="0 0 360 184" role="img" aria-label="Перестановка трёх адресов за одну операцию">';
    const x=i=>60+i*120;
    const text=(x,y,v,c='#bdc9e6',size=11)=>'<text x="'+x+'" y="'+y+'" text-anchor="middle" fill="'+c+'" font-size="'+size+'">'+v+'</text>';
    function card(j,i,y){
      return '<rect x="'+(x(i)-47)+'" y="'+y+'" width="94" height="32" fill="#222f49" rx="8"/>'+
        (j==null?text(x(i),y+21,'···'):text(x(i),y+21,label(j)+'  '+words[j],colors[j],15));
    }
    for(let i=0;i<3;i++){
      svg+=text(x(i),13,['Сейчас','Ближе','Дальше'][i])+card(s.before[i],i,21);
      svg+=card(decided?s.after[i]:null,i,132)+text(x(i),179,['Следом','В ожидании','В хвосте'][i]);
    }
    if(answered){
      for(const [i,j] of s.before.entries()){
        const dest=s.after.indexOf(j),a=x(i),b=x(dest);
        const progress=decided?1:count/12;
        const d='M'+a+' 53 C'+a+' 98 '+b+' 86 '+b+' 131';
        svg+='<path d="'+d+'" pathLength="100" stroke="#101627" stroke-width="8" fill="none"/>'+
          '<path d="'+d+'" pathLength="100" stroke="'+colors[j]+'" stroke-width="3" stroke-dasharray="'+(100*progress)+' 100" fill="none"/>';
        if(decided)svg+='<path d="M'+(b-5)+' 124l5 8 5-8Z" fill="'+colors[j]+'"/>';
      }
    }else svg+=text(180,96,'Ожидаем ответ '+label(s.before[0]),'#d5dff9',14);
    $('branchScene').innerHTML='<div class="branchRule">'+rule+' · фаза W0 в начале '+s.phase0+'</div>'+svg+'</svg>'+
      '<div class="branchPath">'+steps.map((step,i)=>'<button data-idx="'+i+'" style="--addr:'+(t>=step.base?colors[step.before[0]]:'#808ea9')+'" class="'+(i===index?'here':'')+'" aria-label="Операция '+(i+1)+'">'+(t>=step.base?path[i]:'·')+'</button>').join('')+'</div>';
    $('branchScene').onclick=e=>{if(e.target.dataset.idx!=null)seek((+e.target.dataset.idx+1)*stride-1)};
    write('logicLegend',done?'Цикл · '+[...path].join(' → '):!answered?'Выполняется '+label(s.before[0]):
      !decided?'W0 · контакты '+count+' / 12':'Ответ '+s.probe+' · следом '+label(s.after[0]));
    write('logicFinding',done?(new Set(path).size<3?'B не выполняется. Все 12 импульсов вернулись в начальное состояние, поэтому этот цикл повторяется.':'Все три адреса выполнились. Все 12 импульсов вернулись на исходные рёбра.'):
      !answered?'Содержимое слов сохраняется. Сравните их адреса до и после перехода.':
      !decided?'Зонд W0 последовательно встречает шесть импульсов данных на входах и выходах развилок.':
      swap?'Дальнее слово '+label(s.before[2])+' вышло вперёд. '+label(s.before[1])+' остаётся в очереди.':
      mute?'Влияние зонда отключено. Очередь сдвигается на одно слово.':s.probe===0?'При этой фазе W0 проходит мимо развилок.':'Обычный переход к ближнему слову.');
    write('logicExplain','Одна операция занимает '+stride+' обходов. При возврате сверяем направление и положение каждого импульса.');
  }
  return {setup,draw,simulate};
})();
