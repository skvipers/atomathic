'use strict';
// A single registry for the menu, URL fragments and the lab controllers.
// Each controller uses the order of its own rows as its internal mode number.
const experimentMenu = (() => {
  const groups = [
    ['chemistry','Столкновения',[
      ['','Три состояния','частицы тройки 31128803'],
      ['binary','Два состояния','двоичные частицы'],
      ['stream','Поток','катализатор'],
      ['link','Логика','И НЕ инвертор nand not twice'],
      ['junction','Узел графа','поворот'],
      ['network','Сеть M','сеть м молекулы']
    ]],
    ['chemistry','Каскад',[
      ['cascade','Цепочка поворотов'],['bound','Предел передачи'],
      ['collective','Пара M','пара м'],['copy','Копирование','бит'],
      ['registers','Два бита','регистры память'],['adder','Сумматор','сложение']
    ]],
    ['chemistry','Сборка',[
      ['formation','Сборка M','молекулы'],['emission','Передача'],
      ['rhythm','Ритм'],['subtraction','Вычитание'],['counter','Счётчик'],
      ['phases','Фазовая память'],['division','Деление и длина'],['frequency','Частоты']
    ]],
    ['chemistry','Сигналы',[
      ['price','Цена чтения','возврат'],['receiver','Приёмник','шум ошибки'],
      ['silence','Тишина','остановка пауза'],['interval','Два числа','интервалы']
    ]],
    ['chemistry','Вычисления',[
      ['pulse','Сумма на ленте','сумматор сложение вычитание'],
      ['program','Шесть фаз','программа команды'],
      ['clean','Программа из пробелов','формула тройки таблица пять битов'],
      ['rings','Кольца и память','кольцо отражение ширина симметрия']
    ]],
    ['geometry','Пространство',[
      ['','Рисунок','пирамида грань сдвиг 48486524 00440000 61787116'],
      ['links','Дальние связи','размерность'],['origin','Без координат']
    ]],
    ['geometry','Время и наблюдатели',[
      ['causal','Без часов'],['clock','Местные часы'],['pair','Два наблюдателя'],
      ['common','Один граф'],['motion','Движение'],['race','Выбор ритма'],
      ['listen','Одна точка','канал C канал С'],['chaos','Столкновения','хаос']
    ]],
    ['geometry','Измерения',[
      ['memory','Память'],['change','Смена закона'],['causes','Причины'],
      ['active','Эксперимент','вмешательство']
    ]],
    ['geometry/logic','Логика',[
      ['','Сложение','сумма'],['chain','Цепочка'],['sync','Копирование'],
      ['assembly','Самосборка'],['readout','Считывание'],['wake','Запуск'],
      ['replay','Повтор'],['rewrite','Запись'],['branch','Переход'],
      ['fused','Программа'],['tape','Лента'],['ripple','Две суммы'],
      ['fibonacci','Фибоначчи'],['error','Ошибка']
    ]],
    ['geometry/logic','Логика · знания',[
      ['witness','Свидетели'],['researcher','Исследователь'],
      ['inheritance','Наследование'],['lineage','Цепочка знаний'],['learning','Обучение']
    ]],
    ['geometry/logic/tape','Лента · диагностика',[
      ['damage','Ошибка наблюдателя','геометрия ущерба'],
      ['batches','Поиск ошибки по раундам','обратная связь пакеты'],
      ['noisy','Ненадёжные ответы','ложь ошибка проверки'],
      ['pairs','Два сбоя с одним следом','две ошибки пакеты инверсии R789'],
      ['access','Потерянные эталоны','пропали регистры пары надёжность архива сверки R804 R805'],
      ['threshold','Распознать порог ущерба','максимум катастрофа'],
      ['frontier','Цена на большой глубине','7/12 Такаги цена сверок'],
      ['mean','Средняя цена диагностики','порог распределение медиана случайный сбой работа R824 R825 R826 R827 R832'],
      ['residues','След умножения','остатки произведение последние младшие биты чётность R846 R847 R848 R849 R850']
    ]],
    ['geometry/logic/tape','Лента · глубина и память',[
      ['memory','Как измерить глубину','порядок память перемешивание пропуск вставка инверсия часы R811'],
      ['blocks','32 блока и семь бит','порядок память перемешивание последний бит глубина 40 R814'],
      ['trap','Зачем нужен пятый бит','память четыре бита счётчик совпадение два блока глубина R818 R822']
    ]]
  ];
  const names={chemistry:'Химия',geometry:'Геометрия'};
  const normalize=s=>s.toLowerCase().replaceAll('ё','е').trim();
  const items=[];
  for(const [base,group,rows] of groups){
    const section=base.split('/')[0];
    for(const [key,title,aliases=''] of rows){
      const path=key?base+'/'+key:base;
      const terms=normalize([names[section],group,title,path,aliases].join(' '));
      items.push({section,group,base,key,title,path,terms});
    }
  }
  const keys=base=>items.filter(i=>i.base===base).map(i=>i.key);
  let current,host,trigger,panel,input,list,status,choices,index;
  function close(focus=false){
    if(!panel||panel.hidden)return;
    panel.hidden=true;
    trigger.setAttribute('aria-expanded','false');
    input.setAttribute('aria-expanded','false');
    if(focus)trigger.focus({preventScroll:true});
  }
  function highlight(i){
    const nodes=list.querySelectorAll('[role=option]');
    if(!nodes.length)return;
    nodes[index]?.classList.remove('highlight');
    index=(i+nodes.length)%nodes.length;
    const node=nodes[index];
    node.classList.add('highlight');
    input.setAttribute('aria-activedescendant',node.id);
    node.scrollIntoView({block:'nearest'});
  }
  function select(i){
    if(!choices[i])return;
    close(true);
    location.hash=choices[i].path;
  }
  function filter(){
    const query=normalize(input.value);
    const words=query.split(/\s+/);
    choices=items.filter(item=>query?words.every(w=>item.terms.includes(w)):item.section===current.section);
    list.replaceChildren();
    list.scrollTop=0;
    input.removeAttribute('aria-activedescendant');
    let heading;
    choices.forEach((item,i)=>{
      const group=(query?names[item.section]+'  /  ':'')+item.group;
      if(group!==heading){
        heading=group;
        const label=document.createElement('div');
        label.className='expGroup';
        label.setAttribute('role','presentation');
        label.textContent=group;
        list.append(label);
      }
      const node=document.createElement('div');
      node.id='expOption'+i;
      node.setAttribute('role','option');
      node.setAttribute('aria-label',group+' · '+item.title);
      node.setAttribute('aria-selected',item===current);
      node.textContent=item.title;
      node.onclick=()=>select(i);
      list.append(node);
    });
    status.textContent=choices.length?'Найдено '+choices.length+' из '+items.length:'Нет совпадений. Попробуйте другое название.';
    index=-1;
    highlight(query?0:Math.max(0,choices.indexOf(current)));
  }
  function open(){
    panel.hidden=false;
    const space=window.innerHeight-trigger.getBoundingClientRect().bottom;
    if(space<290)trigger.scrollIntoView({block:'start'});
    panel.style.setProperty('--room',Math.floor(window.innerHeight-trigger.getBoundingClientRect().bottom-20)+'px');
    trigger.setAttribute('aria-expanded','true');
    input.setAttribute('aria-expanded','true');
    input.value='';
    input.focus({preventScroll:true});
    filter();
  }
  function mount(){
    host=document.createElement('div');
    host.className='expMenu';
    host.innerHTML=`
      <button class="expToggle" type="button" aria-expanded="false" aria-controls="expPanel" title="Выбрать опыт (/)">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="6.5"/><path d="m15 15 6 6"/></svg>
        <span><small></small><strong></strong></span>${icon('down')}
      </button>
      <div id="expPanel" hidden>
        <input type="search" role="combobox" aria-label="Поиск по всем опытам" placeholder="Поиск по всем опытам…" autocomplete="off" aria-controls="expList" aria-expanded="false" aria-autocomplete="list">
        <div id="expList" role="listbox" aria-label="Опыты"></div>
        <div class="expFooter"><span role="status"></span><span aria-hidden="true">↑ ↓ &nbsp; Enter &nbsp; Esc</span></div>
      </div>`;
    trigger=host.querySelector('button');
    panel=host.querySelector('#expPanel');
    input=host.querySelector('input');
    list=host.querySelector('#expList');
    status=host.querySelector('[role=status]');
    trigger.onclick=()=>panel.hidden?open():close(true);
    trigger.onkeydown=e=>{
      if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();open()}
    };
    input.oninput=filter;
    input.onkeydown=e=>{
      if(e.isComposing)return;
      if(e.key==='Tab'){close();return}
      if(e.key==='ArrowDown')highlight(index+1);
      else if(e.key==='ArrowUp')highlight(index-1);
      else if(e.key==='Enter')select(index);
      else if(e.key==='Escape')close(true);
      else return;
      e.preventDefault();
    };
    document.addEventListener('keydown',e=>{
      if(e.key!=='/'||!current||e.ctrlKey||e.altKey||e.metaKey||e.target.matches('input,textarea,select,[contenteditable]')||document.querySelector('dialog[open]'))return;
      e.preventDefault();
      open();
    });
    document.addEventListener('pointerdown',e=>{if(!host.contains(e.target))close()});
    document.addEventListener('focusin',e=>{if(!host.contains(e.target))close()});
  }
  function show(section,path){
    close();
    current=null;
    if(!names[section])return;
    if(!host)mount();
    if(['chemistry/not','chemistry/nand','chemistry/twice'].includes(path))path='chemistry/link';
    current=items.find(i=>i.path===path)||
      (path.startsWith('geometry/logic/tape/')&&items.find(i=>i.path==='geometry/logic/tape'))||
      items.find(i=>i.section===section);
    trigger.querySelector('small').textContent=current.group;
    trigger.querySelector('strong').textContent=current.title;
    document.querySelector('#'+section+' > .intro').append(host);
  }
  return {keys,show};
})();
