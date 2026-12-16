'use strict';
const assemblyLab=(()=>{
  let orbit;
  const colors=['#57e5c7','#ffbb77','#c5acff'];
  const write=(id,value)=>$(id).textContent=value;
  const num=n=>n.toLocaleString('ru-RU');
  function forward(ports,q,solo=false){
    const [[u,v],...rest]=q,row=ports[v];
    const hit=!solo&&rest.some(e=>e[1]===v);
    return [...rest,[v,row[(row.indexOf(u)+(hit?-1:1)+row.length)%row.length]]];
  }
  function setup(data,refresh){
    const {ports,natural}=data;
    if(!orbit){
      orbit=[natural.seed];
      for(let i=1;i<natural.period;i++)orbit.push(forward(ports,orbit[i-1]));
    }
    const mode=$('asmMode').selectedIndex, picker=$('asmCase'),solo=$('asmSolo').checked;
    const cases=[
      natural.words.filter(r=>r.t!==null&&!r.bits[0]).sort((a,b)=>a.t-b.t),
      natural.words,natural.events,data.cases
    ][mode];
    if(picker.dataset.mode!==String(mode)){
      picker.dataset.mode=mode;
      picker.replaceChildren(...cases.map((r,i)=>{
        const bits=r.bits.join('');
        const label=mode===0?'Ход '+num(r.t)+' · '+bits.slice(1):
          mode===1?bits+(r.t===null?' · другая орбита':' · ход '+num(r.t)):
          mode===2?'Ход '+num(r.t)+' · '+bits+(r.match?' · условие есть':r.correct?' · совпало':' · ошибка'):bits;
        return new Option(label,i);
      }));
      picker.selectedIndex=mode===2?cases.findIndex(r=>!r.correct):mode===3?3:0;
    }
    const row=cases[picker.selectedIndex], bits=row.bits;
    const start=mode===3?row.frames[0]:row.t===null?bits.map(b=>[ports[4][b],4]):orbit[row.t];
    const frames=[start],max=[22,22,21,24][mode];
    while(frames.length<=max)frames.push(forward(ports,frames[frames.length-1],solo));
    const input=bits.slice(-2),ref=bits.length===3?bits[0]:0;
    const expected=input.filter(b=>b!==ref).length;
    $('asmMode').onchange=()=>{ $('asmSolo').checked=false;refresh() };
    picker.onchange=$('asmSolo').onchange=()=>refresh(true);
    write('logicTitle',['Одна орбита · четыре суммы','Сколько входов отличается от первого?','Что меняет третий импульс?','Полусумматор из двух импульсов'][mode]);
    write('asmHelp',[
      'Стартуем с трёх входов 2 → 1. Выбор момента перемещает наблюдателя по одной траектории длиной 9 912 ходов. Входы не переписываются.',
      'Три импульса в узле 5. Из 4 приходит 0, из 6 приходит 1. Первое направление задаёт образец. Слово 101 встречается на отдельном цикле.',
      'Два первых импульса в узле 5. Проверяем сумму через 21 ход, независимо от третьего входа. Для точного правила нужен вход 5 → 6 у третьего.',
      'Оба импульса оказались в узле 9 после 10 обходов от двух входов 2 → 1. Теперь задаём два бита извне. Из 7 приходит 0, из 8 приходит 1.'
    ][mode]);
    write('logicSubtitle',mode===2?'Все встречи двух импульсов в узле 5':'Выберите строку для повтора');
    const chosen=cases.indexOf(row);
    $('logicDetails').innerHTML='<div class="asmCases">'+cases.map((r,i)=>
      '<button class="small" data-case="'+i+'" aria-pressed="'+(i===chosen)+'">'+
      (mode===2?num(r.t):r.bits.join('').slice(mode===0?1:0))+' '+(mode===2?(r.match?'●':r.correct?'✓':'×'):'→ '+(mode===3?Number(r.frames.at(-1).some(e=>e[1]===1))+2*Number(r.frames.at(-1).some(e=>e[1]===2)):r.value))+'</button>').join('')+'</div><p>'+
      (mode===2?'● — условие выполнено, ✓ — совпадение без условия, × — ошибка. При игнорировании третьего входа 40 ошибок из 72.':
       mode===3?'Для следующего запроса надо дождаться возвращения обоих импульсов в узел 9. Сразу после ответа повторная операция не гарантирована.':
       'В узле 5 первый импульс выходит в 6 при образце 0 и в 4 при образце 1. Через 22 хода считаем занятость узлов 2 и 3. Момент чтения задаёт наблюдатель.')+
      ' Кнопки показывают исходный опыт со встречами.</p>';
    $('logicDetails').onclick=e=>{
      if(e.target.dataset.case!=null){picker.selectedIndex=+e.target.dataset.case;refresh(true)}
    };
    return {mode,solo,ports,bits,ref,input,expected,frames,max,origin:mode===3?null:row.t,
      stops:[[0,'Начало'],[start.length,'Один обход'],[max-1,'За ход до ответа'],[max,'Ответ']]};
  }
  function draw(run,t){
    const {frames,max,mode,ref,input,expected,ports,solo,origin}=run;
    const q=frames[t],done=t===max, value=Number(q.some(e=>e[1]===1))+2*Number(q.some(e=>e[1]===2));
    const pp=[[180,28],[135,106],[225,106],[90,184],[45,262],[135,262],[270,184],[225,262],[315,262]];
    const color=i=>colors[(t+i)%q.length];
    const line=(i,j,c,width)=>'<line x1="'+pp[i][0]+'" y1="'+pp[i][1]+'" x2="'+pp[j][0]+'" y2="'+pp[j][1]+'" stroke="'+c+'" stroke-width="'+width+'"/>';
    const dot=(x,y,r,fill,c)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+c+'" stroke-width="2"/>';
    let svg=ports.map((neighbors,v)=>neighbors.filter(u=>v<u).map(u=>line(v,u,'#46557a',2)).join('')).join('');
    if(t)svg+=line(...q.at(-1),color(q.length-1),4);
    pp.forEach(([x,y],v)=>{
      const ids=q.map((e,i)=>e[1]===v?i:-1).filter(i=>i>=0);
      const sensor=v===1||v===2;
      svg+=dot(x,y,17,sensor&&ids.length?'#206761':'#1c253e',sensor?'#57e5c7':'#6d789b');
      svg+='<text x="'+x+'" y="'+(y+5)+'" text-anchor="middle" fill="#eef2ff" font-size="14">'+(v+1)+'</text>';
      ids.forEach((i,j)=>{const a=2*Math.PI*j/ids.length-Math.PI/2;svg+=dot(x+17*Math.cos(a),y+17*Math.sin(a),6,color(i),'#101627')});
    });
    $('asmMap').innerHTML=svg;
    $('asmQueue').innerHTML=q.map(([u,v],i)=>'<div><i style="background:'+color(i)+'"></i>'+(u+1)+' → '+(v+1)+'</div>').join('');
    $('asmRead').innerHTML='<small>'+(mode===1?'Образец '+ref+' · ':'')+'Входы '+input.join('')+'</small>'+
      [1,2].map(n=>'<div>Узел '+(n+1)+' · вес '+n+'<b>'+Number(!!(value&n))+'</b></div>').join('')+
      '<strong>'+(done?'Ответ '+value:'Ждём ответ')+'</strong>';
    write('logicState',solo?'Без встреч':origin===null?'Проба':'Отметка '+num(origin));
    write('logicLegend',done?(value===expected?'Совпадение':'Ошибка')+' · '+value+' из сети':t?'Переход '+q.at(-1).map(v=>v+1).join(' → '):'Исходная очередь');
    write('logicFinding',(mode===1?'Отличий от образца ожидается '+expected:input.join(' + ')+' = '+expected)+'. '+(done?'Датчики дали '+(value&1)+' × 1 + '+(value>>1)+' × 2 = '+value+'.':'Ответ читаем после '+max+' ходов.'));
    write('logicExplain',solo?'В этой пробе каждый импульс поворачивает как одиночный. Момент старта сохранён.':origin===null?(mode===1?'Слово 101 на цикле длиной 1 479 ходов.':'Внешний ввод меняет только предыдущие узлы.'):'От начала свободной траектории прошло '+num(origin+t)+' ходов. Цвета помогают проследить каждый импульс.');
  }
  return {setup,draw};
})();