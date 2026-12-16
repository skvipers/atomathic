'use strict';
const chemistryLab = (() => {
  let data, timer, version=0, mode=0, ready=false;
  const el = key => document.getElementById('ch'+key);
  const operands=['11','01','0'];
  let port=0;
  let zoom=false, firstRow=0, rowCount=0;
  const inverterModes=['not','nand','twice'];
  const outcomes = {
    empty:'Все частицы исчезли', left:'Осталась частица, летящая влево', right:'Осталась частица, летящая вправо',
    pass:'Обе частицы прошли насквозь', other:'Возник растущий след',
    molecule:'Группа M продолжает полёт', both:'Группа M и единица летят вправо'
  };
  function stop(){
    clearInterval(timer);
    timer=null;
    el('Play').innerHTML=icon('play');
    el('Play').title='Воспроизвести';
  }
  function draw(){
    const canvas=el('Canvas'), w=canvas.clientWidth, h=canvas.clientHeight;
    if(!data||!w||!h)return;
    const scale=window.devicePixelRatio||1;
    canvas.width=Math.round(w*scale);
    canvas.height=Math.round(h*scale);
    const ctx=canvas.getContext('2d');
    ctx.scale(scale,scale);
    const rows=data.rows, t=+el('Time').value, close=zoom&&data.width;
    const cols=close?52:data.width||rows[0].length;
    rowCount=close?34:rows.length;
    firstRow=close?Math.max(0,Math.min(t-18,rows.length-rowCount)):0;
    const left=close?firstRow-13-data.origin-(t>=data.contact+534?8:0):0;
    const dy=(h-14)/rowCount, dx=Math.min((w-48)/cols,dy*1.35);
    const x0=36+(w-36-dx*cols)/2, r=Math.min(dx,dy)*.41;
    ctx.textAlign='right';
    ctx.textBaseline='middle';
    ctx.font='12px Consolas, monospace';
    for(let i=firstRow;i<firstRow+rowCount;i++){
      const y=7+(i-firstRow+.5)*dy;
      if(i===t){
        ctx.fillStyle='#272e4b';
        ctx.fillRect(0,y-dy/2,w,dy);
      }
      const step=Math.max(2,Math.ceil(15/dy));
      if(i===t||(i%step===0&&Math.abs(i-t)*dy>12)){
        ctx.fillStyle=i===t?'#fff':'#8992b4';
        ctx.fillText(i,30,y);
      }
      ctx.globalAlpha=i<=t?1:.14;
      for(let k=0;k<rows[i].length;k++){
        const j=data.width?rows[i][k][0]-left:k;
        if(j<0||j>=cols)continue;
        const x=x0+(j+.5)*dx,v=data.width?rows[i][k][1]:+rows[i][k];
        if(!v&&dx<4)continue;
        ctx.fillStyle=['#303854','#ab8aff','#43e2c2'][v];
        if(dx<2.8){
          ctx.fillRect(x-dx/2,y-dy/2,Math.max(1,dx),Math.max(1,dy));
          continue;
        }
        ctx.beginPath();
        ctx.arc(x,y,v?r:Math.min(1.25,r*.27),0,Math.PI*2);
        ctx.fill();
      }
      if(data.wire && !zoom && data.sent!==null && data.stored){
        const u=data.base+data.wire[0], col=2*u+1-i-data.origin;
        if(i>=u-7 && i<=u && rows[i].some(([x,v])=>x===col && v===1)){
          ctx.fillStyle='#ffbc74';
          ctx.beginPath();
          ctx.arc(x0+(col+.5)*dx,y,Math.max(1.7,r),0,2*Math.PI);
          ctx.fill();
        }
      }
      if(data.slots){
        ctx.strokeStyle='#ffbc74';
        ctx.lineWidth=1.4;
        data.slots.forEach((s,k)=>{
          const end=rows.length-1, col=s+end-i-left;
          if(col<0||col>=cols)return;
          if(i<(data.starts?.[k]??25+k*data.stride)||(!data.outputs.includes(s)&&i!==end))return;
          if(dy<4&&i!==end){
            ctx.fillStyle='#ffbc74';
            ctx.fillRect(x0+col*dx-1,y-dy/2,Math.max(2,dx+1),dy+.2);
            return;
          }
          ctx.beginPath();
          ctx.arc(x0+(col+.5)*dx,y,Math.max(r+1.5,3),0,Math.PI*2);
          ctx.stroke();
        });
      }
      ctx.globalAlpha=1;
    }
  }
  function show(t){
    if(!data)return;
    el('Time').value=t;
    el('Frame').textContent=el('Time').value+' / '+el('Time').max;
    draw();
  }
  function seek(t){stop();show(t)}
  function eventButton(h,label,close){
    const b=document.createElement('button');
    b.className='small subtle';
    b.textContent=h+' · '+label;
    b.onclick=()=>{if(close!==undefined)setZoom(close);seek(h)};
    el('Events').append(b);
  }
  function gateArgs(){
    const type=el('Gate').value, single=type==='not', invert=inverterModes.includes(type);
    const repeat=type==='repeat'||type==='twice';
    el('Pairs').hidden=single;
    el('Single').hidden=!single;
    el('Again').hidden=!repeat;
    el('Remove').textContent=invert?'Убрать инвертор':'Убрать приёмник';
    el('Description').textContent=single?'Входная единица летит влево. Опорные импульсы приходят позже и не зависят от входа.':
      invert?'Справа налево работают три M. Первая передаёт биты, вторая вычисляет И, третья инвертирует результат.':
      'Правая M отправляет сигналы влево. Вторая M принимает их. Выберите входы по два бита.';
    ['First','Second','Input'].forEach((key,i)=>{
      for(const b of el(key).children)b.setAttribute('aria-pressed',b.textContent===operands[i]);
    });
    if(single)return {first:operands[2],refs:+el('Refs').value};
    if(invert)return {first:operands[0],second:repeat?operands[1]:null,control:el('NoReceiver').checked};
    return {first:operands[0],second:type==='repeat'?operands[1]:null,
      encoded:type!=='short',control:el('NoReceiver').checked};
  }
  function setZoom(value){
    zoom=value;
    el('Zoom').textContent=zoom?'Вся лента':data.wire?'Приблизить память':'Приблизить НЕ';
    el('Zoom').setAttribute('aria-pressed',zoom);
  }
  function inverterReport(d,args){
    const single=args.first.length===1;
    el('Signal').hidden=false;
    el('Answer').textContent=(args.control?'Контроль · ':'Выход · ')+d.result.split('').join('  ');
    el('Encoding').textContent=single?'Для сравнения меняйте только входной бит.':
      'В каждом блоке 15 бит задают аргументы, ещё 38 одинаковы для всех входов.';
    el('Word').textContent=single?'':d.word.match(/.{1,53}/g).join(' ');
    const labels={0:'Без опоры нет выходного импульса',2:'Ответ получен, состояние зависит от входа',4:'Инвертор восстановлен'};
    el('Result').textContent=args.control?'Передатчик и И работают без инвертора':
      single?labels[args.refs]:args.second?'Две операции И-НЕ на одной ленте':'Только при 11 выход пуст';
    el('Note').textContent='Координаты чтения в строке '+(d.rows.length-1)+' — '+d.slots.map(x=>x+d.origin).join(', ')+
      '. Оранжевый след показывает выход. Нажмите на событие, чтобы рассмотреть инвертор крупнее.';
    d.starts.forEach((start,i)=>{
      for(const [h,label] of [[start-377,'Вход'],[start,'Ответ'],[start+126,'Конец блока']]){
        eventButton(h,(args.second?(i+1)+' · ':'')+label,true);
      }
    });
    eventButton(d.rows.length-1,'Чтение',false);
  }
  function gateReport(d,args){
    el('Signal').hidden=false;
    el('Answer').textContent=(args.control?'Контроль · ':'Выход · ')+d.result.split('').join('  ');
    el('Word').textContent=d.word.match(/.{1,15}/g).join(' ');
    el('Encoding').textContent='Расстояние между стартами M — '+d.distance+' клеток. '+
      (args.encoded?'Первый аргумент занимает 2 бита, второй — 13. Переданное сообщение':'Переданное сообщение');
    el('Result').textContent=args.control?'В точках чтения нет импульсов':
      args.encoded?'Обе M вернулись в фазу 20122':'Только пара 11 даёт импульс влево';
    el('Note').textContent=args.control?
      'Убраны только две единицы, из которых собирался приёмник. Передатчик по-прежнему посылает то же сообщение. Импульсы проходят мимо точек чтения.':
      args.encoded?'Оранжевый след показывает выходной импульс. Пустое кольцо в последней строке означает ноль. После каждой операции приёмник возвращается в одну фазу при всех входах.':
      'В строке 61 считываем клетку 40. Оранжевое кольцо отмечает её положение. Приёмник сохраняет след входа. Для повторения выберите опыт «Два И подряд».';
    eventButton(14,'Сборка');
    eventButton(d.contact,'Первый бит');
    if(args.second)eventButton(d.contact+159,'Вторая пара');
    eventButton(d.rows.length-1,'Чтение');
  }
  function streamArgs(){
    const bits=el('Bits').value, kind=el('Kind').value;
    el('Message').hidden=kind!=='bits';
    el('Train').hidden=kind==='bits';
    el('Amount').textContent=el('Count').value;
    el('Rhythm').textContent=kind==='seven'?
      'Расстояние между единицами — 8 клеток. Сравните серию из 5, 6 и 7 входов.':
      'Расстояние между единицами — 4 клетки. За три полутакта M поглощает одну единицу и сдвигается на клетку вправо.';
    el('Switches').replaceChildren();
    if(kind==='bits'&&!/^[01]{1,8}$/.test(bits)){
      el('Read').textContent='Введите от 1 до 8 нулей и единиц.';
      return null;
    }
    [...bits].forEach((v,i)=>{
      const b=document.createElement('button');
      b.textContent=v;
      b.setAttribute('aria-label','Изменить бит '+(i+1));
      b.setAttribute('aria-pressed',v==='1');
      b.onclick=()=>{
        el('Bits').value=bits.slice(0,i)+(v==='1'?'0':'1')+bits.slice(i+1);
        loadExperiment();
        el('Switches').children[i].focus();
      };
      el('Switches').append(b);
    });
    return {mode:kind,bits:kind==='bits'?bits:'1',count:+el('Count').value,control:el('Control').checked};
  }
  function streamReport(d,args){
    const bits=args.mode==='bits', seven=args.mode==='seven';
    d.stride=bits?11:34;
    el('Signal').hidden=!d.slots.length;
    el('Read').textContent=args.control?'Свободный полёт · '+d.inputs+' влево':
      bits?'На выходе  '+d.result:'Входов '+d.inputs+' · Выходов влево '+d.outputs.length;
    el('Result').textContent=args.control?'Единицы сохранили исходные интервалы':
      d.outcome==='right'?'После обрыва осталась единица справа':
      d.outcome==='both'?'M и единица летят вправо':'M вернулась в фазу 2222';
    el('Note').textContent=args.control?
      'Убраны две единицы, из которых собиралась M. Все остальные стартуют с прежних позиций и летят влево.':
      bits?'Каждые 11 полутактов M сдвигается на 9 клеток. На последней строке кольца отмечают позиции чтения. Пустое кольцо означает ноль.':
      seven?'Полная группа из семи входов даёт один сигнал влево за 34 полутакта. Он отделяется уже после второго входа. На пятом M распадается, на шестом возникает снова.':
      'На каждом шаге серии остаётся та же форма M. Отдельных выходящих частиц нет.';
    const marks=d.checkpoints;
    if(!args.control){
      marks.forEach((h,i)=>{
        if(marks.length<=9||i%4===0||i===marks.length-1)eventButton(h,i?'Блок '+i:'Старт M');
      });
      if(seven&&args.count>=5)eventButton(36,'Распад');
      if(seven&&args.count>=6)eventButton(43,'Сборка');
    }
  }
  function nodeArgs(){
    const mode=el('Circuit').value, distance=+el('Span').value,wait=+el('Wait').value;
    [...el('Ports').children].forEach((b,i)=>{
      b.disabled=mode==='empty';
      b.setAttribute('aria-pressed',mode!=='empty'&&i===port);
    });
    const short=mode==='node'||mode==='empty';
    el('SpacingPanel').hidden=short;
    el('SpanVal').textContent=distance;
    el('WaitVal').textContent=6*wait;
    return {mode,port,hit:el('Hit').checked,distance:short?56:distance,wait};
  }
  function nodeReport(d,args){
    const short=!d.stored, mode=args.mode, memory=mode==='chain'||mode==='hold';
    const label=(index,list)=>index!==null?'ABC'[index]:list.length?'сбой':'—';
    el('Verdict').replaceChildren();
    const values=[['Граф',label(d.graph,[])],['Узел M',label(d.sent,d.wire)]];
    if(!short)values.push(['Чтение',label(d.received,d.reply)]);
    for(const [key,value] of values){
      const box=document.createElement('span'),b=document.createElement('b');
      b.textContent=value;
      box.append(key,b);
      el('Verdict').append(box);
    }
    el('Store').hidden=!memory;
    el('Store').textContent='Память на шаге '+d.storage+' · '+d.stored;
    const matched=d.received===d.graph;
    const details={
      node:['Поворот совпал с графом','Уберите входной сигнал, чтобы проверить, могут ли опорные импульсы дать ответ сами.'],
      empty:['Нет входа — нет поворота','Сохранены пять опорных импульсов и выбранное состояние метки.'],
      hold:['Чтение отключено','Первая M передала номер порта. Увеличьте паузу и сравните содержимое памяти.'],
      no_node:['Нет узла поворота','Стартовая пара правой M удалена. На месте одиночного сообщения проходит несколько импульсов.'],
      no_memory:['Нет памяти','После удаления левой M сигнал и четыре импульса чтения проходят свободно.'],
      chain:[matched?'Обе M передали порт '+label(d.graph,[]):'Память и узел рассинхронизированы',
        (matched?'Ответ следует за импульсом чтения № '+([3,2,4][d.received])+'. ':'Сравните с расстоянием 56, 68 или 80 клеток. ')+
        'Метка меняет поворот с «следующего» на «предыдущий». Порты A, B и C используют один путь в разное время.']
    };
    el('Result').textContent=details[mode][0];
    el('Note').textContent=details[mode][1];
    el('Signal').hidden=false;
    el('Zoom').hidden=!memory;
    if(d.sent!==null)eventButton(d.base+d.wire[0]-2,'Канал',false);
    if(memory)eventButton(d.storage,'Запись',true);
    if(mode==='chain')eventButton(d.storage+10,'Начало чтения',true);
    eventButton(d.rows.length-1,'Итог',false);
  }
  async function loadExperiment(){
    stop();
    const rev=++version, n=el('Third').checked?+el('N').value:null;
    const two=mode===1, stream=mode===2, link=mode===3, node=mode===4;
    el('Junction').hidden=!node;
    el('LinkPanel').hidden=!link;
    el('Three').hidden=mode!==0;
    el('Legend').hidden=two;
    el('Signal').hidden=true;
    el('Stream').hidden=!stream;
    el('Two').hidden=!two;
    el('Spacing').hidden=n===null;
    el('Val').textContent='n = '+n;
    el('Distance').textContent='Число нулей между второй и третьей единицами равно '+(13+2*n)+'.';
    for(const b of el('Picks').children)b.setAttribute('aria-pressed',+b.textContent===n);
    el('Workspace').hidden=mode>=5;
    document.getElementById('cascadePanel').hidden=mode!==6;
    document.getElementById('boundPanel').hidden=mode!==7;
    document.getElementById('coPanel').hidden=mode!==8;
    document.getElementById('cpPanel').hidden=mode!==9;
    document.getElementById('rgPanel').hidden=mode!==10;
    document.getElementById('adPanel').hidden=mode!==11;
    selfLab.select(mode-12);
    document.getElementById('netPanel').hidden=mode!==5;
    if(mode>=12)return;
    if(mode>=6)return cascadeLab.open(mode-6);
    if(mode===5)return networkLab.open();
    try {
      const pair=two?+(el('Pair').value||4):null;
      const args=node?nodeArgs():link?gateArgs():stream?streamArgs():{pair,n,gap:+el('Gap').value};
      document.querySelector('#chWorkspace .view').hidden=!args;
      el('Bits').setAttribute('aria-invalid',stream&&!args?'true':'false');
      if(!args){
        el('Seed').textContent='—';
        el('Link').hidden=true;
        return;
      }
      const invert=link&&inverterModes.includes(el('Gate').value);
      const d=await request(node?'junction':invert?'inverter':link?'m_link':stream?'catalyst':'chemistry',args);
      if(rev!==version)return;
      data=d;
      el('Zoom').hidden=!invert;
      setZoom(false);
      if(d.choices&&!el('Pair').options.length){
        d.choices.forEach(([code,a,b],i)=>el('Pair').add(new Option(code+' · '+a+' → ← '+b,i)));
        el('Pair').value='4';
      }
      el('Code').textContent=d.code;
      el('Seed').textContent=d.seed;
      const code=two?binary(d.code,d.seed).code:d.code;
      el('Link').hidden=d.seed.length>48;
      el('Link').href='#lab/'+code+'/'+d.seed+'/32';
      el('Events').replaceChildren();
      if(node)nodeReport(d,args);
      else if(invert)inverterReport(d,args);
      else if(link)gateReport(d,args);
      else if(stream)streamReport(d,args);
      else{
        el('Result').textContent=outcomes[d.outcome];
        if(!two&&d.outcome==='right')el('Result').textContent='Одна единица летит вправо';
        el('Note').textContent=two?
          'Сдвиньте правый рисунок на две клетки, чтобы поменять полутакт встречи. Сдвиг на четыре клетки повторит реакцию на такт позже.':
          n===null?'Через шесть полутактов рисунок в точности повторяется на шесть клеток правее. Сравните строки 8 и 14.':
          'Группа M меняет форму за шесть полутактов. При n = 0, 6, 12 после встречи остаётся пустота. Попробуйте соседние значения.';
        if(!two){
          for(const [h,label] of [[4,'Первая встреча'],[8,'Рождение M'],n===null?[14,'Повтор M']:[11+n,'Вторая встреча']]){
            eventButton(h,label);
          }
        }
      }
      el('Time').max=d.rows.length-1;
      seek(d.rows.length-1);
    }catch(e){if(rev===version)notify(e.message)}
  }
  function open(section){
    mode=inverterModes.includes(section)?3:Math.max(0,experimentMenu.keys('chemistry').indexOf(section));
    if(mode===3)el('Gate').value=section==='link'?'short':section;
    if(ready){loadExperiment();return}
    ready=true;
    ['First','Second','Input'].forEach((key,i)=>{
      for(const pair of i===2?['0','1']:['00','01','10','11']){
        const b=document.createElement('button');
        b.textContent=pair;
        b.onclick=()=>{operands[i]=pair;loadExperiment()};
        el(key).append(b);
      }
    });
    for(let i=0;i<18;i++){
      const b=document.createElement('button');
      b.textContent=i;
      b.onclick=()=>{el('N').value=i;loadExperiment()};
      el('Picks').append(b);
    }
    [...el('Ports').children].forEach((b,i)=>b.onclick=()=>{port=i;loadExperiment()});
    for(const id of ['Third','N','Pair','Gap','Bits','Count','Control','Kind','Refs','NoReceiver','Circuit','Hit','Span','Wait'])el(id).oninput=loadExperiment;
    el('Gate').oninput=()=>{
      const type=el('Gate').value;
      history.replaceState(null,'','#chemistry/'+(inverterModes.includes(type)?type:'link'));
      loadExperiment();
    };
    el('Zoom').onclick=()=>{setZoom(!zoom);draw()};
    el('Back').onclick=()=>seek(0);
    el('Prev').onclick=()=>seek(+el('Time').value-1);
    el('Next').onclick=()=>seek(+el('Time').value+1);
    el('Time').oninput=e=>seek(e.target.value);
    el('Play').onclick=()=>{
      if(timer)return stop();
      if(!data)return;
      if(el('Time').value===el('Time').max)show(0);
      el('Play').innerHTML=icon('pause');
      el('Play').title='Пауза';
      timer=setInterval(()=>{
        show(+el('Time').value+1);
        if(el('Time').value===el('Time').max)stop();
      },zoom?180:Math.min(310,16000/data.rows.length));
    };
    el('Canvas').onclick=e=>data&&seek(firstRow+Math.floor((e.offsetY-7)*rowCount/(el('Canvas').clientHeight-14)));
    new ResizeObserver(draw).observe(el('Canvas'));
    loadExperiment();
  }
  return {open,stop};
})();
