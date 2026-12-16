'use strict';
const readoutLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const edge=e=>e.map(n=>n+1).join(' → ');
  const turn=(row,u,hit)=>row[(row.indexOf(u)+(hit?-1:1)+row.length)%row.length];
  function local(data,row,mode){
    const ports=data.assembly.ports;
    const def=data.readout.detector[mode===1?'port':'busy'];
    let q=row.bits.map(b=>[ports[4][b],4]);
    const history=ports.map(()=>''),frames=[];
    const period=mode===3?0:data.assembly.natural.words[$('readWord').selectedIndex].period;
    if(mode===3)frames.push({q});
    // Warm up on the same orbit. Each receiver updates on arrivals only.
    for(let i=1-period;i<=24;i++){
      const [[u,v],a,b]=q;
      const w=turn(ports[v],u,a[1]===v||b[1]===v);
      q=[a,b,[v,w]];
      const symbol=mode?ports[w].indexOf(v):Number(a[1]===w||b[1]===w);
      history[w]=(history[w]+symbol).slice(-def.width);
      if(i<0)continue;
      const hit=def.patterns.find(p=>p.node===w&&history[w].endsWith(p.suffix));
      frames.push({q,node:w,history:history[w],pattern:hit?.suffix});
    }
    if(mode===3){
      const registers=[0,0,0];
      frames[0].registers=registers.slice();
      for(let j=1;j<frames.length;j++){
        const i=(j-1)%3,trigger=frames[j-1].q.every(e=>e[1]===4);
        frames[j].tick=!!(registers[i]&64);
        registers[i]=((registers[i]<<1)&127)+Number(trigger);
        frames[j].registers=registers.slice();
      }
    }
    return {frames,width:def.width,stops:[[0,'Начало'],[21,'До ответа'],[22,'Ответ'],[23,'После']],focus:22,max:24};
  }
  function probes(data,row,cut){
    const {ports,names}=data.readout;
    const q=row.start.slice(),frames=[q.slice()],carriers=new Set();
    for(let t=1;t<=53;t++){
      if(t===37){
        if(cut===3)[q[2],q[3]]=[q[3],q[2]];
        if(cut===1||cut===2)for(const j of [0,2,3])if(q[j][1]===cut)carriers.add(j);
      }
      const i=(t-1)%5,[u,v]=q[i];
      const hit=q.some((e,j)=>j!==i&&e[1]===v&&
        !(carriers.has(i)&&'KS'.includes(names[j]))&&!(carriers.has(j)&&'KS'.includes(names[i])));
      carriers.delete(i);
      q[i]=[v,turn(ports[v],u,hit)];frames.push(q.slice());
    }
    return {frames,names,cut,max:53,stops:[[0,'Старт'],[36,'Ответ'],[37,'Поворот K'],[43,'Перенос'],[53,'Проверка нуля']]};
  }
  function setup(data,refresh){
    const picker=$('readWord'),mode=$('readMode').selectedIndex;
    if(!picker.options.length){
      for(const row of data.readout.trials)picker.add(new Option(row.bits.join('')+' · результат '+row.value));
      picker.selectedIndex=3;
    }
    const row=data.readout.trials[picker.selectedIndex],physical=mode===2;
    $('readControl').hidden=!physical;
    $('readMode').onchange=()=>refresh();
    picker.onchange=$('readCut').onchange=()=>refresh(true);
    const run=physical?probes(data,row,$('readCut').selectedIndex):local(data,row,mode);
    write('logicTitle',physical?'Передача результата двум зондам':'Местная отметка без общих часов');
    write('readHelp',physical?'А, B и C — исходная тройка. K и S идут по дополнительным ветвям. До ответа все 22 перехода тройки сохранены. Потом зонды меняют её путь.':
      'Каждый узел помнит только свои приходы. Начальная память взята из предыдущего цикла. '+
      (mode?'Цифра — номер входящего порта с нуля.':'При входе записываем 1, если кто-то уже был в узле, иначе 0.'));
    write('logicSubtitle',physical?'Как проверить влияние зонда':'Что знает наблюдатель');
    $('logicDetails').innerHTML=physical?
      '<p>На ходу 36 сравниваем позиции только A, B и C. Переход K из 3 в 7 на следующем ходу означает перенос. На ходах 43 и 53 занятость узла 9 даёт старший и младший биты. Занятый узел 1 на ходу 53 означает нулевой ответ.</p><p>Для 011 отключите влияние в узле 3, для 001 — в узле 2. Зонд и носитель бита игнорируют друг друга до ухода носителя. Перестановка B и C меняет порядок дальнейших ходов при тех же позициях данных.</p>':
      '<p>За все 13 824 состояния на 60 циклах нашлось восемь нужных отметок и ни одной ложной. Окно на один символ короче даёт ложную отметку. Номер узла известен, начальная память заполнена. Узлы не обмениваются записями.</p><p>Здесь распознавание выполняет программа наблюдателя. В режиме «Два зонда» контакты происходят в самой расширенной сети. Это отдельный опыт.</p>';
    $('logicDetails').onclick=null;
    if(mode===3){
      write('logicTitle','Первый ответ без предыстории');
      write('readHelp','У каждого импульса семь ячеек памяти. При своём ходе он сдвигает запись влево и добавляет 1, если все трое были в узле 5. Когда единица выходит слева, ответ готов.');
      write('logicSubtitle','Дополнительная память');
      write('logicDetails','Это расширение модели. Нужно отличать двух соседей от одного. Измерение не меняет повороты. Перейдите к началу и посмотрите, как движется единица у A.');
    }
    return {...run,mode,bits:row.bits,expected:row.value};
  }
  function draw(run,t){
    const {frames,mode,expected}=run;
    if(mode===3){
      const f=frames[t];
      $('readScene').innerHTML=f.registers.map((reg,i)=>'<div class="readHistory">'+
        'ABC'[i]+' '+[...reg.toString(2).padStart(7,'0')].map(b=>'<span class="'+(b==='1'?'marked':'')+'">'+b+'</span>').join('')+'</div>').join('');
      write('logicState',f.tick?'Ответ готов':'Память импульсов');
      write('logicLegend',f.tick?'Ответ · '+(Number(f.q.some(e=>e[1]===1))+2*Number(f.q.some(e=>e[1]===2))):t?'Ходил импульс '+'ABC'[(t-1)%3]:'Память пуста');
      write('logicFinding',f.tick?'Метка вышла из памяти A. Пора читать узлы 2 и 3.':'Каждый импульс обновляет только свою запись.');
      write('logicExplain','Видимый номер хода в правило сдвига не передаётся.');
      return;
    }
    if(mode!==2){
      const f=frames[t],n=f.pattern?.length||0;
      const value=Number(f.q.some(e=>e[1]===1))+2*Number(f.q.some(e=>e[1]===2));
      $('readScene').innerHTML='<small>Вход в узел '+(f.node+1)+' · память до '+run.width+' символов</small>'+
        '<div class="readHistory">'+[...f.history].map((s,i)=>'<span class="'+(i>=f.history.length-n?'marked':'')+'">'+s+'</span>').join('')+'</div>'+
        '<div class="readInputs">'+f.q.map(e=>'<span>'+edge(e)+'</span>').join('')+'</div>';
      write('logicState',n?'Ответ распознан':'Нет отметки');
      write('logicLegend',n?'Ответ · '+value:'Текущее показание · '+value);
      write('logicFinding',n?'Конец местной записи совпал с образцом. Показание можно читать.':'Датчики меняются, но этот приход не даёт разрешения на чтение.');
      write('logicExplain','При каждом ходе видна история того узла, куда пришёл импульс. Номер хода показан только для просмотра.');
      return;
    }
    const {names}=run,now=frames[t],i=(t+4)%5;
    const bit=(step,v)=>Number(frames[step].some(e=>e[1]===v));
    const high=bit(43,8),low=bit(53,8),zero=bit(53,0);
    const steps=Math.floor(t/5)*3+[0,1,1,2,3][t%5];
    const labels=['Перенос','Младший бит','Признак нуля'];
    $('readScene').innerHTML='<small>Пути импульсов · предыдущий и текущий узлы</small><div class="probeSlots">'+
      now.map((e,j)=>'<div class="'+('KS'.includes(names[j])?'probe ':'')+(t&&i===j?'current':'')+'">'+names[j]+'<b>'+edge(e)+'</b></div>').join('')+
      '</div><div class="readInputs">'+[high,low,zero].map((v,j)=>'<span>'+labels[j]+'<b>'+(t>=(j?53:43)?v:'·')+'</b></span>').join('')+'</div>';
    write('logicState','Ходов тройки · '+steps);
    write('logicLegend',t?names[i]+' · '+edge(now[i]):'Начальная очередь');
    write('logicFinding',t===53?'Считано '+(2*high+low)+', ожидалось '+expected+'. Признак нуля '+(zero===Number(!expected)?'верен.':'ошибочен.'):
      t===36?'Тройка завершила 22 хода. Её состояние совпадает с исходным опытом.':
      t===37?'Зонд K '+(now[1][0]===2&&now[1][1]===6?'прошёл из 3 в 7.':'не прошёл из 3 в 7.'):
      t<36?'Зонды идут к точке считывания.':'Движение продолжается по тому же правилу поворота.');
    write('logicExplain','Ходы 43 и 53 показывают два последовательных чтения узла 9. Предыдущее показание сохраняет интерфейс.');
  }
  return {setup,draw};
})();
