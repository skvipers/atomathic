'use strict';
const adderLab=(()=>{
  let version=0, selected=0, program='+*+**+';
  const examples={same:['+**++','*+++*'],zero:['++','+*'],short:['+**++','+*+*']};
  let compared=examples.same.slice();
  const el=id=>document.getElementById('ad'+id);
  const fmt=v=>BigInt(v).toLocaleString('ru-RU');
  function configure(){
    const order=el('Mode').value==='order', triple=el('Mode').value==='triple';
    const mixed=el('Mode').value==='mixed';
    const compare=el('Mode').value==='compare';
    const pair=triple||el('Mode').value==='pair', serial=compare||mixed||order||pair||el('Mode').value==='serial';
    el('Compare').hidden=!compare;
    el('Builder').hidden=!mixed;
    el('Order').hidden=!order;
    el('Chain').textContent=compare?'Вернуть исходную пару':mixed?'Вернуть пример с 13':order?'Вернуть пример 3 + 2':'Перенос через все разряды';
    el('ThirdLabel').hidden=!triple;
    el('PlusLabel').hidden=!pair;
    el('Width').max=serial?32:5;
    const n=+el('Width').value;
    selected=Math.min(selected,n-1);
    for(const id of ['A','B'])el(id).max=2**n-1;
    const cut=el('Cut'),old=cut.value;
    cut.replaceChildren(new Option('Все переносы включены',''));
    for(let i=0;i<n-1;i++)cut.add(new Option('Убрать M'+i+' → M'+(i+1),i));
    if(old!==''&&+old<n-1)cut.value=old;
    el('CutLabel').hidden=serial||n===1;
    if(serial)cut.value='';
    el('Hint').textContent=compare?
      'S — сумма на входе обеих цепочек. Проверьте 0 и 1. Нажмите на любую операцию, чтобы заменить +1 на ×2 или обратно.':mixed?
      '«Собрать» обнуляет вход и выбирает кратчайшую цепочку. Нажмите на операцию в схеме, чтобы сменить её фазу. Можно добавить до 16 приёмников.':order?
      'Нажмите ⇄, чтобы поменять M₂ и M₃ местами. Входные импульсы и расстояния между молекулами останутся прежними.':triple?
      'Меняйте начальные фазы M₂ и M₃ галочками. Весь поток на входе задаётся заранее. Выберите разряд, чтобы проследить его через три молекулы.':pair?
      'Снимите галочку у второй M. Изменится только её начальная фаза. Вход и все импульсы между молекулами останутся прежними.':serial?
      'Одна M принимает разряды по очереди, начиная с младшего. Импульс на выходе означает единицу, тишина — ноль. Нажмите на бит, чтобы изменить вход.':
      'Одна M на разряд. В контрольном опыте можно убрать только один импульс переноса. При переходе к каскаду ширина ограничена пятью битами.';
    load();
  }
  async function load(target=null){
    if(typeof target!=='number')target=null;
    const token=++version, width=+el('Width').value, a=+el('A').value, b=+el('B').value;
    const mode=el('Mode').value, triple=mode==='triple', pair=triple||mode==='pair', serial=pair||mode==='serial';
    const order=mode==='order';
    const plus=order?el('Left').value==='1':el('Plus').checked, third=order?el('Right').value==='1':el('Third').checked;
    const cin=+el('Cin').checked, cut=el('Cut').value===''?null:+el('Cut').value;
    el('Bits').textContent=width;
    el('First').textContent=a;
    el('Second').textContent=b;
    try{
      const params=mode==='compare'?{program:compared[0],other:compared[1]}:{program,target};
      const data=await request('adder',{a,b,cin,width,cut,mode,plus,third,...params});
      if(token!==version)return;
      if(mode==='compare'){
        renderComparison(data);
        return;
      }
      const {rows,binary,value,count,duration}=data;
      const broken=cut!==null&&rows[cut].carry===1;
      const equation=a+' + '+b+(cin?' + 1':'');
      if(mode==='mixed'){
        program=data.program;
        renderMixed(data,equation);
        return;
      }
      if(order){
        renderOrder(data,equation,plus,third);
        return;
      }
      el('Title').textContent=triple?`${equation} = ${data.values[0]} → +${+plus} = ${data.values[1]} → +${+third} = ${value}`:
        pair?`M₁ · ${equation} = ${data.intermediate}   →   M₂ · ${data.intermediate} + ${+plus} = ${value}`:
        broken?'После разрыва на ленте осталось '+value:equation+' = '+value;
      el('Cost').innerHTML=triple?`<b>Путь импульсов</b>
        <div>Вход M₁<b>${fmt(count)}</b></div>
        <div>M₁ → M₂<b>${fmt(data.links[0])}</b></div>
        <div>M₂ → M₃<b>${fmt(data.links[1])}</b></div>
        <div class="adActive">Выход M₃<b>${fmt(data.links[2])}</b></div>
        <p>В каждом разряде M₁ выдаёт 107 служебных импульсов, M₂ — 7. Шагов по диагонали — ${fmt(duration)}.</p>`:pair?`<b>Путь импульсов</b>
        <div>Вход первой M<b>${fmt(count)}</b></div>
        <div>Между молекулами<b>${fmt(data.linkCount)}</b></div>
        <div>Из них служебных<b>${7*rows.length}</b></div>
        <div class="adActive">Выход второй M<b>${rows.filter(r=>r.bit).length}</b></div>
        <p>Начальные формы M₁ и M₂ — ${cin?'202':'2'} и ${plus?'2121':'2'}. Шагов по диагонали — ${fmt(duration)}.</p>`:'<b>Входные импульсы</b>'+
        ['По символу','Блоками','Одна M'].map((name,i)=>
          `<div class="${['classic','packed','serial'][i]===mode?'adActive':''}">${name}<b>${fmt(data.costs[i])}</b></div>`).join('')+
        `<p>Импульсов на входе — ${fmt(count)}. Шагов по диагонали — ${fmt(duration)}. ${serial?'Начальный перенос задан фазой M.':'Начальный перенос задаётся импульсом.'}</p>`;
      const reversed=rows.slice(0,width).reverse();
      const digits=(id,key)=>reversed.map(r=>
        `<button data-id="${id}" data-bit="${r.index}" aria-label="${id}, разряд ${r.index}" aria-pressed="${!!r[key]}">${r[key]}</button>`).join('');
      const cells=bits=>Array.from(bits,(v,i)=>`<b class="${i===0?'top ':''}${v==='1'?'on':''}">${v}</b>`).join('');
      const arrow=r=>cut===r.index?'<span class="broken">×</span>':`<span class="${r.carry?'lit':''}">${r.carry?'↖ 1':'·'}</span>`;
      const oldScroll=el('Digits').querySelector('.adScroll')?.scrollLeft;
      const pad='<span></span>'.repeat(binary.length-width);
      el('Digits').innerHTML=`<div class="adScroll"><div class="adBoard" style="--places:${binary.length}">
        <strong>A</strong>${pad}${digits('A','a')}
        <strong>+ B</strong>${pad}${digits('B','b')}
        ${pair?`<strong>M₁</strong>${cells(rows.map(r=>r.middle).reverse())}`:
          `<small>Перенос</small>${reversed.map(arrow).join('')}<span class="${cin?'lit':''}">${cin?'Вх. 1':'Вх. 0'}</span>`}
        ${triple?`<strong>M₂</strong>${cells(rows.map(r=>r.second).reverse())}`:''}
        <strong>${triple?'M₃':pair?'M₂':'Итог'}</strong>${cells(binary)}
        </div></div><div class="adCaption">${pair?'Младший бит справа. Нажмите на бит A или B, чтобы изменить число.':cut===null?'Младший разряд справа. Оранжевый бит слева — последний перенос.':
          broken?'Убран импульс на шаге '+fmt(rows[cut].moment)+'. Для сравнения верните все переносы.':'В выбранном окне не было импульса. Разрыв не изменил результат.'}</div>`;
      const board=el('Digits').querySelector('.adScroll');
      board.scrollLeft=oldScroll??board.scrollWidth;
      for(const button of el('Digits').querySelectorAll('button')){
        button.onclick=()=>{
          const slider=el(button.dataset.id);
          slider.value=(+slider.value^(1<<+button.dataset.bit))>>>0;
          load();
        };
      }
      if(serial){
        const trace=document.createElement('div');
        trace.className='adTrace';
        trace.innerHTML=`<small>${triple?'M₁ → M₂ → M₃':pair?'Бит M₁ → бит M₂':'Выход M'} · от младшего бита к старшему · внизу шаг выхода</small><div>`+
          rows.map(r=>`<button class="${r.bit?'pulse':''}" aria-label="Шаг ${r.moment}, бит ${r.bit}">${pair?r.middle+' → ':''}${triple?r.second+' → ':''}${r.bit}<small>${r.moment}</small></button>`).join('')+'</div>';
        el('Digits').append(trace);
        [...trace.querySelectorAll('button')].forEach((b,i)=>b.onclick=()=>{selected=i;detail()});
      }
      el('Table').innerHTML=triple?'<div class="adLine"><span>Разряд</span><span>M₁</span><span>M₂</span><span>M₃</span><span>Шаг M₃</span></div>':
        pair?'<div class="adLine"><span>Разряд</span><span>M₁ + перенос</span><span>M₂</span><span>Перенос ↑</span><span>Шаг M₂</span></div>':
        `<div class="adLine"><span>${serial?'Разряд':'Узел'}</span><span>A + B + вх.</span><span>Бит</span><span>Перенос</span><span>${serial?'Окно бита':'Шаг'}</span></div>`;
      const buttons=rows.map(r=>{
        const button=document.createElement('button');
        button.className='adLine';
        button.innerHTML=triple?`<b>${r.index}</b><span>${r.middle}</span><span>${r.second}</span><b>${r.bit}</b><span>${fmt(r.moment)}</span>`:
          pair?`<b>${r.index}</b><span>${r.middle} + ${r.extra}</span><b>${r.bit}</b><span>${r.nextExtra}</span><span>${fmt(r.moment)}</span>`:
          `<b>${serial?r.index===width?'Сброс':r.index:'M'+r.index}</b><span>${serial&&r.index===width?'Вых. '+r.incoming:r.a+' + '+r.b+' + '+r.incoming}</span><b>${r.bit}</b>
          <span>${cut===r.index&&r.carry?'1 → ×':r.carry}</span><span>${serial||r.carry?fmt(r.moment):'—'}</span>`;
        button.onclick=()=>{selected=r.index;detail()};
        el('Table').append(button);
        return button;
      });
      function detail(){
        const r=rows[selected];
        buttons.forEach((b,i)=>b.setAttribute('aria-pressed',selected===i));
        const table=el('Table'), active=buttons[selected].getBoundingClientRect();
        const bounds=table.getBoundingClientRect();
        if(active.top<bounds.top+32)table.scrollTop+=active.top-bounds.top-32;
        if(active.bottom>bounds.bottom)table.scrollTop+=active.bottom-bounds.bottom;
        if(serial){
          const phase=c=>c?'202':'2';
          const trace=el('Digits').querySelector('.adTrace>div');
          [...trace.children].forEach((b,i)=>b.setAttribute('aria-pressed',i===selected));
          const bit=trace.children[selected].getBoundingClientRect(), box=trace.getBoundingClientRect();
          if(bit.left<box.left)trace.scrollLeft+=bit.left-box.left-2;
          if(bit.right>box.right)trace.scrollLeft+=bit.right-box.right+2;
          if(triple){
            el('Detail').innerHTML=`<b>Разряд ${selected} · фазы и переносы</b>`+r.stages.map((s,i)=>
              `<p><b>${['M₁','M₂','M₃'][i]}</b> <code>${s.start} → ${s.end}</code> · перенос ${s.incoming} → ${s.carry} · шаг ${fmt(s.moment)} · ${s.bit?'импульс данных':'тишина'}</p>`).join('');
            return;
          }
          if(pair){
            const receiver=c=>c?'2121':'2';
            el('Detail').innerHTML=`<b>Разряд ${selected} · M₁ <code>${phase(r.incoming)} → ${phase(r.carry)}</code> · M₂ <code>${receiver(r.extra)} → ${receiver(r.nextExtra)}</code></b>
              <p>${selected===width+1?'Дополнительный ноль для последнего переноса M₂.':selected===width?'M₁ выдаёт свой последний перенос.':`M₁ складывает ${r.a} + ${r.b} + ${r.incoming}.`} На шаге ${fmt(r.dataTime)} ${r.middle?'есть импульс данных':'импульса данных нет'}. На шаге ${fmt(r.moment)} M₂ ${r.bit?'выдаёт единицу':'молчит'}.</p>
              <p>Семь служебных импульсов от M₁ приходят на шагах ${r.support.map(fmt).join(', ')}. Их расписание одинаково для всех входов.</p>`;
            return;
          }
          el('Detail').innerHTML=`<b>${selected===width?'Последний перенос':'Разряд '+selected} · фаза M <code>${phase(r.incoming)} → ${phase(r.carry)}</code></b>
            <p>На шаге ${fmt(r.moment)} ${r.bit?'вышел импульс':'импульса нет'}. ${selected===width?'Молекула вернулась в фазу 2.':'Фаза 202 хранит перенос 1, фаза 2 — перенос 0.'} Общий сдвиг M равен ${r.shift}.</p>
            <p>Код входа <code>${r.word}</code>. Каждая цифра задаёт шаг импульса внутри окна из 12 шагов.</p>`;
          return;
        }
        const count=r.count-r.carry;
        const carry=r.carry?'Импульс переноса вышел на шаге '+fmt(r.moment)+'.':'На шаге '+fmt(r.moment)+' переноса нет.';
        el('Detail').innerHTML=`<b>M${selected} · где записан бит</b>
          <p>Сдвиг на ${fmt(r.zero-1)} означает 1, на ${fmt(r.zero)} — 0. Измеренный сдвиг <b>${fmt(r.shift)}</b>.
          ${carry} ${count?'Остальных импульсов для старших разрядов — '+fmt(count)+'.':''}</p>
          <details><summary>Когда пришли 12 импульсов разряда</summary>
          <p>A · ${r.command.slice(0,3).join(', ')}<br>B · ${r.command.slice(3,8).join(', ')}<br>Общая серия · ${r.command.slice(8).join(', ')}</p></details>`;
      }
      detail();
    }catch(error){
      if(token!==version)return;
      el('Title').textContent=error.message;
      for(const id of ['Digits','Cost','Table','Detail'])el(id).replaceChildren();
    }
  }
  function renderComparison({left,right,equal}){
    const sides=[left,right], result=x=>x.values.at(-1), op=x=>x==='+'?'+1':'×2';
    const formula=x=>(x.scale===1?'':fmt(x.scale))+'S'+(x.bias?' + '+fmt(x.bias):'');
    const sameLength=left.program.length===right.program.length;
    el('Title').textContent='S = '+fmt(left.values[0])+' · '+(equal?'Одинаковый ответ на всех входах':
      result(left)===result(right)?'Совпадение на этом входе':'Ответы различаются');
    const digits=el('Digits');
    digits.innerHTML=sides.map((x,i)=>`<section class="adComparison">
      <div><small>Цепочка ${i+1} · ${formula(x)}</small><b>${fmt(result(x))}</b></div>
      <div class="adProgram">${[...x.program].map((c,k)=>
        `<button data-side="${i}" data-index="${k}" class="${c==='+'?'inc':'twice'}" aria-label="Цепочка ${i+1}, шаг ${k+1}, ${op(c)}"><small>${op(c)}</small><b>${fmt(x.values[k+1])}</b></button>`).join('')}</div>
    </section>`).join('');
    function replace(i,word){
      compared[i]=word;
      el('Example').value='manual';
      load();
    }
    digits.querySelectorAll('button').forEach(button=>button.onclick=()=>{
      const i=+button.dataset.side,k=+button.dataset.index,w=compared[i];
      replace(i,w.slice(0,k)+(w[k]==='+'?'*':'+')+w.slice(k+1));
    });
    el('Cost').innerHTML='<b>Входные импульсы</b>'+sides.map((x,i)=>
      `<div>Цепочка ${i+1}<b>${fmt(x.count)}</b></div>`).join('')+
      `<p>${sameLength?'Входной поток и расписание одинаковы.':'Длины различаются. Для каждой цепочки подготовлен свой поток.'}</p>`;
    const table=el('Table');
    table.innerHTML='<b>Что видно на выходе</b>'+sides.map((x,i)=>
      `<div class="adSignature"><span>Цепочка ${i+1}</span><div aria-label="Метки ${x.marks}">${[...x.marks].map(m=>`<b class="${m==='1'?'adMark':''}">${m==='1'?'●':'–'}</b>`).join('')}</div>
      <span>Первый импульс · ${fmt(x.first)}</span></div>`).join('')+
      '<p>Подготовительные окна идут от последней M к первой. Точка означает удвоение, прочерк — прибавление единицы.</p>';
    const detail=el('Detail');
    detail.innerHTML=`<b>${equal?'Обе формулы совпадают.':'Формулы различаются.'} ${left.program===right.program?'Метки одинаковы.':'Метки различаются.'}</b>
      <p>Кратчайшие цепочки с сохранением формулы для всех S</p>`+
      sides.map((x,i)=>`<div class="adShort"><code>${i+1} · ${[...x.shortest].map(op).join(' → ')}</code>
      <button data-side="${i}" ${x.shortest===x.program?'disabled':''}>${x.shortest===x.program?'Минимум':'Сократить'}</button></div>`).join('');
    detail.querySelectorAll('button').forEach(b=>b.onclick=()=>replace(+b.dataset.side,sides[+b.dataset.side].shortest));
  }
  function renderMixed(data,equation){
    const {values,words,rows,count,duration,distinct}=data;
    const depth=program.length, op=s=>s==='+'?'+1':'×2';
    const name=i=>'M'+String(i+1).replace(/\d/g,d=>'₀₁₂₃₄₅₆₇₈₉'[d]);
    el('Append').disabled=el('Double').disabled=depth>=16;
    el('Undo').disabled=!depth;
    el('Title').textContent='Вход '+equation+' · операций '+depth+' · результат '+fmt(values[depth]);
    el('Cost').innerHTML=`<b>Приёмников · ${depth}</b>
      <div>Расстановок<b>${fmt(2**depth)}</b></div>
      <div>Разных функций<b>${fmt(data.functions)}</b></div>
      <div class="adActive">Разных итогов из нуля<b>${fmt(distinct)}</b></div>
      ${program!==data.shortest?'<button id="adOptimize" class="subtle full">Сравнить с кратчайшей</button>':''}
      <details><summary>Цена на ленте</summary>
      <div>Входных импульсов<b>${fmt(count)}</b></div><div>Шагов по диагонали<b>${fmt(duration)}</b></div>
      <p>Одинаковые фрагменты с одной начальной формой рассчитаны один раз.</p></details>`;
    if(el('Optimize'))el('Optimize').onclick=()=>{
      compared=[data.program,data.shortest];
      el('Example').value='manual';
      el('Mode').value='compare';
      configure();
    };
    const digits=el('Digits');
    digits.innerHTML='<div class="adProgram">'+values.map((v,i)=>{
      const content=`<small>${name(i)} · ${i?op(program[i-1]):'Сумма'}</small><b>${fmt(v)}</b><code>${rows[0].start[i]}</code>`;
      return i?`<button class="${program[i-1]==='+'?'inc':'twice'}" aria-label="${name(i)}, ${op(program[i-1])}, сменить операцию">${content}</button>`:`<div>${content}</div>`;
    }).join('')+'</div><div class="adCaption">Сверху операция, в центре результат, внизу начальная форма M.</div>'+
      '<div class="adTrace"><small>Выход '+name(depth)+' · от младшего бита к старшему · внизу номер окна</small><div>'+
      rows.map(r=>`<button class="${r.digits[depth]===1?'pulse':''}" aria-label="Окно ${r.index}">${r.digits[depth]??'–'}<small>${r.index}</small></button>`).join('')+'</div></div>';
    digits.querySelectorAll('.adProgram button').forEach((b,i)=>b.onclick=()=>{
      program=program.slice(0,i)+(program[i]==='+'?'*':'+')+program.slice(i+1);
      load();
    });
    const table=el('Table');
    table.innerHTML='<div class="adLine adMixedLine"><span>Окно</span><span>Назначение</span><span>Выход</span></div>'+
      rows.map(r=>`<button class="adLine adMixedLine"><b>${r.index}</b><span>${r.gate?'Подготовка '+name(r.gate):r.index===rows.length-1?'Завершение':'Бит суммы '+(r.index-depth)}</span><b>${r.digits[depth]??'–'}</b></button>`).join('');
    const trace=digits.querySelector('.adTrace>div');
    const lines=[...table.querySelectorAll('button')], buttons=[...trace.children];
    function select(i){
      selected=i;
      const r=rows[i];
      highlight(table,trace,lines,buttons,i);
      const reading=r.events.length?'Метка на шаге '+fmt(r.events[0])+(r.events.length===2?', импульс данных на шаге '+fmt(r.events[1])+'.':'. Бит равен нулю.'):'Метки нет. Это окно не занимает разряд.';
      el('Detail').innerHTML=`<b>Окно ${i} · ${reading}</b><p>Биты по цепочке · ${r.digits.map(x=>x??'–').join(' → ')}</p>
        <p>Двоичный итог · <code>${words[depth]}</code></p>`;
    }
    lines.forEach((b,i)=>b.onclick=buttons[i].onclick=()=>select(i));
    select(Math.min(selected,rows.length-1));
  }
  function highlight(table,trace,lines,buttons,i){
    lines.forEach((b,j)=>{
      b.setAttribute('aria-pressed',j===i);
      buttons[j].setAttribute('aria-pressed',j===i);
    });
    const box=table.getBoundingClientRect(), line=lines[i].getBoundingClientRect();
    if(line.top<box.top+32)table.scrollTop+=line.top-box.top-32;
    if(line.bottom>box.bottom)table.scrollTop+=line.bottom-box.bottom;
    trace.scrollLeft=buttons[i].getBoundingClientRect().left-trace.getBoundingClientRect().left+trace.scrollLeft-trace.clientWidth/2+26;
  }
  function renderOrder(data,equation,plus,third){
    const {values,words,rows,count,duration}=data;
    const names=['M₁','M₂','M₃'], op=flag=>flag?'+1':'×2';
    const labels=['Сумма',op(plus),op(third)];
    el('Title').textContent=equation+' = '+values[0]+' → '+labels[1]+' → '+values[1]+' → '+labels[2]+' → '+values[2];
    el('Cost').innerHTML='<b>Начальные формы</b>'+
      names.map((name,i)=>`<div>${name} · ${labels[i]}<b>${rows[0].start[i]}</b></div>`).join('')+
      `<div class="adActive">Входных импульсов<b>${fmt(count)}</b></div><div>Шагов по диагонали<b>${fmt(duration)}</b></div>`;
    el('Digits').innerHTML='<div class="adFlow">'+values.map((v,i)=>
      `<div><small>${names[i]} · ${labels[i]}</small><b>${fmt(v)}</b><code>${words[i]}</code></div>`).join('')+
      '</div><div class="adTrace"><small>Выход M₃ · от младшего бита к старшему · внизу номер окна</small><div>'+
      rows.map(r=>`<button class="${r.digits[2]===1?'pulse':''}" aria-label="Окно ${r.index}">${r.digits[2]??'–'}<small>${r.index}</small></button>`).join('')+
      '</div></div><div class="adCaption">Метка без бита данных даёт 0. Прочерк означает, что окно пропущено.</div>';
    const table=el('Table');
    table.innerHTML='<div class="adLine"><span>Окно</span><span>M₁</span><span>M₂</span><span>M₃</span><span>Метка M₃</span></div>'+
      rows.map(r=>`<button class="adLine"><b>${r.index}</b>${r.digits.map(x=>'<span>'+(x??'–')+'</span>').join('')}<span>${r.events.length?fmt(r.marker):'–'}</span></button>`).join('');
    const trace=el('Digits').querySelector('.adTrace>div');
    const lines=[...table.querySelectorAll('button')], buttons=[...trace.children];
    function select(i){
      selected=i;
      const r=rows[i];
      highlight(table,trace,lines,buttons,i);
      const description=i===0?'M₃ может вставить младший ноль.':i===1?'M₂ может передать младший ноль на M₃.':
        i===rows.length-1?'Завершающий ноль освобождает перенос.':i===rows.length-2?'M₁ выдаёт последний перенос.':'M₁ передаёт разряд '+(i-2)+'.';
      const reading=r.events.length?`Метка на шаге ${fmt(r.marker)}. На шаге ${fmt(r.moment)} ${r.digits[2]?'есть импульс данных':'тишина'}.`:'Метки нет, окно не занимает разряд.';
      el('Detail').innerHTML=`<b>Окно ${i} · ${description}</b><p>${reading}</p><p>${names.map((name,j)=>name+' <code>'+r.start[j]+' → '+r.end[j]+'</code>').join(' · ')}</p>`;
    }
    lines.forEach((b,i)=>b.onclick=buttons[i].onclick=()=>select(i));
    select(selected);
  }
  function open(){
    function probe(bit){
      el('A').value=bit;
      el('B').value=0;
      el('Cin').checked=false;
      load();
    }
    el('Probe0').onclick=()=>probe(0);
    el('Probe1').onclick=()=>probe(1);
    el('Example').onchange=()=>{
      compared=examples[el('Example').value].slice();
      probe(0);
    };
    el('Build').onclick=()=>{
      if(!el('Target').reportValidity())return;
      el('Width').value=1;
      el('A').max=el('B').max=1;
      el('A').value=el('B').value=0;
      el('Cin').checked=false;
      selected=0;
      load(+el('Target').value);
    };
    el('Target').onkeydown=e=>{if(e.key==='Enter')el('Build').click()};
    el('Append').onclick=()=>{if(program.length<16){program+='+';load()}};
    el('Double').onclick=()=>{if(program.length<16){program+='*';load()}};
    el('Undo').onclick=()=>{program=program.slice(0,-1);load()};
    el('Mode').onchange=el('Width').oninput=configure;
    el('A').oninput=el('B').oninput=el('Cin').onchange=el('Plus').onchange=el('Third').onchange=el('Cut').onchange=load;
    el('Left').onchange=el('Right').onchange=load;
    el('Swap').onclick=()=>{
      const left=el('Left'), right=el('Right');
      [left.value,right.value]=[right.value,left.value];
      load();
    };
    el('Chain').onclick=()=>{
      if(el('Mode').value==='compare'){
        el('Width').value=1;
        el('A').max=el('B').max=1;
        el('Example').value='same';
        el('Example').onchange();
        return;
      }
      if(el('Mode').value==='mixed'){
        el('Target').value=13;
        el('Build').click();
        return;
      }
      if(el('Mode').value==='order'){
        el('Width').value=3;
        el('A').max=el('B').max=7;
        el('A').value=3;
        el('B').value=2;
        el('Cin').checked=false;
        el('Left').value='1';
        el('Right').value='0';
        selected=0;
        configure();
        return;
      }
      el('A').value=el('A').max;
      const triple=el('Mode').value==='triple', pair=triple||el('Mode').value==='pair';
      el('B').value=pair?el('B').max:1;
      el('Cin').checked=pair;
      if(pair)el('Plus').checked=true;
      if(triple)el('Third').checked=true;
      el('Cut').value='';
      load();
    };
    configure();
  }
  return {open};
})();
