'use strict';
const fusedLab=(()=>{
  const phases=[2,0,1],colors=['#64e5c4','#ffbf80','#a4baff'];
  const write=(id,value)=>$(id).textContent=value;
  const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  const address=i=>'ABC'[i];
  const switches=new Set(Array.from({length:12},(_,i)=>'W0.'+i));
  const writers=new Set([0,1,2].flatMap(k=>['W'+k+'.12','X'+k]));
  let forecast;

  function simulate(model,words,phase,skip,lock){
    const {graph,starts,stride}=model;
    const q=words.flatMap((w,j)=>[...w].map((b,i)=>starts[j][i][+b]));
    phase.forEach((p,k)=>q.push(['R'+k+'.'+(p+2)%3,'R'+k+'.'+p]));
    const begin=q.slice(),steps=[];
    // Read the three incoming edges of each marked triple at the instruction boundary.
    const decode=()=>starts.map(row=>{
      for(let j=0;j<3;j++){
        const bits=row.map((choices,i)=>choices.findIndex(e=>same(e,q[3*j+i])));
        if(!bits.includes(-1))return {id:j,word:bits.join('')};
      }
      throw Error('Тройка не достигла входа');
    });
    let before=decode();
    do{
      const phase0=+q[9][1].slice(-1);
      let probe,release,contacts=0,writeAt=null;
      for(let t=1;t<=stride;t++){
        for(let i=0;i<q.length;i++){
          const [u,v]=q[i],row=graph[v];
          const hit=!(skip&&switches.has(v)||lock&&writers.has(v))&&q.some((edge,j)=>j!==i&&edge[1]===v);
          const w=row[(row.indexOf(u)+(hit?-1:1)+row.length)%row.length];
          if(hit&&switches.has(v))contacts++;
          if(hit&&writers.has(v))writeAt=t;
          if(w.startsWith('O')){probe=i-9;release=t}
          q[i]=[v,w];
        }
      }
      const after=decode();
      steps.push({before,after,probe,release,contacts,writeAt,phase0});
      before=after;
      if(steps.length>512*6*3)throw Error('Очередь не вернулась');
    }while(!q.every((edge,i)=>same(edge,begin[i])));
    const max=steps.length,path=steps.map(s=>address(s.before[0].id)).join('');
    const output=steps.map(s=>s.probe).join('');
    let outputPeriod=1;
    while(max%outputPeriod||output.slice(0,outputPeriod).repeat(max/outputPeriod)!==output)outputPeriod++;
    const stops=[[0,'Старт'],[1,'Запись'],[2,'Следующий ответ'],[3,'Третья'],[9,'9 ответов'],[10,'10 ответов']];
    if(outputPeriod>10&&outputPeriod<max)stops.push([outputPeriod,'Повтор ответов']);
    const checkpoints=stops.filter(([t])=>t<max);
    checkpoints.push([max,'Возврат']);
    return {steps,phase,words,skip,lock,max,path,output,outputPeriod,stride,stops:checkpoints,focus:1};
  }

  function setup(data,refresh){
    const mode=$('fusedMode'),skip=$('fusedSkip'),lock=$('fusedLock');
    forecast=data.observer.forecast;
    if(!$('fusedWords').children.length){
      $('fusedWords').innerHTML=[...'ABC'].map(s=>'<label>'+s+'<select id="fused'+s+'"></select></label>').join('');
      for(const [j,id] of [...'ABC'].entries()){
        const picker=$('fused'+id);
        for(let i=0;i<8;i++){const w=i.toString(2).padStart(3,'0');picker.add(new Option(w,w))}
        picker.value=['000','001','111'][j];
      }
      $('fusedPhases').innerHTML=phases.map((_,k)=>'<div class="logicOptions"><b>W'+k+'</b>'+
        [0,1,2].map(p=>'<button class="small" data-k="'+k+'" data-p="'+p+'">'+p+'</button>').join('')+'</div>').join('');
    }
    const pickers=[...'ABC'].map(id=>$('fused'+id));
    for(const input of [mode,skip,lock,...pickers])input.onchange=()=>refresh();
    $('fusedPhases').querySelectorAll('button').forEach(b=>{
      const k=+b.dataset.k,p=+b.dataset.p;
      b.setAttribute('aria-pressed',phases[k]===p);
      b.setAttribute('aria-label','Зонд '+k+', фаза '+p);
      b.onclick=()=>{phases[k]=p;refresh()};
    });
    function preset(words,focus){
      mode.selectedIndex=0;skip.checked=lock.checked=false;phases.splice(0,3,2,0,1);
      pickers.forEach((picker,i)=>picker.value=words[i]);refresh();
      $('logicStops').querySelector('[data-t="'+focus+'"]').click();
    }
    $('fusedDemo').onclick=()=>preset(['000','001','111'],2);
    $('fusedShort').onclick=()=>preset(['010','000','000'],9);
    $('fusedLong').onclick=()=>preset(['010','000','011'],9);
    const run=simulate(mode.selectedIndex?data.gated:data.plain,pickers.map(p=>p.value),phases.slice(),skip.checked,lock.checked);
    write('logicTitle','Зонд выбирает и меняет слово');
    write('logicSubtitle','Как вернуть B в программу');
    $('logicDetails').innerHTML='<p>Выберите «Возвращение B». На первом шаге A выбирает C и переключает в нём первый бит. На втором шаге C уже даёт 2 и передаёт ход B. Отключите запись и посмотрите, повторится ли очередь за два шага.</p>'+
      '<p>Зонд W0 меняет первую цифру выбранного слова, W1 — вторую, W2 — третью. В режиме «При нуле в фазе 2» перестановка зависит от фазы W0 в начале операции. Запись работает при любой фазе.</p>'+
      '<p>В «Опыте А» и «Опыте Б» первые девять ответов одинаковы. Сравните десятый. Прогноз строится только по номерам зондов и доступен в основной схеме с включённой записью и перестановкой.</p>';
    return run;
  }

  function draw(run,t){
    const {steps,output,max,stride,lock,skip}=run;
    const s=steps[Math.max(0,t-1)],{before,after,probe}=s;
    const next=after[0],source=before.find(w=>w.id===next.id);
    const done=t===max,swapped=next.id===before[2].id;
    const label=w=>address(w.id)+' '+w.word;
    write('logicState',done?'Все 12 рёбер совпали':t?'Выход W'+probe+' · обход '+s.release:'Начальная очередь');
    let svg='<svg viewBox="0 0 360 172" role="img" aria-label="Слова до и после операции, изменённый бит выделен">';
    const x=i=>60+120*i;
    const text=(x,y,v,c='#c6d0ef',size=11)=>'<text x="'+x+'" y="'+y+'" text-anchor="middle" fill="'+c+'" font-size="'+size+'">'+v+'</text>';
    function card(w,i,y,bit=-1){
      let html='<rect x="'+(x(i)-49)+'" y="'+y+'" width="98" height="34" fill="#222f49" rx="8"/>';
      html+=text(x(i)-31,y+23,address(w.id),colors[w.id],16);
      for(let j=0;j<3;j++){
        const cx=x(i)-9+j*19;
        if(j===bit)html+='<rect x="'+(cx-9)+'" y="'+(y+4)+'" width="18" height="26" rx="5" fill="#64e5c4"/>';
        html+=text(cx,y+23,w.word[j],j===bit?'#101627':'#eef3ff',16);
      }
      return html;
    }
    for(let i=0;i<3;i++){
      svg+=text(x(i),12,['Сейчас','Ближе','Дальше'][i])+card(before[i],i,20);
      if(!t)continue;
      svg+=card(after[i],i,117,i===0&&!lock?probe:-1)+text(x(i),167,['Следом','В ожидании','В хвосте'][i]);
      const a=x(i),b=x(after.findIndex(w=>w.id===before[i].id)),c=colors[before[i].id];
      const d='M'+a+' 54 C'+a+' 94 '+b+' 76 '+b+' 114';
      svg+='<path d="'+d+'" stroke="#101627" stroke-width="8" fill="none"/><path d="'+d+'" stroke="'+c+'" stroke-width="3" fill="none"/><path d="M'+(b-5)+' 109l5 8 5-8Z" fill="'+c+'"/>';
    }
    if(!t)svg+=text(180,105,'Первой выполняется A','#e6eeff',15);
    const history=output.slice(Math.max(0,t-10),t);
    const guess=Object.entries(forecast).filter(([w])=>w.endsWith(history)).map(([,v])=>v);
    const forecastText=!skip&&!lock&&stride===75?'Прогноз · '+[...new Set(guess)].sort().join(' или '):'Период ответов · '+run.outputPeriod;
    $('fusedScene').innerHTML=svg+'</svg>'+ (t?'Ответы · '+Math.max(1,t-9)+'–'+t+'　'+forecastText:'Ожидание первого ответа')+
      '<div class="fusedStream">'+[...history.padEnd(10,'·')].map((v,i)=>'<span class="'+(i===history.length-1?'last':'')+'">'+v+'</span>').join('')+'</div>';
    write('logicLegend',!t?'Старт':done?'Возврат через '+max+' операций':lock?'Следом '+label(next):label(source)+' → '+label(next));
    write('logicFinding',!t?'Нажмите + для одной полной операции.':done?
      (new Set(run.path).size===3?'Все три адреса выполнялись. ':'B осталась в ожидании. ')+
      'Период ответов — '+run.outputPeriod+', полный период — '+max+'.':
      address(before[0].id)+' даёт '+probe+'. '+(swapped?'Выбрано дальнее слово ':'Выбрано ближнее слово ')+address(next.id)+'. '+
      (lock?'Запись отключена.':'На обходе '+s.writeAt+' переключена '+['первая','вторая','третья'][probe]+' цифра.')+' '+label(after[1])+' сохранено.');
    write('logicExplain','Выполнены · '+(t?run.path.slice(Math.max(0,t-10),t).split('').join(' → '):'—')+
      '. Фаза W0 в начале операции · '+s.phase0+'. Обходов за операцию · '+stride+'.');
  }
  return {setup,draw,simulate};
})();
