'use strict';
const tapeDepthLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const fmt=n=>n.toLocaleString('ru-RU');
  const bits=n=>Math.ceil(Math.log2(n));
  const memory=n=>bits(n)+' '+([2,3,4].includes(bits(n))?'бита':'бит');
  const options=(min,max)=>Array.from({length:max-min+1},(_,i)=>'<option>'+(i+min)+'</option>').join('');
  let sample=0,blockSample=0,ruleNumber=1;
  function bind(refresh){
    for(const id of ['trapFirst','trapLast']){
      $(id).innerHTML=options(2,16);
      $(id).value=id==='trapFirst'?'14':'16';
    }
    const changeRule=()=>{
      $('trapExtra').checked=false;
      refresh();
    };
    for(const id of ['trapFirst','trapLast','trapRule'])$(id).onchange=changeRule;
    $('trapExtra').onchange=()=>refresh();
    for(const [id,n] of [['trapDefault',14],['trapConstant',16]]){
      $(id).onclick=()=>{
        $('trapRule').value='counter';$('trapFirst').value=String(n);$('trapLast').value='16';
        changeRule();
      };
    }
    $('trapNext').onclick=()=>{
      $('trapRule').value='table';ruleNumber=(ruleNumber%65535)+1;
      changeRule();
    };
    $('blocksDepth').innerHTML=options(1,39);
    $('blocksDepth').value='39';
    $('blocksDepth').onchange=()=>refresh();
    $('blocksNext').onclick=()=>{blockSample=(blockSample+1)%65536;refresh()};
    for(const d of [4,31,39]){
      $('blocksPreset'+d).onclick=()=>{blockSample=0;$('blocksDepth').value=String(d);refresh()};
    }
    $('scopeMaximum').innerHTML=options(2,10);
    $('scopeMaximum').value='7';
    const resize=()=>{
      const previous=+$('scopeDepth').value||4,h=+$('scopeMaximum').value;
      $('scopeDepth').innerHTML=options(1,h);
      $('scopeDepth').value=String(Math.min(h,previous));
    };
    resize();
    $('scopeMaximum').onchange=()=>{resize();refresh()};
    for(const id of ['scopeDepth','scopeChannel','scopeSegments'])$(id).onchange=()=>refresh();
    $('scopeNext').onclick=()=>{sample=(sample+1)%65536;refresh()};
    $('scopeDefault').onclick=()=>{
      sample=0;
      $('scopeMaximum').value='7';resize();$('scopeDepth').value='4';
      $('scopeChannel').value='loss';$('scopeSegments').checked=false;
      refresh();
    };
  }
  const weight=(word,t)=>word.slice(0,t).split('1').length-1;
  function examine(run){
    const {ordered,mixed,copies:q,losses,flips,cuts,config,states}=run;
    const correction=losses+flips;
    let tag=1;
    run.marks=cuts.map((time,i)=>{
      const residue=weight(ordered,time)%(2*q);
      const odd=Math.floor((residue+correction)/q)%2;
      if(odd)tag=i+1;
      return {time,odd,tag};
    });
    const total=weight(mixed,run.max);
    const mod=states[1]/q;
    const w=Math.floor((total%states[1]+correction)/q)%mod;
    const answer=w?config.maximum-Math.log2(w&-w):1;
    if(tag!==answer||tag!==config.depth||total!==weight(ordered,run.max)){
      throw Error('Два способа измерить глубину дали разные ответы.');
    }
    run.answer=answer;
    run.recovered=Math.floor((total+correction)/q);
    return run;
  }
  async function setup(mode){
    if(mode==='trap')return trap();
    if(mode==='blocks'){
      write('tapeHint','Сначала посмотрите на два семибитных состояния. Нажмите «Ответ», чтобы прочитать последний бит. Затем выберите другую глубину и пройдите по блокам.');
      return request('tape-blocks',{depth:+$('blocksDepth').value,sample:blockSample});
    }
    write('tapeHint','Оба наблюдателя получают одну запись в разном порядке. Двигайте ползунок между отметками или включите воспроизведение. Часы у каждого внешние.');
    return examine(await request('tape-depth',{maximum:+$('scopeMaximum').value,depth:+$('scopeDepth').value,
      channel:$('scopeChannel').value,segments:$('scopeSegments').checked,sample}));
  }
  function strip(word,t){
    let s='';
    for(let i=t-20;i<t;i++){
      const b=word[i];
      s+='<i class="'+(b==='1'?'one':b==='0'?'zero':'')+'">'+(b??'')+'</i>';
    }
    return '<div class="scopeStrip" aria-label="Последние принятые биты">'+s+'</div>';
  }
  // A set bit x means some ordering of weight x ends in this state.
  function reachable(step,offset,start){
    const layers=[Array(16).fill(0n)];
    layers[0][start]=1n;
    for(let i=1;i<=256;i++){
      const prev=layers[i-1],next=Array(16).fill(0n);
      prev.forEach((mask,q)=>{
        if(mask){
          next[step(q,offset+i,0)]|=mask;
          next[step(q,offset+i,1)]|=mask<<1n;
        }
      });
      layers.push(next);
    }
    return layers;
  }
  function recoverWord(step,layers,offset,end,x){
    let result='';
    const total=x;
    for(let i=256;i>0;i--){
      const before=layers[i-1];
      let q=-1;
      // Prefer evenly distributed ones when both predecessors are possible.
      const prefer=Number(x>Math.round((i-1)*total/256));
      for(const bit of [prefer,1-prefer]){
        if(bit>x)continue;
        const mask=1n<<BigInt(x-bit);
        q=before.findIndex((entry,p)=>(entry&mask)&&step(p,offset+i,bit)===end);
        if(q>=0){result=bit+result;x-=bit;end=q;break}
      }
      if(q<0)throw Error('Не удалось восстановить порядок показаний.');
    }
    return result;
  }
  function collision(step,preferred){
    const first=reachable(step,0,0),second=new Map(),seen=new Map();
    const priority=new Set([...preferred,...Array.from({length:257},(_,i)=>i)]);
    const even=((1n<<258n)-1n)/3n;
    // Equal weights give the seven smaller depths. Opposite parities give depth 8.
    for(const high of [false,true])for(const x of priority){
      if(!high&&x%128===0)continue;
      const bit=1n<<BigInt(x);
      const accept=high?(x%2?even:even<<1n):bit;
      const depth=high?8:7-Math.log2(x&-x);
      for(let q=0;q<16;q++){
        if(!(first[256][q]&bit))continue;
        if(!second.has(q))second.set(q,reachable(step,256,q));
        const last=second.get(q)[256];
        for(let end=0;end<16;end++){
          const mask=last[end]&accept;
          if(!mask)continue;
          const y=(mask&-mask).toString(2).length-1;
          const item={x,y,depth,q,end},old=seen.get(end);
          if(!old)seen.set(end,item);
          else if(old.depth!==depth)return [old,item].map(row=>({
            ...row,word:recoverWord(step,first,0,row.q,row.x)+
              recoverWord(step,second.get(row.q),256,row.end,row.y)
          }));
        }
      }
    }
    throw Error('Не найдено совпадение для четырёх битов.');
  }
  // R812, H=8, j=5. The parity is encoded in the low bit after the cut.
  function five(q,t,bit){
    if(t<=256){
      const z=(q+bit)%32;
      if(t<256||z===0)return z;
      return 14+2*(4-Math.log2(z&-z))+(z&1);
    }
    const p=(q&1)^bit;
    const index=q<14?((q>>1)+2*bit)%7:q>>1;
    if(t<512)return 2*index+p;
    if(p)return 8;
    const x=index||7;
    return q>=14?index-4:Math.max(1,2-Math.log2(x&-x));
  }
  function trap(){
    const table=$('trapRule').value==='table',extra=$('trapExtra').checked;
    $('trapModuli').hidden=table;
    const a=+$('trapFirst').value,b=+$('trapLast').value;
    const step=(q,t,bit)=>{
      if(!table)return (q+bit)%(t<=160?a:b);
      let h=Math.imul(ruleNumber,0x9e3779b1)^Math.imul(32*t+2*q+bit,0x85ebca6b);
      h=Math.imul(h^(h>>>16),0xc2b2ae35);
      return (h^(h>>>13))&15;
    };
    const preferred=table?[3<<((ruleNumber+5)%7),3<<((ruleNumber+2)%7)]:[64,a===b?16:8];
    const pair=collision(step,preferred),size=extra?5:4;
    for(const item of pair){
      const states=[0],drive=extra?five:step;
      for(let t=1;t<=512;t++)states.push(drive(states[t-1],t,+item.word[t-1]));
      if(states[512]!== (extra?item.depth:item.end))throw Error('Расхождение при повторном чтении.');
      item.states=states;
      item.path=states.map((n,i)=>i+','+(94-88*n/(2**size-1)).toFixed(1)).join(' ');
    }
    const changed=pair[0].states.map((x,i)=>x!==pair[1].states[i]);
    const split=changed.indexOf(true),same=changed.lastIndexOf(true)+1;
    const stops=new Map([[0,'Старт'],[256,'Граница'],[512,'Ответ']]);
    if(split>0&&!stops.has(split))stops.set(split,'Расхождение');
    if(!extra&&same>0&&!stops.has(same))stops.set(same,'Снова вместе');
    const rule=table?'Таблицы № '+ruleNumber:'Модуль '+a+(a===b?'':' → '+b);
    write('tapeHint','Измените переходы, чтобы получить другую пару. Включите пять битов и проверьте, как новый алгоритм различит эти же деревья.');
    return {config:{mode:'trap',extra,rule},pair,size,max:512,focus:512,stride:8,
      stops:[...stops].sort(([x],[y])=>x-y)};
  }
  function drawTrap(run,t){
    const {size,pair,config:{extra,rule}}=run,done=t===512;
    const cards=pair.map(({depth,states,word},i)=>{
      const code=states[t].toString(2).padStart(size,'0');
      const cells=Array.from(code,(bit,j)=>'<i class="'+(bit==='1'?'one':'zero')+'">'+bit+'</i>').join('');
      return '<div class="scopeMachine"><span>'+('AB'[i])+' · глубина '+depth+'</span><strong>'+
        (done&&extra?'Ответ ':'Состояние ')+states[t]+'</strong><div class="scopeStrip" style="grid-template-columns:repeat('+
        size+',minmax(0,1fr))" aria-label="Память '+code+'">'+cells+'</div><div>Единиц по блокам<br><b>'+
        weight(word,Math.min(t,256))+' и '+weight(word.slice(256),Math.max(0,t-256))+'</b></div></div>';
    }).join('');
    const match=pair[0].states[t]===pair[1].states[t];
    const paths=pair.map(({path},i)=>'<polyline points="'+path+'" stroke="'+(i?'#ffb36b':'#61ecd1')+
      '" fill="none" stroke-width="1.7" '+(i?'stroke-dasharray="4 3"':'')+' vector-effect="non-scaling-stroke"/>').join('');
    $('tapeScene').innerHTML='<div class="scopeBoard trapBoard"><div class="scopeMachines">'+cards+'</div>'+
      '<div class="scopeCapacity">Память после каждого бита · '+(extra?'5 битов':rule)+'</div>'+
      '<svg viewBox="-4 0 520 100" preserveAspectRatio="none" role="img" aria-label="Состояния двух наблюдателей, вертикальная черта делит блоки">'+
      '<path stroke="#405577" d="M0 94H512 M0 50H512 M0 6H512 M256 0V100"/>'+paths+
      '<line x1="'+t+'" x2="'+t+'" y1="0" y2="100" stroke="#f5f7ff" stroke-width="2"/></svg>'+
      '<div class="scopeAxis"><span>0</span><span>256</span><span>512</span></div></div>';
    write('logicTitle','Зачем нужен пятый бит');
    write('logicTime','Шаг '+t+' / 512');
    write('logicState',size===4?'4 бита · 16 состояний':'5 битов · 32 состояния');
    write('logicLegend',match?'Память совпадает':'Память различается');
    write('logicFinding',done?(extra?'На тех же записях получены обе верные глубины. Этому алгоритму хватает пяти битов при любом старте и перестановках внутри блоков.':
      'Деревья имеют разные глубины, но итоговый код один. Какой бы ответ мы ему ни назначили, хотя бы в одном случае он будет неверен.'):
      'Сплошная линия показывает память для A, пунктир для B. Белая линия отмечает выбранный шаг. Сравните состояния на границе и в конце.');
    write('logicExplain','Показания поступают по одному. Их суммы видит экспериментатор. '+(extra?
      'В первом блоке считаем по модулю 32. Если остаток нулевой, во втором используем модуль 7. Нечётность всей записи указывает на глубину 8.':
      'Подбираем два входа перебором достижимых весов, затем заново читаем каждый из 512 битов.'));
    write('logicSubtitle',extra?'Как помогает пятый бит':'Почему четырёх битов мало');
    write('logicDetails','Есть 16 кодов для четырёх битов памяти. При глубинах от 1 до 8 и двух блоках любой такой автомат путает хотя бы два дерева. Для каждого правила лаборатория ищет свою пару, даже если на каждом шаге действует новая таблица. Пятый бит позволяет сменить способ счёта. Номер шага поступает извне.');
  }
  function drawBlocks(run,t){
    const done=t===run.max,block=Math.min(32,t);
    const a=run.rows[t],b=done?run.twin:a;
    const time=block*2**36-Number(t===32);
    const chart=run.rows.slice(1,33).map(({capacity},i)=>
      '<i class="'+(i===block-1?'active':i<block?'read':'')+'" title="Блок '+(i+1)+' · до '+capacity+
      ' состояний"><b style="height:'+(capacity/128*100)+'%"></b></i>').join('');
    const card=(letter,row)=>{
      const code=row.code.toString(2).padStart(7,'0');
      const result=done?'Глубина '+row.tag:row.tag===0?'Определяем':row.tag<0?'Метка 30–35':'Метка '+row.tag;
      const register=Array.from(code,(bit,i)=>'<i class="'+(bit==='1'?'one':'zero')+
        (bit!==a.code.toString(2).padStart(7,'0')[i]?' changed':'')+'">'+bit+'</i>').join('');
      return '<div class="scopeMachine"><span>'+letter+(done?' · принят '+(letter==='A'?'0':'1'):'')+
        '</span><strong>'+result+'</strong><div class="scopeStrip" aria-label="Состояние '+code+'">'+register+
        '</div><div>Единиц в блоке<br><b>'+fmt(row.weight)+'</b></div></div>';
    };
    $('tapeScene').innerHTML='<div class="scopeBoard"><div class="scopeMachines">'+card('A',a)+card('B',b)+'</div>'+
      '<div class="scopeCapacity">Память при чтении каждого блока · до 128 состояний</div>'+
      '<div class="scopeChart" role="img" aria-label="32 блока и верхние границы числа состояний">'+chart+'</div>'+
      '<div class="scopeAxis"><span>1</span><span>8</span><span>16</span><span>24</span><span>32</span></div></div>';
    write('logicTitle','32 блока и семь бит');
    write('logicTime',done?'Ответ':t===32?'Остался один бит':'Блок '+block+' / 32');
    write('logicState','Прочитано · '+fmt(time));
    write('logicLegend',done?'Глубины '+a.tag+' и '+b.tag:'Состояния совпадают');
    write('logicFinding',done?'Последний ноль оставил сумму чётной, а единица сделала её нечётной. Поэтому B обязательно имеет глубину 40. Ранний ответ был бы одинаковым для двух разных деревьев.':
      t===32?'Это последний общий момент. Сравните семь битов и нажмите «Ответ».':
      'Метка предварительная. Старшая глубина может проявиться после 2, 4, 8, 16 или 32 блоков и заменить её.');
    write('logicExplain','Семь разрядов кодируют состояние после выбранного шага. Смысл номера зависит от шага. График показывает, сколько состояний достаточно внутри каждого блока.'+
      (t?' Для блока '+block+' оценка равна '+a.capacity+'.':''));
    write('logicSubtitle','Почему хватает семи битов');
    write('logicDetails','Порядок внутри каждого блока из 68 719 476 736 битов можно потерять. Для глубин до 35 число единиц повторяется, и каждый блок позволяет уточнить его остаток. Для больших глубин используется чётность в контрольных точках. Опыт сворачивает шаги по суммам. В память наблюдателя не входят эти суммы и внешние часы. Образец № '+run.config.sample+'.');
  }
  function draw(run,t){
    if(run.config.mode==='trap')return drawTrap(run,t);
    if(run.config.mode==='blocks')return drawBlocks(run,t);
    const {ordered,mixed,marks,copies:q,states,config,max}=run;
    const {segments,maximum:h,depth}=config;
    const done=t===max,seen=marks.filter(m=>m.time<=t);
    const last=seen.at(-1),tag=last?.tag??1;
    const left=weight(ordered,t),right=weight(mixed,t);
    const card=(title,word,n,mod,i,summary)=>'<section><div class="scopeTop">'+
      '<span>'+title+'</span><b>'+memory(states[i])+'</b></div>'+strip(word,t)+
      '<div class="scopeReading"><span>Остаток '+fmt(n%mod)+' по модулю '+fmt(mod)+'</span><strong>'+summary+'</strong></div></section>';
    const stamps=marks.map(({time,odd,tag:chosen},i)=>{
      const active=t>=time;
      const cls=(active?odd?'on':'off':'')+(active&&i+1===tag&&i+1===chosen?' chosen':'');
      return '<div class="'+cls+'" title="Шаг '+fmt(time)+'"><small>'+(i+1)+'</small>'+(active?odd?'1':'0':'·')+'</div>';
    }).join('');
    $('tapeScene').innerHTML='<div class="scopeBoard">'+
      card(segments?'По отрезкам':'По порядку',ordered,left,2*q,0,(done?'Глубина ':'Метка ')+tag)+
      '<div class="scopeMarks" aria-label="Чётность на контрольных отметках">'+stamps+'</div>'+
      card('Всё перемешано',mixed,right,states[1],1,done?'Глубина '+run.answer:'Ждём конец')+
      '<div class="scopeNote">'+(done?'Единиц в каждой записи · '+fmt(left):
        'Единиц на этом шаге · '+fmt(left)+' и '+fmt(right))+'</div></div>';
    write('logicTitle','Как измерить глубину');
    write('logicTime','Шаг '+fmt(t)+' / '+fmt(max));
    write('logicState','Возможны глубины 1–'+h);
    write('logicLegend',done?'Оба получили глубину '+depth:'Следующая отметка · '+fmt(marks[seen.length].time));
    write('logicFinding',done?'Исходных ходов было '+fmt(run.sent)+', принято показаний '+fmt(max)+'. После поправки получаем вес '+fmt(run.recovered)+
      ' на участке длины '+fmt(2**(h+1))+'. Его двоичная запись — '+run.recovered.toString(2)+'. Вычитаем число нулей на конце и получаем '+h+' − '+(h-depth)+' = '+depth+'.':
      'Единица под номером отметки обновляет метку. Верный ответ гарантирован после последнего шага. Суммы единиц под лентами видны только экспериментатору.');
    write('logicExplain','Первый наблюдатель хранит остаток по модулю '+2*q+' и метку. Каждая отметка показывает чётность после поправки на помехи. Второй получает только остаток по модулю '+fmt(states[1])+' и сигнал конца.');
    write('logicSubtitle','Сколько нужно памяти');
    write('logicDetails','Число состояний верхнего наблюдателя — '+fmt(states[0])+
      (q===1?' (точный минимум).':' (достаточная оценка).')+' Для нижнего минимум равен '+fmt(states[1])+'. Считаем память одного прохода. Часы и данные для показа на экране в неё не входят. '+
      'Образец № '+config.sample+'. Истинный период '+fmt(run.period)+', единиц за период '+fmt(run.weight)+'.');
  }
  return {bind,setup,draw};
})();
