'use strict';
const copyLab=(()=>{
  let version=0;
  const el=id=>document.getElementById('cp'+id);
  function memory(label,word,bit,base){
    const digits=word.replace(/^0+/,'');
    const cells=Array.from(digits.padEnd(8,'0'),v=>`<span class="trit${v}">${v}</span>`).join('');
    const pos=digits?'v = '+(base+word.length-digits.length):'∅';
    return `<div class="cpMemory"><div class="coHead">${label}<b>${bit===null?'—':bit}</b></div>
      <div class="coCells" style="--width:${Math.max(8,digits.length)}">${cells}</div><small>${pos}</small></div>`;
  }
  async function load(){
    const token=++version, mode=el('Mode').value, cut=el('Cut').checked;
    const auto=mode==='auto', support=mode==='support';
    el('ReadLabel').hidden=!auto||cut;
    const reads=auto&&!cut?+el('Reads').value:0;
    el('Hint').textContent=auto?
      'Вторая ячейка начинает с нуля. На вход первой подаётся одинаковая программа для обоих битов. Между ячейками нет дополнительной опоры.':
      support?'Вторая ячейка получает ответ первой и пять дополнительных импульсов на шагах 14, 15, 18, 20 и 23.':
      'Во вторую ячейку приходит только один импульс на шаге 5 или 11. Свободный цикл пары занимает шесть шагов.';
    const time=el('Time');
    time.disabled=true;
    for(const id of ['Stage','Stops','Note'])el(id).replaceChildren();
    el('Title').textContent='Расчёт копирования…';
    try{
      const data=await request('copy_bit',{mode,cut,reads});
      if(token!==version)return;
      const {runs,gap,copy_end:copy,read_length:period}=data;
      const end=runs[0].inputs.length;
      time.max=end;
      time.value=end;
      time.disabled=false;
      const stops=[['Старт',0],[auto?'Копия':'Итог',copy]];
      if(!reads)stops.splice(1,0,['Сигнал',auto?21:12]);
      for(let j=1;j<=reads;j++)stops.push(['Чт. '+j,copy+period*j]);
      for(const [name,step] of stops){
        const b=document.createElement('button');
        b.textContent=name;
        b.onclick=()=>{time.value=step;draw()};
        el('Stops').append(b);
      }
      function draw(){
        const t=+time.value;
        el('Count').textContent=t+' / '+end;
        [...el('Stops').children].forEach((b,i)=>{
          const on=stops[i][1]===t;
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on);
        });
        const copied=runs.every((r,i)=>r.source_bits[t]===i&&r.target_bits[t]===i);
        el('Title').textContent=cut?'Связь разорвана':!t?'Вторая ячейка хранит ноль':
          t<copy?'Передача сигнала':(t-copy)%period?'Чтение с дальнего конца':
          copied?(t===copy?'Копия создана, исходный бит сохранён':'Обе записи сохранились после чтения'):'Вторая пара не различила биты';
        const wave=(label,s,planned=false)=>{
          const line=Array.from(s,(v,i)=>{
            const on=v==='1'&&(planned||i<t);
            return `<i class="${on?'on ':''}${i>=t?'future ':''}${i===t?'now ':''}${i>=copy?'probe ':''}${i>=copy&&(i-copy)%period===0?'begin':''}" title="Шаг ${i}"></i>`;
          }).join('');
          return `<div class="coWave ${planned?'':'out'}"><small>${label}</small><div>${line}</div></div>`;
        };
        const steps=s=>Array.from(s.slice(0,t),(v,i)=>v==='1'?i:null).filter(i=>i!==null).join(', ')||'—';
        const inputs=wave('Программа',runs[0].inputs,true)+(support?wave('Опора',runs[0].support,true):'');
        el('Stage').innerHTML='<div class="cpPlan">'+inputs+'</div>'+runs.map((r,i)=>`<section>
          <div class="cpPair">${memory('Источник '+i,r.source[t],r.source_bits[t],0)}
          <strong>${cut?'×':'→'}</strong>${memory('Приёмник',r.target[t],r.target_bits[t],gap)}</div>
          ${wave('От первой',r.sent)}${cut||support?wave('Ко второй',r.received):''}
          <div class="coResult">Вход второй <b>${steps(r.received)}</b></div>
          ${reads?wave('На выходе',r.output)+'<div class="coResult">Дальний ответ <b>'+steps(r.output)+'</b></div>':''}
          </section>`).join('');
        el('Note').innerHTML=cut?
          '<b>Контроль без передачи</b><p>Первую ячейку читаем как обычно, но её выход удаляем. Вторая получает одинаковый вход в обоих опытах.</p>':
          reads?'<b>Как проверить обе записи</b><p>После копирования каждый запрос занимает ещё 86 шагов. Для двух нулей на выходе тишина, для двух единиц — три импульса подряд. Результат установлен для двух совпадающих битов.</p>':
          auto?'<b>Как проверить копирование</b><p>Сравните «Старт» и «Копия». Обе строки проходят одни и те же 90 шагов. Затем разорвите связь и проверьте, сможет ли вторая ячейка записать единицу.</p>':
          support?'<b>Что делает опора</b><p>Общий пакет позволяет различить ранний и поздний ответы. Уберите его в режиме «Только ответ без опоры».</p>':
          '<b>Почему без опоры запись не удалась</b><p>Время прихода различается на целый период. На последнем шаге в обоих случаях расстояние между M равно семи вместо четырёх.</p>';
      }
      time.oninput=draw;
      draw();
    }catch(error){
      if(token===version)el('Title').textContent=error.message;
    }
  }
  function open(){
    el('Mode').onchange=el('Cut').onchange=el('Reads').onchange=load;
    load();
  }
  return {open,memory};
})();
