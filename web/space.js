'use strict';
const spaceLab=(()=>{
  let run, frame, root=0, timer, busy=false, ready=false, cellView=true, anchored=true;
  const diagrams=['grown','control'];
  const layouts=new WeakMap();

  function distances(adj,start){
    const d=new Int32Array(adj.length).fill(-1),queue=[start];
    d[start]=0;
    for(const i of queue)for(const j of adj[i]){
      if(d[j]===-1){d[j]=d[i]+1;queue.push(j)}
    }
    return d;
  }

  // A drawing of an already finished graph. Project vectors of distances
  // to landmarks onto their first two principal axes. No positions go to Python.
  function project(n,edges){
    const adj=Array.from({length:n},()=>[]);
    for(const [a,b] of edges){adj[a].push(b);adj[b].push(a)}
    const landmarks=[],nearest=new Float64Array(n).fill(Infinity);
    let pivot=0;
    for(let i=0;i<Math.min(n,48);i++){
      const d=distances(adj,pivot),avg=d.reduce((s,x)=>s+x,0)/n;
      const col=new Float64Array(n);
      for(let j=0;j<n;j++){
        col[j]=d[j]-avg;nearest[j]=Math.min(nearest[j],d[j]);
        if(nearest[j]>nearest[pivot])pivot=j;
      }
      landmarks.push(col);
    }
    function dot(a,b){
      let sum=0;
      for(let i=0;i<n;i++)sum+=a[i]*b[i];
      return sum;
    }
    function axis(previous){
      let v=Float64Array.from({length:n},(_,i)=>Math.sin((i+1)*(previous?3.11:1.75)));
      let next=new Float64Array(n);
      for(let k=0;k<32;k++){
        next.fill(0);
        for(const col of landmarks){
          const p=dot(v,col);
          for(let i=0;i<n;i++)next[i]+=col[i]*p;
        }
        if(previous){
          const p=dot(previous,next);
          for(let i=0;i<n;i++)next[i]-=p*previous[i];
        }
        const norm=Math.sqrt(dot(next,next));
        if(norm<1e-8)return new Float64Array(n);
        for(let i=0;i<n;i++)next[i]/=norm;
        [v,next]=[next,v];
      }
      return v;
    }
    const a=axis(),b=axis(a);
    function scaled(v){
      const size=Math.sqrt(landmarks.reduce((s,col)=>s+dot(v,col)**2,0));
      return v.map(t=>t*size);
    }
    const x=scaled(a),y=scaled(b);
    const midX=(Math.max(...x)+Math.min(...x))/2,midY=(Math.max(...y)+Math.min(...y))/2;
    return {adj,x:x.map(t=>t-midX),y:y.map(t=>t-midY)};
  }

  function draw(key){
    const canvas=$(key),dim=setup(canvas);
    if(!dim||!frame)return;
    const {w,h,c}=dim,graph=frame[key],r=+$('wave').value;
    if(!layouts.has(graph))layouts.set(graph,project(frame.n,graph.edges));
    const g=layouts.get(graph);
    const dist=distances(g.adj,root);
    if(key==='grown'&&cellView&&frame.mapping){
      const {cells}=frame.mapping, D=graph.diameter;
      const scale=Math.min(w-32,(h-32)*2/Math.sqrt(3))/Math.max(1,2*D);
      g.px=cells.map(([x,t])=>w/2+(x-t)*scale);
      g.py=cells.map(([,t])=>h/2+(t-D/2)*Math.sqrt(3)*scale);
    }else{
      const sx=(w-32)/Math.max(1,Math.max(...g.x)-Math.min(...g.x));
      const sy=(h-32)/Math.max(1,Math.max(...g.y)-Math.min(...g.y));
      const s=Math.min(sx,sy);
      g.px=g.x.map(x=>w/2+x*s);g.py=g.y.map(y=>h/2+y*s);
    }
    const size=Math.min(6,Math.max(1.45,Math.min(w,h)/Math.sqrt(frame.n)*.16));
    for(const lit of [false,true]){
      c.beginPath();
      for(const [u,v] of graph.edges){
        if((dist[u]<=r&&dist[v]<=r)!==lit)continue;
        c.moveTo(g.px[u],g.py[u]);c.lineTo(g.px[v],g.py[v]);
      }
      c.strokeStyle=lit?'#4bdfca':'#ac96ff';
      c.lineWidth=frame.n>300?.85:1.25;
      c.globalAlpha=key==='control'&&frame.n>100?.19:.6;
      c.stroke();c.globalAlpha=1;
      c.fillStyle=lit?'#56efd4':'#b09afa';
      c.beginPath();
      for(let i=0;i<frame.n;i++){
        if((dist[i]<=r)!==lit)continue;
        c.moveTo(g.px[i]+size,g.py[i]);c.arc(g.px[i],g.py[i],size,0,Math.PI*2);
      }
      c.fill();
    }
    c.lineWidth=2;c.strokeStyle='#fff';c.fillStyle='#ffae62';
    c.beginPath();c.arc(g.px[root],g.py[root],5,0,Math.PI*2);c.fill();c.stroke();
    $(key+'Count').textContent=fmt(dist.filter(d=>d<=r).length)+' / '+fmt(frame.n);
  }

  function display(){
    if(!run||$('origin').hidden||$('geometry').hidden)return;
    const t=+$('epoch').value;
    frame=run.frames[t];
    if(anchored&&frame.mapping&&t)root=frame.mapping.anchors[0];
    if(root>=frame.n)root=0;
    const max=Math.max(frame.grown.diameter,frame.control.diameter);
    // Keep a useful signal radius when rewinding and playing growth again.
    $('wave').max=max;
    const r=+$('wave').value;
    $('waveText').textContent='R = '+r;
    $('epochText').textContent=t+' / '+run.steps;
    $('spaceSize').textContent=fmt(frame.n)+' частиц · '+fmt(frame.grown.edges.length)+' связей';
    $('spaceAgent').textContent='Источник № '+(root+1);
    $('mapModes').hidden=$('spaceMatch').hidden=!frame.mapping||!t;
    if(frame.mapping&&t){
      const [x,y]=frame.mapping.cells[root];
      $('matchSummary').textContent=frame.mapping.exact?
        'Проверено полное совпадение. '+frame.n+' узлов сети соответствуют всем занятым чётным клеткам первых '+(frame.grown.diameter+1)+' строк.':
        'Множества адресов не совпали.';
      $('matchNode').textContent='№ '+(root+1)+' → x = '+x+', t = '+y;
      $('shellReadout').textContent=root===frame.mapping.anchors[0]?
        'Время автомата равно расстоянию от верхней вершины. На шаге '+r+
        ' впервые достигнуто узлов — '+frame.mapping.cells.filter(([,t])=>t===r).length+'.':
        'Нажмите «От вершины», чтобы сверить шаги волны со строками автомата.';
    }
    diagrams.forEach(draw);
    $('spaceDegree').textContent='Изменено связей — '+fmt(frame.changed);
    function volume(g,d){return g.volume[Math.min(g.diameter,d)]}
    const metrics=[
      ['Диаметр',g=>g.diameter],
      ['Средний путь',g=>g.mean.toFixed(2)],
      ['Средний охват V(R)',g=>volume(g,r).toFixed(2)],
      ['Рост от R до 2R',g=>r===0||2*r>g.diameter?'—':Math.log2(volume(g,2*r)/volume(g,r)).toFixed(3)]
    ];
    $('spaceTable').innerHTML=metrics.map(([label,read])=>'<tr><td>'+label+'</td>'+
      diagrams.map(k=>'<td>'+read(frame[k])+'</td>').join('')+'</tr>').join('');
    $('spaceClaim').textContent=run.probability===100?
      'При полном росте в каждой группе '+run.group+' частиц. За такт N умножается на '+run.group+
      ', а диаметр плюс один удваивается. Показатель роста семейства log₂('+run.group+') ≈ '+Math.log2(run.group).toFixed(3)+'.':
      'Вероятность роста после первого шага — '+run.probability+'%. Формула полного роста здесь не применяется.';
    $('spaceDetails').textContent=(frame.changed===0?'Контроль совпал с исходной сетью. ':'')+
      'V(R) усреднён по всем источникам. Рост равен log₂(V(2R) / V(R)). Прочерк означает нулевой радиус или выход за диаметр. На малых сетях насыщение влияет на оценку.';
  }
  function stop(){
    clearInterval(timer);timer=null;
    for(const id of ['wavePlay','growPlay'])$(id).classList.remove('subtle');
  }
  function play(type){
    const btn=$(type==='epoch'?'growPlay':'wavePlay');
    const active=btn.classList.contains('subtle');
    stop();
    if(active||!frame||busy)return;
    const slider=$(type);
    if(+slider.max===0)return;
    if(slider.value===slider.max)slider.value=0;
    btn.classList.add('subtle');
    display();
    timer=setInterval(()=>{
      slider.stepUp();
      if(type==='epoch')$('wave').value=0;
      display();
      if(slider.value===slider.max)stop();
    },type==='epoch'?750:Math.max(18,Math.min(280,4800/+slider.max)));
  }
  async function generate(){
    if(busy)return;
    stop();
    const settings={group:+$('arity').value,probability:+$('chance').value,
      steps:+$('rounds').value,seed:+$('spaceSeed').value};
    busy=true;
    for(const el of $('spaceForm').elements)el.disabled=true;
    $('spaceSize').textContent='Сборка и расчёт расстояний…';
    try{
      run=await request('space',settings);
      root=0;anchored=true;
      $('epoch').max=run.steps;$('epoch').value=run.steps;
      $('wave').max=run.frames.at(-1).grown.diameter;
      $('wave').value=Math.min(8,Math.max(1,Math.floor(+$('wave').max/6)));
      $('spaceExport').disabled=false;
    }catch(error){notify(error.message);$('spaceSize').textContent='Не удалось построить сеть'}
    finally{
      busy=false;
      for(const el of $('spaceForm').elements)el.disabled=false;
      display();
    }
  }
  function open(){
    if(ready){if(run)display();else generate();return}
    ready=true;
    $('toCells').onclick=$('toGraph').onclick=e=>{
      cellView=e.currentTarget===$('toCells');
      $('toCells').ariaPressed=String(cellView);
      $('toGraph').ariaPressed=String(!cellView);
      display();
    };
    $('spaceForm').onsubmit=e=>{e.preventDefault();generate()};
    $('arity').onchange=()=>{
      $('rounds').max=[0,0,10,6,5,4][+$('arity').value];
      $('rounds').value=$('rounds').max;
    };
    $('stochastic').onclick=()=>{
      $('chance').value=70;
      $('spaceSeed').value=Math.floor(Math.random()*2147483648);
      $('spaceForm').requestSubmit();
    };
    $('epoch').oninput=$('wave').oninput=()=>{stop();display()};
    $('growPlay').onclick=()=>play('epoch');
    $('wavePlay').onclick=()=>play('wave');
    $('anchorWave').onclick=()=>{
      stop();anchored=true;cellView=true;
      $('toCells').ariaPressed='true';$('toGraph').ariaPressed='false';
      $('wave').value=0;display();play('wave');
    };
    $('spaceExport').onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      a.download='space-'+run.group+'-'+run.probability+'-'+run.steps+'-'+run.seed+'.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    for(const key of diagrams){
      const canvas=$(key);
      canvas.onclick=e=>{
        if(!frame)return;
        anchored=false;
        const g=layouts.get(frame[key]);if(!g)return;
        let best=Infinity;
        for(let i=0;i<frame.n;i++){
          const d=(g.px[i]-e.offsetX)**2+(g.py[i]-e.offsetY)**2;
          if(d<best){best=d;root=i}
        }
        display();
      };
      new ResizeObserver(()=>{if(!$('geometry').hidden&&!$('origin').hidden)draw(key)}).observe(canvas);
    }
    generate();
  }
  return {open,stop};
})();
