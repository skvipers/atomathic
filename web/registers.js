'use strict';
const registerLab=(()=>{
  let version=0, selected=1;
  const el=id=>document.getElementById('rg'+id);
  const names={
    assign:'Перезапись B = A',
    silent:'Перезапись без ответа',
    read:'Чтение A и B',
    xor:'Полусумматор · B = A XOR B',
    flip:'Инверсия B при A = 1 без ответа'
  };
  const hints={
    assign:'Старое значение B заменяется значением A. По дальнему ответу можно узнать оба исходных бита.',
    silent:'Записываем A в B. За второй ячейкой не появляется ни одного импульса.',
    read:'Сравните шаги ответа. Все четыре варианта различимы, обе ячейки сохраняют биты.',
    xor:'В B остаётся младший разряд суммы A + B. Перенос даёт один импульс на шаге 5 только для 1 + 1. Ячейка A сохраняет свой бит.',
    flip:'Та же операция без дальнего ответа. Выберите её дважды, чтобы вернуть исходные биты.'
  };
  const value=(r,t)=>String(r.source_bits[t]??'—')+String(r.target_bits[t]??'—');
  const pulses=(s,t)=>Array.from(s.slice(0,t),(v,i)=>v==='1'?i:null).filter(i=>i!==null);
  function wave(label,s,t,mid,color,planned=false){
    const marks=pulses(s,planned?s.length:t).map(i=>
      `<rect x="${i}" width="1" height="14" opacity="${i<t?1:.35}"><title>Шаг ${i}</title></rect>`).join('');
    const bar=(i,c)=>`<line x1="${i}" x2="${i}" y1="0" y2="14" vector-effect="non-scaling-stroke" stroke="${c}"/>`;
    return `<div class="rgWave"><small>${label}</small><svg viewBox="0 0 ${s.length} 14" preserveAspectRatio="none" fill="${color}" role="img" aria-label="${label}, импульсов ${pulses(s,t).length}">${marks}${mid<s.length?bar(mid,'#af9fff'):''}${bar(t,'white')}</svg></div>`;
  }
  async function load(){
    const token=++version, op=el('Op').value, then=el('Then').value||null, cut=el('Cut').checked;
    el('Hint').textContent=cut?'Первая ячейка получает программу. Её выход удаляется, вторая ячейка остаётся в свободном цикле.':hints[op];
    el('Title').textContent='Расчёт четырёх траекторий…';
    for(const id of ['Grid','Stage','Note','Stops'])el(id).replaceChildren();
    const time=el('Time');
    time.disabled=true;
    try{
      const data=await request('registers',{op,then,cut});
      if(token!==version)return;
      const {runs,gap,inputs,boundary,merges}=data;
      const end=inputs.length;
      time.max=end;
      time.value=end;
      time.disabled=false;
      const stops=[['Старт',0]];
      if(then)stops.push(['После 1-й',boundary]);
      else if(merges[0]!==null)stops.push(...merges.map((t,i)=>['A = '+i,t,i]).sort((a,b)=>a[1]-b[1]));
      else stops.push(['Первый ответ',Math.min(end,...runs.map(r=>r.output.indexOf('1')+1).filter(Boolean))]);
      if(stops.at(-1)[1]===end)stops.pop();
      stops.push(['Итог',end]);
      for(const [text,step,bit] of stops){
        const b=document.createElement('button');
        b.textContent=text;
        if(bit!==undefined)b.title='Когда исчезает разница между двумя прежними значениями B';
        b.onclick=()=>{
          if(bit!==undefined)selected=2*bit+(1-bit);
          time.value=step;
          draw();
        };
        el('Stops').append(b);
      }
      el('Grid').innerHTML='<div class="rgRow"><span>Вход AB</span><span>Сейчас</span><span>Шаги ответа</span></div>';
      const buttons=runs.map((r,i)=>{
        const b=document.createElement('button');
        b.className='rgRow';
        b.innerHTML='<span>'+value(r,0)+'</span><b></b><span></span>';
        b.onclick=()=>{selected=i;draw()};
        el('Grid').append(b);
        return b;
      });
      function draw(){
        const t=+time.value;
        el('Count').textContent=t+' / '+end;
        el('Title').textContent=cut?'Связь разорвана':then&&t>boundary?names[then]:names[op];
        [...el('Stops').children].forEach((b,i)=>{
          const on=stops[i][1]===t;
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on);
        });
        buttons.forEach((b,i)=>{
          b.setAttribute('aria-pressed',i===selected);
          b.children[1].textContent=value(runs[i],t);
          b.children[2].textContent=pulses(runs[i].output,t).join(', ')||'Тишина';
        });
        const r=runs[selected];
        el('Stage').innerHTML=`<div class="cpPair">
          ${copyLab.memory('Ячейка A',r.source[t],r.source_bits[t],0)}
          <strong>${cut?'×':'→'}</strong>
          ${copyLab.memory('Ячейка B',r.target[t],r.target_bits[t],gap)}</div>
          ${wave('Программа',inputs,t,boundary,'#ffb675',true)}
          ${wave(cut?'До разрыва':'Из A в B',r.sent,t,boundary,'#a598ff')}
          ${wave('Ответ',r.output,t,boundary,'#58dec6')}
          <div class="coResult">Вход ${value(r,0)} · ${pulses(inputs,end).length} имп. · ${end} шагов</div>`;
        const same=merges[selected>>1];
        const text=cut?'На вход B не пришло ни одного импульса. Выход A показан до разрыва.':
          same!==null?`После ${same} шагов при исходном A = ${selected>>1} состояния ячейки B для двух разных записей совпадают клетка в клетку. С этого момента их дальнейшие состояния одинаковы.`:
          'Два варианта B остаются различимыми внутри ленты на протяжении всей программы.';
        const sum=op==='xor'&&!cut&&t>=boundary?
          '<p><b>Сложение</b> · '+(selected>>1)+' + '+(selected%2)+' = '+(2*Number(r.output[5])+r.target_bits[boundary])+
          '. В B после первой команды записано '+r.target_bits[boundary]+', перенос равен '+r.output[5]+'.</p>':'';
        el('Note').innerHTML='<b>Что стало со старым B</b><p>'+text+'</p>'+sum+
          (then?'<p>Вторая команда начинается на шаге '+boundary+' без паузы и сброса. Её входом служит состояние после первой.</p>':'');
      }
      time.oninput=draw;
      draw();
    }catch(error){
      if(token===version)el('Title').textContent=error.message;
    }
  }
  function open(){
    if(!el('Op').options.length){
      for(const [key,name] of Object.entries(names)){
        for(const id of ['Op','Then'])el(id).add(new Option(name,key));
      }
    }
    el('Op').onchange=el('Then').onchange=el('Cut').onchange=load;
    load();
  }
  return {open};
})();
