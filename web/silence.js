'use strict';
// A union of finite exceptions and at most three progressions. Only timestamps
// strictly below t have been heard. Rows ahead of the cursor are predictions.
function silenceFamily(data){
  const {small,rays,common,response,m}=data,d=rays.length;
  const before=(xs,t)=>xs.filter(u=>u<t);
  const same=(xs,ys)=>xs.length===ys.length&&xs.every((v,i)=>v===ys[i]);
  function trace(n){
    if(n<=small.length)return small[n-1];
    const k=n-small.length-1,delta=6*Math.floor(k/d);
    return common.concat(rays[k%d].late.map(u=>u+delta));
  }
  function candidates(t){
    const heard=before(response,t),base=before(common,t),finite=[],tails=[];
    small.forEach((xs,i)=>{if(same(before(xs,t),heard))finite.push(i+1)});
    for(const {start,late} of rays){
      if(same(heard,base)){
        const q=late.length?Math.max(0,Math.ceil((t-late[0])/6)):0;
        tails.push(start+d*q);
      }else if(late.length&&heard.length>base.length){
        const q=(heard[base.length]-late[0])/6;
        if(Number.isInteger(q)&&q>=0&&same(heard,before(trace(start+d*q),t)))finite.push(start+d*q);
      }
    }
    const sort=xs=>xs.sort((a,b)=>a-b);
    return {heard,finite:sort(finite),tails:sort(tails)};
  }
  function difference(n){
    const other=trace(n);
    let i=0;
    while(i<response.length&&response[i]===other[i])++i;
    return Math.min(response[i]??Infinity,other[i]??Infinity);
  }
  function rival(options){
    const others=options.finite.concat(options.tails.map(n=>n===m?n+d:n)).filter(n=>n!==m);
    if(!others.length)return null;
    // Prefer a provably identical twin. Otherwise show a soon-to-split pair.
    const twin=others.find(n=>!Number.isFinite(difference(n)));
    if(twin)return twin;
    return others.sort((a,b)=>difference(a)-difference(b)||a-b)[0];
  }
  return {trace,candidates,rival,difference};
}

function makeSilence({get,set,hide,bind,run,read,seek,time,changeTime,box,label,dot,line,
                      countWords,canvas,debounce}){
  let data,model,automatic,pinned,grid;
  const num=n=>n.toLocaleString('ru-RU');
  const steps=n=>countWords(n,'шаг','шага','шагов').replace(String(n),num(n));
  const length=()=>get('siLength'),preset=()=>get('siPreset'),word=()=>get('siWord');
  const pin=n=>{pinned=n;changeTime(time())};
  function jump(t){
    seek(Math.max(144,t+30,(data.known||0)+20,...data.response.map(u=>u+20)),t);
    changeTime(t);
  }
  function init(){
    preset().onchange=()=>{
      if(preset().value==='custom'){get('siEdit').open=true;word().focus()}
      else length().value=preset().value==='divide'?1:2;
      run();
    };
    word().oninput=()=>{preset().value='custom';debounce()};
    length().oninput=debounce;
    bind('siCases',i=>{length().value=[1,2,3,20,1e6][i];run()});
    bind('siStops',i=>jump([0,100,1e6,data.known][i]));
    get('siPin').onclick=()=>pin(pinned?null:automatic);
    get('siJump').onclick=()=>{
      pinned=pinned||automatic;
      const t=model.difference(pinned);
      if(Number.isFinite(t))jump(t+1);
    };
  }
  function settings(){
    const m=+length().value,key=preset().value;
    const warn=!length().checkValidity()?'Длина должна быть целым числом от 1 до 1 000 000.':
      key==='custom'&&!/^[01]{0,160}$/.test(word().value)?'Оставьте в запросе только нули и единицы.':'';
    hide('siWarn',!warn);set('siWarn',warn);
    hide('siTests',true);
    if(warn)return null;
    return key==='custom'?{m,preset:key,word:word().value}:{m,preset:key};
  }
  function update(d){
    data=d;model=silenceFamily(d);pinned=null;
    if(d.preset!=='custom')word().value=d.word;
    hide('siTests',false);
    set('slPlotTitle','Что уже услышал приёмник');
    set('slBadge',d.pulses+' из '+d.word.length+' шагов с импульсом');
    const tests=get('siChecks').querySelectorAll('strong');
    ['first','last','full','online'].forEach((key,i)=>{
      const [why,ms]=d.verdicts[key],ok=why==='unique';
      tests[i].dataset.ok=ok;
      tests[i].textContent=ok?'да':why==='same'?ms.join(' = '):why==='limit'?'нет · '+ms[0]+' M':'нет · ∅';
      tests[i].title=ok?'Для всех положительных длин':why==='same'?'Здесь совпадают ответы двух длин':
        why==='limit'?'Есть ответ, который нельзя узнать за конечное время':'При '+ms[0]+' M нет импульса';
    });
    let hint={
      silent:'Две M молчат всегда. В любой момент найдётся длинная цепочка, которая ответит позже. Попробуйте подождать миллион шагов.',
      single:'Две M отвечают при u = 32. Чтобы услышать этот импульс, нужно прочитать 33 шага, начиная с нулевого.',
      inside:'Две и три M дают по шесть импульсов с одинаковым началом и концом. Различается положение единственной паузы.',
      divide:'Цепочки из 1, 4, 7, … M одинаково молчат. Даже полная запись их не различит.',
      quick:'Для любой длины m достаточно услышать не более 2m + 24 шагов. Это лучший запас среди запросов из 53 битов.',
      first:'У каждой длины свой первый импульс. Можно остановиться сразу, как только он прозвучит.'
    }[d.preset];
    if(!hint){
      const [why,ms]=d.verdicts.online;
      hint=why==='same'?'Длины '+ms.join(' и ')+' M звучат одинаково всегда.':
        why==='limit'?'Длину '+ms[0]+' M невозможно подтвердить за конечное время.':
        'Для каждой длины существует момент, когда останется ровно один вариант.';
    }
    set('siHint',hint);
    set('siProof','Начиная с '+d.rays[0].start+' M '+(d.kind==='wave'?
      'каждые три добавленные M отодвигают позднюю часть ответа на шесть шагов.':'все длины отвечают одинаково.'));
    get('siStops').lastElementChild.disabled=d.known===null;
    let t=d.known===null?100:d.known-1;
    if(d.m===1&&d.preset==='divide')t=15;
    seek(Math.max(144,t+25,...d.response.map(v=>v+20)),t);
  }
  function describe({finite,tails}){
    const list=finite.slice(),d=data.rays.length;
    let tail='';
    if(tails.length===d&&tails[d-1]-tails[0]===d-1){
      let start=tails[0];
      while(list.length&&list.at(-1)===start-1){list.pop();--start}
      tail=start===1?'все длины':'любая длина от '+num(start)+' M';
    }else if(tails.length){
      tail=tails.map(n=>num(n)+' + '+d+'k').join(' или ')+' M, где k = 0, 1, …';
    }
    const spans=[];
    for(let i=0,j;i<list.length;i=j+1){
      j=i;
      while(j+1<list.length&&list[j+1]===list[j]+1)++j;
      spans.push(num(list[i])+(j>i?'–'+num(list[j]):''));
    }
    return [spans.length?spans.join(', ')+' M':'',tail].filter(Boolean).join(' или ');
  }
  function click(x,y){
    if(!grid)return;
    const {x0,y0,dy,rows,w,start,step}=grid;
    if(y>=y0&&y<y0+rows.length*dy){
      const n=rows[Math.floor((y-y0)/dy)];
      if(n!==data.m)pin(n===pinned?null:n);
    }else if(y<y0-20&&x>=x0&&x<=x0+w){
      jump(start+Math.round((x-x0)/step));
    }
  }
  function draw(){
    const t=time(),{m,known,response}=data,options=model.candidates(t);
    const certain=!options.tails.length&&options.finite.length===1;
    automatic=model.rival(certain?model.candidates(known-1):options);
    const n=pinned||automatic,other=model.trace(n),diff=model.difference(n);
    const split=diff<t,never=!Number.isFinite(diff);
    set('siPin',pinned?'Отпустить '+num(n)+' M':'Закрепить '+num(n)+' M');
    get('siPin').setAttribute('aria-pressed',!!pinned);
    get('siJump').disabled=never;
    set('siJump',never?'Всегда совпадают':'К различию');
    set('slTick','t = '+num(t));
    set('slTitle',certain?'Длина определена':'Длина пока неизвестна');
    set('slInfo',certain?'Записи соответствует только одна цепочка.':'Возможные длины — '+describe(options)+'.');
    const heard=options.heard;
    set('slDetail',!t?'Пока не сделали ни одного шага.':!heard.length?'Пока не услышали ни одного импульса.':
      (heard.length===1?'Услышан импульс':'Услышаны импульсы')+' при u = '+heard.map(num).join(', ')+'.');
    read(certain?num(m)+' M':options.tails.length?'∞ вариантов':countWords(options.finite.length,'вариант','варианта','вариантов'),
      known===null?'Ни одно конечное ожидание не даст точной длины.':
      (certain?'Минимум — ':'Нужно ')+steps(known)+'.',certain?'good':'');
    set('slCaption',(never?'Эти две цепочки звучат одинаково всегда.':
      (split?'Первое различие уже слышно':'Первое различие впереди')+' при u = '+num(diff)+'.')+
      ' Справа от черты показан прогноз. Нажмите на нижний ряд, чтобы выбрать цепочку для сравнения.');
    const {W,H,ctx}=canvas(),narrow=W<480,pad=narrow?11:19;
    const x0=pad+Math.max(44,num(Math.max(n,m)+12).length*7+19),w=W-x0-pad;
    const count=Math.max(11,Math.floor(w/(narrow?13:16))),step=w/count;
    const start=Math.max(0,t-Math.floor(count*.58)),cursor=x0+(t-start)*step;
    const x=u=>x0+(u-start+.5)*step;
    const rows=[],y0=171,nh=Math.floor((H-y0-11)/19),dy=(H-y0-11)/nh;
    const first=Math.max(1,n-Math.floor(nh*.42));
    for(let i=0;i<nh;i++)rows.push(first+i);
    grid={x0,w,y0,rows,start,step,dy};
    label(split?'Ответы различаются':'Ответы совпадают',pad,23,split?2:1,'left',narrow?13:15,true);
    label(t?'Прочитано '+num(t):'Начало',W-pad,23,5,'right',narrow?11:13);
    box(x0,37,cursor-x0,89,'#19223b',6);
    box(cursor,37,x0+w-cursor,89,'#141b30',6);
    const nth=Math.max(2,Math.ceil((num(start+count).length*7+14)/step));
    for(let i=0;i<count;i++){
      const u=start+i;
      if(u%nth===0&&x(u)<W-pad-num(u).length*3)label(num(u),x(u),51,5,'center',11);
    }
    function row(k,trace,y,color,detail=false){
      const size=detail?22:Math.min(11,dy-5),bright=color!==5;
      label(num(k)+(detail?' M':''),pad,y+4,color,'left',detail?13:11,bright);
      if(detail)line(x0+2,y,W-pad-2,y,0);
      for(let i=0,j=0;i<count;i++){
        const u=start+i;
        while(j<trace.length&&trace[j]<u)++j;
        const on=trace[j]===u;
        if(!on&&!detail)continue;
        ctx.globalAlpha=u>=t?.43:1;
        if(on)box(x(u)-step*.37,y-size/2,step*.74,size,color,detail?4:2);
        else dot(x(u),y,1.8,5);
        ctx.globalAlpha=1;
      }
    }
    row(m,response,74,1,true);
    row(n,other,108,2,true);
    if(diff>=start&&diff<start+count){
      ctx.strokeStyle='#ffae63';ctx.lineWidth=1.3;
      ctx.beginPath();ctx.roundRect(x(diff)-step/2,58,step,66,4);ctx.stroke();
    }
    line(cursor,34,cursor,129,4);
    dot(cursor,35,3,4);
    label('Длина',pad,155,5,'left',11);
    label(pinned?'Пара закреплена':'Автоподбор пары',x0,155,3,'left',11,true);
    if(W>430)label('Карта импульсов',W-pad,155,5,'right',11);
    for(let j=0;j<nh;j++){
      const k=rows[j],top=y0+j*dy;
      const color=k===m?1:k===n?2:5;
      box(pad-5,top+1,W-2*pad+10,dy-2,color===1?'#133439':color===2?'#372a2d':j%2?'#141c33':'#182038',4);
      row(k,model.trace(k),top+dy/2,color);
    }
    line(cursor,y0,cursor,H-10,4,true);
  }
  return {init,settings,update,draw,click};
}
if(typeof module!=='undefined')module.exports={silenceFamily};
