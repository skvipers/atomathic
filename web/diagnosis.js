'use strict';
const diagnosisLab=(()=>{
  let policy,columns,allPairs;
  const write=(id,value)=>$(id).textContent=value;
  const fmt=value=>BigInt(value).toLocaleString('ru-RU');
  function bind(refresh){
    const options=(first,last)=>Array.from({length:last-first+1},(_,i)=>'<option>'+(first+i)+'</option>').join('');
    $('frontierDepth').innerHTML=options(3,128);
    $('frontierDepth').value='40';
    $('meanPrior').onchange=$('meanRounds').onchange=()=>refresh(true);
    for(const id of ['residuePrior','residueMod','residueView'])$(id).onchange=()=>refresh(true);
    $('noisyError').innerHTML='<option value="0">Без сбоя</option>'+options(1,127);
    $('noisyError').value='86';
    $('noisyThreshold').innerHTML=options(1,84);
    $('noisyThreshold').value='84';
    $('noisyRounds').innerHTML=options(1,7);
    $('noisyRounds').value='3';
    $('noisyLie').innerHTML='<option value="0">Все достоверны</option>'+options(1,11);
    $('noisyLie').value='5';
    $('noisyGoal').onchange=()=>{
      const max=$('noisyGoal').value==='verdict'?24:11,prev=+$('noisyLie').value;
      $('noisyLie').innerHTML='<option value="0">Все достоверны</option>'+options(1,max);
      $('noisyLie').value=String(prev<=max?prev:0);
      refresh();
    };
    for(const id of ['frontierDepth','frontierFocus','frontierValue','noisyError','noisyLie','noisyRounds','noisyThreshold','pairStrategy']){
      $(id).onchange=()=>refresh();
    }
    for(const id of ['pairFirst','pairSecond']){
      const other=id==='pairFirst'?'pairSecond':'pairFirst';
      $(id).innerHTML='<option value="0">Нет</option>'+options(1,127);
      $(id).onchange=()=>{
        if($(other).value===$(id).value)$(other).value='0';
        refresh();
      };
    }
    $('pairFirst').value='13';$('pairSecond').value='77';
    for(const [id,a,b] of [['pairDouble',13,77],['pairSingle',64,0],['pairLong',96,0],['pairClear',0,0]]){
      $(id).onclick=()=>{$('pairFirst').value=String(a);$('pairSecond').value=String(b);refresh()};
    }
    $('frontierValue').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
    for(const id of ['accessFirst','accessSecond']){
      const other=id==='accessFirst'?'accessSecond':'accessFirst';
      $(id).innerHTML=options(1,127);
      $(id).onchange=()=>{
        if($(other).value===$(id).value)$(other).value=String(1+(+$(id).value)%127);
        $('accessRank').value='1';refresh();
      };
    }
    $('accessFirst').value='4';$('accessSecond').value='5';
    $('accessDuration').onchange=()=>{$('accessRank').value='1';refresh()};
    $('accessRank').onchange=()=>refresh();
    for(const [id,a,b,period] of [['accessExtra',4,5,'first'],['accessUnique',4,7,'first'],
      ['accessTwins',64,96,'always'],['accessLoss',68,70,'always']]){
      $(id).onclick=()=>{
        $('accessFirst').value=String(a);$('accessSecond').value=String(b);
        $('accessDuration').value=period;$('accessRank').value='1';refresh();
      };
    }
  }

  // The simulator supplies the answers. Selection of each next batch uses
  // only the previous answers and the independently certified decision tree.
  function noisyRun(tree,error,lie,damageMasks){
    const truth=damageMasks(error).after.slice(64),verdict=tree.threshold!==undefined;
    const targets=verdict?Array.from({length:128},(_,j)=>damageMasks(j).after.reduce((a,b)=>a+b,0)>=tree.threshold):null;
    let node=tree.root,total=0;
    const strikes=Array(128).fill(0);
    const rows=[{strikes:strikes.slice(),checks:[],total}];
    while(verdict?rows.length<=tree.batches.length:node>=128){
      const [batch,next]=verdict?[tree.batches[rows.length-1],null]:tree.nodes[node-128],checks=[];
      let word=0;
      for(const s of batch){
        total++;
        const value=truth[s-1]^Number(total===lie);
        word=2*word+value;
        checks.push({leaf:s,value,number:total});
        for(let j=0;j<128;j++){
          if(value!==Number(s<=j&&j<s+64))strikes[j]++;
        }
      }
      if(!verdict)node=next[word];
      rows.push({strikes:strikes.slice(),checks,total});
    }
    const failed=verdict?targets.some((hit,j)=>strikes[j]<=1&&hit!==tree.answer):
      node!==error||strikes.filter(k=>k<=1).length!==1;
    if(failed||strikes[error]>1||total>tree.budget||rows.length>tree.rounds+1)throw Error('Стратегия и реконструкция расходятся.');
    const max=rows.length-1,altered=rows.findIndex(row=>row.checks.some(c=>c.number===lie));
    const stops=[[0,'Старт']];
    if(altered>0&&altered<max)stops.push([altered,'Искажённый ответ']);
    stops.push([max,'Решение']);
    return {config:{mode:'noisy',error,lie},rows,max,stops,focus:altered>0?altered:1,
      targets,threshold:tree.threshold,budget:tree.budget,rounds:tree.rounds,boundaries:tree.boundaries};
  }

  function drawNoisy(run,t){
    const {checks,total,strikes}=run.rows[t],lie=run.config.lie;
    const possible=strikes.filter(k=>k<=1).length;
    const yes=run.targets?.filter((hit,j)=>hit&&strikes[j]<=1).length;
    const cells=strikes.map((k,j)=>'<span class="'+(k===0?'honest':k===1?'spent':'')+(run.targets?.[j]?' target':'')+
      '" title="'+(j?'Сбой № '+j:'Чистая запись')+' · противоречий '+k+'">'+(j||'∅')+'</span>').join('');
    const replies=checks.map(c=>'<span class="'+(c.number===lie?'altered':'')+'">№ '+c.number+
      ' · лист '+c.leaf+' · '+(c.value?'≠':'=')+(c.number===lie?' · искажение':'')+'</span>').join('');
    const found=strikes.findIndex(k=>k<=1);
    let heading=possible===1?(found?'Сбой найден · № '+found:'Сбоев в записи нет'):'Совместимых вариантов · '+possible;
    if(run.targets)heading=yes===0?'Ущерб ниже порога':yes===possible?'Порог достигнут':
      'Достигают порога · '+yes+'   /   Ниже порога · '+(possible-yes);
    $('tapeScene').innerHTML='<div class="batchSummary">'+heading+'</div>'+
      '<div class="noiseCandidates">'+cells+'</div><div class="noiseReplies">'+(replies||'Сверок ещё не было')+'</div>';
    write('logicTitle','Ненадёжные ответы');
    write('logicTime','Раунд '+t+' / '+run.max);
    write('logicState','Сверок · '+total+' из '+run.budget);
    const unused=run.config.lie>run.rows[run.max].total;
    if(run.targets){
      write('logicTitle','Ущерб ≥ '+run.threshold+' из 127');
      write('logicLegend','Осталось версий · '+possible+'   /   Достигают порога · '+yes);
      write('logicFinding','Черта снизу отмечает случаи, когда порог достигнут. Бирюзовые номера совместимы со всеми ответами, оранжевые требуют одной поправки. Серые исключены.');
      write('logicExplain','Наблюдатель останавливается, когда все оставшиеся версии согласны по вопросу о пороге. Точное место сбоя может остаться неизвестным.');
      write('logicSubtitle','Сколько стоят сомнения');
      write('logicDetails','На границах меняются ответы '+run.boundaries+' разных листьев. С одной возможной ложью нужно до '+run.budget+
        ' сверок при лимите раундов '+run.rounds+'. В одном пакете понадобилось бы '+(3*run.boundaries)+'.'+
        (unused?' Указанный номер искажения на этой ветви не встретился.':''));
      return;
    }
    write('logicLegend','Без противоречий · '+strikes.filter(k=>k===0).length+'   /   С одним · '+strikes.filter(k=>k===1).length);
    write('logicFinding','Бирюзовые варианты согласуются со всеми ответами. Оранжевым нужна ровно одна поправка. Два противоречия исключают вариант. Символ ∅ означает чистую запись.');
    write('logicExplain','Рамка с пометкой об искажении видна только экспериментатору. Стратегия выбирает вопросы по полученным ответам. Знак ≠ означает, что при сверке сообщили о несовпадении листа.');
    write('logicSubtitle','Как выдержать один неверный ответ');
    write('logicDetails','Для 128 вариантов достаточно 11 сверок за 9 раундов даже с одним искажением. Некоторые ветви завершаются раньше.'+
      (unused?' Выбранный номер ответа на этой ветви не встретился.':''));
  }

  function pairRun(plan,damageMasks){
    columns??=Array.from({length:128},(_,j)=>damageMasks(j).after);
    if(!allPairs){
      allPairs=[0];
      for(let a=0;a<128;a++)for(let b=a+1;b<128;b++)allPairs.push(128*a+b);
    }
    const {errors,batches,strategy,budget}=plan;
    const encode=e=>e.length===2?128*e[0]+e[1]:e[0]??0;
    const actual=encode(errors),access=strategy==='access'?plan:null;
    const bit=(code,t)=>columns[code>>7][t]^columns[code&127][t];
    let live=allPairs,total=0;
    const rows=[{live,checks:[],total}];
    for(const batch of batches){
      const checks=batch.map(t=>[t,bit(actual,t)]);
      total+=checks.length;
      live=live.filter(code=>checks.every(([t,b])=>bit(code,t)===b));
      rows.push({live,checks,total});
    }
    const goal=code=>strategy==='count'?Number(code>0)+Number(code>=128):
      strategy==='detect'?Number(code>0):code;
    const ambiguous=access?.duration==='always'&&access.conflict;
    const incorrect=ambiguous?live.length<2||!access.conflict.every(e=>live.includes(encode(e))):
      total>budget||live.some(code=>goal(code)!==goal(actual));
    if(incorrect||!live.includes(actual)){
      throw Error('Набор проверок не различает нужные варианты.');
    }
    const max=batches.length,stops=[[0,'Старт']];
    if(max>1)stops.push([1,strategy==='leaves'?'После листьев':'Первый ответ']);
    if(max>4)stops.push([Math.floor(max/2),'Середина']);
    stops.push([max,ambiguous?'Все доступные':'Решение']);
    return {config:{mode:access?'access':'pairs',errors,strategy},access,actual,budget,rows,max,stops,focus:1};
  }

  function pairPlot(live,actual){
    // a*128+b encodes two flipped readings. Column zero also holds singletons.
    const x=code=>code>>7,y=code=>code&127;
    let path='';
    if(live.length>256){
      for(const code of live)path+='M'+x(code)+' '+y(code)+'h1v1h-1z';
    }
    const dots=path?'<path fill="#56cabc" d="'+path+'"/>':live.map(code=>
      '<circle cx="'+(x(code)+.5)+'" cy="'+(y(code)+.5)+'" r="1.15" fill="#61ecd1"><title>'+
      (code===0?'Без сбоя':x(code)?x(code)+' и '+y(code):'Только '+y(code))+'</title></circle>').join('');
    const ticks=[0,32,64,96,127].map(i=>'<path d="M'+i+' 0v128M0 '+i+'h128" stroke="#33415d" stroke-width=".34"/>'+
      '<text x="'+i+'" y="136" text-anchor="middle">'+i+'</text><text x="-3" y="'+(i+2)+'" text-anchor="end">'+i+'</text>').join('');
    return '<svg class="pairPlot" role="img" aria-label="Совместимых вариантов '+live.length+
      '. По горизонтали меньший номер ошибки, по вертикали больший." viewBox="-16 -6 152 146">'+
      '<rect width="128" height="128" fill="#11192d"/><path d="M0 0L128 128H0Z" fill="#1e2b45"/>'+
      '<g fill="#aab8d6" font-size="5.6">'+ticks+'</g>'+dots+
      '<circle fill="none" stroke="#ffb36b" stroke-width="1" cx="'+(x(actual)+.5)+'" cy="'+(y(actual)+.5)+'" r="3.1"/></svg>';
  }

  function drawPairs(run,t){
    const {live,checks,total}=run.rows[t],strategy=run.config.strategy;
    const access=run.access,permanent=access?.duration==='always';
    const impossible=permanent&&access.conflict;
    const singles=live.filter(code=>code>0&&code<128).length,clean=Number(live[0]===0);
    const pairs=live.length-clean-singles;
    const label=code=>!code?'Чистая запись':code<128?'№ '+code:'№ '+(code>>7)+' и '+(code&127);
    const asking=checks.map(([i,b])=>(i<64?'Стрелка '+i:'Лист '+(i-63))+' '+(b?'≠':'='));
    const replies=checks.length<=4?asking.join(' · '):'Сверено '+checks.length+' · расхождений '+checks.filter(([,b])=>b).length;
    const visible=new Map();
    for(let i=1;i<=t;i++)for(const [id,value] of run.rows[i].checks)visible.set(id,value);
    const strip=(start,end,name)=>{
      let html='';
      for(let i=start;i<=end;i++){
        const val=visible.get(i);
        const blocked=access?.unavailable.includes(i)&&(permanent||t<=1);
        const cell='T = '+i+' · '+(i<64?'Стрелка '+i:'Лист '+(i-63))+(blocked?' · недоступен':
          val==null?' · неизвестно':val?' · расхождение':' · совпадение');
        html+='<i class="'+(blocked?'blocked':val==null?'':val?'diff':'same')+(checks.some(([j])=>i===j)?' latest':'')+'" title="'+cell+'"></i>';
      }
      return '<div class="pairStrip"><span>'+name+'</span><div>'+html+'</div></div>';
    };
    const example=live.length<=5?live.map(label).join(' · '):'';
    let heading='Осталось версий';
    if(live.length===1)heading=label(live[0]);
    else if(t===run.max)heading=impossible?'Неразличимые версии':strategy==='count'?'Число сбоев · '+run.config.errors.length:'Сбой обнаружен';
    const compare=access?'<div class="pairCompare"><div class="'+(permanent?'':'current')+'">Пауза · два пакета<b>'+
      access.temporary+' сверок</b></div><div class="'+(permanent?'current':'')+'">Потеря · один пакет'+
      (access.conflict?'<b class="impossible">Не различить</b>':'<b>96 сверок</b>')+'</div></div>':'';
    const hidden=impossible&&t===run.max?'<table class="pairHidden"><caption>Скрытые ответы · видит только экспериментатор</caption>'+
      '<thead><tr><th>Сбои</th>'+access.unavailable.map(k=>'<th>T = '+k+'</th>').join('')+'</tr></thead><tbody>'+
      access.conflict.map(errors=>'<tr><th>'+(errors.join(' + ')||'Нет')+'</th>'+access.unavailable.map(k=>{
        const diff=errors.reduce((v,j)=>v^columns[j][k],0);
        return '<td class="'+(diff?'diff':'')+'">'+(diff?'≠':'=')+'</td>';
      }).join('')+'</tr>').join('')+'</tbody></table>':'';
    $('tapeScene').innerHTML=compare+'<div class="pairLayout">'+pairPlot(live,run.actual)+
      '<div class="pairResults"><span>'+heading+'</span><b>'+fmt(live.length)+'</b>'+
      '<dl><dt>Без сбоя</dt><dd>'+clean+'</dd><dt>Один сбой</dt><dd>'+singles+'</dd><dt>Два сбоя</dt><dd>'+fmt(pairs)+'</dd></dl>'+
      '<div>'+(replies||'Сверок ещё не было')+'</div></div></div>'+
      strip(1,63,'Стрелки')+strip(64,127,'Листья')+hidden;
    write('logicTitle','Два сбоя с одним следом');
    write('logicTime','Раунд '+t+' / '+run.max);
    write('logicState','Сверок · '+total+' из '+run.budget);
    write('logicLegend',example||'Бирюзовый · совпало    /    Оранжевый · расхождение');
    write('logicFinding','Точка задаёт пару номеров. Меньший идёт вправо, больший вниз. На нулевой вертикали — одиночные сбои, в начале координат — чистая запись. Кольцо показывает экспериментатору истинный вариант.');
    write('logicExplain','Полоски показывают все полученные ответы. Бирюзовый означает совпадение с начальным битом, оранжевый — расхождение, тёмный — бит ещё не проверяли. Светлая черта отмечает последний пакет.');
    if(access){
      write('logicTitle','Нет доступа к эталонам '+access.unavailable.join(' и '));
      if(impossible)write('logicState','Проверено · '+total+' из 125');
      const description=access.matches?'Из '+fmt(access.catalog)+' первых пакетов на 26 сверок подходят '+fmt(access.matches)+'.':
        'Ни один из '+fmt(access.catalog)+' первых пакетов на 26 сверок не подходит. Запасной план требует 16 + 11.';
      write('logicExplain','Фиолетовым отмечены недоступные эталоны. Бирюзовый означает совпадение, оранжевый — расхождение. '+description);
      if(permanent){
        write('logicSubtitle',impossible?'Почему даже повтор не поможет':'Какие эталоны можно заменить');
        const name=e=>e.length?'сбой '+e.join(' + '):'чистая запись';
        write('logicDetails',impossible?'Варианты «'+name(access.conflict[0])+'» и «'+name(access.conflict[1])+
          '» дают одинаковые ответы на всех 125 оставшихся местах. Порядок вопросов ничего не изменит.':
          'Для этой пары потерь можно заранее выбрать 96 сохранившихся эталонов. Они различают все 8 129 вариантов. В одном пакете меньшего числа не хватит.');
      }else{
        write('logicSubtitle',access.planId?'Первый пакет № '+fmt(access.planId):'Запасной первый пакет');
        write('logicDetails','Показана ветвь с максимальным числом сверок. В первом пакете проверяем эталоны '+
          access.batches[0].join(', ')+'. После ответа на этой ветви нужны '+access.batches[1].join(', ')+'. В этот момент снова доступны все эталоны.');
      }
      return;
    }
    const notes={
      leaves:'Сбой 64 и любая пара k и k+64 искажают все листья. Проверка нижних стрелок различает 64 версии за шесть дополнительных сверок.',
      adaptive:'Дерево вопросов проверено на всех 8 129 вариантах. Выбор каждой следующей стрелки или листа зависит только от предыдущих ответов. Гарантировать успех за 13 вопросов невозможно.',
      batch:'Первые 14 сверок разбивают 8 129 версий на 2 948 групп. Для любой из них хватит ещё 12 вопросов. Попробуйте «Только 96», чтобы увидеть полный второй пакет. В худшем случае 26 сверок необходимы.',
      fixed:'Все 64 листа и 32 нижние стрелки различают каждую запись. Если выбрать проверки заранее, меньшего числа не хватит.',
      count:'Число ошибок можно узнать по 14 заранее выбранным битам. Если осталось несколько пар, их точные адреса ещё неизвестны.',
      detect:'Для обнаружения достаточно 13 заранее выбранных проверок. Среди совместимых записей могут быть и одиночные сбои, и пары.'
    };
    write('logicSubtitle','Как устроен опыт');
    write('logicDetails',notes[strategy]);
  }

  // R824–834. Sweep every edge once. Count attained values separately
  // from the integer levels crossed by that edge. Keep only the histogram.
  // Every modulus in the residue selector divides 120.
  const meanCache=new Map(),residueCache=new Map();
  function meanProfile(depth){
    if(meanCache.has(depth))return meanCache.get(depth);
    const n=2**depth,peak=2*Math.floor(2*n/3);
    const delta=new Int32Array(peak+2),hits=new Int32Array(peak+1);
    let height=0;
    function move(slope){
      const next=height+slope;
      hits[next]++;
      if(slope){
        delta[Math.min(height,next)+1]++;
        delta[Math.max(height,next)+1]--;
      }
      height=next;
    }
    move(2);move(0);
    for(let p=0;p<depth;p++){
      const count=1<<p,reverse=p===depth-1;
      for(let x=0;x<count;x++){
        let slope=p+1;
        for(let v=reverse?count-1-x:x;v;v&=v-1)slope-=2;
        if(reverse)slope=-slope;
        move(slope);move(slope);
      }
    }
    if(height||hits[0]!==1||!hits[peak])throw Error('Не удалось замкнуть профиль ущерба.');
    const hist=[],bins={};
    for(const key of ['integer','work','distinct','calibration'])bins[key]=new Float64Array(120);
    for(let t=1,c=0;t<=peak;t++){
      c+=delta[t];
      const cost=c-Number(t===n-1),row=hist[cost]??={integer:0,distinct:0,calibration:0};
      row.integer++;
      if(hits[t])row.distinct++;
      row.calibration+=hits[t];
      const r=t%120;
      bins.integer[r]++;
      bins.work[r]+=cost;
      bins.distinct[r]+=Number(hits[t]>0);
      bins.calibration[r]+=hits[t];
    }
    residueCache.set(depth,bins);
    meanCache.set(depth,hist);
    return hist;
  }

  function meanRun(prior,rounds){
    const labels=['1–2','3–4','5–8','9–16','17–32','33+'];
    const rows=Array.from({length:18},(_,t)=>{
      const depth=t+3,groups=labels.map(label=>({label,count:0,work:0}));
      let count=0,total=0,max=0;
      const prices=[];
      meanProfile(depth).forEach((weights,c)=>{
        const price=rounds==='fixed'?c:rounds==='two'?Math.ceil(2*Math.sqrt(c+1))-2:32-Math.clz32(c);
        const amount=weights[prior];
        if(!amount)return;
        prices.push([price,amount]);
        const group=groups[Math.min(5,Math.max(0,Math.ceil(Math.log2(price))-1))];
        group.count+=amount;group.work+=amount*price;
        count+=amount;total+=amount*price;max=price;
      });
      let rank=Math.ceil(count/2),median=0;
      for(const [price,amount] of prices){
        rank-=amount;
        if(rank<=0){median=price;break}
      }
      return {depth,count,total,max,median,groups};
    });
    return {config:{mode:'mean',prior,rounds},rows,max:17,focus:17,
      stops:[3,6,10,14,17,20].map(d=>[d-3,'D = '+d])};
  }

  function drawMean(run,t){
    const {depth,count,total,max,median,groups}=run.rows[t],prior=run.config.prior;
    const percent=x=>x>0&&x<.0005?'&lt;0,1%':(100*x).toLocaleString('ru-RU',{maximumFractionDigits:1})+'%';
    const bar=(part,whole)=>'<div title="'+fmt(part)+' из '+fmt(whole)+'"><span><i style="width:'+
      (100*part/whole)+'%"></i></span><b>'+percent(part/whole)+'</b></div>';
    const decimal=x=>x.toLocaleString('ru-RU',{minimumFractionDigits:3,maximumFractionDigits:3});
    const average=decimal(total/count);
    const price=groups.map(g=>'<div class="meanLine"><span>'+g.label+'</span>'+
      bar(g.count,count)+bar(g.work,total)+'</div>').join('');
    const unit=prior==='calibration'?'сбоев':'порогов';
    $('tapeScene').innerHTML='<div class="meanBoard"><div class="frontierTotals">'+
      '<span>Среднее<b>'+average+'</b></span><span>Медиана<b>'+fmt(median)+'</b></span>'+
      '<span>Максимум<b>'+fmt(max)+'</b></span></div>'+
      '<div class="meanLine meanHeading"><span>Сверки</span><span>Доля '+unit+'</span><span>Доля работы</span></div>'+
      price+'</div>';
    write('logicTitle','Средняя цена диагностики');
    write('logicTime','Глубина · '+depth);
    write('logicState','Листьев · '+fmt(2**depth));
    write('logicLegend','Всего сверок · '+fmt(total)+'   /   Число '+unit+' · '+fmt(count));
    write('logicFinding','В каждой строке слева указана цена. Бирюзовая полоска показывает, как часто встречается такая цена. Оранжевая — какая доля всех сверок приходится на эти случаи.');
    const choice={
      integer:'Каждое целое от 1 до максимума берём один раз. Даже если ущерб перескочил с 4 на 6, вопрос «хотя бы 5?» всё равно учитывается.',
      distinct:'Каждый встретившийся положительный ущерб берём один раз. Совпадающие значения разных сбоев объединяем.',
      calibration:'Берём по одному контрольному сбою на каждом месте записи. Его ущерб задаёт порог для нового опыта. Частые значения учитываются чаще.'
    };
    let detail=choice[prior];
    if(prior==='integer'&&run.config.rounds==='fixed'){
      const leading=3*Math.sqrt(depth/(2*Math.PI));
      const corrected=leading*(1-(6+(-1)**depth)/(12*depth));
      detail+=' Приближение 3√(D/(2π)) даёт '+decimal(leading)+
        ', с поправкой на чётность '+decimal(corrected)+'. Точное среднее '+average+'.';
    }else if(prior==='distinct'){
      const peak=2*Math.floor(2**(depth+1)/3);
      detail+=' Из '+fmt(peak)+' целых порогов встретились '+fmt(count)+
        '. Пропущено '+fmt(peak-count)+'.';
    }
    write('logicExplain',detail);
    write('logicSubtitle','Что входит в цену');
    write('logicDetails','Для каждого порога берём минимальное число сверок с верными начальными битами листьев в худшем случае. В новой записи возможна одна ошибка или ни одной. Затем усредняем по выбранным порогам. Медиана — наименьший бюджет, которого хватает хотя бы для половины случаев.');
  }

  function residueRun(prior,modulus,view){
    if(!Number.isInteger(modulus)||modulus<2||120%modulus)throw Error('Неизвестный модуль.');
    const product=Array(modulus).fill(0);
    for(let i=0;i<modulus;i++)for(let j=0;j<modulus;j++)product[i*j%modulus]++;
    const target=product.map(x=>x/(modulus*modulus));
    const distance=(a,b)=>a.reduce((s,x,i)=>s+Math.abs(x-b[i]),0)/2;
    const attained=prior==='distinct'||prior==='calibration';
    // The odd factor is uniform. On the power of two only the product law remains.
    const binary=modulus&-modulus,weights=Array(binary).fill(0);
    for(let i=0;i<binary;i++)for(let j=0;j<binary;j++)weights[i*j%binary]++;
    const limit=target.map((_,i)=>attained?weights[i%binary]/(binary*modulus):1/modulus);
    const histograms=Array.from({length:19},(_,t)=>{
      const depth=t+3,counts=Array(modulus).fill(0);
      meanProfile(depth);
      residueCache.get(depth)[prior].forEach((value,i)=>counts[i%modulus]+=value);
      const size=counts.reduce((s,x)=>s+x,0);
      return {counts,size,law:counts.map(x=>x/size)};
    });
    const rows=histograms.slice(0,-1).map(({counts,size,law},i)=>{
      const next=histograms[i+1],pair=law.map((x,r)=>(x+next.law[r])/2);
      const odd=arr=>arr.reduce((s,x,r)=>s+(r%2?x:0),0);
      return {depth:i+3,counts,size,law,next,pair,tv:distance(pair,target),
        success:(1+distance(law,next.law))/2,
        parity:modulus%2?null:(1+Math.abs(odd(law)-odd(next.law)))/2};
    });
    return {config:{mode:'residues',prior,modulus,view},rows,product,target,limit,
      limitTV:distance(limit,target),max:17,focus:17,
      stops:[3,6,10,14,17,20].map(d=>[d-3,d+' и '+(d+1)])};
  }

  function drawResidues(run,t){
    const row=run.rows[t],d=row.depth,{prior,modulus:m,view}=run.config;
    const guess=view==='guess',observed=prior==='distinct'||prior==='calibration';
    const a=guess?row.law:row.pair,b=guess?row.next.law:run.target,top=Math.max(...a,...b);
    const pct=x=>(100*x).toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})+'%';
    const bar=x=>'<div><span><i style="width:'+100*x/top+'%"></i></span><b>'+pct(x)+'</b></div>';
    const metric=(label,x)=>'<span>'+label+'<b>'+pct(x)+'</b></span>';
    const stats=guess?
      metric('Лучший ответ',row.success)+metric(row.parity===null?'Наугад':'По чётности',row.parity??.5):
      metric('Расстояние',row.tv)+metric('Его предел',run.limitTV);
    const table=a.map((x,i)=>'<div class="meanLine"><span>'+i+'</span>'+bar(x)+bar(b[i])+'</div>').join('');
    $('tapeScene').innerHTML='<div class="meanBoard residueBoard"><div class="frontierTotals">'+stats+
      '</div><div class="meanLine meanHeading"><span>Остаток</span><span>'+(guess?'D = '+d:'В дереве')+
      '</span><span>'+(guess?'D = '+(d+1):'У произведения')+'</span></div>'+table+'</div>';
    write('logicTitle',guess?'Угадать глубину':'След умножения');
    write('logicTime','Глубины · '+d+' и '+(d+1));
    write('logicState','Модуль · '+m);
    write('logicLegend','Размеры выборок · '+fmt(row.size)+' и '+fmt(row.next.size));
    const which={
      distinct:'Каждый встретившийся положительный ущерб учитываем один раз.',
      calibration:'Равновероятно выбираем одну позицию ошибки в записи и берём полученный ущерб.',
      integer:'Равновероятно выбираем любое целое от 1 до максимума ущерба.',
      work:'Для каждого целого порога резервируем нужное число сверок одним пакетом. Выбираем наугад одну из всех сверок и берём её порог.'
    };
    write('logicFinding',guess?
      'Обе глубины равновероятны. Узнав остаток, выбираем глубину с большей долей в его строке. При равенстве бросаем монету. Вверху показан шанс угадать.' :
      'Сначала бросаем монету для выбора глубины. Бирюзовые полоски показывают среднее двух долей. Оранжевые получены перебором всех '+m*m+' пар множителей от 0 до '+(m-1)+'.');
    write('logicExplain',which[prior]+' Берём остаток от деления на '+m+'.');
    write('logicSubtitle',guess?'Хватит ли одного бита?':'Почему полоски расходятся');
    write('logicDetails',guess?(m%2?
      'По нечётному модулю в пределе обе глубины дают равные доли всех остатков. Шанс угадать стремится к 50%.' :
      observed?'На больших глубинах последний бит даёт ту же предельную точность, что и весь этот остаток. При чётном ущербе называем чётную глубину. На малой глубине правило может уступать полному сравнению.' :
      'В пределе обе глубины дают равные доли остатков. По чётности и по полному остатку точность стремится к 50%.') :
      'Расстояние равно половине суммы абсолютных разностей долей. '+(!observed?
        'В пределе все остатки равновероятны. У произведения частоты обычно другие.' :
        !(m&(m-1))?'У двух соседних глубин с равными весами доли сходятся к закону произведения по модулю степени двойки. Совпадают частоты, сами множители дереву никто не задавал.' :
        'По нечётному множителю модуля в пределе все остатки равновероятны. Закон произведения действует только для двоичной части. Попробуйте модуль 8.'));
  }

  function drawFrontier(run,t){
    const current=run.rows[t],offset=t-run.focus;
    const highest=Math.max(1,...run.rows.map(row=>Number(row.cost)));
    // Floating point is used only for bar heights, never to compare thresholds.
    const bars=run.rows.map(({t:threshold,cost},i)=>{
      const h=cost==='0'?0:Math.max(1,Number(cost)/highest*100);
      return '<div class="'+(i===t?'current ':'')+(i===run.focus?'center':'')+
        '" title="Порог '+fmt(threshold)+' · сверок '+fmt(cost)+'"><i style="height:'+h+'%"></i></div>';
    }).join('');
    const label=offset===0?'Центр':(offset>0?'+':'')+offset;
    $('tapeScene').innerHTML='<div class="frontierSummary">Порог ≥ '+fmt(current.t)+' из '+fmt(run.size)+'</div>'+
      '<div class="frontierChart" role="img" aria-label="Цена одного пакета вблизи выбранного порога">'+bars+'</div>'+
      '<div class="frontierAxis"><span>−'+run.focus+'</span><span>Смещение в битах</span><span>+'+(run.max-run.focus)+'</span></div>'+
      '<div class="frontierTotals"><span>Одним пакетом<b>'+fmt(current.cost)+'</b></span>'+
      '<span>По одному<b>'+current.adaptive+'</b></span></div>';
    write('logicTitle','Цена на большой глубине');
    write('logicTime',label);
    write('logicState','Глубина · '+run.config.depth);
    write('logicLegend','Узлов в индексе · '+fmt(current.states));
    write('logicFinding','Высота столбцов показывает число заранее назначенных сверок. Жёлтым выделен выбранный порог, рамкой — центр. Локальный масштаб высоты меняется вместе с окном.');
    write('logicExplain','Максимальный ущерб · '+fmt(run.peak)+' битов. Самый дорогой порог на этой глубине требует '+fmt(run.worst)+' сверок за один раунд.');
    write('logicSubtitle','Что хранит индекс');
    write('logicDetails','Индекс считает переходы через порог, разделяя график ущерба пополам. Повторяющиеся части считаются один раз. В цену сверок не входят запись истории и получение доступа к начальным битам.');
  }

  async function setup(mode,damageMasks){
    if(mode==='residues'){
      write('tapeHint','Ползунок меняет пару соседних глубин. Сравните модули 8 и 3. Затем попробуйте угадать глубину по одному остатку.');
      return residueRun($('residuePrior').value,+$('residueMod').value,$('residueView').value);
    }
    if(mode==='mean'){
      write('tapeHint','Ползунок меняет глубину дерева. Выберите способ задания порога и посмотрите, на какие случаи уходит больше всего сверок.');
      return meanRun($('meanPrior').value,$('meanRounds').value);
    }
    if(mode==='access'){
      const rank=+$('accessRank').value||1,duration=$('accessDuration').value;
      write('tapeHint','Эталоны и показания нумеруются отдельно. Сравните, что меняется для одной пары, когда доступ возвращается ко второму раунду или пропадает навсегда.');
      const plan=await request('tape-access',{first:+$('accessFirst').value,second:+$('accessSecond').value,duration,rank});
      return pairRun({...plan,rank},damageMasks);
    }
    if(mode==='pairs'){
      write('tapeHint','Выберите до двух разных показаний. Ползунок показывает, как с каждой проверкой сокращается число возможных объяснений.');
      const plan=await request('tape-pairs',{first:+$('pairFirst').value,second:+$('pairSecond').value,strategy:$('pairStrategy').value});
      return pairRun(plan,damageMasks);
    }
    if(mode==='noisy'){
      write('tapeHint','Выберите ошибку в истории и номер недостоверного ответа. Перемещайтесь по раундам, чтобы проследить, какие версии остаются возможными.');
      const error=+$('noisyError').value,lie=+$('noisyLie').value;
      const verdict=$('noisyGoal').value==='verdict';
      $('verdictControls').hidden=!verdict;
      if(verdict){
        const tree=await request('tape-verdict',{error,lie,threshold:+$('noisyThreshold').value,rounds:+$('noisyRounds').value});
        return noisyRun(tree,error,lie,damageMasks);
      }
      policy??=await request('nested-noisy6');
      return noisyRun(policy,error,lie,damageMasks);
    }
    const focus=$('frontierFocus').value;
    $('frontierManual').hidden=focus!=='custom';
    write('tapeHint','В центре — выбранная доля с округлением вверх или точный порог в битах. Ползунок меняет порог на один бит за шаг.');
    return request('tape-frontier',{depth:+$('frontierDepth').value,focus,target:$('frontierValue').value.replace(/\s/g,'')});
  }
  function draw(run,t){
    if(run.access){
      const p=run.access;
      $('accessChoices').hidden=p.duration!=='first'||p.matches<2;
      $('accessRank').max=Math.max(1,p.matches);
      $('accessRank').value=p.rank;
      write('accessNumber',fmt(p.rank)+' из '+fmt(p.matches));
    }
    if(run.config.mode==='mean')drawMean(run,t);
    else if(run.config.mode==='residues')drawResidues(run,t);
    else if(run.config.mode==='noisy')drawNoisy(run,t);
    else if(run.config.mode==='pairs'||run.config.mode==='access')drawPairs(run,t);
    else drawFrontier(run,t);
  }
  return {bind,setup,draw};
})();
