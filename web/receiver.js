'use strict';
// A recording starts at an unknown phase. Only the sampled bits reach the
// decoder. The display also shows the original bits and surviving phases.
function makeReceiver(ui){
  const {get,set,hide,choose,bind,run,read,seek,time,changeTime,box,label,dot,line,
         countWords,canvas,debounce}=ui;
  const plans=['continuous','fixed','fast','adaptive'];
  const notes={
    continuous:'Слушаем каждый шаг. Можно узнать и длину, и начальную фазу.',
    fixed:'Пропуски выбраны заранее. Достаточно узнать только длину.',
    fast:'Выбираем шаги по ответам, чтобы уложиться в первые 100 шагов.',
    adaptive:'Каждый ответ помогает выбрать время следующей пробы. Экономим измерения.'
  };
  let m=3,errors=1,plan='adaptive',flips=[80],jump=null,d=null;
  const probes=n=>countWords(n,'проба','пробы','проб');
  const steps=n=>countWords(n,'шаг','шага','шагов');

  function changeSetup(){
    flips=[];jump=null;run();
  }
  function preset(i){
    const choices=[
      [3,72,0,'continuous',[],99],
      [3,92,1,'adaptive',[80],null],
      [4,19,2,'adaptive',[99,100],null]
    ];
    let phase;
    [m,phase,errors,plan,flips,jump]=choices[i];
    get('rxPhase').value=phase;
    run();
  }
  function init(){
    bind('rxExamples',preset);
    bind('rxSource',i=>{m=i+1;changeSetup()});
    const slider=get('rxPhase');
    slider.oninput=()=>{
      set('rxPhaseV',slider.value);flips=[];jump=null;debounce();
    };
    bind('rxErrors',i=>{
      errors=i;
      if(plan==='fast'&&errors)plan='adaptive';
      changeSetup();
    });
    bind('rxPlans',i=>{
      plan=plans[i];
      if(d)flips=flips.filter(t=>t<(d.methods[plan]?.[1]??0));
      jump=null;run();
    });
    bind('rxStops',i=>{if(d)changeTime([0,d.before,d.times.length][i])});
    get('rxClear').onclick=changeSetup;
    get('rxFlip').onclick=()=>{
      const k=time();
      if(!d||!k||!errors)return;
      const t=d.times[k-1];
      if(flips.includes(t))flips=flips.filter(v=>v!==t);
      else if(flips.length<errors)flips=[...flips,t];
      else return;
      jump=k;run();
    };
  }
  function settings(){
    const phase=+get('rxPhase').value;
    set('rxPhaseV',phase);
    choose('rxSource',m-1);choose('rxErrors',errors);
    choose('rxPlans',plans.indexOf(plan));
    get('rxPlans').children[2].hidden=!!errors;
    set('rxMethod',notes[plan]);
    hide('rxEdit',false);
    return {m,phase,errors,plan,flips};
  }
  function update(data){
    d=data;
    const ignored=flips.length-d.flips.length;
    flips=[...d.flips];
    const {methods,times,period}=d;
    [...get('rxPlans').children].forEach((el,i)=>{
      const limits=methods[plans[i]];
      if(!limits)return;
      el.querySelector('strong').textContent=limits[0];
      el.querySelector('span').textContent=limits[1];
      el.title=probes(limits[0])+' за '+steps(limits[1]);
    });
    set('slPlotTitle','Что слышит приёмник');
    set('slBadge',probes(times.length)+' · '+steps(times.at(-1)+1));
    set('rxFaults',(!errors?'Запись без замен.':flips.length?
      (flips.length===1?'Изменён бит на шаге ':'Изменены биты на шагах ')+flips.join(', ')+'.':'Замен нет.')+
      (ignored?' Новый путь проходит мимо прежней ошибки.':''));
    get('rxClear').disabled=!flips.length;
    hide('rxClear',!errors);hide('rxFlip',!errors);
    // Each wrong length disappears when its last compatible phase does.
    let last=0;
    for(let i=0;i<d.limits.length;i++){
      if(Math.floor(i/period)+1!==m)last=Math.max(last,d.limits[i][errors]);
    }
    d.before=last-1;
    seek(times.length,jump===null?times.length:Math.min(times.length,jump));
    jump=null;
  }
  function geometry(){
    const {W,H}=canvas(),small=W<500;
    const left=small?36:55,right=W-(small?33:51);
    const top=39,rows=Math.ceil(d.signal.length/d.period);
    const map=Math.round(H*.50),gap=Math.min(35,(map-top-35)/rows);
    const dx=(right-left)/d.period,dy=(H-map-45)/5;
    return {W,H,left,right,top,rows,map,gap,dx,dy,small};
  }
  function click(x,y){
    if(!d)return;
    const {left,right,top,rows,map,gap,dx}=geometry();
    if(x<left-3||x>right+3||y<top-12||y>map-18)return;
    const row=Math.min(rows-1,Math.max(0,Math.floor((y-top)/gap)));
    const t=row*d.period+Math.max(0,Math.min(d.period-1,Math.floor((x-left)/dx)));
    let best=0;
    d.times.forEach((s,i)=>{if(Math.abs(s-t)<Math.abs(d.times[best]-t))best=i});
    changeTime(best+1);
  }
  function draw(){
    if(!d)return;
    const {W,H,left,right,top,rows,map,gap,dx,dy,small}=geometry();
    const {ctx}=canvas();
    const k=time(),{times,record,signal,period,limits,errors}=d,t=times[k-1]??-1;
    const font=small?10:12;
    const start=left+dx*.5;
    const axis=(i,y)=>label(i,start+i*dx,y,5,'center',font);
    const samples=new Map(times.map((s,i)=>[s,i]));
    const header=small?'Запись по периодам':'Шаг t от включения · по 101 в строке';
    label(header,12,22,4,'left',font+1,true);
    label(k?'t = '+t:'до первой пробы',W-12,22,3,'right',font+1,true);
    const bh=Math.min(18,gap-9);
    for(let r=0;r<rows;r++){
      const y=top+r*gap;
      const max=Math.min(period,signal.length-r*period);
      label(r*period,left-7,y+bh*.5+4,5,'right',font);
      label(r*period+max-1,right+6,y+bh*.5+4,5,'left',font);
      box(left,y,dx*max,bh,'#1b243c',3);
      for(let j=0;j<max;j++){
        const s=r*period+j,x=left+j*dx,i=samples.get(s);
        if(i===undefined)continue;
        const seen=i<k,changed=seen&&record[i]!==Number(signal[s]);
        const color=!seen?'#303b59':changed?6:record[i]?1:'#666f9b';
        const thick=changed||seen&&record[i];
        const ht=thick?bh:seen?Math.max(6,bh*.6):Math.max(3,bh*.35);
        const mid=x+dx/2;
        box(x,y+(bh-ht)/2,Math.max(1.05,dx-.68),ht,color,1);
        if(thick)dot(mid,y-3.8,Math.min(3,dx*.46+1),color);
        if(s===t){
          ctx.strokeStyle='#fff';ctx.lineWidth=1.5;
          ctx.strokeRect(x-1,y-2,dx+1.4,bh+4);
        }
      }
    }
    const legends=small?['тишина','импульс','замена','впереди']:
      ['считан 0','считана 1','замена бита','ещё не считано'];
    const yLegend=top+gap*rows+6;
    legends.forEach((s,i)=>{
      const x=12+i*(W-18)/4;
      dot(x+3,yLegend-4,3.3,[5,1,6,0][i]);
      label(s,x+11,yLegend,5,'left',font);
    });
    line(12,map-16,W-12,map-16);
    label(small?'Оставшиеся фазы θ':'Какие фазы θ ещё возможны',12,map+6,4,'left',font+1,true);
    const counts=[],kept=[];
    const phaseY=map+19;
    for(let i=0;i<5;i++){
      const y=phaseY+i*dy,h=dy*.69;
      let n=0,only;
      box(left,y,right-left,h,'#202942',3);
      for(let j=0;j<period;j++){
        const misses=limits[i*period+j];
        let used=0;
        for(const z of misses)if(z<=k)used++;
        if(used>errors)continue;
        ++n;only=j;
        const color=used===0?1:used===1?2:3;
        box(left+j*dx,y,Math.max(1.2,dx-.65),h,color,1);
      }
      counts.push(n);
      if(n)kept.push({m:i+1,n,phase:only});
      label((i+1)+' M',left-6,y+h/2+4,n?4:5,'right',font,true);
      label(n,right+6,y+h/2+4,n?4:5,'left',font,true);
    }
    [0,25,50,75,100].forEach(i=>axis(i,H-8));
    const total=counts.reduce((sum,n)=>sum+n,0),one=kept.length===1;
    label(total+' / 505',W-12,map+6,one?1:5,'right',font+1,true);
    set('slTick',k+' / '+times.length);
    const flipped=flips.includes(t);
    const edit=get('rxFlip');
    edit.disabled=!k||(!flipped&&flips.length>=errors);
    edit.textContent=!k?'Выберите пробу':flipped?'Вернуть бит '+t:'Изменить бит '+t;
    set('slCaption',!k?'До первого измерения возможны все пять длин и 101 фаза для каждой.':
      'Проба '+k+' на шаге '+t+'. На выходе '+signal[t]+', записано '+record[k-1]+'. '+
      (k===times.length?'Программа завершена.':'Следующая проба на шаге '+times[k]+'.'));
    set('slTitle',one?'Длина определена':'Возможны '+kept.map(x=>x.m).join(', ')+' M');
    set('slInfo',total===1?'Определена и начальная фаза θ = '+kept[0].phase+'.':
      'Остаётся '+countWords(total,'вариант','варианта','вариантов')+
      (one?' начальной фазы.':' длины и фазы.'));
    const hint=errors?'Бирюзовые фазы совпали без замен, оранжевым нужна одна'+(errors>1?', фиолетовым две.':'.'):
      'Бирюзовым показаны фазы, которые точно совпадают со всеми измерениями.';
    set('slDetail',hint+' В верхних строках выберите пробу или сдвиньте ползунок. Пустые места приёмник пропустил.');
    read(one?kept[0].m+' M':countWords(kept.length,'длина','длины','длин'),
      one?'Длина известна с пробы '+(d.before+1):'Пока есть выбор',one?'good':'');
  }
  return {init,settings,update,draw,click};
}
