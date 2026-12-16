'use strict';
// Assembly experiments share navigation, transport and a high-DPI canvas.
const selfLab=(()=>{
  const sections=experimentMenu.keys('chemistry').slice(12);
  const names=['','Emission','Rhythm','Subtraction','Counter','Phases','Division','Frequency','Price','Receiver','Silence','Interval','Pulse','Program','Clean','Rings'];
  const get=id=>document.getElementById(id);
  const set=(id,value)=>{get(id).textContent=value};
  const hide=(id,yes)=>{get(id).hidden=yes};
  const colors=['#343d59','#53e0bf','#ffac64','#b295ff','#f0f3ff','#a2aecb','#ff897e'];
  const programs=['(()())','++?---?'];
  let active=-1,ready=false,serial=0,mode=0,view=0,bit=1,info=null,args=null,pending;
  let ctx,W,H,pmMode=0,pmSample=0,pmMax=6,zoom=true;
  const time=()=>+get('slTime').value;

  function choose(id,n){
    [...get(id).children].forEach((b,i)=>{
      b.classList.toggle('active',i===n);
      b.setAttribute('aria-pressed',i===n);
    });
  }
  function bind(id,action){
    [...get(id).children].forEach((b,i)=>b.onclick=()=>action(i));
  }
  function button(id,text,action){
    const b=document.createElement('button');
    b.textContent=text;
    b.onclick=action;
    get(id).append(b);
    return b;
  }
  function countWords(n,one,two,many){
    return n+' '+(n%100>=11&&n%100<=14?many:n%10===1?one:n%10>=2&&n%10<=4?two:many);
  }
  const pulses=n=>countWords(n,'импульс','импульса','импульсов');
  function label(msg,x,y,color=5,align='left',size=12,bold=false){
    ctx.textAlign=align;
    ctx.fillStyle=colors[color];
    ctx.font=(bold?'600 ':'')+size+'px "Segoe UI",sans-serif';
    ctx.fillText(msg,x,y);
  }
  function line(x1,y1,x2,y2,color=0,dashed=false){
    ctx.strokeStyle=colors[color];
    ctx.lineWidth=1;
    ctx.setLineDash(dashed?[4,4]:[]);
    ctx.beginPath();
    ctx.moveTo(x1,y1);
    ctx.lineTo(x2,y2);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  function dot(x,y,r,color=1){
    ctx.fillStyle=colors[color];
    ctx.beginPath();
    ctx.arc(x,y,r,0,Math.PI*2);
    ctx.fill();
  }
  function box(x,y,w,h,color,r=3){
    ctx.fillStyle=typeof color==='number'?colors[color]:color;
    ctx.beginPath();
    ctx.roundRect(x,y,w,h,Math.min(r,w/2,h/2));
    ctx.fill();
  }
  function read(result,subtitle,status=''){
    set('slResult',result);
    set('slValue',subtitle);
    get('slRead').dataset.status=status;
  }
  function changeTime(n){
    get('slTime').value=n;
    draw();
  }
  function seek(max,start=max){
    get('slTime').min=0;
    get('slTime').max=max;
    get('slTime').value=start;
    get('slTime').disabled=max===0;
  }
  function pickCounter(i){
    mode=i;
    choose('ctMode',mode);
    hide('ctInitialLabel',!mode);
    set('ctPrompt',mode?'Команды':'Строка скобок');
    get('ctText').value=programs[i];
    get('ctKeys').replaceChildren();
    for(const c of mode?'+-?':'()'){
      button('ctKeys',c,()=>{
        const field=get('ctText');
        if(field.value.length<32)field.value+=c;
        field.focus();
        run();
      });
    }
    button('ctKeys','⌫',()=>{
      get('ctText').value=get('ctText').value.slice(0,-1);
      run();
    }).setAttribute('aria-label','Удалить последний символ');
    button('ctKeys','Очистить',()=>{get('ctText').value='';run()});
    get('ctExamples').replaceChildren();
    for(const s of mode?['++?---?','-?++?','+++--?']:['(()())','())(','(()','()()']){
      button('ctExamples',s,()=>{get('ctText').value=s;get('ctInitial').value=0;run()});
    }
    set('ctTip',mode?
      'Каждая M сверх первой хранит одну единицу. + добавляет её, − вычитает до нуля, ? проверяет, есть ли запас.':
      'Открытие добавляет M. При каждом закрытии ждём импульс. В конце запрос ? должен пройти в тишине.');
  }
  const shared={get,set,hide,choose,bind,run,read,seek,time,changeTime,box,label,dot,line,
    countWords,canvas:()=>({W,H,ctx}),debounce:()=>{
      clearTimeout(pending);++serial;
      pending=setTimeout(run,70);
    }};
  const receiver=makeReceiver(shared),silence=makeSilence(shared),interval=makeInterval(shared);
  const pulseLab=makePulseLab(shared),programLab=makeProgramLab(shared);
  const cleanLab=makeCleanLab(shared),ringLab=makeRingLab(shared);
  function init(){
    ready=true;
    priceInit();
    receiver.init();
    silence.init();
    interval.init();
    pulseLab.init();
    programLab.init();
    cleanLab.init();
    ringLab.init();
    for(let i=0;i<=12;i++)get('ctInitial').add(new Option(i,i));
    bind('ctMode',i=>{pickCounter(i);run()});
    bind('ctView',i=>{view=i;choose('ctView',view);draw()});
    bind('emBit',i=>{bit=i;run()});
    bind('pmMode',i=>{pmMode=i;pmSample=0;run()});
    bind('pmExamples',i=>{
      get('pmText').value=get('pmExamples').children[i].textContent;
      pmSample=0;
      run();
    });
    get('pmText').oninput=()=>{pmSample=0;run()};
    get('pmSample').onchange=()=>{pmSample=+get('pmSample').value;run()};
    bind('dvExamples',i=>{get('dvNumber').value=get('dvExamples').children[i].textContent;run()});
    get('dvNumber').oninput=run;
    get('dvMode').onchange=run;
    get('dvTry').onclick=()=>{get('dvMode').value='last';run()};
    get('dvJump').onclick=()=>{if(info?.stamp!==undefined)changeTime(info.stamp)};
    for(let i=0;i<=10;i++)get('fqWeight').add(new Option(i,i));
    for(let i=0;i<6;i++)get('fqDelay').add(new Option(i?'u = 25n + '+i:'u = 25n',i));
    for(const id of ['fqKind','fqWeight','fqEdge','fqDelay'])get(id).onchange=run;
    get('fqFour').onclick=()=>{
      zoom=true;
      get('fqWeight').value='4';get('fqEdge').value='1';
      get('fqKind').value='3';get('fqDelay').value='5';run();
    };
    get('fqZoom').onclick=()=>{
      if(active!==7||!info?.exact)return;
      zoom=!zoom;
      frequency();draw();
    };
    get('fqReset').onclick=()=>{
      get('fqWeight').value='';get('fqEdge').value='0';get('fqKind').value='3';get('fqDelay').value='0';run();
    };
    for(const id of ['emKind','emPhase','ctInitial','ctText','ctProtocol','rhD','rhDepth','rhRepeats','sbA','sbB','sbLarge']){
      get(id).oninput=run;
    }
    get('rhD').oninput=()=>{
      clearTimeout(pending);
      ++serial;
      settings();
      pending=setTimeout(run,120);
    };
    get('sbSwap').onclick=()=>{
      const a=get('sbA'), b=get('sbB'), v=a.value;
      a.value=b.value;
      b.value=v;
      run();
    };
    get('sbEqual').onclick=()=>{get('sbB').value=get('sbA').value;run()};
    get('rhFit').onclick=()=>{
      const m=+get('rhDepth').value;
      if(m===3)get('rhRepeats').value=1;
      get('rhD').value=m===1?4:18*(+get('rhRepeats').value)*7**(m-2)+4;
      run();
    };
    get('rhTight').onclick=()=>{get('rhD').value=4;run()};
    get('slTime').oninput=draw;
    get('slNext').onclick=()=>changeTime(time()+1);
    get('slBack').onclick=()=>changeTime(time()-1);
    get('slCanvas').onclick=e=>{
      if(info&&active===9)return receiver.click(e.offsetX,e.offsetY);
      if(info&&active===10)return silence.click(e.offsetX,e.offsetY);
      if(info&&active===11)return interval.click(e.offsetX,e.offsetY);
      if(info&&active===12)return pulseLab.click(e.offsetX,e.offsetY);
      if(info&&active===13)return programLab.click(e.offsetX,e.offsetY);
      if(info&&active===14)return cleanLab.click(e.offsetX,e.offsetY);
      if(info&&active===15)return ringLab.click(e.offsetX,e.offsetY);
      if(info&&active===8)return priceClick(e.offsetX,e.offsetY);
      if(info&&(active===5||active===6)){
        const h=info.candidates?H-157:H-91;
        changeTime(Math.floor((e.offsetY-39)*info.rows.length/h));
        return;
      }
      if(info&&active===7){
        const max=info.curves.sparse.length,start=+get('slTime').min;
        const n=Math.round(start+(max-start)*(e.offsetX-53)/(W-72));
        changeTime(Math.max(start,Math.min(max,n)));
        return;
      }
      if(!info||active!==4||view)return;
      const n=info.rows.length+1;
      changeTime(Math.max(0,Math.min(n-1,Math.floor((e.offsetX-31)*n/(W-44)))));
    };
    for(const prefix of ['ct','pm','dv'])get(prefix+'Copy').onclick=async()=>{
      const field=get(prefix+'Seed');
      try{await navigator.clipboard.writeText(field.value);set(prefix+'Copy','Скопировано')}
      catch{field.select();notify('Лента выделена. Нажмите Ctrl+C.')}
    };
    pickCounter(0);
    choose('ctView',0);
    new ResizeObserver(draw).observe(get('slCanvas'));
  }
  function select(index){
    clearTimeout(pending);
    if(!ready)init();
    ++serial;
    active=index;
    info=null;
    hide('rxEdit',index!==9);
    hide('siEditTime',index!==10);
    interval.stop();
    hide('icTransport',index!==11);
    pulseLab.stop();
    hide('paTransport',index!==12);
    hide('pgTransport',index!==13);
    cleanLab.stop();
    hide('clTransport',index!==14);
    hide('clCheck',index!==14);
    ringLab.stop();
    hide('rrTransport',index!==15);
    hide('fmPanel',index!==0);
    hide('slPanel',index<1);
    if(index===0)return formationLab.open();
    if(index<0)return;
    for(let i=1;i<names.length;i++)hide('sl'+names[i],i!==active);
    hide('ctView',active!==4);
    hide('slBadge',active===4);
    hide('slSeek',active===2);
    hide('fqCompare',true);
    run();
  }
  function settings(){
    if(active===9)return receiver.settings();
    if(active===10)return silence.settings();
    if(active===11)return interval.settings();
    if(active===12)return pulseLab.settings();
    if(active===13)return programLab.settings();
    if(active===14)return cleanLab.settings();
    if(active===15)return ringLab.settings();
    if(active===8)return priceSettings();
    if(active===1){
      choose('emBit',bit);
      const p=get('emPhase').value;
      return {bit,kind:get('emKind').value,phase:p==='off'?0:+p,bypass:p==='off'};
    }
    if(active===2){
      const d=+get('rhD').value,depth=+get('rhDepth').value;
      set('rhPitch',(2*d+1)+' и '+2*d);
      set('rhSize',7**depth);
      return {depth,d,repeats:+get('rhRepeats').value};
    }
    if(active===3){
      const a=+get('sbA').value,b=+get('sbB').value;
      set('sbAv',a);set('sbBv',b);
      return {a,b,large:get('sbLarge').value==='1'};
    }
    if(active===5){
      const bits=get('pmText').value;
      const valid=/^[01]{1,16}$/.test(bits),available=bits.length<=pmMax;
      hide('pmWarn',valid);
      get('pmText').setAttribute('aria-invalid',!valid);
      get('pmMode').children[2].disabled=!available;
      hide('pmLimit',available||!valid);
      set('pmLimit','Одна копия проверена до '+pmMax+' битов. Для длинного слова используйте режим «Копии».');
      if(!available&&pmMode===2)pmMode=1;
      choose('pmMode',pmMode);
      hide('pmSampleBox',pmMode!==1||!valid);
      get('pmBits').replaceChildren();
      if(!valid)return null;
      [...bits].forEach((b,i)=>{
        const el=button('pmBits',b,()=>{
          get('pmText').value=bits.slice(0,i)+(b==='1'?'0':'1')+bits.slice(i+1);
          run();
          get('pmBits').children[i]?.focus();
        });
        el.setAttribute('aria-label','Бит '+(i+1)+' · '+b+', изменить');
        el.setAttribute('aria-pressed',b==='1');
      });
      set('pmModeInfo',[
        'Нажимайте на биты. Ноль даёт шаг сборки за 6 тактов по u, единица за 9. Последние две M всегда совпадают.',
        'Каждый замер стирает свежую копию. Меняем момент сдвига входной серии и считаем, сколько импульсов поглотится до первого ответа.',
        'Один запрос для всех слов этой длины. Сравниваем только выход с таблицей ответов. После чтения цепочка может разрушиться.'
      ][pmMode]);
      return {bits,view:['assembly','copies','single'][pmMode],sample:pmSample};
    }
    if(active===6){
      const number=+get('dvNumber').value;
      set('dvValue',number);
      return {number,mode:get('dvMode').value};
    }
    if(active===7){
      const w=get('fqWeight').value;
      hide('fqClock',get('fqKind').value!=='3');
      return {weight:w===''?null:+w,edges:get('fqEdge').value==='1',delay:+get('fqDelay').value,
              compare:get('fqKind').value==='3'};
    }
    const field=get('ctText');
    const text=field.value.replaceAll('−','-');
    programs[mode]=text;
    const valid=(mode?/^[+?-]*$/:/^[()]*$/).test(text);
    field.setAttribute('aria-invalid',!valid);
    hide('ctWarn',valid);
    set('ctWarn',mode?'Допустимы +, − и ?.':'Допустимы только круглые скобки.');
    if(!valid)return null;
    return {text,mode:mode?'counter':'brackets',initial:mode?+get('ctInitial').value:0,
            balanced:get('ctProtocol').value==='even'};
  }
  async function run(){
    clearTimeout(pending);
    const id=++serial, cfg=settings();
    hide('slPlot',!cfg);hide('slReport',!cfg);
    if(!cfg){info=null;return}
    try{
      const data=await request(sections[active],cfg);
      if(id!==serial)return;
      args=cfg;
      info=data;
      if(active===1)emission();
      if(active===2)rhythm();
      if(active===3)subtraction();
      if(active===4)counter();
      if(active===5)phases();
      if(active===6)division();
      if(active===7)frequency();
      if(active===8)price();
      if(active===9)receiver.update(info);
      if(active===10)silence.update(info);
      if(active===11)interval.update(info);
      if(active===12)pulseLab.update(info);
      if(active===13)programLab.update(info);
      if(active===14)cleanLab.update(info);
      if(active===15)ringLab.update(info);
      get('slCanvas').setAttribute('aria-label',get('slPlotTitle').textContent);
      draw();
    }catch(e){
      if(id!==serial)return;
      info=null;hide('slPlot',true);hide('slReport',true);
      if(active===14)cleanLab.error(e.message);
      else if(active===15)ringLab.error(e.message);
      else notify(e.message);
    }
  }
  function draw(){
    const c=get('slCanvas');
    if(!info||active<1||!c.clientWidth)return;
    const r=window.devicePixelRatio||1;
    W=c.clientWidth;H=c.clientHeight;
    c.width=Math.round(W*r);c.height=Math.round(H*r);
    ctx=c.getContext('2d');ctx.scale(r,r);
    get('slBack').disabled=time()===+get('slTime').min;
    get('slNext').disabled=time()===+get('slTime').max;
    if(active===1)drawEmission();
    if(active===2)drawRhythm();
    if(active===3)drawSubtraction();
    if(active===4)drawCounter();
    if(active===5||active===6)drawTape();
    if(active===7)drawFrequency();
    if(active===8)drawPrice();
    if(active===9)receiver.draw();
    if(active===10)silence.draw();
    if(active===11)interval.draw();
    if(active===12)pulseLab.draw();
    if(active===13)programLab.draw();
    if(active===14)cleanLab.draw();
    if(active===15)ringLab.draw();
  }

  let prMode=0,prSize=4,prPreset=true;
  const num=n=>n.toLocaleString('ru-RU');
  function priceInit(){
    returnInit();
    seriesInit();
    bind('prMode',i=>{prMode=i;run()});
    const reset=()=>{
      prPreset=true;
      get('prOther').replaceChildren();
      for(let i=1;i<=6;i++)get('prOther').add(new Option((prSize+i)+' M',prSize+i));
      run();
    };
    bind('prSize',i=>{prSize=i+1;reset()});
    for(let i=1;i<=6;i++)get('prOther').add(new Option((prSize+i)+' M',prSize+i));
    get('prGoal').onchange=reset;
    get('prReset').onclick=reset;
    get('prTrio').onclick=()=>{prSize=4;get('prGoal').value='trio';reset()};
    get('prOther').onchange=run;
    const field=get('prWord');
    field.oninput=()=>{prPreset=false;run()};
    get('prAdd').onclick=()=>{
      if(field.value.length<160)field.value+='0';
      field.oninput();
    };
    get('prJump').onclick=()=>{if(info?.diff!=null)changeTime(info.diff)};
    get('prLength').oninput=run;
    get('prPace').oninput=run;
    bind('prExamples',i=>{
      get('prLength').value=[48,4800,1000000][i];run();
    });
  }
  function priceSettings(){
    choose('prMode',prMode);
    hide('slSeek',prMode===1);
    hide('prPair',prMode!==0);hide('prLarge',prMode!==1);hide('prReturn',prMode!==2);
    hide('prSeries',prMode!==3);hide('fqCompare',true);
    if(prMode===3)return seriesSettings();
    if(prMode===2){
      set('prAmount',get('prHidden').value);
      choose('prWays',prProtocol);
      set('prMethod',methods[prProtocol]);
      return {m:+get('prHidden').value,goal:'return',protocol:protocols[prProtocol]};
    }
    if(prMode===1){
      const m=+get('prLength').value,pace=+get('prPace').value;
      const valid=Number.isInteger(m)&&m>=48&&m<=1000000;
      hide('prSizeWarn',valid);
      get('prLength').setAttribute('aria-invalid',!valid);
      set('prRate',pace);
      set('prBudget',valid?(pace===1?'Каждый шаг ввода несёт импульс.':
        'На '+countWords(pace,'шаг','шага','шагов')+' ввода нужен в среднем хотя бы один импульс.'):'');
      return valid?{m,goal:'scale',max_ratio:pace}:null;
    }
    choose('prSize',prSize-1);
    const word=get('prWord').value;
    const goal=get('prGoal').value,shared=['both','common','trio'].includes(goal);
    hide('prOtherBox',shared);hide('prTrio',goal==='trio'&&prSize===4);
    set('prTask',goal==='trio'?'Один запрос на три соседние длины. Нужны три разных ответа, общая фаза и одинаковый сдвиг.':
      goal==='common'?'Сравните соседние длины. После разных ответов обе цепочки должны вернуться с общей фазой и сдвигом.':
      goal==='both'?'Сравните соседние длины. Нужны разные ответы и сохранение количества M в обеих цепочках.':
      'Один запрос на два входа. Нужно получить разные ответы и восстановить меньшую цепочку.');
    const valid=prPreset||/^[01]{0,160}$/.test(word);
    get('prWord').setAttribute('aria-invalid',!valid);
    hide('prWarn',valid);
    get('prAdd').disabled=!valid||word.length>=160;
    get('prJump').disabled=true;
    if(!valid){
      get('prBits').replaceChildren();
      set('prNote','');
      return null;
    }
    return {m:prSize,goal,...(prPreset?{}:{word,partner:shared?prSize+1:+get('prOther').value})};
  }
  function price(){
    if(args.goal==='series')return seriesData();
    if(args.goal==='readcode')return codeData();
    if(args.goal==='return')return returnData();
    if(args.goal==='scale'){
      const {m,lost,retained,units,floor,minimum,max_ratio:k,reply,duration}=info;
      set('slPlotTitle','Измерение и возврат');
      set('slBadge',num(m)+' M');
      set('slTitle','Сколько придётся подать');
      set('slInfo','При ограничении T ≤ '+(k===1?'':k)+'p нужно хотя бы '+num(minimum)+
        ' импульсов. При любых паузах требуется p ≥ '+num(floor)+' и T ≥ '+num(duration)+'.');
      set('slDetail','p — число импульсов, T — шаги до последнего из них включительно. Это нижние границы. Для сравнения, деление на три даёт p = '+
        num(info.example.pulses)+' и T = '+num(info.example.duration)+'.');
      set('slCaption','Запрос за 53 шага даёт последний ответ при u = '+num(reply)+'. Остаётся '+
        num(retained)+' M'+(units?' и одна отдельная частица':'')+'. '+(lost?
        'По оценке теряется хотя бы '+num(lost)+' M.':'Для этой длины оценка ещё не гарантирует потерь.'));
      read('≥ '+num(minimum),'импульсов при выбранном темпе');
      return;
    }
    const {m,partner,diff,end,word,minimum,target:a,other:b,third,success}=info;
    const tapes=third?[a,b,third]:[a,b], sizes=[m,partner,m+2];
    const group=['both','common','trio'].includes(args.goal);
    if(prPreset){
      get('prWord').value=word;
      get('prOther').value=partner;
      prPreset=false;
    }
    const field=get('prWord');
    field.style.height='auto';
    field.style.height=field.scrollHeight+2+'px';
    const bits=get('prBits'),focus=bits.contains(document.activeElement)?[...bits.children].indexOf(document.activeElement):-1;
    const top=focus<0?0:bits.scrollTop;
    bits.replaceChildren();
    [...word].forEach((v,i)=>{
      const el=button('prBits',v,()=>{
        const now=get('prWord').value;
        get('prWord').value=now.slice(0,i)+(now[i]==='1'?'0':'1')+now.slice(i+1);
        run();
      });
      el.setAttribute('aria-label','Вход u = '+i+', изменить');
      el.setAttribute('aria-pressed',v==='1');
      el.title='u = '+i;
    });
    bits.scrollTop=top;
    if(focus>=0)bits.children[focus]?.focus({preventScroll:true});
    get('prAdd').disabled=word.length>=160;
    get('prJump').disabled=diff===null;
    set('prJump',third?'К различению трёх длин':'К первому отличию');
    const note=minimum===null?'Минимум для этой тройки пока неизвестен.':
      group?'Для этих длин минимум — '+pulses(minimum)+'.':
      'Минимум для '+m+' M при свободном выборе второй длины — '+pulses(minimum)+'.';
    set('prNote',note+' Нажимайте на биты, чтобы изменить запрос.');
    set('slPlotTitle',third?m+', '+partner+' и '+(m+2)+' M':m+' M и '+partner+' M');
    set('slBadge',pulses(a.inputs.length)+' · '+countWords(word.length,'шаг','шага','шагов')+' ввода');
    const reply=d=>d.response.length?'u = '+d.response.join(', '):'тишина';
    const result=(n,d)=>n+' M → '+d.molecules.length+' M'+(d.units.length?' и '+countWords(d.units.length,'частица','частицы','частиц'):'')+
      (d.level===2?' в одной фазе':'');
    set('slTitle',diff===null?(third?'Есть одинаковые ответы':'Выходы совпали'):
        (third?'Все три ответа различимы при u = ':'Первое отличие при u = ')+diff);
    set('slInfo',tapes.map((d,i)=>'При '+sizes[i]+' M — '+reply(d)+'.').join(' '));
    set('slDetail',tapes.map((d,i)=>result(sizes[i],d)+'.').join(' ')+
      (success&&['trio','common'].includes(args.goal)?' Общий сдвиг по v равен '+a.molecules[0][0]+'.':''));
    read(success?'Успех':diff===null?'Нет отличия':'Нет возврата',
      success?(a.inputs.length===minimum?'Минимум импульсов':group?'Все условия выполнены':'Сохранена меньшая цепочка'):
      (diff===null?'Не все длины различимы':['trio','common'].includes(args.goal)?'Проверьте фазы, плотность и сдвиг':
      args.goal==='sync'?'Нужны плотная укладка и общая фаза':'Не хватило молекул'),
      success?'good':'error');
    seek(end,diff??end);
  }
  function priceClick(x,y){
    if(args.goal==='series'){
      const {left,right}=seriesAxis();
      return changeTime(Math.round((x-left)*info.end/(right-left)));
    }
    if(args.goal==='readcode'){
      const {pad,step}=codeAxis();
      if(y>H-56)flipSample(Math.floor((x-pad)/step));
      return;
    }
    if(args.goal==='return')return changeTime(Math.floor((y-39)*info.rows.length/(H-140)));
    if(args.goal==='scale'){
      if(y<H*.52)return;
      get('prPace').value=1+Math.round((info.costs.length-1)*(x-24)/(W-48));
      run();
    }else{
      changeTime(Math.floor((y-39)*(info.end+1)/(H-117)));
    }
  }
  function drawPrice(){
    if(args.goal==='series')return drawSeries();
    if(args.goal==='readcode')return drawCode();
    if(args.goal==='return')return drawReturn();
    if(args.goal==='scale')return drawPriceScale();
    const {m,partner,diff,end,target,other,third}=info,t=time(),small=W<490;
    const tapes=third?[target,other,third]:[target,other], sizes=[m,partner,m+2];
    const left=small?22:38,gap=small?12:30,w=(W-left-(tapes.length-1)*gap-12)/tapes.length;
    const n=end+1,dy=(H-117)/n,top=39,Y=i=>top+(i+.5)*dy;
    const cols=Math.max(...tapes.flatMap(d=>d.rows.map(s=>s.length)),4*partner);
    const dx=(w-14)/cols;
    const details=[];
    set('slTick','u = '+t);
    [...get('prBits').children].forEach((b,i)=>b.classList.toggle('now',t===i));
    for(let i=0;i<tapes.length;++i){
      const d=tapes[i],x=left+i*(w+gap);
      const color=1+i,hit=d.response.includes(t);
      label(sizes[i]+' M',x,23,color,'left',14,true);
      label(w<106?String(+hit):hit?'импульс':'тишина',x+w,23,hit?4:5,'right',small?11:12);
      box(x,top,w-13,n*dy,'#1b243b');
      for(const [j,s] of d.rows.entries()){
        for(let k=0;k<s.length;k++)if(s[k]!=='0'){
          ctx.fillStyle=colors[s[k]==='1'?1:2];
          ctx.fillRect(x+k*dx,top+j*dy,Math.max(.7,dx-.55),Math.max(.95,dy-.45));
        }
      }
      for(const j of d.response)dot(x+w-4,Y(j),Math.max(1.7,Math.min(4,dy*.43)),j===diff?4:3);
      if(diff!==null)line(x-1,Y(diff),x+w+2,Y(diff),3,true);
      line(x-1,Y(t),x+w+2,Y(t),4);
      if(hit)dot(x+w-4,Y(t),3.7,4);
      label((w<95?'Итог ':'Осталось ')+d.molecules.length+' M',x,H-49,color,'left',small?11:12,true);
      const phases=d.phases;
      if(phases.length){
        const bw=Math.min(25,w/phases.length);
        phases.forEach((v,j)=>{
          box(x+j*bw,H-38,bw-1.6,23,'#293551');
          if(bw>=10)label(v,x+(j+.46)*bw,H-22,4,'center',Math.min(bw-1,12),true);
          else dot(x+(j+.42)*bw,H-26,1.8,color);
        });
      }else label('нет M',x,H-22,5,'left',11);
      details.push(sizes[i]+' M → '+(hit?'1':'0'));
    }
    label('u',left-6,23,5,'right',11);
    for(const j of target.inputs)dot(left-7,Y(j),Math.max(1.4,Math.min(3,dy*.4)),3);
    set('slCaption','u = '+t+' · вход '+(target.inputs.includes(t)?1:0)+' · '+details.join(' · ')+
      '. Время идёт вниз. Слева отмечены входы, справа от каждой ленты — ответы. Бирюзовый означает 1, оранжевый 2. Внизу показаны фазы M на последнем общем шаге.');
  }

  let seriesTier=4,repeatSeries=false,extraSeries=false,codeLength=5,codeDistance=3;
  const flips=new Set();
  function seriesInit(){
    const kind=get('prRange');
    kind.onchange=()=>{extraSeries=false;flips.clear();run()};
    bind('prTier',i=>{seriesTier=i+2;run()});
    bind('prRepeat',i=>{repeatSeries=!!i;run()});
    get('prExtra').onclick=()=>{extraSeries=!extraSeries;run()};
    get('prLong').oninput=run;
    bind('prStopsSeries',i=>{if(info?.tapes)changeTime([0,info.distinct,info.end][i])});
    get('prNoise').onclick=()=>{kind.value='code';kind.onchange()};
    get('prTimeline').onclick=()=>{
      kind.value='5';seriesTier=4;repeatSeries=codeDistance===3;kind.onchange();
    };
    bind('prSource',i=>{codeLength=i+1;flips.clear();draw()});
    bind('prDistance',i=>{codeDistance=i+1;flips.clear();run()});
    get('prVariant').onchange=()=>{flips.clear();run()};
    get('prFlip').onclick=()=>{flips.clear();flips.add(0);draw()};
    get('prClear').onclick=()=>{flips.clear();draw()};
  }
  function seriesSettings(){
    const kind=get('prRange').value,code=kind==='code';
    hide('prSeriesOptions',code);
    hide('prCode',!code);hide('slSeek',code);
    if(code){
      choose('prDistance',codeDistance-1);
      choose('prSource',codeLength-1);
      hide('prVariantBox',codeDistance!==3);
      return {goal:'readcode',tier:codeDistance,kind:codeDistance===3?get('prVariant').value:'5'};
    }
    choose('prTier',seriesTier-2);
    choose('prRepeat',+repeatSeries);
    const any=kind==='any';
    hide('prExtra',any);hide('prLongBox',!any);
    get('prExtra').setAttribute('aria-pressed',extraSeries);
    if(!any)set('prExtra',(extraSeries?'Убрать проверку ':'Проверить ещё и ')+(+kind+1)+' M');
    const m=+get('prLong').value;
    set('prLongValue',m+' M');
    return {goal:'series',kind,tier:seriesTier,m,repeat:repeatSeries,outside:extraSeries};
  }
  function seriesData(){
    const {tier,kind,tapes,period,end,word,repeat,distinct,costs,common,outside,
           matches,recovered,same_phase,aligned,samples}=info;
    [...get('prTier').children].forEach((b,i)=>{
      b.querySelector('strong').textContent=costs[i];
      b.title=pulses(costs[i])+' за один запрос';
    });
    const any=kind==='any',last=tapes.at(-1),price=costs[tier-2];
    set('prTierNote','Минимум импульсов за один запрос. '+[
      'Все цепочки снова плотные. Фазы на разных лентах могут различаться.',
      'Все ленты вернутся в исходную фазу. Сдвиги могут различаться.',
      'После запроса у всех лент совпадут и фаза, и сдвиг.'
    ][tier-2]);
    set('prSchedule',[...word].flatMap((b,i)=>b==='1'?[i]:[]).join(', ')+'. Нумерация с нуля.');
    set('slPlotTitle',any?'Одна, две или больше':'Один запрос на 1–'+kind+' M');
    set('slBadge',(repeat?'2 × ':'')+pulses(price)+' · '+countWords(word.length,'шаг','шага','шагов'));
    const bad=outside||!recovered;
    set('slTitle',outside?'Проверка за границей диапазона':
      !recovered?'При повторе цепочки изменились':
      any?'Проверка работает при любой длине':
      'Ответы различимы к шагу '+distinct);
    const notes=[];
    if(matches.length)notes.push('Совпали выходы для '+matches.map(x=>x.join(' и ')).join(', ')+' M.');
    if(outside)notes.push('Контрольный запуск с '+last.n+' M оставил '+last.amount+' M'+
      (last.units?' и '+countWords(last.units,'частицу','частицы','частиц'):'')+'.');
    if(!outside&&any)notes.push('Третья лента показывает один пример для всех m ≥ 3.');
    if(!outside&&!recovered)notes.push('Второй запрос пришёл в другую фазу. Один и тот же протокол уже не гарантирует возврат.');
    if(!notes.length)notes.push('Минимальные отсчёты для первого чтения — '+samples.join(', ')+'.');
    if(common.length&&!outside)notes.push('У всех есть ответ на '+(common.length>1?'шагах ':'шаге ')+common.join(', ')+'.');
    set('slInfo',notes.join(' '));
    set('slDetail',tapes.map(d=>d.n+' M → '+(d.response.join(', ')||'тишина')).join('  ·  ')+'.');
    if(!recovered)read('Есть потери','Не все цепочки вернулись','error');
    else if(aligned)read('Сдвиг +'+tapes[0].offset,'Общая фаза '+tapes[0].phase,'good');
    else if(same_phase)read('Фаза '+tapes[0].phase,'Разные сдвиги','good');
    else read('Разные фазы','Каждая длина сохранена');
    seek(end,repeat?end:bad?end:distinct);
  }
  function seriesAxis(){
    const left=W<470?36:55,right=W-(W<470?82:125);
    return {left,right,at:t=>left+(right-left)*t/info.end};
  }
  function drawSeries(){
    const {tapes,samples,word,period,repeat,outside,end}=info;
    const t=time(),small=W<470, {left,right,at}=seriesAxis();
    const dy=(H-91)/tapes.length,base=69;
    const span=Math.max(...tapes.map(d=>d.rows[t].length),1),dx=(right-left)/span;
    const col=j=>right+(W-right)*(.2+j*.315);
    const font=small?10:12;
    label('Вход',left-6,43,3,'right',font,true);
    label('Итог',right+(W-right)*.5,21,5,'center',11,true);
    ['M','φ','v'].forEach((a,i)=>label(a,col(i),43,4,'center',12,true));
    line(left,39,right,39,0);
    for(let i=0;i<word.length;i++)if(word[i]==='1')box(at(i)-1.5,32,3,14,3,1);
    const points=repeat?samples.concat(samples.map(p=>p+period)):samples;
    let prev=-100;
    for(const j of points){
      const x=at(j);
      if(x-prev>(small?18:24)){label(j,x,18,1,'center',font,true);prev=x}
      line(x,50,x,H-20,1,true);
    }
    if(repeat)line(at(period),24,at(period),H-22,5,true);
    tapes.forEach((d,i)=>{
      const y=base+dy*i+dy*.18,control=i===tapes.length-1&&outside;
      label(d.n+' M',left-7,y+4,control?6:4,'right',font,true);
      line(left,y,right,y,0);
      for(const u of d.response){
        const selected=points.includes(u);
        dot(at(u),y,selected?4:small?2.3:3.3,selected?1:2);
      }
      const s=d.rows[t],h=Math.min(13,dy*.28);
      box(left,y+9,right-left,h,'#222d49',2);
      for(let j=0;j<s.length;j++)if(s[j]!=='0'){
        ctx.fillStyle=colors[s[j]==='2'?2:1];
        ctx.fillRect(left+j*dx,y+9,Math.max(.7,dx-.65),h);
      }
      [d.amount,d.phase,d.offset].forEach((v,j)=>label(v??'–',col(j),y+9,
        d.phase===null?6:j?5:1,'center',font+1,true));
    });
    line(at(t),25,at(t),H-19,4);
    label('0',left,H-6,5,'center',10);
    label('u',at(end/2),H-6,5,'center',11);
    label(end,right,H-6,5,'center',10);
    set('slTick','u = '+t);
    const now=tapes.filter(d=>d.response.includes(t)).map(d=>d.n+' M');
    set('slCaption',(t===end?'Финальная строка. ':'u = '+t+' · '+(now.length?'ответили '+now.join(', '):'тишина')+'. ')+
      'Время идёт вправо. Точки показывают ответы, пунктир отмечает выбранные отсчёты. Полосы под точками — клетки на шаге u. Справа итоговые число M, фаза и сдвиг.');
  }
  function flipSample(i){
    if(!info?.words||i<0||i>=info.times.length)return;
    if(flips.has(i))flips.delete(i);else flips.add(i);
    draw();
  }
  function codeData(){
    const {distance:d,times,period,cost,repeats,kind}=info;
    set('slPlotTitle','Пять длин · коды ответов');
    set('slBadge',pulses(cost)+' · '+(period*repeats)+' шагов');
    set('prCodeNote',kind==='fused'?
      'Шесть отсчётов — минимум для исправления одной ошибки. После 376 шагов все цепочки сдвинуты на 39 клеток.':
      kind==='protected'?'Восемь отсчётов исправляют одну ошибку. После 143 шагов цепочки сдвинуты на 14 клеток.':[
      'Трёх отсчётов хватает для чтения без ошибок.',
      'Шесть отсчётов позволяют заметить одну ошибку. Для исправления их мало.',
      'Девять отсчётов за два чтения исправляют любую одну ошибку в записи.'
    ][d-1]);
    get('prReceived').replaceChildren();
    get('prReceived').style.gridTemplateColumns='repeat('+times.length+',minmax(0,1fr))';
    times.forEach((t,i)=>{
      const b=button('prReceived','0',()=>flipSample(i));
      b.title='Шаг '+t+(t>=period?' · второй запуск':'');
    });
  }
  function codeAxis(){
    const pad=W<450?35:63,step=(W-2*pad)/info.times.length;
    return {pad,step,x:j=>pad+step*(j+.5)};
  }
  function drawCode(){
    const {distance:d,times,words}=info,small=W<450,{pad,step,x}=codeAxis();
    choose('prSource',codeLength-1);
    const sample=[...words[codeLength-1]].map((b,i)=>flips.has(i)?String(1-Number(b)):b);
    const scores=words.map(row=>sample.reduce((n,c,i)=>n+(c!==row[i]),0));
    const least=Math.min(...scores),guess=least*2<d?scores.indexOf(least)+1:null;
    const correct=guess===codeLength,allowed=Math.floor((d-1)/2);
    const dy=(H-104)/5,side=Math.min(32,step-4,dy-5),font=small?11:13;
    label('M',pad/2,25,5,'center',font,true);
    label('Δ',W-pad/2,25,5,'center',font,true);
    times.forEach((t,i)=>label(t,x(i),25,t>=info.period?3:5,'center',small?10:12,true));
    const drawBit=(b,j,y,changed=false)=>{
      const x0=x(j);
      box(x0-side/2,y-side/2,side,side,changed?'#753d4c':b==='1'?'#195055':'#26304a',5);
      label(b,x0,y+5,changed?4:b==='1'?1:5,'center',font+1,true);
    };
    words.forEach((row,i)=>{
      const y=39+(i+.5)*dy;
      if(guess===i+1)box(5,y-dy/2+1,W-10,dy-2,correct?'#143436':'#502a3c',7);
      label(i+1,pad/2,y+5,codeLength===i+1?3:4,'center',font+2,true);
      [...row].forEach((b,j)=>drawBit(b,j,y));
      label(scores[i],W-pad/2,y+5,least===scores[i]?1:5,'center',font+1,true);
    });
    line(12,H-56,W-12,H-56,0);
    label('→',pad/2,H-19,4,'center',16,true);
    sample.forEach((b,j)=>{
      drawBit(b,j,H-25,flips.has(j));
      const el=get('prReceived').children[j];
      el.textContent=b;
      el.setAttribute('aria-pressed',flips.has(j));
      el.setAttribute('aria-label','Шаг '+times[j]+', бит '+b+', изменить');
    });
    set('slTitle',!flips.size?'Запись без ошибок':!guess?'Запись отвергнута':
      correct?'Исходная длина '+(least?'восстановлена':'подтверждена'):'Ошибка изменила результат');
    set('slInfo','Получено '+sample.join('')+'. '+(guess?
      'Подходит длина '+guess+' M. Отличий от её кода — '+least+'.':
      'Ни один код не укладывается в допустимое число отличий ('+allowed+').'));
    set('slDetail',flips.size>allowed&&!(d===2&&flips.size===1)?
      'Число изменений за пределами гарантии. Декодер может принять чужое значение.':
      'Расстояние между любыми двумя кодами не меньше '+d+'. Ошибки меняют только считанные биты. Вход и лента остаются прежними.');
    read(guess?guess+' M':'Ошибка',!guess?'Нет допустимого кода':correct?'Длина определена верно':'На входе было '+codeLength+' M',correct?'good':'error');
    set('slCaption','Над столбцами указаны шаги u. Справа Δ — число отличий от полученной записи. Нажмите на бит в нижней строке, чтобы изменить его.');
  }
  const protocols=['counter','mark','wave'];
  const how=['Вычитание','Метка конца','Деление на три'];
  const methods=[
    'Снимаем по одной M и считаем ответы. Когда остаётся одна опорная M, восстанавливаем снятые.',
    'Добавляем одну M. Две крайние меняют фазу. Снимаем по звену, пока не придёт единственный ответ от метки.',
    'Подаём запрос из 16 импульсов. Время последнего ответа даёт длину. Сохраняем конец цепочки для сборки.'
  ];
  let prProtocol=1;
  function returnInit(){
    const slider=get('prHidden');
    slider.oninput=()=>{
      ++serial;clearTimeout(pending);
      set('prAmount',slider.value);
      pending=setTimeout(run,90);
    };
    bind('prCases',i=>{slider.value=[1,5,12,48][i];run()});
    protocols.forEach((v,i)=>{
      const b=button('prWays',how[i],()=>{prProtocol=i;run()});
      const strip=document.createElement('span');
      strip.className='prMeter';
      strip.append(document.createElement('i'));
      b.append(document.createElement('em'),strip);
    });
    bind('prStops',i=>{
      if(info?.protocol)changeTime([0,info.known+1,info.duration,info.steps][i]);
    });
  }
  function returnData(){
    const {m,pulses:count,steps,known,shift,options,duration}=info;
    const max=Math.max(...protocols.map(k=>options[k].pulses));
    protocols.forEach((k,i)=>{
      const b=get('prWays').children[i],n=options[k].pulses;
      b.querySelector('em').textContent=num(n);
      b.querySelector('i').style.width=100*n/max+'%';
      b.title=pulses(n)+' · '+num(options[k].steps)+' шагов';
      b.setAttribute('aria-label',how[i]+', '+b.title);
    });
    set('slPlotTitle',how[prProtocol]);
    set('slBadge',pulses(count)+' · '+countWords(steps,'шаг','шага','шагов'));
    set('slTitle','Что увидел контроллер');
    set('slInfo','Контроллер знает длину к концу шага u = '+known+'. Последний входной импульс подан на шаге u = '+
      (duration-1)+'. Через '+countWords(steps-duration,'шаг','шага','шагов')+' после этого цепочка восстановлена.');
    set('slDetail','Числа у протоколов показывают расход импульсов. В конце снова '+m+' M. Сдвиг по v равен '+shift+'.');
    seek(steps,known+1);
  }
  function drawReturn(){
    const {m,inputs,outputs,rows,steps,known,duration}=info;
    const t=time(),small=W<500,n=rows.length,x=small?25:42,w=W-2*x;
    const height=H-140,dy=height/n,top=39,Y=i=>top+(i+.5)*dy;
    const width=Math.max(...rows.map(s=>s.length));
    const dx=w/width;
    label('Вход',x-11,23,3,'left',12,true);
    label('Выход',W-x+11,23,2,'right',12,true);
    label('Время идёт вниз',W/2,23,5,'center',11);
    box(x,top,w,height,'#192139');
    // Downsample the overview. The selected row below always uses the exact state.
    const ds=Math.max(1,Math.floor(n/height));
    for(let i=0;i<rows.length;i+=ds){
      const s=rows[i];
      for(let j=0;j<s.length;j++)if(s[j]!=='0'){
        ctx.fillStyle=colors[s[j]==='2'?2:1];
        ctx.fillRect(x+j*dx,top+i*dy,Math.max(.7,dx-.35),Math.max(.94,ds*dy-.36));
      }
    }
    inputs.forEach(j=>dot(x-7,Y(j),Math.max(1,Math.min(3,dy*.5)),3));
    outputs.forEach(j=>dot(W-x+7,Y(j),Math.max(1.7,Math.min(3,dy*.6)),2));
    line(x-1,Y(known+1),W-x+1,Y(known+1),3,true);
    line(x-1,Y(duration),W-x+1,Y(duration),1,true);
    line(x-1,Y(t),W-x+1,Y(t),4);
    const sent=inputs.filter(i=>i<t).length,heard=outputs.filter(i=>i<t).length;
    label('Введено '+sent,x,H-73,3,'left',12,true);
    label('Получено '+heard,W-x,H-73,2,'right',12,true);
    box(x,H-61,w,24,'#1c2741');
    const s=rows[t];
    for(let j=0;j<s.length;j++)if(s[j]!=='0'){
      const c=s[j]==='1'?1:2;
      ctx.fillStyle=colors[c];
      ctx.fillRect(x+j*dx,H-61,Math.max(.6,dx-.6),24);
    }
    label(t===steps?'Исходная фаза восстановлена':'Выбранная строка · u = '+t,W/2,H-14,4,'center',12,true);
    set('slTick','u = '+t);
    set('slCaption',t===steps?'Цепочка готова к повторному чтению.':
      'На шаге u = '+t+' вход '+(inputs.includes(t)?1:0)+', выход '+(outputs.includes(t)?1:0)+
      '. Фиолетовый пунктир отмечает ответ, зелёный — конец ввода. Белая линия показывает выбранную строку.');
    read(t>known?'m = '+m:'Идёт чтение',t===steps?'Цепочка возвращена':t>known?
         'До возврата ещё '+countWords(steps-t,'шаг','шага','шагов'):'Длина пока неизвестна',t>known?'good':'');
  }

  function drawPriceScale(){
    const {m,lost,retained,costs,max_ratio:pace,minimum}=info;
    const x=22,w=W-2*x,small=W<490;
    const header=small?12:14;
    label('Потери при запросе из 53 шагов',x,27,4,'left',header,true);
    const bars=[[lost,'Гарантировано',3],[m-retained,'Получено',2]];
    bars.forEach(([v,s,c],i)=>{
      const y=52+i*H*.145;
      label(s,x,y,5,'left',12);
      label(num(v)+' M',W-x,y,c,'right',12,true);
      box(x,y+8,w,11,'#28324e',5);
      if(v)box(x,y+8,Math.max(1,w*v/m),11,c,5);
    });
    line(x,H*.46,W-x,H*.46);
    label('При возврате всех M',x,H*.46+25,4,'left',header,true);
    label('≥ '+num(minimum),W-x,H*.46+25,1,'right',header,true);
    const top=H*.46+47,bottom=H-47,hi=Math.max(...costs);
    const X=i=>24+(W-48)*i/(costs.length-1),Y=v=>bottom-(bottom-top)*v/hi;
    for(const frac of [0,.5,1])line(x,Y(hi*frac),W-x,Y(hi*frac),0,true);
    for(let i=1;i<costs.length;i++)line(X(i-1),Y(costs[i-1]),X(i),Y(costs[i]),1);
    line(X(pace-1),top,X(pace-1),bottom,4,true);
    costs.forEach((v,i)=>{
      const picked=i===pace-1;
      dot(X(i),Y(v),picked?5:2.5,picked?4:1);
      label(i+1,X(i),bottom+16,picked?4:5,'center',11,picked);
    });
    label('Максимум шагов на импульс',W/2,H-10,5,'center',11);
  }

  function emission(){
    const {source,changed,pulses:times,output,molecules,units}=info;
    const pair=changed.length===2;
    set('emTip',pair?'Подсвечены позиции '+changed.join(' и ')+'. Между стартами перемещается одна единица.':
      'Подсвечены клетки, в которых два старта различаются. Число частиц сохраняется.');
    get('emSeed').replaceChildren();
    const columns=source.length===42?14:source.length===18?9:10;
    get('emSeed').style.gridTemplateColumns='repeat('+columns+',minmax(0,1fr))';
    [...source].forEach((c,i)=>{
      const s=document.createElement('span');
      s.textContent=c;s.title='x = '+i;
      s.classList.toggle('unit',c==='1');
      s.classList.toggle('changed',changed.includes(i));
      get('emSeed').append(s);
    });
    seek(info.rows.length-1);
    set('slPlotTitle','Два среза одной ленты');
    set('slBadge','Бит '+args.bit);
    set('slCaption','Ось x направлена вправо, время идёт вниз. Кружки на пунктире отмечают пересечения, учтённые в итогах за весь опыт.');
    set('slTitle','Пакет при u = '+times.join(' и '));
    set('slInfo',args.bypass?'Приёмника нет. Оба импульса проходят дальше.':
      'После реакции на ленте '+molecules.length+' M. Свободных единиц вправо — '+units.length+'.');
    set('slDetail','В исходном слове обе позиции прямой отправки пусты.');
    read(pulses(output.length),output.length?'Выход при u = '+output.join(', '):'На выходе тишина');
  }
  function drawEmission(){
    const t=time(), rows=info.rows;
    set('slTick','h = '+t);
    const lo=-45,hi=91,dx=(W-50)/(hi-lo),dy=(H-62)/(rows.length-1);
    const x=i=>30+(i-lo)*dx,y=j=>31+j*dy;
    for(let i=-40;i<=90;i+=W<500?40:20){
      line(x(i),24,x(i),H-25);
      label(i,x(i),17,5,'center',11);
    }
    for(let i=0;i<=60;i+=10)label(i,6,y(i)+3,5,'left',10);
    box(25,y(t)-dy/2,W-34,dy,'#272e48',1);
    for(const cut of [7,20])line(x(1-2*cut),y(0),x(61-2*cut),y(60),cut===7?3:2,true);
    rows.forEach((row,j)=>{
      ctx.globalAlpha=j<=t?1:.13;
      for(const [pos,c] of row){
        const cross=[7,20].some(v=>j>=v&&pos===j-2*v+1);
        if(cross||(!j&&info.changed.includes(pos))){
          dot(x(pos),y(j),5,4);dot(x(pos),y(j),3.7,3);
        }else dot(x(pos),y(j),Math.max(1.05,Math.min(3,dx*.48,dy*.43)),c);
      }
    });
    ctx.globalAlpha=1;
    label('● 1',15,H-9,1);label('● 2',52,H-9,2);
    label('⋯ пакет',W*.48,H-9,3,'center');label('⋯ выход',W-15,H-9,2,'right');
  }

  function rhythm(){
    const {depth,repeats}=args, d=info;
    set('slPlotTitle','Ритм импульсов');
    set('slBadge','Шаги по u');
    set('rhTip',depth===1?'Одна M выдаёт один импульс на каждые семь.':
      'Минимальное расстояние для разделённых M — '+d.threshold+' клеток.'+
      (d.threshold>321?' Кнопка «Развести M» оставит одну серию.':''));
    set('slCaption',d.separate?'Каждая отметка показывает один импульс. Промежуточные ряды рассчитаны по закону деления. Последний проверен на общей ленте.':
      'При таком расстоянии M встречаются. Показаны полный вход и фактический выход общей ленты.');
    set('slTitle',d.separate?'Каждая ступень делит частоту на 7':'Молекулы вступили в контакт');
    set('slInfo','На входе '+pulses(d.size)+'. После прекращения подачи осталось M — '+d.nodes.length+', одиночных единиц вправо — '+d.units.length+'.');
    set('slDetail',d.separate?'Расчётный период по u на входе и выходе — '+args.d+' и '+args.d*7**depth+'.':
      'Для раздельных ступеней ожидалось '+pulses(repeats)+'.');
    read(d.size+' → '+d.outputs.length,'Вход и весь выход',d.separate?'good':'');
  }
  function drawRhythm(){
    const d=info, bands=d.separate?d.streams:[d.inputs,d.outputs];
    const end=Math.max(d.duration,d.outputs.at(-1)+1||0);
    const gap=(H-44)/bands.length;
    const X=t=>17+(W-34)*t/end;
    for(let i=0;i<=4;i++){
      const t=Math.floor(i*end/4);
      line(X(t),14,X(t),H-26);
      label(t.toLocaleString('ru-RU'),X(t),H-9,5,i===0?'left':i===4?'right':'center',11);
    }
    bands.forEach((band,i)=>{
      const y=18+i*gap, col=i===bands.length-1?2:i?3:1;
      label(!i?'Вход':i===bands.length-1?'Выход':'После M'+i,21,y+12,4,'left',13,true);
      label(pulses(band.length),W-21,y+12,col,'right',13,true);
      const base=y+gap*.77;
      line(17,base,W-17,base);
      for(const t of band){
        const thick=Math.max(1,Math.min(4,(W-34)/(3*band.length)));
        box(X(t)-thick/2,y+gap*.35,thick,gap*.42,col);
      }
      if(!band.length)label('тишина',W/2,base-6,5,'center');
    });
  }

  function subtraction(){
    const d=info, {a,b}=args;
    set('sbTip','Одна единица a — '+countWords(d.size,'пара','пары','пар')+'. Одна единица b — '+pulses(d.dose)+'.');
    set('slPlotTitle','Встреча двух рядов');
    set('slBadge','Шаги 9 и '+d.spacing);
    seek(b);
    set('slTitle','Начальных единиц слева '+2*a*d.size+', справа '+b*d.dose);
    set('slInfo','После всех встреч осталось '+d.molecules.length+' M вправо и '+pulses(d.signals.length)+' влево.');
    set('slDetail','Знак определяется направлением остатка. Пустая лента означает равенство.');
    read(a+' − '+b+' = '+(d.result<0?'−'+Math.abs(d.result):d.result),'Итог по всей ленте','good');
  }
  function drawSubtraction(){
    const {a,b}=args,t=time(),d=info;
    set('slTick',t+' из '+b);
    const pitch=(W-38)/Math.max(a,b,1);
    label('Пары слева',18,24,1,'left',13,true);
    label('Единицы справа',W-18,24,2,'right',13,true);
    for(let i=0;i<Math.max(a,b);i++){
      const x=19+i*pitch;
      for(const [n,y,col] of [[a,37,1],[b,65,2]]){
        if(i>=n)continue;
        const spent=i<t&&i<Math.min(a,b);
        box(x,y,pitch-4,21,spent?0:col);
        if(pitch>27){
          ctx.fillStyle=spent?'#aab0c9':'#101629';
          ctx.textAlign='center';ctx.font='600 12px Consolas, monospace';
          ctx.fillText(spent?'×':(col===1?d.size:d.dose),x+pitch/2-2,y+15);
        }
      }
    }
    label('Погашено блоков · '+Math.min(t,a),18,107,4);
    label('Подано · '+t,W-18,107,2,'right');
    line(18,122,W-18,122);
    label('Одна встреча под увеличением',18,144,4,'left',13,true);
    const rows=d.motif,cols=d.size*d.pitch,dx=(W-76)/cols,dy=(H-193)/rows.length;
    for(let j=0;j<rows.length;j++){
      const y=155+dy*j;
      if(j%(d.spacing/2)===0&&j<rows.length-1)box(20,y,6,Math.max(dy*.7,.7),3);
      for(let i=0;i<rows[j].length;i++){
        const c=+rows[j][i];
        if(!c)continue;
        if(args.large)box(40+dx*i,y,Math.max(1,dx),Math.max(.7,dy),c,0);
        else dot(40+dx*(i+.5),y+dy/2,Math.min(5,dy*.43,dx*.42),c);
      }
    }
    label('↓ u',15,H-14,5);
    label(pulses(d.dose)+' · выходов 0',W-17,H-14,5,'right',12);
    set('slCaption','Ползунок показывает, сколько блоков подано справа. Внизу — отдельная реакция одного полного блока за '+(rows.length-1)+' шагов.');
  }

  function phases(){
    const d=info, isAssembly=args.view==='assembly';
    pmMax=d.limit;
    set('pmSeed',d.initial);set('pmCopy','Скопировать');
    set('pmSeedInfo',isAssembly?'Только сборка. Снаружи все клетки пусты.':
      'Сборка и запрос на одной ленте. Входные импульсы расставлены до запуска.');
    seek(d.rows.length-1);
    set('slTitle','Цепочка из '+d.phases.length+' M');
    if(isAssembly){
      set('slPlotTitle','Сборка по шагам');
      set('slBadge',countWords(args.bits.length+2,'частица','частицы','частиц'));
      set('slInfo','При известном моменте встречи читается всё слово. С одного позднего снимка без часов виден хвост «'+(d.relative||'пусто')+'».');
      set('slDetail','Фазы после сборки · '+d.phases.join('  ')+'. Каждый переход между 0 и 3 означает единицу.');
      read(d.decoded,'Прочитано по фазам','good');
    }else if(args.view==='copies'){
      pmSample=d.sample;
      const picker=get('pmSample');
      picker.replaceChildren();
      d.queries.forEach((v,i)=>picker.add(new Option('№ '+(i+1)+' · поглощено '+v.count,i)));
      picker.value=pmSample;
      const q=d.queries[pmSample];
      set('slPlotTitle','Замер № '+(pmSample+1));
      set('slBadge',countWords(d.queries.length,'копия','копии','копий'));
      set('slInfo','Сначала подано '+pulses(q.drop)+'. Вторая серия начинается на шаге '+q.switch+'. Ответ на шаге '+q.response+'.');
      set('slDetail','Поглощено во второй серии · ('+q.response+' − '+q.switch+') / 6 = '+q.count+'. По всем замерам восстанавливаем сообщение.');
      read(d.decoded,'Прочитано по задержкам','good');
    }else{
      set('slPlotTitle','Один запрос');
      set('slBadge',pulses(d.inputs.length));
      set('slInfo','На выходе '+pulses(d.outputs.length)+'. У всех '+d.distinct+' возможных слов разные ответы. Для этого сообщения хватает первых '+d.candidates.indexOf(1)+' шагов.');
      set('slDetail','Ответ · '+d.signal.match(/.{1,8}/g).join(' '));
      read(d.decoded,'Прочитано с одной копии','good');
    }
  }
  function division(){
    const d=info,isDivide=args.mode==='divide';
    set('dvSeed',d.seed);
    set('dvCopy','Скопировать');
    set('dvOrigin','Сборка и все входы на одной ленте. Начало запроса при u = '+d.epoch+'. На графике этот момент принят за 0.');
    hide('dvDivide',!isDivide);
    hide('dvReadout',isDivide);
    seek(d.rows.length-1);
    if(!isDivide){
      const title=d.first?'Первый':'Последний',n=d.decoded-1;
      const column=get('dvRays');
      column.replaceChildren();
      for(const [a,t] of d.nearby){
        const el=button('dvRays','n = '+a,()=>{get('dvNumber').value=a;run()});
        const limit=document.createElement('strong');
        limit.textContent='u = '+t;
        el.append(limit);
        el.setAttribute('aria-pressed',a===n);
      }
      set('dvRule',(d.marker?'За цепочкой стоят ещё '+(d.first?3:2)+' M. ':'Цепочка без приставки. ')+
        'Один запрос для всех чисел. Прибавьте 3 к n, и ответ задержится на 6 шагов'+
        (d.start>1?' при n ≥ '+(d.start-1):'')+'.');
      set('dvNote','Сверху число, снизу время ответа. Выберите соседнее число и сравните. Чтение меняет цепочку.');
      set('slPlotTitle',title+' импульс');
      set('slBadge',pulses(d.inputs.length)+' за '+countWords(d.command.length,'шаг','шага','шагов'));
      set('slTitle','На выходе · '+d.outputs.join(', '));
      const q=Math.floor((d.decoded-d.start)/3),r=d.decoded-d.start-3*q;
      set('slInfo',q<0?'У короткой цепочки особый ответ. Время '+d.stamp+' соответствует числу '+n+'.':
        'Время '+d.stamp+' = '+d.offsets[r]+' + 6 × '+q+'. Отсюда n = '+(d.start-1+r)+' + 3 × '+q+' = '+n+'.');
      set('slDetail',(d.first?'Достаточно первого импульса. ':
        q<0?'На короткой цепочке проверяем все шаги от 0 до '+d.known+'. ':
        'После начала ответа ждём ещё два шага. ')+
        'В конце опыта осталось '+d.columns.length+' M. Одиночных единиц вправо — '+d.units.length+'.');
      read('n = '+n,'Известно на шаге '+d.known,'good');
      return;
    }
    set('slPlotTitle','Волна деления');
    set('slBadge',(args.number+1)+' M → '+d.columns.length+' M');
    set('slTitle',args.number+' = 3 × '+d.quotient+' + '+d.remainder);
    set('slInfo','Осталось '+d.columns.length+' M. Первая служит опорой. Между началами соседних M теперь 12 столбцов вместо 4.');
    set('slDetail',d.outputs.length?'Выходные импульсы на шагах '+d.outputs.join(', ')+'. Последний шаг даёт частное ('+d.outputs.at(-1)+' − 10) / 6.':
      'Выходных импульсов нет. Частное здесь прочитано только по оставшимся M.');
    read('Остаток '+d.remainder,pulses(d.outputs.length)+' на выходе','good');
    [...get('dvLegend').children].forEach((el,i)=>el.classList.toggle('picked',i===d.remainder));
  }
  function drawTape(){
    const d=info,t=time(),last=d.rows.length-1,build=active===5&&args.view==='assembly';
    const cols=Math.max(...d.rows.map(s=>s.length),4*(active===6?args.number+1:d.phases.length));
    const dx=Math.min(31,(W-77)/cols),dy=(H-(d.candidates?157:91))/(last+1);
    const left=(W-cols*dx)/2,top=39;
    const px=i=>left+dx*(i+.5),py=i=>top+dy*(i+.5);
    const q=d.queries?.[d.sample];
    label(build?'Сборка': 'Вход',12,20,3,'left',12,true);
    label(build?'Фазы M':'Выход',W-12,20,2,'right',12,true);
    label('столбцы v →',W/2,20,5,'center',11);
    for(let i=0;i<cols;i+=4){
      if((i/4)%2===0)box(left+i*dx,top,dx*Math.min(4,cols-i),dy*(last+1),'#171f35',0);
    }
    if(q){
      line(15,py(q.switch),W-15,py(q.switch),3,true);
    }
    const marks=new Set(d.outputs),inputs=new Set(d.inputs);
    for(let j=0;j<=last;j++){
      const s=d.rows[j],y=py(j);
      ctx.globalAlpha=j<=t?1:.17;
      if(inputs.has(j))dot(18,y,Math.min(4,Math.max(1.3,dy*.4)),3);
      if(marks.has(j))dot(W-18,y,Math.min(4,Math.max(1.3,dy*.4)),2);
      for(let i=0;i<s.length;i++){
        const c=+s[i];
        if(!c)continue;
        if(dx>6&&dy>6)dot(px(i),y,Math.min(6,dx*.42,dy*.42),c);
        else box(px(i)-dx*.41,y-dy*.42,Math.max(1.1,dx*.82),Math.max(1.1,dy*.84),c,1);
      }
    }
    ctx.globalAlpha=1;
    if(active===6&&d.stamp!==undefined){
      const y=py(d.stamp);
      ctx.strokeStyle=colors[1];ctx.lineWidth=2;
      ctx.beginPath();ctx.arc(W-18,y,7.5,0,Math.PI*2);ctx.stroke();ctx.lineWidth=1;
    }
    if(build){
      d.steps.slice(1).forEach((u,i)=>{
        const x=left+(i+1)*4*dx,y=py(u);
        line(x-4*dx,py(d.steps[i]),x,y,3);
        dot(x,y,2.4,3);
      });
    }
    line(26,py(t),W-26,py(t),4,true);
    if(build){
      const size=dx*4;
      d.phases.forEach((p,i)=>{
        const x=left+(i+.5)*size,color=p===0?1:2;
        box(x-size*.43,H-38,size*.86,20,color,4);
        label(p,x,H-24,0,'center',Math.min(13,size*.83),true);
      });
    }else if(d.candidates){
      const high=Math.log2(d.distinct);
      const cx=i=>20+i*(W-40)/last;
      const cy=i=>H-22-52*Math.log2(d.candidates[i])/high;
      label('Подходит слов · '+d.candidates[t]+' из '+d.distinct,18,H-88,4,'left',12,true);
      label('u →',W-18,H-88,5,'right',11);
      for(let j=0;j<=high;j++)line(20,H-22-j*52/high,W-20,H-22-j*52/high);
      for(let j=1;j<=last;j++){
        const shade=j<=t?1:5;
        line(cx(j-1),cy(j-1),cx(j),cy(j-1),shade);
        line(cx(j),cy(j-1),cx(j),cy(j),shade);
      }
      dot(cx(t),cy(t),4,1);
    }else{
      if(active===6&&d.stamp!==undefined){
        label('Ответ · '+d.stamp,14,H-17,1,'left',12,true);
        label(t<d.known?'Ещё ждём':'Число известно',W-14,H-17,t<d.known?5:1,'right',12,true);
      }else{
        label('↓ u',12,H-17,5);
        label('● 1',W/2-34,H-17,1);
        label('● 2',W/2+8,H-17,2);
        label('v →',W-12,H-17,5,'right');
      }
    }
    set('slTick',t+' / '+last);
    if(build){
      const done=d.steps.slice(1).filter(u=>u<=t).length;
      set('slCaption','Пройдено переходов · '+done+' из '+args.bits.length+'. Линия отмечает ход сборки. Внизу показаны итоговые фазы в общем ритме. Бирюзовые точки — 1, оранжевые — 2.');
    }else if(d.candidates){
      set('slCaption','Шаг u = '+t+'. Слева вход, справа ответ. Нижняя линия показывает, сколько сообщений совпадает с уже видимой частью ответа. Каждая ступень сетки означает двукратное уменьшение.');
    }else{
      const note=q?'Фиолетовая линия отмечает начало второй серии.':
        d.stamp!==undefined?'Кольцо отмечает импульс, по которому мы узнаём число.':'Пунктир отмечает выбранный срез.';
      set('slCaption','Шаг u = '+t+'. Время идёт вниз. Слева вход, справа выход. '+note);
    }
  }
  const intFmt=new Intl.NumberFormat('ru-RU');
  const percent=v=>(100*v).toLocaleString('ru-RU',{maximumSignificantDigits:4})+' %';
  function frequency(){
    const d=info,k=+get('fqKind').value;
    const limits=d.limit?.[k-1];
    const max=d.curves.sparse.length;
    const keep=+get('slTime').max===max&&+get('slTime').min>0;
    const prev=time();
    seek(max,keep?prev:d.exact?30:16);
    get('slTime').min=d.exact&&zoom?20:1;
    set('fqZoom',zoom?'С начала':'От 40 клеток');
    set('slPlotTitle',get('fqKind').selectedOptions[0].textContent);
    hide('fqCompare',!d.exact);
    set('slBadge',d.exact?'Точная формула':'Точный перебор');
    if(d.exact){
      const columns=get('fqColumns');
      columns.replaceChildren();
      const lead=document.createElement('span');
      for(const field of ['Шаг','Все','Без 11']){
        const row=document.createElement('span');
        row.textContent=field;
        lead.append(row);
      }
      columns.append(lead);
      for(let i=0;i<6;i++){
        const el=button('fqColumns','',()=>{get('fqDelay').value=i;run()});
        for(const v of ['+'+i,'','']){
          const row=document.createElement('span');
          row.textContent=v;
          el.append(row);
        }
        el.setAttribute('aria-pressed',i===args.delay);
      }
    }
    if(limits){
      const [a,b]=limits;
      set('fqNote','Если длина растёт, а число единиц постоянно, обе частоты стремятся к '+(a?a+' / '+b+' ('+percent(a/b)+')':'нулю')+'.'+
        (d.exact?' Задержка 5 лидирует с 60 клеток, без соседства 11 — с 62.':
         args.edges&&k===3&&args.weight>=4&&args.weight<=6?' Сравните задержки 0 и 5.':''));
    }else set('fqNote',args.edges&&args.weight!==null?'На длинной ленте с занятыми краями нужны хотя бы две единицы.':
      'Выберите точное число единиц, чтобы увидеть доказанный предел при росте длины.');
  }
  function drawFrequency(){
    const d=info,k=d.exact?3:+get('fqKind').value,n=time(),max=d.curves.sparse.length;
    const all=d.curves.all,sparse=d.curves.sparse;
    const start=+get('slTime').min;
    const ratio=r=>r?.[0]?r[k]/r[0]:null;
    const lim=d.limit?.[k-1],target=lim?lim[0]/lim[1]:null;
    const high=Math.max(...all.slice(start-1).concat(sparse.slice(start-1)).map(r=>ratio(r)||0),target||0)||.01;
    const x=i=>53+(i-start)*(W-72)/(max-start),y=v=>H-43-v*(H-104)/high;
    label('● Все',15,22,1);
    label('● Без 11',W/2,22,2,'center');
    if(lim)label('╌ Предел',W-12,22,3,'right');
    for(let i=0;i<=4;i++){
      const v=high*i/4;
      label((v*100).toLocaleString('ru-RU',{maximumSignificantDigits:3})+'%',47,y(v)+4,5,'right',10);
      line(x(start),y(v),x(max),y(v));
    }
    const step=d.exact?(W<480?10:5):W<480?4:2;
    for(let i=d.exact?Math.max(start,step):2;i<=max;i+=step)label(2*i,x(i),H-22,5,'center',11);
    if(lim)line(x(start),y(target),x(max),y(target),3,true);
    line(x(n),39,x(n),H-38,4,true);
    for(const [list,c] of [[all,1],[sparse,2]]){
      let prev=null;
      list.forEach((r,j)=>{
        if(j+1<start)return;
        const v=ratio(r);
        if(v!==null){
          if(prev!==null)line(x(j),y(prev),x(j+1),y(v),c);
          dot(x(j+1),y(v),Math.min(n===j+1?5:3,(W-72)/55),c);
        }
        prev=v;
      });
    }
    function describe(title,r){
      if(!r)return title+' · перебор до 32 клеток.';
      if(!r[0])return title+' · нет слов с такими условиями.';
      return title+' · '+intFmt.format(r[k])+' из '+intFmt.format(r[0])+' ('+percent(ratio(r))+').';
    }
    set('slTick',2*n+' кл.');
    set('slTitle',countWords(2*n,'клетка','клетки','клеток'));
    set('slInfo',describe('Все слова',all[n-1]));
    set('slDetail',describe('Без соседних единиц',sparse[n-1]));
    const p=ratio(all[n-1]),q=ratio(sparse[n-1]);
    if(p&&q!==null)read((q/p).toLocaleString('ru-RU',{maximumFractionDigits:2})+'×','Отношение частот без 11 и в общей выборке');
    else read(q===null?'—':percent(q),'Частота без 11');
    if(d.exact){
      const rows=[all[n-1],sparse[n-1]];
      const vals=[d.exact.all[n-1],d.exact.sparse[n-1]];
      [...get('fqColumns').querySelectorAll('button')].forEach((el,i)=>{
        vals.forEach((v,j)=>{
          el.children[j+1].textContent=rows[j][0]?v[i]:'—';
          el.children[j+1].classList.toggle('winner',v[i]>0&&v[i]===Math.max(...v));
        });
      });
    }
    set('slCaption',d.exact?'По горизонтали — длина в клетках. Сравните 58, 60 и 62 клетки. Ниже выделен максимум в каждой строке.':
      'По горизонтали — длина в клетках. Выберите точку мышью или ползунком. Пропуски означают, что подходящих слов нет или данных ещё нет.');
  }

  function counter(){
    const d=info;
    set('ctSeed',d.seed);
    set('ctCopy','Скопировать');
    const at=!mode&&d.error!==null?d.error+1:d.rows.length;
    seek(d.rows.length,at);
    if(!mode){
      const bad=d.error!==null;
      const where=bad&&d.error<args.text.length;
      read(bad?'Ошибка':'Скобки верны',bad?(where?'Лишняя ) на позиции '+(d.error+1):'Остались открытые скобки'):'Все пары закрыты',bad?'error':'good');
    }else read('Итог · '+d.value,pulses(d.outputs.length)+' на выходе');
  }
  function drawCounter(){
    const d=info,t=time(),row=d.rows[t-1],prev=d.rows[t-2];
    const op=opText(row);
    set('slTick',t+' из '+d.rows.length);
    set('slPlotTitle',view?'Внутри команды':'Длина цепочки');
    set('slTitle',row?op+' · число '+row.value:'Начало · число 0');
    set('slInfo',row?'На границе команды осталось '+(row.value+1)+' M. '+(row.events.length?'Выход на шаге '+row.events[0]+' команды.':'Выходных импульсов нет.'):'Одна опорная M задаёт ноль.');
    set('slDetail',row?'Затрачено шагов по u — '+row.end+'. Сдвиг начала по v — '+row.shift+'.':'Сдвиг начала по v — 0.');
    const n=d.rows.length+1;
    if(view){
      const first=prev?.shift||0, start=row?.start||0,end=row?.end||0;
      const rows=d.tape.slice(start,end+1);
      const cols=Math.max(...rows.map(s=>s.length))-first;
      const dx=Math.min(25,(W-83)/cols),dy=Math.min(22,(H-77)/rows.length);
      const left=(W-cols*dx)/2,top=34+(H-72-rows.length*dy)/2;
      label('Вход',12,20,3);label('Выход',W-12,20,2,'right');
      rows.forEach((s,j)=>{
        const y=top+(j+.5)*dy;
        if(d.inputs.includes(start+j)&&j<rows.length-1)dot(20,y,3.8,3);
        if(d.outputs.includes(start+j)&&j<rows.length-1)dot(W-20,y,3.8,2);
        for(let i=first;i<s.length;i++){
          const c=+s[i], x=left+(i-first+.5)*dx;
          dot(x,y,c?Math.min(dx,dy)*.4:.8,c);
        }
      });
      label('↓ u',12,H-13);label('● 1',W/2-36,H-13,1);label('● 2',W/2+8,H-13,2);
      label('v →',W-12,H-13,5,'right');
      set('slCaption','Выберите команду ползунком. Время идёт вниз. Первая строка — состояние до команды, последняя — после неё.');
      return;
    }
    const vals=[0,...d.rows.map(r=>r.value)];
    const max=Math.max(2,...vals);
    const dx=(W-44)/n, dy=Math.min(81,(H-104)/(max+1)), floor=H-62;
    const x=i=>31+(i+.5)*dx;
    box(x(t)-dx/2,34,dx,H-55,'#252d48',5);
    for(let i=0;i<=max;i++){
      const y=floor-(i+.5)*dy;
      if(i%Math.ceil((max+1)/7)===0||i===max)label(i,19,y+4,5,'right',11);
      line(26,y+dy/2,W-10,y+dy/2);
    }
    vals.forEach((v,i)=>{
      const r=d.rows[i-1];
      const err=!mode&&i>0&&i===d.error+1&&d.error!==null;
      const width=Math.min(dx*.7,62), height=Math.min(dy*.72,42);
      for(let k=0;k<=v;k++)box(x(i)-width/2,floor-(k+.5)*dy-height/2,width,height,k?1:3,4);
      if(r?.events.length)dot(x(i),H-19,Math.min(4,dx*.34),2);
      if(err)box(x(i)-width/2,H-33,width,3,6,1);
      if(dx>10||i===t||i%4===0){
        const tag=!r?'·':r.index<0?'+':!mode?args.text[r.index]||'?':r.op;
        label(tag,x(i),H-41,err?6:i===t?4:5,'center',dx<14?11:16,true);
      }
    });
    label('● Опора',13,21,3);label('● Число',W/2,21,1,'center');
    label('● Ответ',W-13,21,2,'right');
    set('slCaption','Столбец показывает цепочку после команды. Нажмите на него для разбора. Одна фиолетовая M хранит ноль.');
  }
  function opText(row){
    if(!row)return '';
    if(row.index<0)return 'Подготовка';
    if(row.op==='?')return 'Проверка';
    return row.op==='+'?'Прибавление':'Вычитание';
  }
  return {select};
})();
