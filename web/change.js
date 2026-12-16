'use strict';
const changeLab=(()=>{
  let run,ready=false,busy=false,control=false,zoom=true,series,low,high;
  const keys=['full','window'],colors=['#bc9aff','#4ee1ca'];
  const write=(id,t)=>$(id).textContent=t;
  const num=n=>n.toLocaleString('ru-RU');
  const pct=(hits,n)=>n?(100*hits/n).toFixed(1).replace('.',',')+'%':'—';
  const world=()=>control?run.control:run.bits;
  const alarms=k=>run[k][control?'controlAlerts':'alerts'];
  const events=()=>[...new Set(keys.flatMap(k=>alarms(k).map(a=>a.event)))].sort((a,b)=>a-b);

  function draw(){
    if(!run||$('changeLab').hidden||$('geometry').hidden||$('shiftReplay').hidden)return;
    const dim=setup($('shiftPlot'));if(!dim)return;
    const {w,h,c}=dim,k=+$('shiftFrame').value;
    const x=i=>43+(w-62)*(i-low)/Math.max(1,high-low), y=v=>h-32-(h-70)*v;
    c.font='12px Segoe UI, sans-serif';c.textAlign='right';
    for(let i=0;i<=4;i++){
      c.fillStyle='#b9c3df';c.fillText(i*25+'%',37,y(i/4)+4);
      c.fillStyle='#2e3650';c.fillRect(43,y(i/4),w-62,1);
    }
    const cut=x(run.cut);
    if(run.cut>=low&&run.cut<=high){
      c.fillStyle='#ffba7710';c.fillRect(cut,32,w-19-cut,h-57);
      c.fillStyle='#ffbc74';c.fillRect(cut,31,1,h-57);
      c.textAlign='center';c.fillText(control?'Без смены':'Смена закона',Math.min(w-53,Math.max(60,cut)),20);
    }
    c.fillStyle='#b9c3df';c.textAlign='left';c.fillText(num(low),43,h-8);
    c.textAlign='right';c.fillText(num(high),w-19,h-8);
    const stride=Math.max(1,Math.floor((high-low)/w/2));
    series.forEach((values,j)=>{
      c.lineWidth=j?1.8:2.7;c.strokeStyle=colors[j];c.beginPath();
      for(let i=Math.max(128,low);i<=high;i+=stride)c.lineTo(x(i),y(values[i]));
      c.stroke();
    });
    keys.forEach((key,j)=>{
      for(const {event} of alarms(key)){
        if(event<low||event>high)continue;
        c.save();c.translate(x(event),y(series[j][event]));c.rotate(Math.PI/4);
        c.fillStyle=colors[j];c.fillRect(-5,-5,10,10);
        c.lineWidth=1.5;c.strokeStyle='white';c.strokeRect(-5,-5,10,10);c.restore();
      }
    });
    c.fillStyle='#ffffff77';c.fillRect(x(k),32,1,h-57);
    if(k>=128)series.forEach((v,j)=>{
      c.fillStyle=colors[j];c.beginPath();c.arc(x(k),y(v[k]),j?3:5,0,Math.PI*2);c.fill();
    });
    const text=k<128?'Ещё нет 128 событий':series.map(v=>pct(v[k],1)).join('  /  ');
    write('shiftEvent','Событие '+num(k)+'  ·  '+text+
      (alarms('full').some(a=>a.event===k)?'  ·  тревога всей истории':'')+
      (alarms('window').some(a=>a.event===k)?'  ·  тревога окна':''));
  }
  function seek(k){
    if(zoom&&(k<low||k>high)){zoom=false;range()}
    $('shiftFrame').value=k;draw();
  }
  function range(){
    low=zoom?Math.max(1,run.cut-512):1;
    high=zoom?Math.min(world().length,run.cut+run.horizon):world().length;
    $('shiftFrame').min=low;$('shiftFrame').max=high;
    write('shiftZoom',zoom?'Вся запись':'Крупнее');
  }
  function view(isControl){
    if(!run)return;
    control=isControl;zoom=true;
    [...$('shiftModes').children].forEach((el,i)=>el.setAttribute('aria-pressed',String(!!i===control)));
    const bits=world();
    series=keys.map(key=>{
      const guesses=run[key][control?'controlPredictions':'predictions'];
      const values=new Float64Array(bits.length+1);
      let count=0;
      for(let i=0;i<bits.length;i++){
        count+=bits[i]!==guesses[i];
        if(i>=128)count-=bits[i-128]!==guesses[i-128];
        values[i+1]=count/128;
      }
      return values;
    });
    $('shiftReplay').hidden=!bits.length;
    $('shiftStatus').hidden=!!bits.length;
    write('shiftStatus','Узел не записал событий. Выберите другой узел.');
    $('shiftAlarm').disabled=!events().length;
    write('shiftCut',control?'К границе':'К смене');
    range();seek(Math.max(1,run.cut));
  }
  function report(){
    const {cut,post,firstDifference,target,full,window:short}=run;
    write('shiftCaption','№ '+run.node+' из '+run.size+' · повороты '+(run.before?'убрали':'включили'));
    write('shiftIntro','До смены узел записал '+num(cut)+' событий, после — '+num(post)+'. '+
      (firstDifference?'Первое различие с контрольной записью появилось на событии № '+num(firstDifference)+' после смены.':'На общей части двух записей различий не видно.')+
      ' Сроки ниже измерены в местных событиях после смены.');
    const delay=r=>r.delay!==null?num(r.delay):post>=run.horizon?'Пропуск':'Не замечено';
    const recover=r=>target===null?'Мало данных':r.recovery===null?'Нет серии':num(r.recovery);
    const row=(name,read)=>'<span>'+name+'</span><b>'+read(full)+'</b><b>'+read(short)+'</b>';
    $('shiftScores').innerHTML='<b>Показатель</b><b>Вся история</b><b>Окно 1 024</b>'+
      row('До тревоги',delay)+row('Пик сдвига, п. п.',r=>r.peak512===null?'—':(100*r.peak512/512).toFixed(2).replace('.',','))+
      row('До перестройки',recover)+row('Последняя ошибка',r=>r.lastError===null?'—':num(r.lastError))+
      row('Точность после смены',r=>pct(r.hits,post))+
      row('Тревоги до смены',r=>r.alerts.filter(a=>a.event<=cut).length)+row('Ложные в контроле',r=>r.controlAlerts.length);
    let note='';
    if(!post)note='После смены узел замолчал. По одним выходам он не может измерить длительность тишины.';
    else if(full.delay===null&&full.recovery!==null)note='Наблюдатель со всей историей перестроился без своевременной тревоги. Его прогноз обновляется после каждого события.'+
      (full.peak512!==null&&full.peak512<103?' Порог тревоги — 20 п. п. Максимальный сдвиг за срок проверки составил '+full.peak512+' из 512, для сигнала нужно хотя бы 103.':'');
    else if(full.delay!==null&&short.delay!==null){
      const diff=full.delay-short.delay;
      note=diff===0?'Оба наблюдателя подали сигнал одновременно.':
        (diff>0?'Окно заметило перемену':'Вся история заметила перемену')+' раньше. Разница в событиях — '+num(Math.abs(diff))+'.';
    }else note='Пропуск означает отсутствие подходящей тревоги в срок. При короткой записи полный срок проверить нельзя.';
    write('shiftFinding',note);
    write('shiftRecovery',target===null?'Для оценки перестройки нужно хотя бы 2 816 выходов после смены.':
      'Ориентир точности после смены — '+pct(target,run.tail)+'. Для подтверждения нужны три успешных блока подряд, минимум 768 событий.');
    $('shiftAlerts').replaceChildren();
    for(const [key,name] of [['full','Вся история'],['window','Окно']]){
      for(const [field,title] of [['alerts','со сменой'],['controlAlerts','без смены']]){
        const p=document.createElement('p');
        p.textContent=name+', '+title+' · '+(run[key][field].map(a=>'№ '+num(a.event)+' ('+pct(a.past,512)+' → '+pct(a.recent,128)+')').join(', ')||'нет тревог');
        $('shiftAlerts').append(p);
      }
    }
    $('shiftReport').hidden=false;$('shiftSave').disabled=false;view(false);
  }
  async function generate(){
    if(busy)return;
    busy=true;
    const settings={size:+$('shiftSize').value,node:+$('shiftNode').value,rounds:+$('shiftRounds').value,
      before:$('shiftLaw').value==='off',reverse:$('shiftOrder').value==='reverse'};
    const controls=[...$('shiftForm').elements,$('shiftMiss')];controls.forEach(el=>el.disabled=true);
    $('shiftSave').disabled=true;$('shiftReplay').hidden=true;$('shiftReport').hidden=true;
    $('shiftStatus').hidden=false;write('shiftStatus','Идёт опыт…');write('shiftCaption','');
    try{run=await request('change',settings);report()}
    catch(e){run=null;write('shiftStatus',e.message)}
    finally{busy=false;controls.forEach(el=>el.disabled=false)}
  }
  function open(){
    if(ready){if(run)draw();else generate();return}
    ready=true;
    $('shiftSize').onchange=()=>{
      $('shiftNode').max=$('shiftSize').value;
      $('shiftNode').value=Math.min(+$('shiftNode').value,+$('shiftSize').value);
    };
    $('shiftForm').onsubmit=e=>{e.preventDefault();generate()};
    $('shiftMiss').onclick=()=>{
      $('shiftForm').reset();$('shiftNode').max=27;$('shiftNode').value=1;$('shiftLaw').value='off';generate();
    };
    $('shiftZoom').onclick=()=>{zoom=!zoom;range();draw()};
    $('shiftCut').onclick=()=>seek(Math.max(1,run.cut));
    $('shiftFrame').oninput=draw;
    $('shiftAlarm').onclick=()=>{
      const ticks=events();seek(ticks.find(t=>t>+$('shiftFrame').value)||ticks[0]);
    };
    $('shiftPlot').onclick=e=>seek(Math.max(low,Math.min(high,Math.round(low+(e.offsetX-43)*(high-low)/($('shiftPlot').clientWidth-62)))));
    [...$('shiftModes').children].forEach((button,j)=>button.onclick=()=>view(!!j));
    $('shiftSave').onclick=()=>{
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([JSON.stringify(run)],{type:'application/json'}));
      link.download=['change',run.size,run.node,run.before?'off':'on',run.reverse?'rev':'fwd',run.rounds].join('-')+'.json';
      link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    };
    new ResizeObserver(draw).observe($('shiftPlot'));generate();
  }
  return {open};
})();
