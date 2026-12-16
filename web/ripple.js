'use strict';
const rippleLab=(()=>{
  const write=(id,value)=>$(id).textContent=value;
  const integer=(id,max)=>{
    const value=Math.min(max,Math.max(0,Math.trunc(+$(id).value)));
    $(id).max=max;
    $(id).value=value;
    return value;
  };
  async function setup(refresh){
    if(!$('rippleBits').onchange){
      for(const id of ['rippleBits','rippleA','rippleB'])$(id).onchange=()=>refresh();
      $('rippleCut').onchange=()=>refresh(true);
      function preset(bits,a,b){
        $('rippleBits').value=bits;
        $('rippleA').value=a;
        $('rippleB').value=b;
        $('rippleCut').checked=false;
        refresh();
      }
      $('rippleDemo').onclick=()=>preset(3,5,7);
      $('rippleCarry').onclick=()=>preset(8,255,1);
    }
    const bits=+$('rippleBits').value,limit=2**bits-1;
    const a=integer('rippleA',limit),b=integer('rippleB',limit);
    const run=await request('ripple',{bits,a,b,cut:$('rippleCut').checked});
    const n=run.width;
    run.focus=0;
    run.max=run.period;
    run.stops=[[0,'Старт'],[n,'Переносы'],[2*n,'Сумма S'],[4*n,'Результат T']];
    if(run.max>4*n)run.stops.push([run.max,'Полный возврат']);
    return run;
  }

  function draw(run,t,seek){
    const {rows,width:n,a,b,cut,max}=run;
    const row=rows[t],{pos,phase,carry}=row,prev=rows[t-1];
    const second=phase>=2,input=second?(cut?'0':'S'):'A',out=second?'T':'S';
    const ascending=phase%2===0,lap=4*n;
    const sum=rows[2*n].S,result=rows[lap].T;
    const columns=Array.from({length:n},(_,i)=>n-1-i);
    const shape=columns.map(i=>'<span class="'+(pos===i?'rPointer':'')+'">'+
      (pos===i?(ascending?'←':'→'):'2'+String(i).replace(/\d/g,d=>'⁰¹²³⁴⁵⁶⁷⁸⁹'[d]))+'</span>').join('');
    const tracks=['A','B','S','T','H'].map(k=>{
      const bits=columns.map(i=>{
        const bit=row[k]>>i&1,changed=prev&&bit!==(prev[k]>>i&1);
        return '<span class="'+(bit?'rBit ':'')+(pos===i?'rHere ':'')+(changed?'rChanged':'')+'">'+bit+'</span>';
      }).join('');
      const role=k===out?'rWrite':k===input||k==='B'?'rRead':'';
      return '<div class="rTrack '+role+'"><b>'+k+'</b>'+bits+'<strong>'+(k==='H'?'':row[k])+'</strong></div>';
    }).join('');
    write('logicTitle','Как первая сумма становится входом');
    write('logicTime','Шаг '+t+' / '+max);
    write('logicState','Перенос в указателе · '+carry);
    const copy=t===3*lap;
    const title=t===max?'Исходное состояние':copy?'На выходе копия B':t===lap?'Оба результата готовы':t===2*n?'Сумма готова':
      (ascending?'Переносы':'Запись и очистка')+' · '+input+' + B';
    $('rippleScene').innerHTML='<div class="rHeading">'+title+'</div>'+
      '<div class="rTrack rScale"><b></b>'+shape+'<strong>Число</strong></div>'+tracks+
      '<div class="rCaption">H · память переносов &nbsp; / &nbsp; младший разряд справа</div>';
    let note;
    if(t===max)note='Все импульсы вернулись на исходные рёбра. Обе дорожки результатов снова пусты.';
    else if(copy)note='На первом и третьем кругах записана одна и та же сумма. Две записи через XOR отменили друг друга. От второго круга осталось B.';
    else if(t===lap)note='S = '+sum+'. '+(cut?'Вместо S прочитан ноль. ':'')+
      (cut?0:sum)+' + '+b+' = '+result+'. Числа A и B сохранены.';
    else if(t===2*n)note=a+' + '+b+' = '+sum+'. Память переносов очищена. Теперь указатель читает '+(cut?'ноль вместо S.':'саму сумму S.');
    else if(ascending)note='Указатель сохранит перенос '+carry+' в H и '+(pos===n-1?'развернётся.':'перейдёт к следующему разряду.');
    else note='Указатель восстановит входящий перенос из H, обновит бит '+out+' и очистит эту ячейку H.';
    const legend=t===max?'Очередь восстановлена':copy?'T = B = '+b:t===lap?'T = '+result:t===2*n?'S = '+sum:
      out+' ← '+out+' XOR ('+input+' + B)';
    write('logicLegend',legend);
    write('logicFinding',note);
    write('logicExplain','Граф содержит '+run.nodes.toLocaleString('ru-RU')+' узлов. Импульсов в очереди — '+run.pulses+
      '. На шаг уходит '+run.stride+' обходов. Оранжевым выделены изменившиеся биты.');
    write('logicSubtitle','Что происходит после второго сложения');
    const marks=[];
    for(let i=0;i<=max;i+=lap){
      const r=rows[i];
      marks.push('<button data-step="'+i+'" aria-pressed="'+(t===i)+'"><small>Шаг '+i+'</small>'+
        '<b>S · '+r.S+'</b><b>T · '+r.T+'</b></button>');
    }
    $('logicDetails').innerHTML='<div id="rippleMarks">'+marks.join('')+'</div>'+
      '<p>При записи единицы соответствующий бит меняется, при записи нуля сохраняется. Это операция XOR. На пустой дорожке получается сама сумма. Две записи одного числа возвращают прежние биты.</p>'+
      '<p>Полный возврат через '+max+' шагов. Кнопки показывают состояние после каждого круга.</p>';
    $('rippleMarks').onclick=e=>{
      const button=e.target.closest('button');
      if(button)seek(+button.dataset.step);
    };
  }
  return {setup,draw};
})();
