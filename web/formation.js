'use strict';
const formationLab = (() => {
  const el = key => document.getElementById('fm'+key);
  const starts = ['100001000000100101','100000000100100101','100011000000000000'];
  const phases = ['2','21','221','202','2121','2202'];
  const pairs = phases.map((_,p)=>{
    const k=(45-1-p)%6||6;
    return ('1'+'0'.repeat(2*k)+'1').padEnd(18,'0');
  });
  let seed = starts[0], data, revision = 0;

  function draw(){
    if(!data)return;
    const c=el('Canvas'), w=c.clientWidth, h=c.clientHeight;
    if(!w||!h)return;
    const ratio=window.devicePixelRatio||1;
    c.width=Math.round(w*ratio);
    c.height=Math.round(h*ratio);
    const ctx=c.getContext('2d');
    ctx.scale(ratio,ratio);
    const {rows,left}=data, t=+el('Time').value;
    el('Tick').textContent=t;
    const dx=Math.min((w-54)/rows[0].length,19), dy=(h-62)/rows.length;
    const x0=30+(w-30-dx*rows[0].length)/2+dx/2;
    const y0=31;
    ctx.font='12px Consolas, monospace';
    ctx.fillStyle='#b9c3e1';
    ctx.textAlign='center';
    for(let i=0;i<rows[0].length;i++){
      const x=left+i;
      if(x% (dx<8?10:5)===0)ctx.fillText(x,x0+dx*i,15);
    }
    ctx.fillStyle='#262e49';
    ctx.fillRect(0,y0+dy*(t-.5),w,dy);
    rows.forEach((row,j)=>{
      const y=y0+j*dy;
      if(j%8===0){
        ctx.fillStyle='#b9c3e1';
        ctx.fillText(j,14,y+4);
      }
      for(let i=0;i<row.length;i++){
        const v=+row[i];
        ctx.fillStyle=v===1?'#54e1c0':v===2?'#ffaf5d':'#36405e';
        ctx.globalAlpha=j<=t?1:.15;
        ctx.beginPath();
        ctx.arc(x0+i*dx,y,v?Math.min(dx,dy)*.44:1,0,Math.PI*2);
        ctx.fill();
      }
      ctx.globalAlpha=1;
    });
    ctx.textAlign='left';
    ctx.fillStyle='#54e1c0';
    ctx.fillText('● 1',20,h-11);
    ctx.fillStyle='#ffaf5d';
    ctx.fillText('● 2',66,h-11);
    ctx.fillStyle='#b9c3e1';
    ctx.fillText('↓ время',112,h-11);
    ctx.textAlign='right';
    ctx.fillText('позиция →',w-14,h-11);
  }

  async function run(){
    const rev=++revision, value=+el('Value').value;
    el('Number').textContent=value;
    [...el('Cells').children].forEach((b,i)=>{
      b.textContent=seed[i];
      b.setAttribute('aria-pressed',seed[i]==='1');
    });
    [...el('Picks').children].forEach((b,i)=>b.classList.toggle('subtle',seed===starts[i]));
    [...el('Phases').children].forEach((b,i)=>{
      b.classList.toggle('subtle',seed===pairs[i]);
      b.setAttribute('aria-pressed',seed===pairs[i]);
    });
    try{
      const d=await request('formation',{seed,value});
      if(rev!==revision)return;
      data=d;
      draw();
      el('Title').textContent='Молекул M · '+d.molecules.length+'    /    Единиц ← '+d.escaped.length+'    → '+d.units.length;
      el('Free').textContent=d.molecules.length?
        'Формы при u = 45  ·  '+d.molecules.map(([v,p])=>'M('+p+'), v = '+v).join('  ·  '):
        d.units.length+d.escaped.length?'Остались только свободные единицы.':'Лента пуста.';
      el('Wait').textContent='После чтения 9 пар до свободного движения осталось шагов по u — '+d.wait+'. Верхняя граница — '+9*d.budget+'.';
      el('Result').textContent=d.probe?value+' → '+d.probe.value:'Проба пропущена';
      el('Bits').textContent=d.probe?
        (d.molecules[0][1]==='2'?'Удвоение':'Прибавление 1')+' · выход '+d.probe.binary:
        'Нужна одна чистая M подходящей фазы.';
    }catch(e){
      if(rev===revision){
        data=null;
        el('Canvas').width=0;
        for(const id of ['Title','Wait','Free','Bits'])el(id).textContent='';
        el('Result').textContent='Ошибка';
        notify(e.message);
      }
    }
  }

  function open(){
    if(!el('Cells').children.length){
      for(let i=0;i<18;i++){
        const b=document.createElement('button');
        b.setAttribute('aria-label','Клетка '+i);
        b.title='x = '+i;
        b.onclick=()=>{
          seed=seed.slice(0,i)+(seed[i]==='0'?'1':'0')+seed.slice(i+1);
          run();
        };
        el('Cells').append(b);
      }
      [...el('Picks').children].forEach((b,i)=>b.onclick=()=>{
        seed=starts[i]??Array.from({length:18},()=>Math.floor(2*Math.random())).join('');
        run();
      });
      phases.forEach((phase,i)=>{
        const b=document.createElement('button');
        b.textContent=phase;
        b.onclick=()=>{seed=pairs[i];run()};
        el('Phases').append(b);
      });
      el('Value').oninput=run;
      el('Time').oninput=draw;
      new ResizeObserver(draw).observe(el('Canvas'));
    }
    run();
  }
  return {open};
})();
