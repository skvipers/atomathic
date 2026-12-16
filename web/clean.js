'use strict';
function makeCleanLab(tools){
  const {get,set,hide,choose,bind,run,read,seek,time,changeTime,box,label,line,dot,canvas,debounce}=tools;
  const modes=['gaps','table','formula','five'];
  const hard=['930b51de','0673ead2','067ad198','067ad398'];
  const schemes={
    gaps:'В трёх соседних позициях меняется только место ноля. На 24 участках недоступны ровно две таблицы. На 25 доступны все.',
    compact:'Два одинаковых участка по шесть единиц. На каждый поступает 32 бита. Управляющий поток определяет программу.',
    S:'Команды заданы участками ленты. Для всех участков с края идёт один и тот же сигнал.',
    T:'Участки одинаковы. Команды задаёт поток. В обоих форматах из 18 секций совпадают длина, число единиц и полная запись ответа.'
  };
  let mode=0,view=0,initial=0,bits='10101',d=null,raw=null,hit=null,timer=0,focus=null;
  const field=id=>get(id).value.trim();
  const holes=()=>field('clHoles');
  const maximum=()=>d?[d.steps.length,raw.L,d.query.length][view]:0;
  function stop(){
    clearInterval(timer);timer=0;
    set('clPlay','▶ Пуск');get('clPlay').setAttribute('aria-pressed','false');
  }
  function jump(t){stop();changeTime(Math.max(0,Math.min(maximum(),t)))}
  function error(message){
    stop();set('clWarn',message);hide('clWarn',false);
    get('clSeed').value='';set('clCost','');set('clWidth','');set('clAddr','');
    get('clUnpack').disabled=true;d=raw=null;
  }
  function setHoles(s){
    mode=0;get('clHoles').value=s;view=0;run();
  }
  function changeHole(i,p){
    const s=d?.holes||holes();
    if(i<s.length)setHoles(s.substring(0,i)+p+s.substring(i+1));
  }
  function toggleBits(i){
    bits=bits.slice(0,i)+(+bits[i]^1)+bits.slice(i+1);run();
  }
  function button(text,desc,fn){
    const b=document.createElement('button');
    b.textContent=text;b.title=desc;b.setAttribute('aria-label',desc);b.onclick=fn;
    return b;
  }
  function choices(){
    const s=holes(),el=get('clTriples');
    const on=/^[012]{1,25}$/.test(s);
    el.replaceChildren();
    if(on)[...s].forEach((c,i)=>{
      const group=document.createElement('div');
      group.setAttribute('role','group');group.setAttribute('aria-label','Тройка '+(i+1));
      for(let j=0;j<3;j++){
        const b=button(j===+c?'0':'1','Тройка '+(i+1)+', поставить ноль на место '+j,()=>changeHole(i,j));
        b.setAttribute('aria-pressed',j===+c);group.append(b);
      }
      el.append(group);
    });
    get('clEdit').children[0].disabled=!on||s.length>=25;
    get('clEdit').children[1].disabled=!on||s.length<=1;
  }
  function makeRing(){
    const loop=get('clLoop'),svg=loop.querySelector('svg');
    const points=[[73,18],[127,57],[106,121],[40,121],[19,57]];
    points.forEach(([x,y],i)=>{
      const [u,v]=points[(i+1)%5],edge=document.createElementNS(svg.namespaceURI,'line');
      for(const [a,b] of Object.entries({x1:x,y1:y,x2:u,y2:v}))edge.setAttribute(a,b);
      svg.append(edge);
      const name='ABCDE'[i],b=button(name,'Клетка '+name+', изменить бит',()=>toggleBits(i));
      b.style.left=x+'px';b.style.top=y+'px';loop.append(b);
    });
  }
  function showRing(show){
    for(const id of ['clRing','clRule'])hide(id,!show);
    for(const id of ['clBits','clEntry'])hide(id,show);
    if(!show)return;
    const points=get('clLoop').querySelectorAll('button'),edges=get('clLoop').querySelectorAll('line');
    let n=0,pairs=0;
    for(let i=0;i<5;i++){
      const on=bits[i]==='1',edge=on&&bits[(i+1)%5]==='1';
      n+=Number(on);pairs+=Number(edge);
      points[i].setAttribute('aria-pressed',on);edges[i].classList.toggle('on',edge);
    }
    const add=Number(n>=4),sum=n+pairs+add;
    set('clNumber',bits);set('clActive',n);set('clLinks',pairs);
    set('clSum',n+'+'+pairs+'+'+add+' = '+sum);
    set('clParity',sum%2?'Нечётно → 1':'Чётно → 0');
  }
  function truth(){
    const s=field('clMask'),el=get('clTruth');
    el.replaceChildren();
    const idx=hard.indexOf(s.toLowerCase());choose('clHard',idx);showRing(idx===0);
    if(!/^[a-fA-F0-9]{8}$/.test(s))return;
    const mask=parseInt(s,16)>>>0;
    for(let i=0;i<32;i++){
      const term=i.toString(2).padStart(5,'0'),v=mask>>>i&1;
      const b=button(v,'Изменить ответ для '+term,()=>{
        get('clMask').value=((mask^(1<<i))>>>0).toString(16).padStart(8,'0');run();
      });
      b.setAttribute('aria-pressed',!!v);b.classList.toggle('picked',bits===term);el.append(b);
    }
  }
  function init(){
    makeRing();
    bind('clMode',i=>{mode=i;view=0;run()});
    bind('clInit',i=>{initial=i;run()});
    bind('clEdit',i=>setHoles(i===0?holes()+'0':i===1?holes().slice(0,-1):'0021202'));
    bind('clExamples',i=>setHoles(['0000000','1','1111000201200001000'][i]));
    bind('clGoals',i=>{get('clGoal').value=['3444446','6444443','1234560','0000000'][i];run()});
    bind('clHard',i=>{get('clMask').value=hard[i];run()});
    bind('clExpr',i=>{get('clFormula').value=get('clExpr').children[i].textContent;run()});
    for(let i=0;i<5;i++){
      const name='ABCDE'[i];
      get('clBits').append(button('',name+', изменить бит',()=>toggleBits(i)));
    }
    for(const id of ['clScheme','clCompiler','clReader','clLimit'])get(id).onchange=()=>{
      if(id==='clReader')view=2;
      run();
    };
    for(const id of ['clHoles','clGoal','clFormula','clMask'])get(id).oninput=()=>{
      stop();get('clUnpack').disabled=true;
      if(id==='clHoles')choices();
      if(id==='clMask')truth();
      debounce();
    };
    get('clUnpack').onclick=()=>{if(d?.holes)setHoles(d.holes)};
    get('clCopy').onclick=async()=>{
      const el=get('clSeed');
      try{await navigator.clipboard.writeText(el.value);set('clCopy','Скопировано')}
      catch{el.select();notify('Лента выделена. Нажмите Ctrl+C.')}
    };
    bind('clView',i=>{
      if(!d)return;
      const t=time(),old=view,ratio=t/maximum();
      view=i;focus=null;choose('clView',i);
      let value=Math.round(ratio*maximum());
      if(old===0&&i===1&&t&&ratio<1){
        const p=d.steps[t-1];value=p.h;focus=2*(d.epoch+p.u)-p.h;
      }
      if(old===1&&i===0&&ratio<1)value=d.steps.filter(s=>s.h<=t).length;
      seek(maximum(),value);jump(value);
    });
    bind('clStops',i=>{
      if(!d)return;
      focus=null;
      if(i!==1){jump(i===0?0:maximum());return}
      const actions=view===1?d.steps.map(s=>s.h):view===2?d.replies[d.answer].taps.map(t=>t+1):null;
      jump(actions?(actions.find(t=>t>time())??(time()<maximum()?maximum():0)):(time()+1)%(maximum()+1));
    });
    get('clPlay').onclick=()=>{
      if(!d||timer){stop();return}
      if(time()===maximum())changeTime(0);
      focus=null;
      set('clPlay','Ⅱ Пауза');get('clPlay').setAttribute('aria-pressed','true');
      const n=maximum(),stride=Math.max(1,Math.ceil(n/240));
      timer=setInterval(()=>{
        changeTime(Math.min(n,time()+stride));
        if(time()===n)stop();
      },Math.min(700,Math.max(28,Math.round(6000/n))));
    };
    for(const id of ['slTime','slNext','slBack'])get(id).addEventListener('pointerdown',stop);
    get('slTime').addEventListener('keydown',stop);
  }
  function settings(){
    stop();focus=null;hide('clWarn',true);
    choose('clMode',mode);choose('clView',view);choose('clInit',initial);
    ['clGapPanel','clTablePanel','clLogicPanel','clFivePanel'].forEach((id,i)=>hide(id,mode!==i));
    hide('clUniv',mode>=2);hide('clInputs',mode<2);
    const scheme=field('clScheme');
    set('clSchemeInfo',schemes[scheme]);hide('clUnpack',scheme!=='gaps');
    if(mode===0)choices();
    if(mode===3)truth();else showRing(false);
    const goal=field('clGoal'),mask=field('clMask'),formula=field('clFormula').toUpperCase();
    const ok=[/^[012]{1,25}$/.test(holes()),/^[0-6]{7}$/.test(goal),!!formula,/^[0-9a-f]{8}$/i.test(mask)][mode];
    if(!ok){
      error(['От 1 до 25 цифр. Используйте 0, 1, 2.','Нужно ровно семь цифр от 0 до 6.',
             'Введите логическую формулу.','Введите восемь цифр от 0 до 9 или букв A–F.'][mode]);
      return null;
    }
    return {mode:modes[mode],initial,holes:holes(),goal,scheme,formula,mask,bits,
            compiler:field('clCompiler'),reader:field('clReader'),capacity:+field('clLimit')};
  }
  function update(data){
    d=data;raw=openTape(d.seed);
    const observed=raw.exits.map(h=>h-raw.L);
    const out=d.replies[d.answer].output;
    const want=[...out].flatMap((b,i)=>+b?[2*(i+1-out.length)]:[]);
    if(raw.counts[raw.L]||String(observed)!==String(want)||
        d.steps.some(s=>raw.at(s.h,2*(d.epoch+s.u)-s.h)!==(s.state===0?1:2))){
      throw Error('Прямой опыт на парах не совпал с переходами. Проверьте начальную строку.');
    }
    set('clCheck','✓ Браузер проверил '+raw.L+' полутактов. До чтения сигналов нет. После чтения лента внутри пуста.');
    get('clUnpack').disabled=false;
    set('clCopy','Копировать ленту');get('clSeed').value=d.seed;
    set('clCost',raw.L.toLocaleString('ru-RU')+' клеток, из них единиц — '+(d.seed.split('1').length-1)+
        '. Первый символ имеет координату 0. Для проверки выберите «Вся лента».');
    set('slPlotTitle',['Программа из пробелов','Таблица '+d.table,'Логическая формула','Пять входов'][mode]);
    if(mode>=2){
      [...get('clBits').children].forEach((b,i)=>{
        const x='ABCDE'[i];
        b.textContent=x+' '+bits[i];b.setAttribute('aria-pressed',bits[i]==='1');
        b.disabled=!d.names.includes(x);
      });
      set('clWidth',[...d.order].join(' → ')+'. При однократном чтении нужно состояний — '+d.once+
          '. В этой программе после каждого чтения занято '+d.widths.slice(1).join(' → ')+
          '. Максимум — '+Math.max(...d.widths)+'.');
      set('clAddr','Вход '+bits+' · позиция '+d.address+' · ответ '+d.answer+'.');
    }
    seek(maximum());
  }
  function route(W,H,t){
    const {ctx}=canvas(),small=W<500,n=d.steps.length;
    const margin=small?27:50,right=W-margin;
    const y0=110,y1=H-62,dx=(right-margin)/n,dy=(y1-y0)/(d.labels-1);
    const x=i=>margin+i*dx,y=i=>y0+i*dy,mid=i=>x(i+.5);
    const pick=Math.min(n-1,Math.max(0,t-1));
    const logic=mode>=2;
    label(d.holes?'Позиция ноля':logic?'Чтения входов':'Участки ленты',W/2,23,4,'center',13,true);
    label('Вход',small?6:15,94,5,'left',11);
    label('Выход',W-(small?6:15),94,5,'right',11);
    if(t)box(x(pick)+1,31,Math.max(3,dx-2),H-78,'#ac98ff18',6);
    if(d.holes){
      for(let j=0;j<3;j++){
        label(j,small?8:17,44+17*j,5,'center',10);
        for(let i=0;i<n;i++){
          const r=Math.min(5,dx*.32),cy=40+j*17;
          if(+d.holes[i]===j){
            ctx.beginPath();ctx.arc(mid(i),cy,r+.85,0,Math.PI*2);
            ctx.strokeStyle='#c2abff';ctx.lineWidth=1.6;ctx.stroke();
          }else dot(mid(i),cy,r,1);
        }
      }
    }else if(logic){
      const fw=dx*d.per;
      for(let i=0;i<d.commands.length;i++){
        const mx=x(i*d.per)+fw/2;
        box(mx-Math.min(fw*.44,28),35,Math.min(fw*.88,56),43,+d.selected[i]?'#17423f':'#283152',6);
        label(d.order[i],mx,52,5,'center',12,true);
        label(d.selected[i],mx,71,+d.selected[i]?1:4,'center',14,true);
      }
    }else{
      d.steps.forEach((s,i)=>{
        const str=d.scheme==='S'?s.cells:s.control;
        const w=Math.min(35,dx*.72),pitch=45/Math.ceil(str.length/4);
        for(let j=0;j<str.length;j++){
          const v=+str[j];box(mid(i)-w/2+j%4*w/4,33+Math.floor(j/4)*pitch,Math.max(1,w/4-1),pitch-1,v,1);
        }
      });
    }
    for(let i=0;i<d.labels;i++){
      line(margin,y(i),right,y(i),0,true);
      label(i,margin-9,y(i)+4,i===d.initial?1:5,'right',12,true);
      label(i,right+9,y(i)+4,i===d.answer?1:5,'left',12,true);
    }
    function arc(j,a,b,active){
      ctx.beginPath();ctx.moveTo(x(j),y(a));
      const q=dx*.47;
      ctx.bezierCurveTo(x(j)+q,y(a),x(j+1)-q,y(b),x(j+1),y(b));
      ctx.strokeStyle=active?'#51e1be':'#485678';
      ctx.lineWidth=active?2.8:1;ctx.stroke();
    }
    for(let i=0;i<n;i++){
      ctx.globalAlpha=i<t?.8:.36;
      for(let j=0;j<d.labels;j++)arc(i,j,+d.steps[i].table[j],false);
    }
    ctx.globalAlpha=1;
    let a=d.initial;
    for(let i=0;i<=t;i++){
      dot(x(i),y(a),i===t?6:3.4,1);
      if(i<t){const b=d.steps[i].state;arc(i,a,b,true);a=b}
    }
    dot(x(t),y(a),2.6,4);
    label(d.initial,margin,H-20,5,'center',14,true);
    const step=t?d.steps[t-1]:null;
    label(step?'Участок '+t+'    '+step.table:'Начало',W/2,H-19,4,'center',13,true);
    label(a,right,H-19,1,'center',16,true);
    hit=(px,py)=>{
      const i=Math.floor((px-margin)/dx);
      if(d.holes&&i>=0&&i<n&&py>=31&&py<83)changeHole(i,Math.round((py-40)/17));
      else if(px<=margin&&py>y0-dy/2&&py<y1+dy/2&&mode<2){
        initial=Math.round((py-y0)/dy);run();
      }else jump(Math.round((px-margin)/dx));
    };
    set('slCaption',d.holes?'Нажмите на кружок сверху, чтобы переместить ноль. Слева можно выбрать вход. Бирюзовая линия показывает путь одного носителя. Серые линии — остальные варианты.':
        d.scheme==='small'?'Одно чтение занимает ровно один участок. Между участками носитель принимает только показанные состояния. Вся начальная строка занимает '+raw.L+' клеток, из них единиц — '+(d.seed.split('1').length-1)+'.':
        logic?'Каждая буква управляет двумя секциями. Память считаем после второй секции каждой буквы. Между ними носитель может принимать любое из семи состояний.':
        'Сверху показаны клетки '+(d.scheme==='S'?'левой части начальной диагонали. После подготовки в них есть молекулы.':'входного потока для каждой секции. Бирюзовые точки означают единицы.'));
    set('slTitle',t===0?'Начальное состояние '+a:'Участок '+t+' · '+(t===1?d.initial:d.steps[t-2].state)+' → '+a);
    set('slInfo',t?'Старый участок пуст. Носитель на позиции '+step.offset+' следующего участка. Встретить его на ленте можно при h = '+step.h+'.':
        'Все инструкции уже находятся на исходной строке. До первого столкновения начальное состояние задаётся тремя единицами.');
    set('slDetail',t===n?(logic?'На последнем шаге запрос 11 поглощает носитель. Для истины остаётся одна единица, для лжи лента пуста.':
        'Таблица всего пути — '+d.table+'. Результат снаружи можно разобрать на вкладке «Сигнал».'):
        'Осталось участков — '+(n-t)+'. Пока наружу не вышло ни одного импульса.');
    read(t===n?(logic?'Ответ '+a:d.initial+' → '+a):'Состояние '+a,
        t===n?'Внутри пусто после чтения':t+' из '+n+' участков',t===n?'good':'');
  }
  function tape(W,H,t){
    const start=d.epoch*2;
    const last=d.steps.filter(s=>s.h<=t).at(-1);
    let pos=last?2*(d.epoch+last.u)-last.h:start-12;
    if(t>d.steps.at(-1).h)pos=Math.max(-1,raw.L-1-t);
    const pick=drawOpenTape(raw,t,focus??pos,tools);
    hit=(x,y)=>{
      const p=pick(x,y);
      if(p){focus=p.x;jump(p.h)}
    };
    const seen=raw.exits.filter(x=>x<=t).length;
    set('slCaption','Прямой опыт на парах клеток. Время идёт вниз. Бирюзовый цвет означает 1, оранжевый — 2. Снизу крупно показан фрагмент белой строки. Выберите точку на рисунке, чтобы рассмотреть её.');
    set('slTitle',t===raw.L?'Последний кадр':'Полутакт '+t+' из '+raw.L);
    set('slInfo','В исходных границах занято '+raw.counts[t]+' мест. Через клетку −1 к этому моменту прошло импульсов — '+seen+'.');
    set('slDetail',mode>=2?'В последнем кадре ответ находится ровно в клетке −1. До этого она пуста.':
        'На рисунке показаны места от −1 до '+raw.L+'. За левой границей единицы продолжают движение с постоянной скоростью.');
    read(t===raw.L?'Ответ '+d.answer:'x = '+(focus??pos),
        t===raw.L?'Внутри пусто':'Значение клетки   '+raw.at(t,focus??pos),t===raw.L?'good':'');
  }
  function signal(W,H,t){
    const {ctx}=canvas(),small=W<500,entries=d.replies;
    const m=d.query.length,step=Math.min((W-(small?76:137))/m,41);
    const sx=(W-step*m-(small?28:60))/2,sy=100,dh=Math.min(57,(H-150)/entries.length);
    const x=j=>sx+step*(j+.5),y=i=>sy+dh*(i+.5);
    const current=entries[d.answer],shown=current.taps.filter(j=>j<t);
    label('Когда измерять выход',W/2,25,4,'center',14,true);
    label('u',sx-10,52,5,'right',10);
    for(let j=0;j<m;j++){
      if(j===0||j===m-1||step>21||j%Math.ceil(28/step)===0&&j<m-Math.ceil(14/step))
        label(j+1,x(j),52,5,'center',10);
      if(step>10)label(d.query[j],x(j),78,2,'center',12,true);
      else if(+d.query[j])box(x(j)-step*.34,65,step*.68,12,2,1);
    }
    label('→',sx-10,78,2,'right',13,true);
    for(let i=0;i<entries.length;i++){
      const e=entries[i],yc=y(i);
      if(i===d.answer)box(7,yc-dh*.47,W-14,dh*.94,'#24414c',6);
      label(i,sx-10,yc+4,i===d.answer?1:4,'right',13,true);
      const visible=e.taps.filter(j=>j<t);
      const code=visible.map(j=>e.output[j]).join('').padEnd(e.code.length,'·');
      label(code,sx+step*m+9,yc+4,i===d.answer?1:5,'left',small?10:12,true);
      for(let j=0;j<m;j++){
        ctx.globalAlpha=j<t?1:.24;
        const on=+e.output[j],a=Math.min(14,step*.76);
        if(step>=9){
          if(e.taps.includes(j))box(x(j)-a/2-1,yc-11,a+2,22,'#674f9b',2);
          dot(x(j),yc,on?Math.min(4,step*.28):1.6,on?1:e.taps.includes(j)?4:0);
        }else{
          if(on)box(x(j)-a/2,yc-6,a,12,1,1);
          if(e.taps.includes(j))box(x(j)-Math.max(1,a/2),yc+8,Math.max(2,a),4,3,1);
        }
      }
      ctx.globalAlpha=1;
    }
    line(sx+step*t,57,sx+step*t,sy+dh*entries.length,4);
    label('Измерения   '+(shown.map(j=>j+1).join('  ·  ')||'—'),W/2,H-19,4,'center',small?11:13,true);
    hit=(px,py)=>{
      const i=Math.floor((py-sy)/dh);
      if(mode<2&&px<sx&&i>=0&&i<7){initial=i;run()}
      else jump(Math.floor((px-sx)/step)+1);
    };
    const consistent=entries.map((e,i)=>shown.every(j=>e.output[j]===current.output[j])?i:null).filter(x=>x!==null);
    set('slCaption','Каждая строка — возможное состояние перед чтением. Подсвечена строка данного опыта. Сверху оранжевым показан запрос, бирюзовым — ответ. Фиолетовые метки отмечают только измеряемые биты.');
    set('slTitle',t===m?'Чтение завершено':'Измерено '+shown.length+' из '+current.taps.length);
    set('slInfo',d.reader==='adaptive'&&mode<2?'Входная строка фиксирована. Следующий момент измерения зависит от уже увиденных битов.':
        'Отсчёт начинается с первого бита последнего запроса. Для чтения нужны только отмеченные позиции.');
    set('slDetail','С наблюдениями совместимы состояния '+consistent.join(', ')+'.'+(t===m?' После чтения не осталось ни одной частицы внутри.':''));
    read(consistent.length===1?'Ответ '+consistent[0]:'Вариантов '+consistent.length,
         'Код   '+(shown.map(j=>current.output[j]).join('')||'—'),consistent.length===1?'good':'');
  }
  function draw(){
    const t=time(),{W,H}=canvas();
    hit=null;
    set('slTick',(view===1?'h = ':view===2?'u = ':'')+t+(view===1?'':' / '+maximum()));
    set('slBadge',view===1?'Правило 31128803':view===2?'Выход в x = −1':
        mode===0?'Таблица '+d.table:mode===1?'Участков — '+d.steps.length:'Чтений — '+d.order.length);
    [route,tape,signal][view](W,H,t);
  }
  return {init,settings,update,draw,click:(x,y)=>hit?.(x,y),stop,error};
}
