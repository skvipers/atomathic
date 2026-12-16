'use strict';
// A and B here count groups. The receiver below only reads the two times.
function makeInterval({get,set,bind,choose,run,read,seek,time,changeTime,box,label,line,dot,
                       canvas,debounce}){
  let mode=0,view=0,locked=false,total=0,d,previous,timer=0,axis;
  const a=()=>+get('icA').value,b=()=>+get('icB').value;
  const put=(x,y)=>{get('icA').value=x;get('icB').value=y};
  function stop(){
    clearInterval(timer);timer=0;
    set('icPlay','▶ Пуск');
    get('icPlay').setAttribute('aria-pressed','false');
  }
  function jump(t){
    stop();changeTime(t);
  }
  function lock(value){
    locked=value;
    total=a()+b();
    get('icOps').lastElementChild.setAttribute('aria-pressed',locked);
    for(const id of ['icA','icB']){
      get(id).min=locked?Math.max(0,total-24):0;
      get(id).max=locked?Math.min(24,total):24;
    }
  }
  function init(){
    bind('icMode',i=>{mode=i;stop();run()});
    bind('icView',i=>{view=i;choose('icView',view);changeTime(time())});
    bind('icOps',i=>{
      if(i===1){lock(!locked);return}
      put(b(),a());run();
    });
    lock(false);
    bind('icCases',i=>{
      lock(false);put(...[[0,0],[2,3],[3,2],[7,4]][i]);run();
    });
    for(const key of ['icA','icB']){
      get(key).oninput=()=>{
        stop();
        if(locked)get(key==='icA'?'icB':'icA').value=total-(+get(key).value);
        set('icAv',a());set('icBv',b());
        debounce();
      };
    }
    get('icCopy').onclick=async()=>{
      const field=get('icSeed');
      try{await navigator.clipboard.writeText(field.value);set('icCopy','Скопировано')}
      catch{field.select();notify('Лента выделена. Нажмите Ctrl+C.')}
    };
    bind('icStops',i=>jump(i?d.outputs[i-1]+1:0));
    get('icPlay').onclick=()=>{
      if(timer){stop();return}
      const end=d.rows.length-1;
      if(time()===end)changeTime(0);
      set('icPlay','Ⅱ Пауза');get('icPlay').setAttribute('aria-pressed','true');
      timer=setInterval(()=>{
        changeTime(time()+1);
        if(time()>=end)stop();
      },Math.max(32,Math.min(180,7600/end)));
    };
    for(const id of ['slTime','slNext','slBack'])get(id).addEventListener('pointerdown',stop);
    get('slTime').addEventListener('keydown',stop);
  }
  function settings(){
    stop();choose('icMode',mode);choose('icView',view);
    set('icAv',a());set('icBv',b());
    return {a:a(),b:b(),mode:mode?'compact':'dense'};
  }
  function update(data){
    previous=d&&d.a!==data.a&&d.mode===data.mode&&d.a+d.b===data.a+data.b?d:null;
    d=data;
    set('icCopy','Копировать ленту');
    get('icSeed').value=d.seed;
    set('icSeedText',d.seed.length+' клеток, из них единиц — '+(d.seed.split('1').length-1)+
      '. Отсчёт u начинается с диагонали '+d.epoch+'. Все частицы заданы заранее.');
    set('icProof','Первый момент u₁ = '+(mode?12:18)+' + 6a. Второй момент u₂ = '+(mode?14:20)+
      ' + 6(a + b). Тогда b = (u₂ − u₁ − 2) / 6. Оба времени получены симуляцией.');
    set('icTip',mode?
      'В этой сборке есть две одиночные единицы. Весь ответ звучит на шесть шагов раньше, чем в плотной цепочке.':
      'Здесь все M стоят вплотную. Включите «Сохранить сумму» и меняйте a. У стартовой ленты останутся те же длина и число единиц.');
    set('slPlotTitle','Два импульса на выходе');
    set('slBadge',mode?(3*(d.a+d.b)+4)+' M и 2 единицы':(3*(d.a+d.b)+9)+' M без промежутков');
    seek(d.rows.length-1);
  }
  function click(x){
    if(axis)jump(Math.max(0,Math.round((x-axis.left)/axis.step)));
  }
  function draw(){
    const t=time(),[u,v]=d.outputs,base=d.mode==='dense'?18:12;
    const one=t>u,two=t>v,delta=v-u;
    const valueA=one?(u-base)/6:'?',valueB=two?(delta-2)/6:'?';
    const sum=two?(v-base-2)/6:'?';
    const {W,H,ctx}=canvas(),small=W<500;
    const left=small?55:96,pad=small?12:24,right=W-pad;
    const step=(right-left)/(v+1),x=k=>left+(k+.5)*step;
    const y0=95,y1=H-105,answer=H-71,dx=small?9:17;
    axis={left,step};
    set('slTick',t?'u = '+(t-1):'Старт');
    set('slTitle',two?'Восстановлены оба числа':one?'Первое число уже известно':'Ждём первый импульс');
    set('slInfo',one?'a = ('+u+' − '+base+') / 6 = '+valueA+'.'+
      (two?' Промежуток равен '+delta+', поэтому b = ('+delta+' − 2) / 6 = '+valueB+'.':' Второго импульса пока нет.'):
      (t?'Прочитано шагов — '+t+'. ':'')+'Слушаем только выход. Значения секций приёмнику неизвестны.');
    set('slDetail',two&&previous?'При замене '+previous.a+' + '+previous.b+' на '+d.a+' + '+d.b+
      ' первый импульс перешёл с '+previous.outputs[0]+' на '+u+', второй остался на '+v+'.':
      two?'Сумма читается по второму импульсу. ('+v+' − '+(base+2)+') / 6 = '+sum+'. После чтения осталось '+d.count+' M.':
      'Вертикальная черта отделяет услышанное от прогноза.');
    read(one?valueA+' + '+valueB+' = '+sum:'? + ? = ?',two?'Оба импульса услышаны':one?'Услышан один импульс':'Выход пока молчит',two?'good':'');
    set('slCaption',view?'По горизонтали идёт время u. Каждый ряд показывает одну клетку v. Бирюзовый цвет означает 1, оранжевый — 2.':
      'Каждая строка показывает сигнал на выходе секции. Бирюзовый цвет означает 1, оранжевый — 2. На внешнем выходе видны только единицы.');
    const middle=(W-2*dx-12)/3;
    const values=[valueA,valueB,sum],colors=[1,2,3];
    for(let i=0;i<3;i++){
      const cx=dx+i*(middle+6);
      box(cx,12,middle,small?45:53,['#163637','#332a2b','#282344'][i],8);
      label(['a','b','a + b'][i]+' = '+values[i],cx+middle/2,small?40:45,colors[i],'center',small?15:19,true);
    }
    const tick=Math.max(1,Math.ceil(36/step));
    label(view?'v':'Секция',dx,83,5,'left',11);
    for(let i=0;i<=v;i+=tick){
      if(x(i)>W-17)break;
      label(i,x(i),83,5,'center',11);
      line(x(i),y0,x(i),y1,0,true);
    }
    function bar(value,j,y,h,dense){
      if(!value)return;
      ctx.globalAlpha=j<t?1:.2;
      if(dense){
        ctx.fillStyle=value===1?'#52dfbf':'#ffab66';
        ctx.fillRect(left+j*step,y,step+.2,h+.14);
      }else{
        const gap=Math.min(1.25,step*.08),size=Math.min(h*.72,21);
        box(left+j*step+gap,y+(h-size)/2,step-2*gap,size,value,Math.min(3,step*.18));
      }
      ctx.globalAlpha=1;
    }
    if(view){
      const size=d.rows[0].length,h=(y1-y0)/size;
      for(let j=0;j<=v;j++){
        const s=d.rows[j];
        for(let i=0;i<s.length;i++)bar(+s[i],j,y0+i*h,h,true);
      }
      for(let i=0;i<size;i+=Math.max(4,4*Math.ceil(24/h/4)))label(i,left-12,y0+i*h+4,5,'right',11);
    }else{
      const h=(y1-y0)/d.sections.length;
      let aIndex=0,bIndex=0;
      d.sections.forEach(({kind,history},i)=>{
        const y=y0+i*h;
        box(left,y+1,right-left,Math.max(1,h-2),['#133031','#282441','#312528','#1d2741'][kind],Math.min(5,h/4));
        if(kind===0)aIndex++;
        if(kind===2)bIndex++;
        const lead=+(d.mode==='dense');
        const text=kind===0?'a · '+aIndex:kind===1?(small?'Связь':'Переход'):
          kind===2?(bIndex===lead?(small?'База':'База b'):'b · '+(bIndex-lead)):(small?'Край':'Считывание');
        if(h>=13||kind===1||kind===3||(h>=7&&i%2===0&&d.sections[i+1]?.kind===kind&&d.sections[i-1]?.kind===kind)){
          label(text,dx,y+h/2+4,[1,3,2,4][kind],'left',h<13?10:small?11:12);
        }
        for(let j=0;j<history.length;j++)bar(+history[j],j,y,h,false);
      });
    }
    line(left,y1+12,right,y1+12,0);
    label('Выход',dx,answer+4,4,'left',small?11:13,true);
    line(left,answer,right,answer,0);
    if(previous){
      const old=x(previous.outputs[0]);
      line(old,answer-13,old,answer+13,5,true);
    }
    for(const [j,color,visible] of [[u,1,one],[v,1,two]]){
      const px=x(j),w=Math.max(2,Math.min(7,step*.75));
      ctx.globalAlpha=visible?1:.35;
      box(px-w/2,answer-12,w,24,color,3);
      dot(px,answer,Math.min(step*.8,4),color);
      ctx.globalAlpha=1;
    }
    const span=x(v)-x(u);
    if(span>55){
      line(x(u),answer+16,x(v),answer+16,3);
      label('Δ = '+delta,(x(u)+x(v))/2,answer+33,3,'center',11,true);
    }
    label('u₁ = '+u,x(u)+2,answer+32,1,'right',small?11:12,true);
    label('u₂ = '+v,Math.min(W-dx,x(v)+13),answer+51,3,'right',small?11:12,true);
    if(t<=v){
      const cursor=left+t*step;
      line(cursor,y0-4,cursor,answer+11,4);dot(cursor,y0-4,3,4);
    }
  }
  return {init,settings,update,click,draw,stop};
}
