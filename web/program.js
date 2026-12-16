'use strict';
// A six-state machine. The active path is read from simulated output pulses.
function makeProgramLab({get,set,hide,choose,bind,run,read,seek,time,changeTime,box,label,line,
                        dot,canvas,debounce}){
  let mode=0,initial=0,d,axis;
  const keys=['binary','compare','layers','custom'];
  const names=['Остаток от деления на 6','Сравнение двух чисел','Два слоя одного сигнала','Своя программа'];
  const tips=[
    'Старший бит идёт первым. Каждый следующий бит выбирает одну из двух секций. Фаза на выходе даёт остаток.',
    'Разряды поступают парами. Первая несовпавшая пара определяет отношение. Оставшиеся разряды проходят через ленту.',
    'Единица сверху меняет чётность фазы. Единица снизу сдвигает остаток по модулю 3. Включите связь и сравните.',
    'Введите по шесть цифр на команду. Цифра на месте i задаёт ответ на вход i. К примеру, 123450 прибавляет один по кругу.'
  ];
  function fields(){
    choose('pgMode',mode);
    hide('pgLeftBox',mode===3);hide('pgRightBox',mode===0||mode===3);
    hide('pgInitBox',mode<2);hide('pgTextBox',mode!==3);hide('pgLinkBox',mode!==2);
    hide('pgExamples',mode===3);hide('pgWords',mode!==3);
    set('pgTip',tips[mode]);choose('pgInit',initial);
    set('pgLeftLab',mode===0?'Биты числа':mode===2?'Двоичный слой':'Первое число');
    set('pgRightLab',mode===2?'Троичный слой':'Второе число');
  }
  function init(){
    bind('pgMode',i=>{mode=i;fields();run()});
    bind('pgInit',i=>{initial=i;choose('pgInit',i);run()});
    bind('pgExamples',i=>{
      const [x,y]=[['101101','101011'],['10','01'],['0111','111']][i];
      get('pgLeft').value=x;get('pgRight').value=y;run();
    });
    bind('pgWords',i=>{
      get('pgText').value=['123450 543210','543210 123450','001122 111111 543210'][i];
      initial=0;choose('pgInit',initial);run();
    });
    get('pgLink').onchange=run;
    for(const id of ['pgLeft','pgRight','pgText'])get(id).oninput=debounce;
    bind('pgStops',i=>{
      if(!d)return;
      changeTime(i===0?0:i===1?Math.floor((d.steps.length+1)/2):d.steps.length);
    });
    get('pgCopy').onclick=async()=>{
      const el=get('pgSeed');
      try{await navigator.clipboard.writeText(el.value);set('pgCopy','Скопировано')}
      catch{el.select();notify('Лента выделена. Нажмите Ctrl+C.')}
    };
    fields();
  }
  function settings(){
    const left=get('pgLeft').value.trim(),right=get('pgRight').value.trim();
    const custom=get('pgText').value.trim();
    const valid=s=>/^[01]{1,12}$/.test(s);
    const good=mode===3?/^[0-5]{6}(?:\s+[0-5]{6}){0,11}$/.test(custom):
               valid(left)&&(mode===0||valid(right));
    hide('pgWarn',good);
    if(!good){
      set('pgWarn',mode===3?'Нужно от 1 до 12 команд по шесть цифр от 0 до 5.':'Введите от 1 до 12 нулей и единиц в каждой строке.');
      get('pgSeed').value='';return null;
    }
    return {mode:keys[mode],initial:mode<2?0:initial,left,right,custom,linked:get('pgLink').checked};
  }
  function update(data){
    d=data;
    set('slPlotTitle',names[mode]);
    set('slBadge',d.steps.length+' × '+d.delay+' шагов');
    get('pgSeed').value=d.seed;
    set('pgCopy','Копировать ленту');
    set('pgCost',d.seed.length.toLocaleString('ru-RU')+' клеток, из них единиц — '+
      (d.seed.split('1').length-1).toLocaleString('ru-RU')+'. Отсчёт ведётся от диагонали '+d.epoch+'.');
    seek(d.steps.length);
  }
  function draw(){
    const {W,H,ctx}=canvas(),small=W<500,n=d.steps.length,j=time();
    const top=64,bottom=H-62,left=small?42:81,right=W-(small?44:90);
    const pitch=(right-left)/5,dy=(bottom-top)/n;
    const x=i=>left+pitch*i,y=i=>top+dy*i;
    const phase=d.times[4*j]%6;
    axis={top,dy};
    label('Вход',small?7:16,25,5,'left',11,true);
    label('Фаза частицы',W/2,25,4,'center',13,true);
    label('Шаг u',W-(small?7:16),25,5,'right',11,true);
    for(let i=0;i<6;i++){
      const xi=x(i);
      if(i===phase)box(xi-Math.min(15,pitch*.35),32,Math.min(30,pitch*.7),bottom-26,'#1c3441',7);
      label(i,xi,49,i===phase?1:5,'center',13,true);
      line(xi,top,xi,bottom,0,true);
    }
    function arc(i,a,b,on){
      const x0=x(a),x1=x(b),y0=y(i),y1=y(i+1),mid=(y0+y1)/2;
      ctx.beginPath();ctx.moveTo(x0,y0);
      ctx.bezierCurveTo(x0,mid,x1,mid,x1,y1);
      ctx.strokeStyle=on?'#53e0bf':'#3c4664';
      ctx.lineWidth=on?3:1;
      ctx.stroke();
    }
    for(let i=0;i<n;i++){
      const r=d.steps[i];
      if(i===Math.max(0,j-1))box(3,y(i)+1,W-6,dy-2,'#ac98ff12',6);
      ctx.globalAlpha=i<j?1:.6;
      for(let k=0;k<6;k++)arc(i,k,+r.table[k],false);
      ctx.globalAlpha=1;
      label(d.mode==='custom'?String(i+1):r.name,small?8:18,y(i)+dy/2+4,
            i<j?2:5,'left',Math.min(13,dy*.75),true);
      label(i<j?r.time:'·',W-(small?7:17),y(i+1)+4,i<j?4:5,'right',Math.min(12,dy*.7));
    }
    label(d.initial,W-(small?7:17),top+4,4,'right',11);
    for(let i=0;i<=j;i++){
      const col=d.times[4*i]%6;
      if(i)arc(i-1,d.times[4*i-4]%6,col,true);
      dot(x(col),y(i),5,1);
    }
    dot(x(phase),y(j),7,4);dot(x(phase),y(j),4,1);
    const rw=Math.min((W-28)/6,65),sx=(W-6*rw)/2;
    for(let k=0;k<6;k++){
      box(sx+rw*k+2,H-36,rw-4,17,k===phase?1:'#2d3653',4);
    }
    label('0',sx-4,H-23,5,'right',10);label('5',W-sx+4,H-23,5,'left',10);
    set('slTick',j+' / '+n);
    const r=d.steps[Math.max(0,j-1)];
    const ts=d.times.slice(Math.max(0,4*j-4),4*j+1);
    set('slCaption','Серым показаны все переходы, бирюзовым — путь одного импульса. Выберите строку. Внизу видны шесть возможных мест импульса, занято одно.');
    set('slTitle',j?'Команда '+j+' · '+r.table:'Начальная фаза '+d.initial);
    set('slInfo',j?'Из фазы '+r.incoming+' в фазу '+phase+'. Моменты на границах четырёх блоков — '+ts.join(' → ')+'.':
        'Фаза задаётся моментом прихода единственного импульса. Команды уже записаны в начальной строке.');
    set('slDetail',j?'На ленте подряд стоят блоки '+r.tiles.join(' · ')+'.':
        'Для каждой из 46 656 функций шести состояний хватает четырёх блоков.');
    let title='Фаза '+phase,value='u = '+d.times[4*j];
    if(mode===0){
      title='Остаток '+phase;
      value=j?parseInt(d.steps.slice(0,j).map(s=>s.name).join(''),2)+' по модулю 6':'Ещё нет разрядов';
    }
    if(mode===1){
      title=['Равны','Первое меньше','Первое больше'][phase];
      value=j===n?'Сравнение завершено':'По пройденным разрядам';
    }
    if(mode===2){
      value='По модулю 2 — '+phase%2+' · по модулю 3 — '+phase%3;
    }
    read(title,value,j===n?'good':'');
  }
  function click(x,y){
    if(axis)changeTime(Math.max(0,Math.min(d.steps.length,Math.round((y-axis.top)/axis.dy))));
  }
  return {init,settings,update,draw,click};
}
