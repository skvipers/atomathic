'use strict';
const replayLab=(()=>{
  const phases=[0,1,2], write=(id,value)=>$(id).textContent=value;
  const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  function simulate(data,words,phase,gap){
    const {graph,starts,stride}=data;
    const inputs=(j,word)=>[...word].map((bit,i)=>starts[j][i][+bit]);
    const q=inputs(0,words[0]);
    if(!gap)q.push(...inputs(1,words[1]));
    phase.forEach((p,k)=>q.push(['R'+k+'.'+(p+2)%3,'R'+k+'.'+p]));
    const frames=[q.slice()],outputs=[],max=2*stride+gap;
    for(let t=1;t<=max;t++){
      for(let j=0;j<q.length;j++){
        const [u,v]=q[j],row=graph[v],hit=q.some((e,i)=>j!==i&&e[1]===v);
        const w=row[(row.indexOf(u)+(hit?-1:1)+row.length)%row.length];
        q[j]=[v,w];
        if(w.startsWith('O'))outputs.push({t,k:j-q.length+3,node:w});
      }
      if(t===gap)q.splice(3,0,...inputs(0,words[1]));
      frames.push(q.slice());
    }
    const names=['A₁','B₁','C₁','A₂','B₂','C₂','W0','W1','W2'];
    const stops=[[0,'Старт'],[max,'Сверить очередь']];
    if(gap)stops.push([gap,'Запись II']);
    else stops.push([stride,'Второе слово']);
    outputs.slice(0,4).forEach(({t,node})=>{
      if(t!==gap)stops.push([t,node+' · '+t]);
    });
    const fault=gap===42&&words.join('')==='000000'&&phase.every(p=>!p);
    if(fault)stops.push([65,'Встреча']);
    stops.sort((a,b)=>a[0]-b[0]);
    // Independent check after simulation. The expected schedule never drives a turn.
    const expected=(word,offset)=>{
      const k=[...word].filter(bit=>bit!==word[0]).length;
      return {k,t:offset+[19,12,5][(phase[k]+offset)%3]};
    };
    const plan=[expected(words[0],0),expected(words[1],gap||stride)];
    if(gap)plan.push(expected(words[0],2*stride));
    const ordered=outputs.length===plan.length&&plan.every(({k,t},i)=>
      (i===0||t>plan[i-1].t)&&outputs[i].t===t&&outputs[i].k===k&&outputs[i].node==='O'+k);
    return {words,phase,gap,frames,outputs,names,stops,max,fault,ordered,focus:fault?65:max};
  }
  function setup(data,refresh){
    const first=$('replayFirst'),second=$('replaySecond'),mode=$('replayMode');
    if(!first.options.length){
      for(const word of new Set(data.cells.map(c=>c.first))){
        for(const picker of [first,second])picker.add(new Option(word,word));
      }
      first.value='110';second.value='001';
      $('replayPhases').innerHTML=phases.map((_,k)=>'<div class="logicOptions"><b>W'+k+'</b>'+
        [0,1,2].map(p=>'<button class="small" data-k="'+k+'" data-p="'+p+'">'+p+'</button>').join('')+'</div>').join('');
    }
    for(const input of [mode,first,second])input.onchange=()=>refresh();
    $('replayGap').oninput=()=>refresh();
    $('replayPhases').querySelectorAll('button').forEach(b=>{
      const k=+b.dataset.k,p=+b.dataset.p;
      b.setAttribute('aria-pressed',phases[k]===p);
      b.setAttribute('aria-label','Зонд '+k+', фаза '+p);
      b.onclick=()=>{phases[k]=p;refresh()};
    });
    $('replayFault').onclick=()=>{
      mode.selectedIndex=1;first.value=second.value='000';$('replayGap').value=42;
      phases.fill(0);selected=3;refresh();
    };
    $('replayTwice').onclick=()=>{
      mode.selectedIndex=0;first.value='110';second.value='001';phases.splice(0,3,0,1,2);selected=7;refresh();
    };
    const gap=mode.selectedIndex?+$('replayGap').value:0;
    $('replayDelay').hidden=!gap;write('replayGapValue',gap);
    const run=simulate(data,[first.value,second.value],phases.slice(),gap);
    const row=data.delays.find(r=>r.gap===gap);
    write('logicTitle',gap?'Второе слово после ответа':'Замкнутая программа');
    write('logicSubtitle',gap?'Как выбрать момент записи':'Почему зонд можно использовать снова');
    $('logicDetails').innerHTML=(gap?
      '<p>После обхода '+gap+' добавляем три импульса. Остальные продолжают путь. Проверка начинается сразу после записи. При таком интервале ответы в нужном порядке и полный возврат получились в <b>'+row.ordered+' из 1 728</b> вариантов.</p><p>Все варианты проходят при интервалах 19–41, 44 и 45. В режиме «Сбой на 65-м» переключите 42 на 41 или 44 и сравните итог.</p>':
      '<p>У каждого кольца есть обходной путь длиной три ребра. Первая встреча выводит зонд на этот путь, вторая возвращает в исходную фазу. Повторные сравнения направляют данные обратно на вход.</p><p>В каждой из 64 пар проверены 27 сочетаний фаз. За 60 обходов все девять импульсов возвращаются на начальные рёбра. Оба слова сохраняются и повторяются.</p>')+
      '<p>Нажмите на имя импульса под схемой, чтобы увидеть его ребро. Бирюзовый цвет означает точное совпадение с началом проверки. Кружки на кольцах показывают зонды, ромбы — сигналы двух слов.</p>';
    $('replayScene').onclick=e=>{
      const b=e.target.closest('button[data-slot]');
      if(b){selected=+b.dataset.slot;draw(run,+$('logicFrame').value);$('replayScene').querySelector('[data-slot="'+selected+'"]').focus({preventScroll:true})}
    };
    return run;
  }
  let selected=7;
  function draw(run,t){
    const {frames,words,outputs,names,gap,max}=run,now=frames[t],start=frames[gap];
    const visible=t>=gap,edges=now.length===9?now:[...now.slice(0,3),null,null,null,...now.slice(3)];
    const matches=edges.map((e,i)=>visible&&e&&same(e,start[i]));
    const n=matches.filter(Boolean).length;
    const seen=outputs.filter(m=>m.t<=t);
    write('logicState',visible?'На исходных рёбрах '+n+'/9':'До записи II · '+(gap-t));
    const mint='#52e5c4',light='#d3dcfa',orange='#ffb566',blue='#a6afff';
    const label=(x,y,s,color=light,size=11)=>'<text x="'+x+'" y="'+y+'" text-anchor="middle" fill="'+color+'" font-size="'+size+'">'+s+'</text>';
    let svg='<svg viewBox="0 0 360 174" role="img" aria-label="Два слова, три зонда и журнал выходов">';
    words.forEach((word,j)=>{
      const x=91+178*j;
      svg+='<rect x="'+(x-80)+'" y="3" rx="8" width="160" height="28" fill="#222c47"/>';
      svg+=label(x,21,(j?'II   ':'I   ')+(j&&!visible?'ожидание':word),j?blue:orange,14);
    });
    for(let k=0;k<3;k++){
      const x=60+k*120,a='R'+k+'.',pos=edges[6+k][1];
      const points=[[a+0,x,89],[a+1,x+29,131],[a+2,x-29,131],['O'+k,x-25,51],['X'+k,x+25,51]];
      const active=pos==='O'+k||pos==='X'+k;
      svg+='<path d="M'+x+' 89l29 42h-58Z" stroke="#647395" stroke-width="2" fill="none"/>'+
        '<path d="M'+x+' 89l-25 -38h50Z" stroke="'+(active?mint:'#53607b')+'" stroke-dasharray="4 3" fill="none"/>';
      svg+=label(x,121,'W'+k,'white',12)+label(x,55,'O'+k,active?mint:light,10);
      for(const [id,cx,cy] of points){
        svg+='<circle cx="'+cx+'" cy="'+cy+'" r="'+(pos===id?7:4)+'" fill="'+(pos===id?mint:'#727fa3')+'"/>';
        for(const j of [0,3])if(edges[j]?.[1]===id)svg+='<path d="M'+(cx+(j?7:-7))+' '+(cy-11)+'l5 5 -5 5 -5 -5Z" fill="'+(j?blue:orange)+'"/>';
      }
      const hits=seen.filter(m=>m.node==='O'+k);
      svg+=label(x,159,hits.length?hits.map(e=>e.t).join(' · '):'—',hits.length?mint:light,12);
    }
    const buttons=names.map((name,i)=>'<button data-slot="'+i+'" class="'+(matches[i]?'matched ':'')+(selected===i?'picked':'')+'"'+(edges[i]?'':' disabled')+'>'+name+'</button>').join('');
    $('replayScene').innerHTML=svg+'</svg><div class="replaySlots">'+buttons+'</div>';
    write('logicLegend',names[selected]+' · '+(edges[selected]?.join(' → ')??'ожидает записи'));
    const last=seen.at(-1),complete=t===max;
    write('logicFinding',complete?(n!==9?'Совпало '+n+' из 9 рёбер. Полного возврата за этот интервал нет.':
      run.ordered?'Все девять рёбер совпали. Ответы идут в нужном порядке. Движение повторится.':'Очередь вернулась, но нарушены сроки или порядок ответов.'):
      run.fault&&t===65?'A₁ вошёл в R0.0 перед уходом A₂. Встреча отправила A₂ обратно на ветвь E0002. На 67-м обходе появится лишний выход.':
      gap&&t===gap?'Добавлены три импульса второго слова. Запоминаем состояние для проверки через 60 обходов.':
      last?'Последний приход в '+last.node+' на обходе '+last.t+'.':'Зонды идут по кольцам. Под ними появятся номера обходов с выходами.');
    write('logicExplain',(visible?'Начальное ребро '+names[selected]+' · '+start[selected].join(' → ')+'. ':'')+
      (seen.length?'Приходы по порядку · '+seen.map(o=>o.node).join(' → '):'Один обход даёт каждому импульсу один ход.'));
  }
  return {setup,draw,simulate};
})();
