'use strict';
function makeRingLab(tools){
  const {get,set,hide,choose,bind,run,read,seek,time,changeTime,box,label,line,dot,canvas}=tools;
  const inputs='ABCDEFGH',starts=['11000','001011','1110010','10110010'];
  const twins=['00','10','01','11'];
  let n=6,word=starts[1],rule=null,view=0,d=null,pick=null,raw=null,focus=null,worker=null,scanError='';
  const small=()=>canvas().W<540;
  const count=v=>v.toLocaleString('ru-RU');
  function stop(){
    if(worker)worker.terminate();
    get('slCanvas').classList.remove('rrTall');
    worker=null;pick=null;raw=null;focus=null;d=null;scanError='';
  }
  function error(message){
    stop();set('rrProblem',message);hide('rrProblem',false);
    get('rrSeed').value='';
  }
  function edit(i){
    word=word.slice(0,i)+(+word[i]^1)+word.slice(i+1);run();
  }
  function adjust(i){
    if(!rule)return;
    rule=rule.slice(0,i)+(+rule[i]^1)+rule.slice(i+1);run();
  }
  function reset(){
    word=starts[n-5];rule=null;run();
  }
  function init(){
    bind('rrN',i=>{n=i+5;view=0;reset()});
    bind('rrChanges',i=>{
      word=i===0?word.slice(1)+word[0]:i===1?[...word].reverse().join(''):starts[n-5];run();
    });
    bind('rrTwin',i=>{
      if(!rule)return;
      rule=rule.slice(0,6)+twins[i]+rule.slice(8);run();
    });
    bind('rrPick',i=>{word=i?'001101':'001011';run()});
    get('rrReset').onclick=reset;
    for(let i=0;i<8;i++){
      const b=document.createElement('button');
      b.onclick=()=>edit(i);b.setAttribute('aria-label','Переключить клетку '+inputs[i]);
      get('rrBits').append(b);
    }
    for(let i=0;i<14;i++){
      const b=document.createElement('button');
      b.onclick=()=>adjust(i);get('rrRules').append(b);
    }
    bind('rrView',i=>{
      if(!d)return;
      view=i;focus=null;enter();changeTime(time());
    });
    bind('rrJumps',i=>{
      if(!d)return;
      focus=null;
      changeTime(i===0?0:i===2?+get('slTime').max:middle());
    });
    get('rrCopy').onclick=async()=>{
      const el=get('rrSeed');
      try{await navigator.clipboard.writeText(el.value);set('rrCopy','Скопировано')}
      catch{el.select();notify('Строка выделена. Нажмите Ctrl+C.')}
    };
  }
  function settings(){
    stop();hide('rrProblem',true);hide('rrSix',n!==6);
    choose('rrN',n-5);choose('rrView',view);
    [...get('rrBits').children].forEach((b,i)=>{
      b.hidden=i>=n;
      if(i<n){b.textContent=word[i];b.setAttribute('aria-pressed',word[i]==='1')}
    });
    set('rrIntro',[
      'Сложите единицы и занятые соседние пары. Если единиц хотя бы четыре, добавьте 1. Ответ — младший бит суммы.',
      'Одно и то же правило для всех поворотов. Совпадут ли ответы после отражения?',
      'Считаем единицы, занятые рёбра и тройки единиц, помещающиеся в четыре соседних места. Ответ — младший бит.',
      'У этого правила на восьми клетках различимы все 32 префикса длины пять, какие бы три буквы ни остались.'
    ][n-5]);
    return {n,word,rule:n===6?rule:null};
  }
  function middle(){
    if(view===0)return d.profile.indexOf(d.width);
    if(view===1){
      const k=d.cuts[0].last.length;
      const end=[...d.order.slice(-k)].sort().join('');
      return d.cuts.findIndex(c=>c.last===end);
    }
    return Math.floor(d.seed.length/2);
  }
  function enter(){
    choose('rrView',view);
    get('slCanvas').classList.toggle('rrTall',view===1&&n===8);
    set('slPlotTitle',['Поворот и отражение','Разные продолжения','Проверка по клеткам'][view]);
    const max=[n,d.cuts.length-1,d.seed.length][view];
    seek(max,restore??(view===2?max:middle()));restore=null;
    const b=get('rrJumps').children;
    b[1].textContent=['К пику','Лучший порядок','Середина'][view];
    if(view===2&&!raw&&!worker&&!scanError)scan();
  }
  function scan(){
    const job=worker=new Worker('/ring-scan.js');
    function finish(message){
      if(worker!==job)return;
      job.terminate();worker=null;scanError=message;
      if(view===2)changeTime(time());
    }
    job.onerror=()=>finish('Не удалось запустить независимый расчёт.');
    job.onmessage=e=>{
      if(worker!==job)return;
      const out=e.data;
      if(out.error){finish(out.error);return}
      if(out.exits.length!==d.answer||out.L!==d.seed.length||out.counts[out.L]){
        finish('Прямой опыт расходится с таблицей.');return;
      }
      raw=loadRingFrames(out);finish('');
    };
    job.postMessage(d.seed);
  }
  function update(data){
    d=data;
    if(n===6){
      rule=d.rule;
      choose('rrTwin',twins.indexOf(rule.slice(6,8)));
      [...get('rrRules').children].forEach((b,i)=>{
        b.textContent=d.orbits[i]+' → '+rule[i];b.setAttribute('aria-pressed',rule[i]==='1');
        b.classList.toggle('picked',d.orbits[i]===d.group);
        b.setAttribute('aria-label','Изменить ответ для '+d.orbits[i]+' и всех поворотов');
      });
    }
    set('rrOnce',d.width);set('rrReal',Math.max(...d.levels));
    set('rrLegend','Число состояний между чтениями. Для одного прохода лучший порядок — '+d.order+
        '. В собранной программе чтений — '+d.program.length+'.');
    set('rrOrder',[...d.program].join(' → '));
    set('rrCost',count(d.seed.length)+' клеток, из них единиц — '+count(d.seed.split('1').length-1)+
        '. Маска '+d.mask+'. На вкладке «Вся лента» браузер заново вычислит каждый кадр.');
    set('rrCopy','Копировать ленту');get('rrSeed').value=d.seed;
    enter();
  }
  function mirrorDiagram(W,H,t){
    const narrow=small(),space=H*.55,r=Math.min(W*.152,space*.31),y=space*.51;
    const touch=[],node=Math.min(narrow?13:18,r*Math.sin(Math.PI/n)*.82);
    function ring(cx,reversed){
      const order=reversed?d.mirror:word;
      const symbol=reversed?d.reflection:d.answer;
      const points=[...order].map((c,i)=>{
        const angle=2*Math.PI*i/n-Math.PI/2;
        return [cx+Math.cos(angle)*r,y+Math.sin(angle)*r];
      });
      label(reversed?'Отражение':'Исходное',cx,22,4,'center',narrow?12:14,true);
      points.forEach(([x,y],i)=>{
        const other=points[(i+1)%n];
        line(x,y,...other,coupled(i)?1:0);
      });
      function coupled(i){return order[i]==='1'&&order[(i+1)%n]==='1'}
      points.forEach(([x,y],i)=>{
        const j=reversed?n-1-i:i,on=order[i]==='1';
        box(x-node-2,y-node-2,2*node+4,2*node+4,d.order.slice(0,t).includes(inputs[j])?3:0,node+2);
        box(x-node,y-node,2*node,2*node,on?1:'#232e4a',node);
        const {ctx}=canvas();
        ctx.textAlign='center';ctx.fillStyle=on?'#073e37':'#a9b5d4';
        ctx.font='600 '+(narrow?11:13)+'px "Segoe UI",sans-serif';ctx.fillText(inputs[j],x,y+4);
        touch.push({x,y,j});
      });
      label(symbol,cx,y+8,symbol?1:4,'center',narrow?22:30,true);
      label(order,cx,space-3,5,'center',narrow?12:14,true);
    }
    ring(W*.252,false);ring(W*.748,true);
    line(W*.5,33,W*.5,space-19,0,true);
    const top=space+32,base=H-41,dx=(W-28)/(n+1),bar=Math.min(43,dx*.66);
    label('Состояний после чтения',W/2,top,4,'center',12,true);
    d.profile.forEach((v,j)=>{
      const x=14+dx*(j+.5),th=Math.max(2,(base-top-29)*v/d.width);
      box(x-bar/2,base-th,bar,th,j===t?1:j<t?3:0,4);
      label(v,x,base-th-7,j===t?1:4,'center',12,true);
      label(j?d.order[j-1]:'·',x,base+20,j===t?1:5,'center',13,true);
    });
    pick=(x,y)=>{
      const p=touch.find(a=>Math.hypot(x-a.x,y-a.y)<=node+6);
      if(p)edit(p.j);
      else if(y>=top)changeTime(Math.max(0,Math.min(n,Math.floor((x-14)/dx))));
    };
    set('slTick',t+' / '+n);
    set('slBadge',d.answer===d.reflection?'Ответы совпали':'Ответы различаются');
    set('slCaption','Нажимайте на клетки любого кольца. Бирюзовые клетки заняты. Сиреневая рамка отмечает уже прочитанные буквы. Столбцы показывают память при лучшем порядке однократного чтения.');
    set('slTitle','На входе '+word+' · в зеркале '+d.mirror);
    set('slInfo',d.group===d.twin?'Эти узоры совмещаются поворотом. Их ответы обязательно совпадают.':
          'Повороты исходного узора и зеркального не пересекаются. Представители двух классов — '+d.group+' и '+d.twin+'.');
    set('slDetail',n===6?'Из 16 384 правил кольца ровно 88 требуют 12 состояний за один проход. Если правило сохраняет ответ при отражении, достаточно десяти. Для поиска лучшего порядка учтены все перестановки.':
          n===5?'Все узоры из пяти клеток совмещаются со своим отражением поворотом.':'Для этого правила после '+(n-3)+' чтений различимы все '+d.width+' вариантов, какие бы три буквы ни остались.');
    read('Ответ '+d.answer,'В зеркале '+d.reflection,d.answer===d.reflection?'good':'');
  }
  function grid(W,H,t){
    const row=d.cuts[t],{first,last,rows}=row;
    const assignment=Object.fromEntries([...word].map((v,i)=>[inputs[i],v]));
    const index=s=>parseInt([...s].map(x=>assignment[x]).join(''),2);
    const chosen=index(first),column=index(last),value=rows[chosen];
    const narrow=small(),bands=rows.length===32&&!narrow?2:1,lines=rows.length/bands;
    const band=W/bands,l=band*.25,r=band*.77,dx=(r-l)/value.length;
    const top=71,dh=(H-top-35)/lines,dy=Math.min(dh*.7,15),w=Math.min(dx*.78,30);
    const ids=[...new Set(rows)].sort(),pad=j=>j.toString(2).padStart(first.length,'0');
    label('Остались '+last+'    ·    разных строк '+row.count+' из '+rows.length,W/2,25,4,'center',narrow?12:14,true);
    for(let i=0;i<bands;i++){
      const a=i*band;
      label(first,a+l/2,56,5,'center',11,true);
      for(let j=0;j<value.length;j++){
        label(j.toString(2).padStart(last.length,'0'),a+l+dx*(j+.5),56,j===column?1:5,'center',dx<24?9:11,true);
      }
      label('Код',a+r+(band-r)*.5,56,5,'center',11,true);
    }
    const ranking=rows.map((s,i)=>i).sort((a,b)=>ids.indexOf(rows[a])-ids.indexOf(rows[b])||a-b);
    ranking.forEach((j,i)=>{
      const base=Math.floor(i/lines)*band,y=top+dh*((i%lines)+.5);
      const group=ids.indexOf(rows[j]),same=value===rows[j];
      if(j===chosen||same||group%2)box(base+6,y-dh*.49,band-12,dh*.98,j===chosen?'#285451':same?'#433660':'#19223b',3);
      label(pad(j),base+l/2,y+3.5,j===chosen?1:5,'center',dh<15?10:12,true);
      for(let h=0;h<value.length;h++){
        const x=base+l+dx*(h+.5),selected=j===chosen&&column===h;
        if(selected)box(x-w/2-2,y-dy*.5-2,w+4,dy+4,4,4);
        box(x-w/2,y-dy*.5,w,dy,+rows[j][h]?1:0,2);
      }
      label(group+1,base+r+(band-r)*.5,y+3.5,same?1:4,'center',dh<15?10:12,true);
    });
    label('Прочитаны '+first+'    ·    разные ответы требуют разной памяти',W/2,H-12,5,'center',narrow?9:12);
    pick=(x,y)=>{
      const a=Math.floor(x/band),j=Math.floor((y-top)/dh);
      if(j<0||j>=lines)return;
      const i=ranking[a*lines+j],b=Math.floor((x-a*band-l)/dx);
      if(i===undefined)return;
      const u=pad(i),v=(b>=0&&b<value.length?b:column).toString(2).padStart(last.length,'0');
      word=[...inputs.slice(0,n)].map(c=>first.includes(c)?u[first.indexOf(c)]:v[last.indexOf(c)]).join('');
      runAt(t);
    };
    set('slBadge','Последние '+last);set('slTick',(t+1)+' / '+d.cuts.length);
    set('slCaption','Ползунок меняет набор последних букв. Бирюзовый прямоугольник — ответ 1. Одинаковые строки можно хранить под одним кодом. Нажмите на ячейку, чтобы выбрать вход.');
    set('slTitle','У входа '+word+' строка '+value);
    set('slInfo','Если остались буквы '+last+', нужно различать '+row.count+' вариантов. Для выбранной строки возможных префиксов — '+rows.filter(s=>s===value).length+'.');
    set('slDetail','Перебрано наборов последних букв — '+d.cuts.length+'. Лучший порядок на всех шагах — '+d.order+'. Для него пиковая память равна '+d.width+'.');
    read('Код '+(ids.indexOf(value)+1),'Ответ '+d.answer,'good');
  }
  let restore=null;
  function runAt(t){restore=t;run()}
  function tape(W,H,t){
    set('slTick','h = '+t);set('slBadge',count(d.seed.length)+' клеток');
    if(!raw){
      label(scanError?'Ошибка проверки':'Проверяем все пары…',W/2,H/2,4,'center',14,true);
      set('slTitle',scanError||'Горизонтальный запуск');
      set('slInfo','В расчёт передана только двоичная начальная строка.');
      set('slCaption','Один шаг меняет все непересекающиеся пары. В следующий раз начало пар сдвигается на одну клетку.');
      set('slDetail','Расчёт идёт в браузере.');read('—','Проверка');return;
    }
    const i=focus??raw.L-1-t;
    const locate=drawOpenTape(raw,t,i,tools);
    pick=(x,y)=>{const a=locate(x,y);if(a){focus=a.x;changeTime(a.h)}};
    set('slTitle','Проверены все '+count(raw.L)+' полутактов');
    set('slCaption','Время идёт вниз. Внизу крупно показана часть выбранного кадра. Нажмите на рисунок, чтобы рассмотреть любое место. Белая линия отмечает текущий полутакт.');
    set('slInfo','Вплоть до последнего полутакта обе внешние области пусты. На последнем внутри не осталось частиц.');
    set('slDetail',d.answer?'На последнем шаге в позиции −1 появилась единица.':'На последнем шаге лента полностью опустела. Ответ 0 известен, потому что срок чтения задан заранее.');
    read(t===raw.L?'Ответ '+d.answer:'x = '+i,t===raw.L?'Внутри пусто':'Клетка   '+raw.at(t,i),t===raw.L?'good':'');
  }
  function draw(){
    if(!d)return;
    pick=null;
    const {W,H}=canvas();
    [mirrorDiagram,grid,tape][view](W,H,time());
  }
  return {init,stop,settings,update,draw,click:(x,y)=>pick?.(x,y),error};
}
