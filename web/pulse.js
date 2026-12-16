'use strict';
// A single open-tape simulation. x-h keeps the reading positions fixed.
function makePulseLab({get,set,hide,choose,bind,run,read,seek,time,changeTime,box,label,line,
                      dot,canvas,debounce}){
  let d,view=0,mode=0,carry=0,selected=0,image,timer=0,axis;
  const n=()=>+get('paWidth').value;
  const input=i=>get('pa'+i);
  const formula=()=>d.a+(d.subtract?' − ':' + ')+d.b+(!d.subtract&&d.carry?' + 1':'');
  function stop(){
    clearInterval(timer);timer=0;
    set('paPlay','▶ Пуск');
    get('paPlay').setAttribute('aria-pressed','false');
  }
  function jump(t){stop();changeTime(t)}
  function showBits(id){
    const target=get('paBits'+id),field=input(id),max=(1<<n())-1;
    field.max=max;
    const valid=field.value!==''&&field.validity.valid;
    field.setAttribute('aria-invalid',!valid);
    if(target.childElementCount!==n()){
      target.replaceChildren();
      for(let j=n()-1;j>=0;j--){
        const b=document.createElement('button');
        b.onclick=()=>{
          selected=j;
          field.value=(+field.value^(1<<j))&max;
          run();
        };
        b.title='Разряд '+j+' · вес '+(1<<j);
        b.setAttribute('aria-label',id+', разряд '+j);
        target.append(b);
      }
    }
    [...target.children].forEach((b,i)=>{
      const bit=+field.value>>(n()-1-i)&1;
      b.textContent=valid?bit:'·';
      b.disabled=!valid;
      b.setAttribute('aria-pressed',!!bit);
    });
    return valid;
  }
  function init(){
    bind('paMode',i=>{mode=i;run()});
    bind('paCarry',i=>{carry=i;run()});
    bind('paView',i=>{
      view=i;choose('paView',view);
      hide('paPick',view!==1);
      if(!d)return;
      jump(i===2?d.end+1:time());
    });
    bind('paCases',i=>{
      const [a,b,m,width]=[[9,7,0,4],[255,1,0,8],[3,7,1,4],[5,11,0,4]][i];
      mode=m;carry=selected=0;
      input('A').value=a;input('B').value=b;
      get('paWidth').value=width;
      run();
    });
    for(const id of ['A','B']){
      input(id).oninput=()=>{stop();showBits(id);debounce()};
    }
    get('paWidth').onchange=()=>{
      selected=Math.min(n()-1,selected);run();
    };
    get('paSwap').onclick=()=>{
      const a=input('A'),b=input('B');
      [a.value,b.value]=[b.value,a.value];run();
    };
    get('paDigit').onchange=()=>{selected=+get('paDigit').value;jump(time())};
    get('paCopy').onclick=async()=>{
      const field=get('paSeed');
      try{await navigator.clipboard.writeText(field.value);set('paCopy','Скопировано')}
      catch{field.select();notify('Лента выделена. Нажмите Ctrl+C.')}
    };
    bind('paStops',i=>{
      if(!d)return;
      if(i===1){
        const t=d.stages.map(s=>s.start+18).find(v=>v>time());
        jump(t??(time()<d.end?d.end:19));
      }else jump([0,0,d.end,d.end+1][i]);
    });
    get('paPlay').onclick=()=>{
      if(timer){stop();return}
      if(!d)return;
      if(time()>=d.end)changeTime(0);
      set('paPlay','Ⅱ Пауза');get('paPlay').setAttribute('aria-pressed','true');
      timer=setInterval(()=>{
        changeTime(Math.min(d.end,time()+Math.ceil(d.end/240)));
        if(time()>=d.end)stop();
      },Math.max(28,Math.round(6000/d.end)));
    };
    for(const id of ['slTime','slNext','slBack'])get(id).addEventListener('pointerdown',stop);
    get('slTime').addEventListener('keydown',stop);
  }
  function settings(){
    stop();choose('paMode',mode);choose('paCarry',carry);choose('paView',view);
    hide('paCarryBox',!!mode);hide('paPick',view!==1);
    const a=showBits('A'),b=showBits('B');
    hide('paWarn',a&&b);
    if(!a||!b){
      set('paWarn','Для этой ширины нужны целые числа от 0 до '+((1<<n())-1)+'.');
      get('paSeed').value='';
      return null;
    }
    return {n:n(),a:+input('A').value,b:+input('B').value,carry:mode?0:carry,subtract:!!mode};
  }
  function update(data){
    d=data;
    get('paDigit').replaceChildren();
    for(let i=0;i<d.n;i++)get('paDigit').add(new Option(i+' · вес '+(1<<i),i));
    get('paDigit').value=selected;
    set('paCopy','Копировать ленту');
    get('paSeed').value=d.seed;
    set('paCost',d.seed.length+' клеток, единиц — '+(d.seed.split('1').length-1)+
      '. Каждый бит исходной строки зависит максимум от одного входного бита.');
    set('slPlotTitle','Один кадр · '+formula());
    set('slBadge',d.end+' полутактов');
    image=document.createElement('canvas');
    image.width=d.seed.length;image.height=d.rows.length;
    const ctx=image.getContext('2d'),img=ctx.createImageData(image.width,image.height);
    d.rows.forEach((s,y)=>{
      for(let j=0;j<s.length;j++){
        if(s[j]==='0')continue;
        const k=(y*s.length+j)*4;
        img.data[k]=s[j]==='1'?83:255;
        img.data[k+1]=s[j]==='1'?224:172;
        img.data[k+2]=s[j]==='1'?191:100;
        img.data[k+3]=255;
      }
    });
    ctx.putImageData(img,0,0);
    seek(d.rows.length-1,view===2?d.end+1:d.end);
  }
  function answer(t){
    let out=t>=d.end?d.bits[0]:'·';
    for(let i=1;i<=d.n;i++)out+=t>=d.stages[d.n-i].start+18?d.bits[i]:'·';
    return out;
  }
  function trace(W,H,t,bits){
    const {ctx}=canvas(),small=W<500;
    const left=small?20:32,right=small?8:18,top=82,bottom=H-62;
    const pitch=(W-left-right)/(d.n+1),x=i=>left+pitch*(.5+i);
    const step=pitch/48,scale=(bottom-top)/d.rows.length;
    const y=h=>top+(h+.5)*scale;
    axis={x0:x(0),pitch,top,bottom,scale};
    for(let i=0;i<=d.n;i++){
      const high=i===0;
      const col=x(i);
      if(!high){
        const bit=d.n-i;
        label(d.a>>bit&1,col,29,1,'center',small?13:15,true);
        label(d.b>>bit&1,col,53,2,'center',small?13:15,true);
        label(bit,col,73,5,'center',10);
      }else{
        label(d.subtract?'≥':'↑',col,49,3,'center',17,true);
      }
      line(col,top,col,bottom+3,0,true);
    }
    label('A',left-6,29,1,'center',12,true);
    label('B',left-6,53,2,'center',12,true);
    label('j',left-6,73,5,'center',10);
    ctx.save();
    ctx.imageSmoothingEnabled=false;
    const draw=()=>ctx.drawImage(image,x(0)-.5*step,top,image.width*step,bottom-top);
    ctx.globalAlpha=.16;draw();
    ctx.globalAlpha=1;
    ctx.beginPath();ctx.rect(0,top,W,(t+1)*scale);ctx.clip();draw();ctx.restore();
    for(let i=0;i<=d.n;i++){
      const col=x(i),when=i===0?d.end:19+36*(d.n-i);
      if(t>=when){
        dot(col,y(when),5,4);dot(col,y(when),3,3);
      }
      const size=Math.min(36,pitch-3);
      box(col-size/2,H-50,size,33,bits[i]==='·'?0:'#263855',6);
      label(bits[i],col,H-27,bits[i]==='·'?5:i===0?3:1,'center',Math.min(size,18),true);
    }
    line(left,Math.min(y(t),bottom),W-right,Math.min(y(t),bottom),4);
    set('slCaption','Время идёт вниз. Сетка движется вправо вместе с ответом. Бирюзовый цвет означает 1, оранжевый — 2. Белая линия отмечает кадр, точки — первые измерения. Нажмите на ленту, чтобы выбрать момент.');
  }
  function digit(W,H,t){
    const j=selected,s=d.stages[j],small=W<500;
    const x0=small?17:36,dx=(W-2*x0)/24,top=78,dy=(H-156)/17;
    const sample=x0+8.5*dx;
    label('Разряд '+j+' · '+(1<<j),x0,25,4,'left',14,true);
    label('h = '+s.start+'…'+(s.start+39),W-x0,25,5,'right',11);
    const arrived=t>=s.start+s.arrival;
    label('Вход  '+(arrived?s.arrival:'·'),x0,52,2,'left',12,true);
    label('Выход  '+(t>=s.start+36+s.outgoing?s.outgoing:'·'),W-x0,52,1,'right',12,true);
    line(sample,top-6,sample,top+dy*17+4,3);
    for(let u=0;u<17;u++){
      for(let k=0;k<24;k++){
        const c=+s.trace[u][k],past=t>=s.start+u+k;
        const {ctx}=canvas();ctx.globalAlpha=past?1:.19;
        const r=Math.min(dx,dy)*.34,px=x0+(k+.5)*dx,py=top+(u+.5)*dy;
        if(c)dot(px,py,r,c);
        else dot(px,py,Math.min(r,1.8),0);
        if(k===8&&u===10){
          ctx.strokeStyle='#e7e2ff';ctx.lineWidth=1.5;
          ctx.beginPath();ctx.arc(px,py,r+2,0,2*Math.PI);ctx.stroke();
        }
        ctx.globalAlpha=1;
      }
    }
    label('Место 8',sample,top+dy*17+19,3,'center',12,true);
    label('Бит результата  '+(t>=s.start+18?s.trace[10][8]:'·'),W/2,H-17,4,'center',15,true);
    set('slCaption','Показаны 24 места секции в диагональных координатах. Подсветка идёт по настоящим горизонтальным кадрам. На входе и на выходе всегда один импульс. Запоздание на полутакт означает перенос.');
  }
  function sensor(W,H,t){
    const known=t>=d.end,small=W<500,w=W/(d.n+1),r=Math.min(10,w*.26);
    const y0=95,dy=(H-200)/3;
    label(known?'Что занято в этом кадре':'Дожидаемся записи всех разрядов',W/2,29,4,'center',small?13:16,true);
    label('Клетки относительно места чтения',W/2,56,5,'center',12);
    for(let i=0;i<=d.n;i++){
      const x=w*(i+.5);
      const points=[5,-3,-4].map(o=>d.rows[t][48*i+o]!=='0');
      for(let j=0;j<(i===0?1:3);j++){
        const y=y0+dy*j;
        dot(x,y,r,0);
        if(points[j])dot(x,y,r*.76,4);
        if(!i||w>40)label(['+5','−3','−4'][j],x,y+r+13,5,'center',10);
      }
      const result=i?points[1]||!points[0]&&!points[2]:points[0];
      if(!i)label(d.subtract?'≥':'↑',x,y0+2*dy,3,'center',13,true);
      const size=Math.min(w-4,38);
      box(x-size/2,H-71,size,32,known?'#263855':0,5);
      label(known?Number(result):'·',x,H-49,i?1:3,'center',Math.min(size,18),true);
    }
    label(known?'Сдвиг от первого кадра   +'+(t-d.end):'Первый кадр   '+d.end,W/2,H-14,5,'center',12);
    set('slCaption','Белое означает занятое место любого цвета. Бит равен единице, если занята средняя точка или пусты обе крайние. Слева для старшего разряда хватает одной точки. Сдвиньте время на один полутакт.');
  }
  function draw(){
    const t=time(),{W,H}=canvas(),bits=answer(t),done=t>=d.end;
    axis=null;
    set('slTick','h = '+t);
    if(view===0)trace(W,H,t,bits);
    if(view===1)digit(W,H,t);
    if(view===2)sensor(W,H,t);
    set('slTitle',done?'Все разряды записаны':'Ответ формируется справа налево');
    set('slInfo',done?
      (d.subtract?'Старший бит равен '+bits[0]+(bits[0]==='1'?' — заём не нужен.':' — вычитаем '+(1<<d.n)+' из младшей части.'):'Слева стоит итоговый перенос. Первое общее чтение на полутакте '+d.end+'.'):
      'До общего чтения осталось '+(d.end-t)+' полутактов. Внизу видны уже измеренные биты.');
    set('slDetail',done?((t-d.end)%6===0?'Биты видны по одной клетке через каждые 48 мест.':'Сейчас ответ можно прочитать по занятости трёх точек на разряд.'):
      'Слагаемые заданы двоичной строкой. Дальше действует только правило 31128803-31128803.');
    read(done?formula()+' = '+d.answer:bits,done?'На ленте   '+bits:'Уже прочитано',done?'good':'');
  }
  function click(x,y){
    if(!axis)return;
    if(y>=axis.top&&y<=axis.bottom)jump(Math.floor((y-axis.top)/axis.scale));
    if(y>axis.bottom){
      const i=d.n-Math.round((x-axis.x0)/axis.pitch);
      if(i>=0&&i<d.n){
        selected=i;get('paDigit').value=i;get('paView').children[1].click();
      }
    }
  }
  return {init,settings,update,draw,click,stop};
}
