'use strict';
const tapeLab=(()=>{
  let bits=[1,0,0,0,0,0,0],cache;
  const arrows=['→','←'];
  const write=(id,value)=>$(id).textContent=value;
  const options=(n,min)=>Array.from({length:n},(_,i)=>'<option>'+ (i+min)+'</option>').join('');
  const key=edge=>edge.join('/');
  function simulate(model,config){
    const {mode,initial,pos,d,steer,feedback}=config;
    const {graph,heads,starts,stride}=model,n=initial.length,joint=!!starts;
    const q=[heads[pos][d]];
    const cells=new Map(),slots=new Map();
    heads.forEach((row,i)=>row.forEach((edge,j)=>cells.set(key(edge),[i,j])));
    if(joint){
      starts.forEach((row,i)=>row.forEach((pair,j)=>{
        pair.forEach((edge,b)=>slots.set(key(edge),[i,b]));
        q.push(pair[+['000','001','111'][i][j]]);
      }));
      q.push(['R0.1','R0.2'],['R1.2','R1.0'],['R2.0','R2.1']);
    }
    initial.forEach((b,i)=>q.push(model.bits[i][b]));
    const start=q.map(key),muted=new Set(),places=q.map(edge=>edge[1]);
    if(!steer){muted.add('W2.1');muted.add('W2.4')}
    if(!feedback){muted.add('input');muted.add('commit')}
    const counter=mode==='counter',rows=[],marks=[];
    const limit=counter?8*2**(n/2-1)-6:mode==='free'?4*n*(n-1):96;
    let offset=0,period=null;
    for(let step=0;step<=limit;step++){
      const [address,state]=cells.get(key(q[0]));
      const heading=counter?Number(state>=2):state;
      if(step)offset+=heading?-1:1;
      const word=model.bits.map((pair,i)=>pair.findIndex(e=>key(e)===key(q[q.length-n+i])));
      if(word.includes(-1))throw Error('Нарушена фаза записи');
      const words=[];
      if(joint)for(let i=0;i<3;i++){
        const triple=q.slice(1+i*3,4+i*3).map(e=>slots.get(key(e)));
        words[triple[0][0]]='ABC'[i]+' '+triple.map(x=>x[1]).join('');
      }
      const row={address,heading,word,offset,words,state};
      if(counter&&address===0&&state===0){
        row.value=parseInt(word.slice(0,-2).filter((_,i)=>i%2).reverse().join(''),2);
        marks.push([step,String(row.value)]);
      }
      rows.push(row);
      if(step&&q.every((e,j)=>key(e)===start[j])){period=step;break}
      if(step===limit)break;
      // The queue is advanced only by cyclic port order and local occupancy.
      for(let t=0;t<stride;t++)for(let j=0;j<q.length;j++){
        const [u,v]=q[j],ports=graph[v];
        places[j]=null;
        const hit=!muted.has(v)&&places.includes(v);
        const w=ports[(ports.indexOf(u)+(hit?-1:1)+ports.length)%ports.length];
        q[j]=[v,w];places[j]=w;
        if(joint&&/^O[012]$/.test(w))row.output=+w[1];
      }
    }
    const max=rows.length-1;
    if((counter||mode==='free')&&!period)throw Error('Не удалось подтвердить возврат');
    if(counter)marks[marks.length-1][1]='Возврат к 0';
    return {config,rows,max,period,stride,nodes:Object.keys(graph).length,pulses:q.length,focus:0,
      stops:counter?marks:[[0,'Старт'],[1,'Первый ход'],[Math.floor(max/2),'Середина'],[max,period?'Возврат':'Конец записи']]
        .filter(([t],i,a)=>a.findIndex(x=>x[0]===t)===i)};
  }
  async function setup(refresh){
    if(!$('tapeSize').options.length){
      $('tapeSize').innerHTML=options(11,2);$('tapeSize').value=bits.length;
      for(const id of ['tapeDir','tapeMode','tapePos','tapeSteer','tapeFeedback','tapeWidth'])
        $(id).onchange=()=>refresh();
      $('tapeSize').onchange=()=>{bits=bits.concat(Array(12).fill(0)).slice(0,+$('tapeSize').value);refresh()};
      $('tapeClear').onclick=()=>{bits.fill(0);refresh()};
      $('tapeExample').onclick=()=>{bits.fill(0);bits[+$('tapePos').value-1]=1;refresh()};
      $('tapeBits').onclick=e=>{
        if(e.target.dataset.i===undefined)return;
        const i=+e.target.dataset.i;bits[i]^=1;refresh();
        $('tapeBits').children[i].focus({preventScroll:true});
      };
    }
    const mode=$('tapeMode').value,counter=mode==='counter';
    const n=counter?2*(+$('tapeWidth').value)+2:bits.length;
    $('tapeStart').hidden=counter;
    $('tapeCounter').hidden=!counter;
    const pos=Math.min(bits.length,+$('tapePos').value||1)-1;
    $('tapePos').innerHTML=options(bits.length,1);$('tapePos').value=pos+1;
    $('tapeBits').innerHTML=bits.map((b,i)=>'<button data-i="'+i+'" aria-label="Ячейка '+(i+1)+'" aria-pressed="'+!!b+'" class="'+(pos===i?'origin':'')+'">'+b+'</button>').join('');
    $('tapeLinks').hidden=mode!=='joint';
    write('tapeHint',counter?'Каждая пара хранит один разряд. Младший разряд слева. Последняя пара 11 отмечает край. Кнопки под схемой ведут к готовым числам.':
      mode==='absolute'?'Ноль ведёт вправо, единица влево. При входе слева бит сохраняется, при входе справа меняется.':
      mode==='joint'?'Сначала действует правило свободной ленты. Программа может ещё раз развернуть указатель. Отключайте связи по одной.':
      'На нуле указатель идёт прямо, на единице разворачивается. В обоих случаях он меняет бит. Края ленты соединены.');
    const config={mode,initial:counter?Array(n-2).fill(0).concat(1,1):bits.slice(),pos:counter?0:pos,d:counter?0:+$('tapeDir').value,steer:$('tapeSteer').checked,feedback:$('tapeFeedback').checked};
    if(cache?.mode!==mode||cache.n!==n)cache={mode,n,model:await request('tape',{mode,n})};
    return simulate(cache.model,config);
  }
  function draw(run,t){
    const {rows,period,config,max}=run,{mode}=config;
    const row=rows[t],next=rows[t+1],n=row.word.length,joint=mode==='joint';
    const {address,word,heading,output}=row,b=word[address];
    const counter=mode==='counter';
    write('logicTitle',counter?'От нуля до '+(2**(n/2-1)-1)+' и обратно к нулю':joint?'Лента и три слова':mode==='free'?'Как указатель обходит кольцо':'Бит выбирает направление');
    write('logicTime','Шаг '+t+' / '+max);
    write('logicState',counter?(row.value!=null?'Число '+row.value:['Поиск разряда','Перенос','Возврат','Поиск края'][row.state]):'Смещение '+(row.offset>0?'+':'')+row.offset);
    const blocks=word.map((bit,i)=>'<div class="tCell '+(bit?'tOne ':'')+(i===address?'tActive':'')+'"><small>'+(i+1)+'</small><b>'+bit+'</b><strong>'+(i===address?arrows[heading]:'')+'</strong></div>').join('');
    const words=row.words.map(w=>'<b>'+w+'</b>').join('');
    const from=Math.min(Math.max(0,t-6),Math.max(0,max-12));
    let history='';
    for(let j=from;j<=Math.min(max,from+12);j++){
      const r=rows[j];
      history+='<div class="'+(j===t?'now':'')+'"><span>'+j+'</span>'+r.word.map((v,i)=>'<i class="'+(i===r.address?'ptr':v?'lit':'')+'">'+(i===r.address?arrows[r.heading]:'')+'</i>').join('')+'</div>';
    }
    $('tapeScene').innerHTML='<div class="tCells'+(counter?' paired':'')+'">'+blocks+'</div>'+(joint?'<div class="tWords">'+words+'</div>':'')+
      '<div class="tHistory">'+history+'</div><small>Шаги сверху вниз · бирюзовый бит равен 1 · стрелка указывает направление входа</small>';
    write('logicLegend',next?'Ячейка '+(address+1)+' · '+b+' → '+next.word[address]+' · ход '+arrows[next.heading]:
      period?'Вернулись все импульсы':'Записано '+max+' шагов');
    let note=next?(heading===next.heading?'Прямо':'Разворот')+'. Следующая ячейка '+(next.address+1)+'.':
      period?'Совпали все направленные рёбра в очереди.':'За это время полного возврата не было.';
    if(joint&&next){
      const target=next.words[0],old=row.words.find(w=>w[0]===target[0]);
      const mid=(parseInt(old.slice(2),2)^(4>>output)).toString(2).padStart(3,'0');
      note='Ответ '+output+' · '+old+' → '+mid+(config.feedback&&b?' → '+target.slice(2):'')+'. '+
        (config.steer&&output===2?'Программа добавила разворот. ':'')+note;
    }
    if(counter&&row.value!=null)note='Готово число '+row.value+' · '+row.value.toString(2).padStart(n/2-1,'0')+'₂. '+(next?'Указатель готов прибавить единицу.':'После переполнения восстановилась вся очередь.');
    write('logicFinding',note);
    write('logicExplain',run.nodes.toLocaleString('ru-RU')+' узлов · импульсов '+run.pulses+' · полных обходов очереди на шаг '+run.stride+'. '+(period?'Период в шагах — '+period+'.':'Показаны первые '+max+' шагов.'));
    write('logicSubtitle',counter?'Как работает перенос':joint?'Два переключения отменяют друг друга':mode==='free'?'Куда движется указатель за полный цикл':'Где хранится прошлое направление');
    write('logicDetails',counter?'Указатель обнуляет единицы подряд. Первый ноль меняет на единицу и возвращается к началу. Если все разряды были единицами, он встречает метку 11 и возвращается с нулевым числом. В этом цикле разных чисел — '+(run.stops.length-1)+'.':
      joint?'Начните с одной единицы под указателем. A даёт 0 и выбирает C. Программа меняет 111 на 011, а единица на ленте возвращает 111. Отключите «Единица меняет слово» и сравните ответ на втором шаге.':
      mode==='free'?'За '+max+' шагов указатель смещается на '+Math.abs(rows[max].offset)+' ячеек '+(rows[max].offset<0?'влево':'вправо')+'. В среднем это пол-ячейки за шаг. Поставьте все нули, затем одну единицу под указателем. Сравните направление сноса.':
      'Старый бит задаёт новый курс. Чтобы восстановить курс до хода, сравните записанный бит со старым. Совпадение означает движение вправо, различие — влево.');
  }
  return {setup,draw};
})();
