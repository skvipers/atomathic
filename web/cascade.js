'use strict';
const cascadeLab=(()=>{
  let port=0, version=0;
  const turns=Array(7).fill('+');
  const el=id=>document.getElementById('mc'+id);
  const name=p=>p===null?'∅':'ABC'[p];
  const fmt=n=>n.toLocaleString('ru-RU');
  const options={'+':'Вперёд','-':'Назад','=':'Сохранить'};
  function configure(){
    const count=+el('Count').value;
    el('Size').textContent=count;
    el('Controls').replaceChildren();
    turns.slice(0,count-1).forEach((value,i)=>{
      const label=document.createElement('label');
      label.textContent='M'+(i+2);
      const select=document.createElement('select');
      for(const [key,title] of Object.entries(options))select.add(new Option(title,key));
      select.value=value;
      select.onchange=()=>{turns[i]=select.value;update()};
      label.append(select);
      el('Controls').append(label);
    });
    update();
  }
  async function update(){
    const token=++version;
    const args={port,hit:el('Hit').checked,turns:turns.slice(0,+el('Count').value-1).join('')};
    [...el('Ports').children].forEach((b,i)=>{
      const selected=i===(port??3);
      b.classList.toggle('active',selected);
      b.setAttribute('aria-pressed',selected);
    });
    el('Status').textContent='Расчёт цепочки…';
    try{
      const data=await request('m_cascade',args);
      if(token!==version)return;
      const path=[port,...data.rows.map(r=>r.received)].map(name);
      el('Status').innerHTML='<h2>Путь сообщения</h2><strong>'+path.join(' → ')+'</strong>';
      const rows=data.rows.map((r,i)=>{
        const op=i?args.turns[i-1]:args.hit?'-':'+';
        const cells=[1,0,2].map(p=>`<div class="mcSlot ${p===r.received?'lit':''}"><b>${name(p)}</b><small>${fmt(r.slots[p])}</small></div>`).join('');
        return `<div class="mcStage"><span><b>M${i+1} · ${options[op]}</b><small>${i?'Шаг '+fmt(r.distance)+' кл.':'Вход R260'}</small></span>${cells}<span class="mcTail">${fmt(r.clock)}</span></div>`;
      });
      el('Chart').innerHTML=`<div class="mcStage mcHeader"><span>Узел</span><span>Позиции сообщения по времени</span><span>Опора</span></div>
        ${rows.join('')}<p>Числа под буквами — номера диагоналей от запуска первого узла. Выделена позиция с импульсом. Справа указано, сколько опорных импульсов ушло дальше.</p>`;
      el('Cost').innerHTML=`<div><small>Общая опора на старте</small><b>${fmt(data.common)} имп.</b></div>
        <div><small>Занятый отрезок ленты</small><b>${fmt(data.extent)} кл.</b></div>
        <p>${port===null?'Без входного сообщения опора проходит между узлами, все позиции A, B и C пусты. На выходе нет импульсов.':'На старте только первая M получает опорную серию. Дальше каждая M получает реальные выходы предыдущей.'} Для более длинной цепочки нужна новая, более длинная серия.</p>`;
      el('Checks').innerHTML=data.checks.map(check=>`<div class="${check.port===port&&check.hit===args.hit?'selected':''}"><span>${name(check.port)} · ${check.hit?'с меткой':'без метки'}</span><b>${check.path.map(name).join(' → ')}</b></div>`).join('');
    }catch(e){
      if(token!==version)return;
      el('Status').textContent=e.message;
      for(const id of ['Chart','Cost','Checks'])el(id).replaceChildren();
    }
  }
  const rb=id=>document.getElementById('rb'+id);
  const samples={same:['2121','10010000001'],sharp:['2121','10001'],lost:['2','111'],other:['21','1']};
  function drawBound(data){
    const {bits,output,before,after,status,residue}=data;
    const titles={restored:'M вернулась в свободный цикл',lost:'Молекула исчезла',
      other:'Остался другой устойчивый рисунок',active:'Выход продолжает повторяться',timeout:'Конец реакции пока неизвестен'};
    rb('Status').textContent=titles[status];
    const length=Math.max(13,output.length);
    const line=(s,editable)=>Array.from(s.padEnd(length,'0'),(bit,i)=>{
      const css=bit==='1'?'pulse':'';
      if(editable&&i<32)return `<button data-index="${i}" aria-label="Шаг ${i}" aria-pressed="${bit==='1'}" class="${css}">${bit}</button>`;
      return `<span class="${css}">${bit}</span>`;
    }).join('');
    const count=s=>s.split('1').length-1;
    rb('Waves').innerHTML=`<div class="rbScroll"><div class="rbGrid" style="--cells:${length}">
      <small>Шаг</small>${Array.from({length},(_,i)=>'<small>'+i+'</small>').join('')}
      <b>Вход</b>${line(bits,true)}<b>Выход</b>${line(output,false)}
      </div></div><div class="rbTotals"><div>Импульсы<strong>${count(bits)} → ${count(output)}</strong></div>
      <div>Группы<strong>${before} → ${after}</strong></div></div>`;
    rb('Waves').querySelectorAll('button').forEach(button=>button.onclick=()=>{
      const i=+button.dataset.index;
      rb('Bits').value=bits.slice(0,i).padEnd(i,'0')+(bits[i]==='1'?'0':'1')+bits.slice(i+1);
      custom();
    });
    const complete=status!=='active'&&status!=='timeout';
    let restored='Без импульсов свободная M движется без ответа.';
    if(before)restored='После этой M дальше передавать нечего.';
    if(after===1)restored='Осталась одна группа. Если следующая M сохранится, она не выпустит ни одного импульса.';
    if(after>1)restored='Если каждая следующая M сохранится, верхняя граница числа проходов до затухания равна '+after+'.';
    const message={restored,
      lost:'Остальные единицы прошли через пустое место. Условие сохранения M нарушено.',
      other:'Остаток не принадлежит циклу M. Для него этот закон не проверяется.',
      active:'Показано начало периодического выхода. Числа относятся к видимой части.',
      timeout:'За 256 дополнительных шагов цикл не обнаружен. Показаны промежуточные числа.'};
    rb('Note').innerHTML=`<b>Остаток по диагонали</b> <code>${residue||'∅'}</code><p>${message[status]}</p>`;
    const next=output.replace(/0+$/,'');
    rb('Next').disabled=!complete||!next||next.length>32;
    if(next.length>32&&complete)rb('Note').insertAdjacentHTML('beforeend','<p>Выход превышает 32 шага редактора.</p>');
    rb('Next').onclick=()=>{rb('Bits').value=next;custom()};
  }
  async function loadBound(){
    const token=++version;
    const bits=rb('Bits').value;
    rb('Next').disabled=true;
    try{
      if(!/^[01]{1,32}$/.test(bits))throw Error('Введите от 1 до 32 нулей и единиц.');
      const data=await request('run_bound',{phase:rb('Phase').value,bits});
      if(token===version)drawBound(data);
    }catch(e){
      if(token!==version)return;
      rb('Status').textContent=e.message;
      rb('Waves').replaceChildren();
      rb('Note').replaceChildren();
    }
  }
  function custom(){
    rb('Case').value='custom';
    loadBound();
  }
  const co=id=>document.getElementById('co'+id);
  async function loadPair(){
    const token=++version, mode=co('Case').value, memory=mode==='memory';
    const align=mode==='align', repeat=align||mode==='repeat';
    const wait=memory||mode==='repeat'?+co('Wait').value:0, delay=6*wait;
    const reads=+co('Reads').value, phase=+co('Phase').value;
    co('Delay').hidden=mode==='sync'||align;
    co('Repeat').hidden=!repeat;
    co('Rotation').hidden=!align;
    co('Times').textContent=reads;
    co('Offset').textContent=phase;
    co('Queries').hidden=true;
    co('Cycles').textContent=wait;
    co('Hint').textContent=align?
      'Меняйте фазу запуска. Одна и та же подготовка за 60 шагов возвращает пару к общей точке отсчёта. Положение пары может меняться.':
      repeat?'Каждое чтение занимает 12 шагов. Три импульса запроса дают один ответ. Нажмите на номер чтения, чтобы проверить фазы после него.':memory?
      'Каждый период добавляет шесть шагов тишины. После паузы обе пары получают одинаковые девять импульсов чтения.':
      'Сравните два пакета. В первом все единицы подряд, во втором пауза делит их на две группы.';
    const time=co('Time');
    time.disabled=true;
    co('Stops').replaceChildren();
    co('Title').textContent='Расчёт двух траекторий…';
    co('Stage').replaceChildren();
    co('Note').replaceChildren();
    try{
      const {runs,start,period,alignment}=await request('collective',{mode,wait,reads,phase});
      if(token!==version)return;
      const end=runs[0].inputs.length, read=27+delay, answer=read+7;
      const stops=repeat?[[align?'До':'Запись',align?start-alignment:24],[align?'После':'Запрос',start+(align?0:5)],['Итог',end]]:
        memory?[['Запись',24],['Ответ',answer+1],['Сброс',end]]:[['Старт',0],['После 111',10],['Итог',12]];
      const queries=co('Queries');
      queries.replaceChildren();
      queries.hidden=!repeat;
      if(repeat){
        for(let i=0;i<reads;i++){
          const b=document.createElement('button');
          const from=start+i*period;
          b.textContent='№ '+(i+1);
          b.title='Шаги '+from+'–'+(from+period-1);
          b.onclick=()=>{time.value=from+period;draw()};
          queries.append(b);
        }
      }
      time.max=end;
      time.disabled=false;
      time.value=memory?24:end;
      function draw(){
        const t=+time.value;
        co('Count').textContent=t+' / '+end;
        for(const [i,b] of [...co('Stops').children].entries()){
          b.classList.toggle('active',stops[i][1]===t);
          b.setAttribute('aria-pressed',stops[i][1]===t);
        }
        let title='Одинаковая пара на старте';
        if(t&&memory)title=t<24?'Запись двух разных битов':t<=read?'Бит хранится в разности фаз':
          t<=answer?'Один и тот же запрос для обеих пар':t<end?'Дополнительный импульс на шаге '+answer:'Пара готова к новой записи';
        if(t&&mode==='sync')title=t<10?'Прохождение пакетов':'Одинаковый выход, разные фазы';
        if(t&&repeat){
          const complete=Math.max(0,Math.floor((t-start)/period));
          title=t<24?'Запись двух разных битов':t<=start-alignment?'Бит хранится в разности фаз':
            t<start?'Согласование фаз':t===start?'Обе пары готовы к чтению':
            (t-start)%period?'Чтение № '+(complete+1):'После чтения № '+complete+' оба бита сохранены';
        }
        [...queries.children].forEach((b,i)=>{
          const at=start+(i+1)*period;
          b.classList.toggle('done',t>=at);
          b.setAttribute('aria-pressed',t===at);
        });
        co('Title').textContent=title;
        const words=runs.map(r=>r.rows[t]);
        const left=repeat?Math.max(0,Math.min(...words.map(s=>s.length-s.replace(/^0+/,'').length))-2):0;
        const width=Math.max(20,...words.map(s=>s.length-left+1));
        const axis=Array.from({length:width},(_,i)=>'<small>'+(left+i)+'</small>').join('');
        const view=words.map(s=>s.slice(left).padEnd(width,'0'));
        const wave=(s,output)=>Array.from(s,(b,i)=>{
          const on=b==='1'&&(!output||i<t);
          const future=i>=t;
          const probe=repeat&&i>=start;
          return `<i class="${on?'on ':''}${future?'future ':''}${i===t?'now ':''}${probe?'probe ':''}${probe&&(i-start)%period===0?'begin':''}" title="Шаг ${i}"></i>`;
        }).join('');
        co('Stage').innerHTML=runs.map((r,i)=>{
          const label=mode==='sync'?'Вход '+r.inputs.replace(/0+$/,''):'Бит '+i;
          const cells=Array.from(view[i],(c,j)=>{
            const diff=c!==view[1-i][j];
            return `<span class="trit${c}${diff?' diff':''}">${c}</span>`;
          }).join('');
          const nodes=r.nodes[t];
          const legend=nodes?.length===2?'Фазы '+nodes[0][1]+' и '+nodes[1][1]+' · Δ = '+((nodes[1][1]-nodes[0][1]+6)%6):'Идёт перестройка';
          const pulses=Array.from(r.output.slice(0,t),(b,j)=>b==='1'&&(!repeat||j>=start)?j:null).filter(j=>j!==null);
          return `<section><div class="coHead"><b>${label}</b><span>${legend}</span></div>
            <div class="coCells" style="--width:${width}">${axis}${cells}</div>
            <div class="coWave"><small>Вход</small><div>${wave(r.inputs,false)}</div></div>
            <div class="coWave out"><small>Выход</small><div>${wave(r.output,true)}</div></div>
            <div class="coResult">${repeat?'Ответы на чтение':'Шаги выхода'} <b>${pulses.join(', ')||'—'}</b></div></section>`;
        }).join('');
        co('Note').innerHTML=repeat?
          `<b>Ранний ответ означает 1, поздний — 0</b><p>Первый запрос приходит на шагах ${start+5}, ${start+6} и ${start+10}. Единица отвечает на шаге ${start+5}, ноль — на шаге ${start+11}. В каждом следующем чтении к этим номерам прибавляется 12.</p>
          <p>После каждого чтения обе M сдвигаются на две позиции, сохраняя разность фаз. Шкала клеток следует за парой. ${align?'До шага '+start+' идёт запись и подготовка. Их выходы не входят в ответы.':'Импульс на шаге 0 относится к записи.'}</p>`:
          memory?
          `<b>Как прочитать разницу</b><p>После записи обе пары стоят на позициях 3 и 7 и дали один ответ на шаге 0. Рамкой отмечены разные клетки. На шаге ${read} начинается чтение. Только единица даёт второй ответ на шаге ${answer}. К отметке ${end} бит стёрт, обе пары сдвинуты на 11 позиций от старта.</p>`:
          '<b>Что стоит сохранение группы</b><p>После 111 одна группа вышла из одной, но фазы сравнялись. Такая пара уже не может повторить передачу без потери групп. После 110001 из двух групп выходит одна, зато исходная разность фаз сохраняется.</p>';
      }
      for(const [text,step] of stops){
        const b=document.createElement('button');
        b.textContent=text;
        b.onclick=()=>{time.value=step;draw()};
        co('Stops').append(b);
      }
      time.oninput=draw;
      draw();
    }catch(e){
      if(token===version)co('Title').textContent=e.message;
    }
  }
  function open(tab){
    if(tab===5)return adderLab.open();
    if(tab===4)return registerLab.open();
    if(tab===3)return copyLab.open();
    if(tab===2){
      co('Case').onchange=co('Wait').oninput=co('Reads').oninput=co('Phase').oninput=loadPair;
      return loadPair();
    }
    if(tab===1){
      rb('Case').onchange=()=>{
        const preset=samples[rb('Case').value];
        if(preset)[rb('Phase').value,rb('Bits').value]=preset;
        loadBound();
      };
      rb('Bits').oninput=rb('Phase').onchange=custom;
      return loadBound();
    }
    [...el('Ports').children].forEach((b,i)=>b.onclick=()=>{port=i===3?null:i;update()});
    el('Count').oninput=configure;
    el('Hit').onchange=update;
    configure();
  }
  return {open};
})();
