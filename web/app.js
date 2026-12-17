'use strict';
const $ = id => document.getElementById(id);
const paths = {
  workspace:'M3 5h6v5H3zM15 5h6v5h-6zM9 15h6v5H9zM6 10v2h12v-2m-6 2v3',
  chemistry:'M9 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0M21 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0M15 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0M8 9l3 6m5-5-3 5M9 6l6 1',
  cube:'M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10',
  layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  lab:'M9 3h6M10 3v7L4 20q0 1 1 1h14q1 0 1-1l-6-10V3M8 14h8',
  dna:'M4 3c0 10 16 8 16 18M20 3C20 13 4 11 4 21M5 6h14M5 18h14M8 9h8M8 15h8',
  grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  star:'m12 2 3 6.4 7 1-5 5 1.2 7-6.2-3.3-6.2 3.3 1.2-7-5-5 7-1z',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 5 2l-2 2v1M12 17v.2',
  down:'m6 9 6 6 6-6', link:'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2',
  dice:'M6 3h12q3 0 3 3v12q0 3-3 3H6q-3 0-3-3V6q0-3 3-3M8 8v.4M16 8v.4M8 16v.4M16 16v.4M12 12v.4',
  sliders:'M3 7h3m5 0h10M3 17h10m5 0h3M6 7a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M13 17a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0',
  reset:'M3 11a9 9 0 1 1 2 7M3 5v6h6',copy:'M9 9h12v12H9zM5 15H3V3h12v2',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',expand:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
  play:'M7 4v16l13-8z',pause:'M8 5v14M16 5v14',prev:'M6 5v14m12-14L8 12l10 7z',next:'M18 5v14M6 5l10 7-10 7z',
  chart:'M3 13h4l3-9 4 16 3-9h4',close:'M6 6l12 12M6 18 18 6',arrow:'M3 12h17m-5-5 5 5-5 5'
};
function icon(name) {
  return `<svg width="18" height="18" viewBox="0 0 24 24" fill="${name==='play'?'currentColor':'none'}" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
}
document.querySelectorAll('[data-i]').forEach(el => el.insertAdjacentHTML('afterbegin',icon(el.dataset.i)));
const presets = [
  {name:'Троичный каскад',code:'48480804-48480804',seed:'1',ticks:81},
  {name:'Резонанс',code:'48407003-56474031',seed:'12',ticks:128},
  {name:'Переплетение',code:'48486524-43470801',seed:'121',ticks:80},
  {name:'Правая грань',code:'61787116-34161476',seed:'1',ticks:96},
  {name:'Наклон',code:'00440000-10400000',seed:'1',ticks:127},
  binary('033-130','111','Двоичные копии',64),
  binary('210-210','10101010100101','Аннигиляция',12),
  binary('132-210','1','Волна',64)
];
function binary(id,seed,name,ticks=48){
  const code=id.split('-').map(part=>{
    const out=Array(8).fill(0);
    [...part].forEach((v,i)=>out[[0,2,3][i]]=[0,1,3,4][Number(v)]);
    return out.join('');
  }).join('-');
  return {name:name||'Мир '+id,code,seed,ticks};
}
let world, original, frames=[], counts=[], current=0, layer=0, playing, revision=0, valid=false, notifyTimer;
const fmt=n=>n.toLocaleString('ru-RU');
const form=$('config').elements;
const goals={balance:'Среднее пяти признаков с равными весами.',memory:'Сохраняются ли различия, если заменить одну начальную частицу?',structure:'Много ли отдельных групп частиц разделено пустотой?',surprise:'Ищем сжимаемые узоры с труднопредсказуемым числом частиц.'};
function notify(message){
  $('toast').textContent=message;
  $('toast').hidden=false;
  clearTimeout(notifyTimer);
  notifyTimer=setTimeout(()=>$('toast').hidden=true,3200);
}
async function request(path,data){
  let res;
  try{
    res=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  }catch{ $('online').className='off'; $('online').textContent='Нет связи'; throw Error('Нет связи с лабораторией. Проверьте запуск lab.py.'); }
  $('online').className=''; $('online').textContent='Локально';
  const json=await res.json();
  if(!res.ok) throw Error(json.error||'Ошибка запроса');
  return json;
}
function modal(title,html){
  $('modalTitle').textContent=title;
  $('modalBody').innerHTML=html;
  $('dialog').showModal();
}
$('help').onclick=$('explain').onclick=()=>modal('Как устроена лаборатория',`
<p>Время идёт сверху вниз. Каждая строка — один такт. Фиолетовые клетки обозначают 1, мятные — 2, тёмные — пустоту. Нажмите на строку, чтобы перейти к этому такту.</p>
<p>Правило меняет соседние пары. Сначала работают пары 0 и 1, 2 и 3, затем 1 и 2, 3 и 4. Первый символ начальной строки имеет индекс 0. Слева и справа есть запас пустых клеток.</p>
<p>Нажмите на выходную пару, чтобы изменить её. Цифры кода задают выходы для 01, 02, 10, 11, 12, 20, 21, 22. Например, цифра 5 означает 12 в троичной записи. Пара 00 всегда остаётся пустой.</p>
<p>Выберите готовый мир в заголовке. В разделе «Эволюция» можно вывести потомков этого мира. Нажмите «Взять настройки» для повтора поиска. «Избранное» хранится только в этом браузере.</p>`);
function pair(n){
  return `<span class="pair"><i class="n${Math.floor(n/3)}"></i><i class="n${n%3}"></i></span>`;
}
function rules(){
  $('first').classList.toggle('active',layer===0);
  $('second').classList.toggle('active',layer===1);
  $('rules').replaceChildren();
  [...world.code.split('-')[layer]].forEach((v,i)=>{
    const el=document.createElement('div');
    el.className='rule';
    const name=(i+1).toString(3).padStart(2,'0');
    el.innerHTML=pair(i+1)+icon('arrow')+`<button title="${name} → ${(+v).toString(3).padStart(2,'0')}">${pair(+v)}</button>`;
    el.querySelector('button').onclick=()=>{
      modal('Новый выход для '+name,'<div id="choices"></div>');
      for(let j=0;j<9;j++){
        const option=document.createElement('button');
        option.type='button';
        option.innerHTML=pair(j)+j.toString(3).padStart(2,'0');
        if(+v===j) option.className='subtle';
        option.onclick=()=>{
          const chars=[...world.code]; chars[i+layer*9]=j;
          $('code').value=chars.join(''); $('dialog').close(); edit();
        };
        $('choices').append(option);
      }
    };
    $('rules').append(el);
  });
}
$('first').onclick=()=>{layer=0;rules()};
$('second').onclick=()=>{layer=1;rules()};
function setForm(w){
  form.code.value=w.code;form.seed.value=w.seed;
}
function load(w){
  original={...w};layer=0;
  $('code').value=w.code;$('seed').value=w.seed;
  $('ticks').value=$('tickText').value=w.ticks;
  $('presets').hidden=true;
  edit();
}
function edit(){
  pause();
  valid=false;
  const token=++revision;
  const code=$('code').value.trim(),seed=$('seed').value.trim(),ticks=+$('tickText').value;
  $('ticks').value=ticks;
  const msg=!/^[0-8]{8}-[0-8]{8}$/.test(code)?'Введите 8 цифр от 0 до 8, дефис и ещё 8 цифр.':
    !/^[012]{1,48}$/.test(seed)||!/[12]/.test(seed)?'Нужны цифры 0, 1, 2 и хотя бы одна частица.':
    !Number.isInteger(ticks)||ticks<1||ticks>256?'Выберите от 1 до 256 тактов.':'';
  $('validation').textContent=msg;
  for(const id of ['save','branch','share','copy','png','csv','probe','prove']) $(id).disabled=!!msg;
  $('proofResult').innerHTML='<p>Поиск замкнутых таблиц и законов роста на степенях двойки.</p>';
  $('points').replaceChildren();
  $('finding').textContent='Поиск линейного роста на тактах, которые являются степенями 2 или 3.';
  if(msg)return;
  world={code,seed,ticks,name:code===original.code&&seed===original.seed?original.name:'Свой мир'};
  $('title').firstElementChild.textContent=world.name;
  Array.from($('seeds').children).forEach(b=>b.classList.toggle('active',b.textContent===seed));
  rules();setForm(world);
  request('sim',{code,seed,ticks}).then(rows=>{
    if(token!==revision)return;
    frames=rows;
    counts=frames.map(row=>[...row].reduce((a,c)=>{a[c]++;return a},[0,0,0]));
    $('frame').max=ticks;
    valid=true;
    seek(ticks);
  }).catch(e=>{if(token===revision)$('validation').textContent=e.message});
}
$('probe').onclick=async()=>{
  const token=revision;
  $('probe').disabled=true;
  try{
    const laws=await request('probe',{code:world.code,seed:world.seed});
    if(token!==revision)return;
    $('points').replaceChildren();
    $('finding').textContent=laws.length?
      'Совпадения на выбранных тактах. Первые две точки задают прямую. Остальные проверяют её. Нажмите на доступный такт для перехода.':
      'Линейного роста на степенях 2 или 3 не найдено. Другие зависимости возможны.';
    for(const law of laws){
      const {base,slope,intercept,ticks}=law;
      const title=document.createElement('strong');
      const extra=intercept===0?'':(intercept>0?' + ':' − ')+Math.abs(intercept);
      title.textContent='N(t) = '+(slope===1?'':slope)+'t'+extra+'   ·   t = '+base+'ⁿ';
      const row=document.createElement('div');row.className='chips';row.style.flexWrap='wrap';
      for(const t of ticks){
        const b=document.createElement('button');b.textContent=t;b.title='Частиц — '+(slope*t+intercept);
        b.disabled=t>world.ticks;b.onclick=()=>{pause();seek(t)};
        row.append(b);
      }
      $('points').append(title,row);
    }
  }catch(e){notify(e.message)}finally{if(token===revision)$('probe').disabled=false}
};
for(const id of ['code','seed','tickText']) $(id).oninput=edit;
$('ticks').oninput=()=>{$('tickText').value=$('ticks').value;edit()};
['1','12','111','121','10201'].forEach(s=>{
  const b=document.createElement('button');b.textContent=s;
  b.onclick=()=>{$('seed').value=s;edit()};$('seeds').append(b);
});
$('title').onclick=()=>$('presets').hidden=!$('presets').hidden;
presets.forEach(w=>{
  const b=document.createElement('button');b.textContent=w.name;b.onclick=()=>load(w);
  $('presets').append(b);
});
document.addEventListener('click',e=>{if(!e.target.closest('.picker'))$('presets').hidden=true});
$('reset').onclick=()=>load(original);
$('random').onclick=()=>{const digits=()=>Array.from({length:8},()=>Math.floor(Math.random()*9)).join('');
  load({name:'Случайный мир',code:digits()+'-'+digits(),seed:world.seed,ticks:world.ticks})};
async function copy(s){
  try{await navigator.clipboard.writeText(s);notify('Скопировано')}catch{prompt('Скопируйте текст',s)}
}
$('copy').onclick=()=>copy(world.code);
$('share').onclick=()=>copy(location.origin+'/#lab/'+[world.code,world.seed,world.ticks].join('/'));
$('branch').onclick=()=>{setForm(world);location.hash='evo'};
function setup(canvas){
  const w=canvas.clientWidth,h=canvas.clientHeight,d=window.devicePixelRatio||1;
  if(!w||!h)return;
  canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);
  const c=canvas.getContext('2d');c.scale(d,d);
  return {c,w,h};
}
const colors=['#101425','#ad8aff','#47e2c6'];
let bounds;
function draw(canvas,rows,until=rows.length-1,main=false){
  const dims=setup(canvas);
  if(!dims||!rows.length)return;
  const {c,w,h}=dims;
  c.fillStyle=colors[0];c.fillRect(0,0,w,h);
  const pad=main?14:3;
  const dx=Math.min((w-pad*2)/rows[0].length,(h-pad*2)/rows.length*2.5);
  const dy=Math.min((h-pad*2)/rows.length,dx*2.15);
  const x0=(w-dx*rows[0].length)/2,y0=(h-dy*rows.length)/2;
  if(main){
    bounds={x0,y0,dx,dy};
    if($('grid').ariaPressed==='true'){
      c.fillStyle='#252b40';
      for(let x=w/2%22;x<w;x+=22)for(let y=6;y<h;y+=22)c.fillRect(x,y,1.3,1.3);
    }
  }
  const gap=main&&dx>3&&dy>3?.55:0;
  for(let y=0;y<=until;y++){
    const row=rows[y];
    for(let x=0;x<row.length;x++){
      if(row[x]==='0')continue;
      c.fillStyle=colors[row[x]];
      c.fillRect(x0+x*dx,y0+y*dy,dx-gap,dy-gap);
    }
  }
  if(main&&until<rows.length-1){
    c.fillStyle='#b9a7ff88';c.fillRect(0,y0+dy*(until+1),w,1);
  }
}
function graph(){
  const dims=setup($('graph'));if(!dims||!counts.length)return;
  const {c,w,h}=dims, values=counts.map(r=>r[1]+r[2]),max=Math.max(...values);
  const step=w/(values.length-1);
  c.beginPath();values.forEach((v,i)=>c.lineTo(step*i,h-3-(h-6)*v/max));
  c.strokeStyle='#815de9';c.lineWidth=1.6;c.stroke();
  const g=c.createLinearGradient(0,0,0,h);g.addColorStop(0,'#a087ff72');g.addColorStop(1,'#a087ff0a');
  c.lineTo(w,h);c.lineTo(0,h);c.fillStyle=g;c.fill();
  c.fillStyle='#6647d9';c.fillRect(current*step,0,1,h);
}
function seek(t){
  if(!frames.length)return;
  current=Math.min(frames.length-1,Math.max(0,t));
  $('frame').value=current;
  $('time').textContent=current+' / '+(frames.length-1);
  const values=counts.slice(0,current+1).map(a=>a[1]+a[2]);
  $('population').textContent=fmt(values.at(-1));$('peak').textContent=fmt(Math.max(...values));
  $('total').textContent=fmt(values.reduce((a,b)=>a+b));
  draw($('canvas'),frames,current,true);graph();
}
function pause(){
  clearInterval(playing);playing=null;$('play').innerHTML=icon('play');$('play').title='Воспроизвести';
}
function play(){
  if(playing)return pause();
  if(current===frames.length-1)seek(0);
  $('play').innerHTML=icon('pause');$('play').title='Пауза';
  playing=setInterval(()=>{seek(current+1);if(current>=frames.length-1)pause()},110/parseFloat($('speed').value));
}
$('speed').onchange=()=>{if(playing){pause();play()}};
$('play').onclick=play;
$('next').onclick=()=>{pause();seek(current+1)};
$('prev').onclick=()=>{pause();seek(current-1)};
$('rewind').onclick=()=>{pause();seek(0)};
$('frame').oninput=e=>{pause();seek(+e.target.value)};
$('grid').onclick=()=>{$('grid').ariaPressed=String($('grid').ariaPressed!=='true');seek(current)};
$('expand').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('visual').requestFullscreen();
$('canvas').onmousemove=e=>{
  if(!bounds)return;
  const t=Math.floor((e.offsetY-bounds.y0)/bounds.dy);
  $('tip').hidden=!counts[t];
  if(!counts[t])return;
  $('tip').style.left=Math.max(0,Math.min(e.offsetX+12,$('canvas').clientWidth-210))+'px';
  $('tip').style.top=Math.max(0,e.offsetY-35)+'px';
  $('tip').textContent=`Такт ${t}  ·  1 → ${counts[t][1]}   ·  2 → ${counts[t][2]}`;
};
$('canvas').onmouseleave=()=>$('tip').hidden=true;
$('canvas').onclick=e=>{if(bounds){pause();seek(Math.floor((e.offsetY-bounds.y0)/bounds.dy))}};
$('graph').onclick=e=>{pause();seek(Math.round(e.offsetX/$('graph').clientWidth*(frames.length-1)))};
new ResizeObserver(()=>seek(current)).observe($('canvas'));
function download(href,ext){
  const a=document.createElement('a');a.href=href;a.download=world.code+'_'+world.seed+'.'+ext;a.click();
}
$('png').onclick=()=>download($('canvas').toDataURL(),'png');
$('csv').onclick=()=>download('data:text/csv;charset=utf-8,'+encodeURIComponent('tick,type1,type2,total\n'+counts.map(([,a,b],i)=>[i,a,b,a+b].join(',')).join('\n')),'csv');

function saved(){return JSON.parse(localStorage.getItem('atomathic.saved')||'[]')}
function store(items){localStorage.setItem('atomathic.saved',JSON.stringify(items))}
$('save').onclick=()=>{
  if(!valid)return;
  modal('Сохранить в избранное','<label>Название<input id="name" maxlength="64" required></label><button type="button" class="primary full" id="confirm">Сохранить</button>');
  $('name').value=world.name;$('name').select();
  $('name').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();$('confirm').click()}};
  $('confirm').onclick=()=>{
    const name=$('name').value.trim();if(!name)return;
    const items=saved();
    items.unshift({...world,name,id:crypto.randomUUID()});
    store(items);$('dialog').close();notify('Мир сохранён в этом браузере');
  };
};
function openWorld(w){
  load(w);location.hash='lab';window.scrollTo(0,0);
}
function tile(parent,w,detail=''){
  const card=document.createElement('article');
  card.className='card tile';
  card.innerHTML=`<button class="preview" title="Открыть в лаборатории"><canvas></canvas></button><div class="body"><div class="row"><strong></strong></div><div class="mono"></div>${detail}<button class="full subtle">Открыть в лаборатории</button></div>`;
  card.querySelector('strong').textContent=w.name;
  card.querySelector('.mono').textContent=w.code;
  card.querySelectorAll('button').forEach(b=>b.onclick=()=>openWorld(w));
  if(w.id){
    const remove=document.createElement('button');remove.className='icon';remove.title='Удалить из избранного';remove.innerHTML=icon('close');
    remove.onclick=()=>{if(confirm('Убрать мир из избранного?')){store(saved().filter(x=>x.id!==w.id));favorites()}};
    card.querySelector('.row').append(remove);
  }
  parent.append(card);
  const canvas=card.querySelector('canvas');
  request('sim',{code:w.code,seed:w.seed,ticks:Math.min(w.ticks,48)}).then(rows=>{
    if(card.isConnected) draw(canvas,rows);
  }).catch(e=>notify(e.message));
}
function favorites(){
  const list=saved();$('favorites').replaceChildren();
  if(!list.length)$('favorites').innerHTML='<p>Сохраните мир в лаборатории, чтобы вернуться к нему в этом браузере.</p>';
  list.forEach(w=>tile($('favorites'),w));
}
let selected='',runList=[],lastReport='',poll=0;
form.goal.onchange=()=>$('goalInfo').textContent=goals[form.goal.value];
form.goal.onchange();
$('reroll').onclick=()=>form.rng_seed.value=Math.floor(Math.random()*2147483648);
$('config').onsubmit=async e=>{
  e.preventDefault();
  const values=Object.fromEntries(new FormData(e.target));
  for(const key of ['population','generations','mutation','rng_seed'])values[key]=+values[key];
  try{
    selected=(await request('start',values)).id;await refresh();
  }catch(err){notify(err.message)}
};
$('runs').onchange=()=>{selected=$('runs').value;report()};
$('repeat').onclick=()=>{
  const run=runList.find(r=>r.id===selected);if(!run)return;
  Object.entries(run.settings).forEach(([k,v])=>form[k].value=v);
  form.goal.onchange();notify('Настройки загружены');
};
$('refresh').onclick=()=>refresh();
async function refresh(){
  const token=++poll;
  try{
    const list=await request('runs');
    if(token!==poll)return;
    runList=list;
    if(!list.some(r=>r.id===selected))selected=list[0]?.id||'';
    const ids=list.map(r=>r.id).join();
    if($('runs').dataset.ids!==ids){
      $('runs').dataset.ids=ids;
      $('runs').replaceChildren(...list.map(r=>new Option(
        new Date(r.created*1000).toLocaleString('ru-RU')+'  ·  '+r.source+'  ·  '+r.settings.code+'  ·  '+r.id.slice(0,6),r.id)));
    }
    $('runs').value=selected;report();
  }catch(err){notify(err.message)}
}
function report(){
  const r=runList.find(r=>r.id===selected);
  $('repeat').disabled=!r;
  $('runs').hidden=!r;
  if(!r){
    $('progress').innerHTML='<p>Выберите параметры и запустите поиск. Здесь появятся лучшие миры поколения.</p>';
    $('leaders').replaceChildren();return;
  }
  const key=r.id+r.status+r.generation;
  if(key===lastReport)return;
  lastReport=key;
  const s=r.settings;
  const statuses={running:'Поиск идёт',done:'Завершён',error:'Ошибка',stopped:'Остановлен',interrupted:'Прерван'};
  const goal=Array.from(form.goal.options).find(o=>o.value===s.goal).text;
  $('progress').innerHTML=`<div class="row"><strong>${statuses[r.status]} · ${r.generation} / ${s.generations}</strong>${r.canStop?'<button id="stop" class="small">Остановить</button>':''}</div>
  <progress max="${s.generations}" value="${r.generation}"></progress>
  <p>${goal} · Начало ${s.seed} · Популяция ${s.population} · Мутация ${s.mutation}% · Повтор ${s.rng_seed}</p>
  <p>Проверено правил — ${fmt(r.evaluated||0)} ${r.history.length?' · Лучший балл от '+r.history[0]+' до '+r.history.at(-1):''}</p>`;
  if($('stop'))$('stop').onclick=async()=>{try{await request('stop',{id:r.id});await refresh()}catch(e){notify(e.message)}};
  $('leaders').replaceChildren();
  r.leaders.forEach((v,i)=>{
    const m=v.metrics;
    tile($('leaders'),{code:v.code,name:'№ '+(i+1)+' · '+v.score.toFixed(2)+' балла',seed:s.seed,ticks:48},
    `<p>Сложность ${m.complexity} · Память ${m.memory}<br>Структуры ${m.structure} · Живучесть ${m.survival}<br>Неожиданность ${m.surprise}</p>`);
  });
}
setInterval(()=>{if(!$('evo').hidden&&!document.hidden)refresh()},1100);
let atlas=[],page=0;
async function showAtlas(){
  $('collection').replaceChildren();presets.forEach(w=>tile($('collection'),w));
  if(!atlas.length){
    const resp=await fetch('/worlds.csv');
    if(!resp.ok)throw Error('Атлас не загружен');
    atlas=(await resp.text()).trim().split(/\r?\n/).slice(1).map(l=>l.split(','));
  }
  table();
}
function table(){
  const match={all:()=>true,rev:r=>r[5]==='1',sub:r=>r[7]==='1:1:-2',rep:r=>!!r[12],cycle:r=>r[3]==='60'};
  const data=atlas.filter(r=>r[0].includes($('search').value.trim())&&match[$('filter').value](r));
  $('found').textContent='Найдено '+fmt(data.length);
  $('results').replaceChildren();
  data.slice(page*12,page*12+12).forEach(r=>{
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${r[0]}</td><td>${r[3]}</td><td>${r[2]}</td><td>${r[5]==='1'?'Да':'Нет'}</td><td><button class="small">Открыть</button></td>`;
    tr.querySelector('button').onclick=()=>{
      const seed=r[7]==='1:1:-2'?'10101010100101':r[12]?'111':'1';
      openWorld(binary(r[0],seed));
      notify('На открытой ленте. Код переведён в троичные пары.');
    };
    $('results').append(tr);
  });
  $('page').textContent=(data.length?page+1:0)+' / '+Math.ceil(data.length/12);
  $('before').disabled=!page;$('after').disabled=(page+1)*12>=data.length;
}
$('search').oninput=$('filter').onchange=()=>{page=0;table()};
$('before').onclick=()=>{page--;table()};
$('after').onclick=()=>{page++;table()};
// R618. Enumerate multiplicities of the six directed handoffs.
function workspaceAllocations(draft, review, change, contact) {
  const links = [[0,1],[0,2],[1,0],[1,2],[2,0],[2,1]];
  const counts = [];
  let peak = Infinity, winners = [];
  function visit(index, left) {
    if(index < links.length - 1) {
      for(let n=left; n>=0; n--) {
        counts[index]=n;
        visit(index+1,left-n);
      }
      return;
    }
    counts[index]=left;
    const people = [0,1,2].map(()=>({drafted:0, reviewed:0, peers:new Set()}));
    const transfers = [];
    links.forEach(([a,b],j)=>{
      const n=counts[j];
      if(!n)return;
      people[a].drafted+=n;
      people[b].reviewed+=n;
      people[a].peers.add(b);
      people[b].peers.add(a);
      transfers.push([a,b,n]);
    });
    for(const p of people){
      p.parts=[p.drafted*draft,p.reviewed*review,p.drafted && p.reviewed ? 2*change : 0,p.peers.size*contact];
      p.minutes=p.parts.reduce((s,n)=>s+n,0);
    }
    const cost=Math.max(...people.map(p=>p.minutes));
    if(cost<peak){peak=cost;winners=[]}
    if(cost===peak)winners.push({people,transfers});
  }
  visit(0,6);
  return {peak,winners};
}

// R621–628. Three people, fixed authors, routing only at review arrival.
function workspaceQueue(rule, delay, cost, threshold, returned, late, assignments=[]){
  const free = [0,0,0], role = [-1,-1,-1];
  if(late >= 0) free[late] = delay;
  const reviews = Array(6).fill(1);
  const pending = reviews.map((_,j)=>[0,j,0]);
  while(pending.length){
    pending.sort((a,b)=>a[0]-b[0] || a[1]-b[1]);
    const [ready,j,stage] = pending.shift();
    const author = j<3 ? 0 : 2;
    const review = stage%2;
    let who = review ? reviews[j] : author, overhead = 0;
    const wait = i=>Math.max(0, free[i]-ready);
    const setup = i=>role[i]===0 ? 8 : 0;
    if(review && rule!=='fixed'){
      const alt = 3-author-who;
      const change = rule==='manual' ? stage===1 && assignments.includes(j) :
        rule==='paired' ? stage===1 && late===1 && delay>=22+cost && (j===0 || j===3) :
        rule==='signal' ? wait(who)>=threshold :
        wait(who)-wait(alt)+(rule==='finish' ? setup(who)-setup(alt) : 0)>cost;
      if(change){
        who = reviews[j] = alt;
        overhead = cost;
      }
    }
    const changeRole = role[who]!==-1 && role[who]!==review;
    free[who] = ready+wait(who)+(changeRole?8:0)+overhead+[8,6,12,6][stage];
    role[who] = review;
    if(stage < (returned===j ? 3 : 1)) pending.push([free[who],j,stage+1]);
  }
  return Math.max(...free.filter((_,i)=>role[i]!==-1));
}

function showQueue(){
  const rules = [
    ['fixed','Закреплённая проверка','Все результаты проверяет Б.'],
    ['wait','Короче ожидание','Передать, если разница в ожидании больше цены передачи.'],
    ['finish','Раньше закончит','Учитываем ожидание, передачу контекста и смену роли. При равном сроке оставляем у текущего проверяющего.'],
    ['signal','Один сигнал','Передать, когда ожидание у назначенного проверяющего достигло порога. Очередь коллеги не запрашиваем.'],
    ['paired','Парный обмен','Если Б заранее сообщает об опоздании хотя бы на 22 минуты плюс цена одной передачи, А и В проверяют первые работы друг друга. Остальные проверяет Б.']
  ];
  let selected=3;
  const inputs=[...document.querySelectorAll('#wsQueue input')];
  function update(){
    inputs.forEach(input=>input.previousElementSibling.value=input.value);
    const args=inputs.map(input=>+input.value);
    const values=rules.map(([rule])=>Array.from({length:28},(_,i)=>
      workspaceQueue(rule,...args,i%7-1,Math.floor(i/7)-1)));
    const peaks=values.map(times=>Math.max(...times));
    const max=Math.max(...peaks);
    $('wsRules').innerHTML=rules.map(([,name],i)=>
      '<button aria-pressed="'+(i===selected)+'"><span>'+name+'</span><i style="width:'+100*peaks[i]/max+'%"></i><b>'+peaks[i]+' мин</b></button>').join('');
    $('wsRules').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
      selected=i;
      update();
      $('wsRules').children[i].focus({preventScroll:true});
    });
    $('wsRuleInfo').textContent=rules[selected][2];
    let html='<div></div>'+['–',1,2,3,4,5,6].map(n=>'<b>'+n+'</b>').join('');
    let faster=0,slower=0;
    values[selected].forEach((t,i)=>{
      if(i%7===0)html+='<b>'+['–','А','Б','В'][i/7]+'</b>';
      const d=t-values[0][i];
      if(d<0)faster++;
      if(d>0)slower++;
      html+='<span class="'+(d<0?'wsFast':d>0?'wsSlow':'')+'" title="Без передачи '+values[0][i]+' мин">'+t+(d<0?'↓':d>0?'↑':'')+'</span>';
    });
    $('wsMatrix').innerHTML=html;
    $('wsDelta').textContent='Быстрее в '+faster+' из 28 · Медленнее в '+slower+' · Без изменений в '+(28-faster-slower);
  }
  inputs.forEach(input=>input.oninput=update);
  document.querySelectorAll('[data-queue]').forEach(button=>button.onclick=()=>{
    const preset=button.dataset.queue.split(',');
    inputs.forEach((input,i)=>input.value=preset[i]);
    selected=button.hasAttribute('data-paired') ? 4 : 3;
    update();
  });
  const first=$('wsFirst'), fifth=$('wsFifth');
  function replay(){
    const jobs=[];
    if(first.getAttribute('aria-pressed')==='true')jobs.push(0);
    if(fifth.getAttribute('aria-pressed')==='true')jobs.push(4);
    const time=workspaceQueue('manual',23,0,18,0,1,jobs);
    $('wsJoint').textContent=time+' мин · '+(time===64 ? 'как у агентов' :
      'на '+Math.abs(time-64)+' мин '+(time<64?'быстрее':'медленнее'));
  }
  for(const button of [first,fifth])button.onclick=()=>{
    button.setAttribute('aria-pressed',String(button.getAttribute('aria-pressed')!=='true'));
    replay();
  };
  replay();
  update();
}

// R630. For each fixed listener mask keep the cheapest sender action.
const protocolCache=new Map();
function protocolOutcomes(delay){
  if(!protocolCache.has(delay)){
    const times=Array.from({length:64},(_,mask)=>{
      const jobs=[0,1,2,3,4,5].filter(j=>mask & (1<<j));
      const duration=r=>workspaceQueue('manual',delay,0,18,r,1,jobs);
      return [duration(-1),[0,1,2,3,4,5].reduce((s,j)=>s+duration(j),0)];
    });
    protocolCache.set(delay,times);
  }
  return protocolCache.get(delay);
}

function workspaceProtocol(limit,price,priority,cleanWeight){
  // Whole seconds, with a common denominator for both possible priorities.
  const scale=2*(cleanWeight+6), rows=[];
  let director=0;
  for(let d=10;d<=limit;d++){
    const outcomes=protocolOutcomes(d);
    const sum=([clean,repairs])=>clean*cleanWeight+repairs;
    const row=Array.from({length:8},(_,b)=>{
      let total=Infinity, action=0;
      for(let a=0;a<8;a++){
        const x=sum(outcomes[a+8*b]), y=sum(outcomes[b+8*a]);
        const score=60*(priority==='A'?2*x:priority==='V'?2*y:x+y);
        if(score<total){total=score;action=a}
      }
      return {total,action};
    });
    const min=Math.min(...row.map(v=>v.total));
    director+=min;
    const optimal=row.reduce((m,v,b)=>v.total===min?m|(1<<b):m,0);
    rows.push({row,optimal});
  }
  let silent=Infinity, best=Infinity, choices=[];
  for(let quiet=0;quiet<8;quiet++){
    silent=Math.min(silent,rows.reduce((s,r)=>s+r.row[quiet].total,0));
    for(let sent=0;sent<8;sent++){
      let score=0;
      const plan=rows.map(({row})=>{
        const bit=row[sent].total+price*scale<row[quiet].total;
        const b=bit?sent:quiet;
        score+=row[b].total+(bit?price*scale:0);
        return {bit,a:row[b].action,b};
      });
      if(score<best){best=score;choices=plan}
    }
  }
  let symbols=8;
  for(let set=1;set<256;set++){
    if(rows.every(r=>r.optimal & set))symbols=Math.min(symbols,set.toString(2).split('1').length-1);
  }
  const n=scale*rows.length;
  return {silent:silent/n,best:best/n,director:director/n,choices,symbols};
}

function showProtocol(){
  const limit=$('wsLimit'),price=$('wsPrice'),priority=$('wsPriority'),risk=$('wsRisk');
  let delay=16;
  const number=v=>v.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2});
  const checks=(mask,start)=>[0,1,2].filter(j=>mask & (1<<j)).map(j=>j+start).join(', ')||'нет';
  function update(){
    delay=Math.min(delay,+limit.value);
    limit.previousElementSibling.value=limit.value+' мин';
    price.previousElementSibling.value=price.value+' с';
    const plan=workspaceProtocol(+limit.value,+price.value,priority.value,+risk.value);
    $('wsSaving').textContent=number(plan.silent-plan.best)+' с';
    $('wsTimes').innerHTML=[['Без связи',plan.silent],['С правом сигнала',plan.best],['Диспетчер',plan.director]]
      .map(([name,t])=>'<span>'+name+'<b>'+number(t/60)+' мин</b></span>').join('');
    $('wsAlphabet').textContent='Минимум при бесплатной связи для среднего срока диспетчера — '+plan.symbols+
      '. Молчание тоже считается. Сейчас для выбора доступны два варианта.';
    const strip=$('wsSignals');
    strip.replaceChildren();
    function select(d){
      delay=d;
      const item=plan.choices[d-10];
      Array.from(strip.children).forEach((b,i)=>b.setAttribute('aria-pressed',String(i+10===d)));
      $('wsAction').textContent=d+' мин · '+(item.bit?'А посылает сигнал.':'А молчит.')+
        ' Задачи на проверке у А — '+checks(item.b,4)+'. У В — '+checks(item.a,1)+'. Остальные у Б.';
    }
    plan.choices.forEach(({bit},i)=>{
      const button=document.createElement('button');
      button.textContent=i+10;
      button.setAttribute('aria-label',(i+10)+' мин, '+(bit?'сигнал':'молчание'));
      button.classList.toggle('wsSent',bit);
      button.onclick=()=>select(i+10);
      strip.append(button);
    });
    select(delay);
  }
  for(const field of [limit,price,priority,risk])field.oninput=update;
  function preset(d){
    limit.value=d;price.value=0;priority.value='A';risk.value=1;delay=d===24?16:d;
    update();
  }
  $('wsDefault').onclick=()=>preset(24);
  $('wsLong').onclick=()=>preset(51);
  update();
}

// R638–641. Replay the frozen receivers on the very same message.
const neuralColors=['#64748b','#9c5187','#ad5d24','#078473','#6947e9','#3275b7','#b66c11','#ba4168'];
const neuralJobs=mask=>[0,1,2].filter(j=>mask & (1<<j));
function neuralRead(net,[x,y]){
  const scores=net.bias.map((c,i)=>c+x*net.receiver[0][i]+y*net.receiver[1][i]);
  return scores.indexOf(Math.max(...scores));
}
function neuralTrial(source,target,d,signal){
  const m=source.msg[signal-10], a=source.a[d-10];
  const home=neuralRead(source,m), raw=neuralRead(target,m);
  const book=new Map(target.msg.map(v=>[neuralRead(target,v),v]));
  const alternative=[...book.keys()].sort((i,j)=>i-j).find(b=>neuralJobs(b).length===neuralJobs(home).length);
  const key=book.has(home)?home:alternative;
  const translated=neuralRead(target,book.get(key)??m);
  const rows=[neuralRead(source,source.msg[d-10]),home,raw,translated].map(b=>{
    const jobs=neuralJobs(a).concat(neuralJobs(b).map(j=>j+3));
    const total=[-1,0,1,2,3,4,5].reduce((s,r)=>s+workspaceQueue('manual',d,0,18,r,1,jobs),0);
    return {b,total};
  });
  return {m,rows,match:key===undefined?'none':key===home?'exact':'count'};
}

function showNeural(){
  showSuccession();
  showQuestions();
  showRepair();
  showBridge();
  showIntervention();
  const pairs=JSON.parse($('nnData').textContent);
  const source=$('nnSource'),target=$('nnTarget'),delay=$('nnDelay'),swap=$('nnSwap');
  for(const field of [source,target]){
    field.replaceChildren(...pairs.map((_,i)=>new Option('Пара '+(100+i),i)));
  }
  const names=b=>neuralJobs(b).map(j=>j+4).join(', ')||'нет';
  function draw(net,m,title,b){
    const box=document.createElement('div'),c=document.createElement('canvas');
    const size=160, pad=10;
    c.width=c.height=size+2*pad;
    const g=c.getContext('2d');
    for(let i=0;i<size;i+=2)for(let j=0;j<size;j+=2){
      const mask=neuralRead(net,[(i+1)/80-1,1-(j+1)/80]);
      g.fillStyle=neuralColors[mask]+'75';
      g.fillRect(i+pad,j+pad,2,2);
    }
    g.beginPath();
    g.arc(pad+(1+m[0])*80,pad+(1-m[1])*80,6,0,Math.PI*2);
    g.fillStyle='#192439'; g.fill();
    g.lineWidth=2; g.strokeStyle='white'; g.stroke();
    box.append(title,c);
    const label=document.createElement('b');
    label.textContent='У А на проверке · '+names(b);
    label.style.color=neuralColors[b];
    box.append(label);
    return box;
  }
  function update(){
    const a=pairs[source.value],b=pairs[target.value];
    const {m,rows,match}=neuralTrial(a,b,+delay.value,+swap.value);
    for(const field of [delay,swap])field.previousElementSibling.value=field.value+' мин';
    $('nnVector').textContent='('+m.map(v=>v.toFixed(4)).join(', ')+')';
    $('nnMaps').replaceChildren(draw(a,m,'Свой В · '+(100+Number(source.value)),rows[1].b),
      draw(b,m,'Новый В · '+(100+Number(target.value)),rows[2].b));
    const titles=['Без подмены, свой В','Свой В','Новый В','С переводом'];
    $('nnResults').innerHTML=rows.map(({b,total},i)=>{
      if(i===0 && delay.value===swap.value)return '';
      return '<div><span>'+titles[i]+'</span><b style="color:'+neuralColors[b]+'">'+names(b)+
        '</b><strong>'+(total/7).toFixed(2).replace('.',',')+' мин</strong></div>';
    }).join('');
    $('nnExplanation').textContent={exact:'Нашлось точное совпадение реакции.',count:'Совпало только число переданных работ.',
      none:'Подходящей реакции в словаре нет. Сообщение передано как есть.'}[match];
  }
  source.onchange=target.onchange=swap.oninput=update;
  delay.oninput=()=>{swap.value=delay.value;update()};
  $('nnRestore').onclick=()=>{swap.value=delay.value;update()};
  $('nnReset').onclick=()=>{source.value=0;target.value=1;delay.value=swap.value=42;update()};
  $('nnReset').onclick();
}

function showStopping(){
  const series=$('ngateSeries'), first=$('ngateFirst'), mode=$('ngateMode');
  const data=JSON.parse($('ngateData').textContent);
  const labels={full:'Передать все сигналы',no_gate:'Без команды длины после первой операции',
    no_sign:'Без знака после первой операции',silence:'Молчание после первой операции',
    no_stop:'Не передавать последний «стоп»'};
  let length=1;
  const signs=[1,0,1,0,1,0];
  function goal(i){
    const head=['a - b','a / b','b - a','b / a'][i>>length];
    let tail='';
    for(let j=0;j<length-1;j++)tail+=' '+('+-'[(i>>(length-j-1))&1])+' '+'cdefg'[j];
    return head+tail+' }';
  }
  function answer(){
    const table=data[series.value][length][mode.value];
    const i=signs.slice(0,length).reduce((a,b)=>a*2+b, first.selectedIndex);
    const show=v=>v.endsWith('}')?v:v+' …';
    $('ngateGoal').textContent=goal(i);
    $('ngateActual').textContent=show(table[i]);
    $('ngateCompare').textContent=(goal(i)===table[i]?'Совпало. ':'Есть расхождение. ')+
      (table[i]===table[i^1]?'Замена последнего знака не меняет ответ.':
        'С другим знаком при остановке получилось '+show(table[i^1]));
    let both=0;
    for(let j=0;j<table.length;j+=2)if(table[j]===goal(j)&&table[j+1]===goal(j))both++;
    const seen=length <= (series.value==='three'?3:2);
    $('ngateStats').textContent=(seen?'Эта длина встречалась при настройке. ':'Эта длина новая для приёмника. ')+
      'При обоих знаках остановки верны '+both+' из '+(table.length/2)+' формул этой длины.';
  }
  function draw(){
    const group=data[series.value], max=Object.keys(group).length;
    length=Math.min(length,max);
    const previous=mode.value;
    mode.replaceChildren(...Object.keys(group[length]).map(k=>new Option(labels[k],k)));
    mode.value=group[length][previous]?previous:'full';
    const area=$('ngateSteps');
    area.replaceChildren();
    for(let j=0;j<length;j++){
      const row=document.createElement('div'), label=document.createElement('span');
      label.textContent='После операции '+(j+1);
      row.append(label);
      function control(text,active,click,disabled=false){
        const b=document.createElement('button');
        b.type='button'; b.textContent=text; b.disabled=disabled;
        b.setAttribute('aria-pressed',String(active)); b.onclick=click; row.append(b);
      }
      control('Стоп',j===length-1,()=>{length=j+1;draw()});
      control('Продолжить',j<length-1,()=>{length=Math.max(length,j+2);draw()},j===max-1);
      for(const bit of [0,1])control(bit?'−':'+',bit===signs[j],()=>{signs[j]=bit;draw()});
      area.append(row);
    }
    answer();
  }
  mode.onchange=first.onchange=answer;
  series.onchange=draw;
  draw();
}

function showDictionary(){
  if($('ndAsk').onclick)return;
  const teams=JSON.parse($('ndData').textContent), letters='ABCD', grid=$('ndGrid');
  const options=teams.map(t=>'<option>Пара '+t.seed+'</option>').join('');
  const old=$('ndOld'), next=$('ndNew');
  old.innerHTML=next.innerHTML=options;
  next.selectedIndex=teams.findIndex(t=>t.seed===14);
  const cells=[],translations=[],codes=[];
  const bit=(value,mode)=>(value>>(1-mode))&1;
  const add=tag=>{const el=document.createElement(tag);grid.append(el);return el};
  for(let m=0;m<4;m++){
    add('b').textContent=letters[m];
    for(let b=0;b<2;b++){
      const el=add('button');
      el.type='button';
      el.onclick=()=>ask(4*b+m);
      cells[4*b+m]=el;
    }
    translations.push(add('span'));
    codes.push(add('span'));
  }
  function permutations(xs){
    if(!xs.length)return [[]];
    return xs.flatMap(x=>permutations(xs.filter(y=>y!==x)).map(t=>[x,...t]));
  }
  let source,target,pool,answers;
  function draw(){
    const solved=pool.length===1;
    cells.forEach((cell,q)=>{
      cell.disabled=solved||answers.has(q);
      cell.textContent=answers.get(q)??'?';
      cell.setAttribute('aria-label',letters[q%4]+', заявка '+(1+(q>>2))+', '+cell.textContent);
    });
    for(let m=0;m<4;m++){
      const choices=new Set(pool.map(p=>p[m]));
      translations[m].textContent=[...choices].sort().map(j=>letters[j]).join(' ');
      codes[m].textContent=letters[m]+' · '+target.profile[m].toString(2).padStart(2,'0');
    }
    $('ndAsk').disabled=solved;
    $('ndStatus').textContent='Задано вопросов · '+answers.size+'   /   Осталось переводов · '+pool.length+
      (solved?'   Все соответствия найдены.':'');
    function score(mapping){
      let ok=0,total=0;
      source.counts.forEach((row,t)=>row.forEach((count,m)=>{
        const diff=t^target.profile[mapping[m]];
        ok+=count*(2-bit(diff,0)-bit(diff,1));
        total+=2*count;
      }));
      return (100*ok/total).toFixed(2).replace('.',',')+'%';
    }
    $('ndAccuracy').textContent='Без перевода · '+score([0,1,2,3])+
      (solved?'   /   С переводом · '+score(pool[0]):'');
  }
  function response(map,q){return bit(target.profile[map[q%4]],q>>2)}
  function ask(q){
    const answer=bit(source.profile[q%4],q>>2);
    answers.set(q,answer);
    pool=pool.filter(p=>response(p,q)===answer);
    draw();
  }
  $('ndAsk').onclick=()=>{
    let best=0,gap=Infinity;
    for(let q=0;q<8;q++){
      const diff=Math.abs(pool.length-2*pool.filter(p=>response(p,q)).length);
      if(diff<gap){best=q;gap=diff}
    }
    if(pool.length>1)ask(best);
  };
  function reset(){
    source=teams[old.selectedIndex];target=teams[next.selectedIndex];
    pool=permutations([0,1,2,3]);answers=new Map();
    draw();
  }
  old.onchange=next.onchange=$('ndReset').onclick=reset;
  reset();
}

function showJoint(){
  const {pairs,families,suffix,sent,receiver,alphabet}=JSON.parse($('njData').textContent);
  const pair=$('njPair');
  pair.innerHTML=pairs.map(([x,y])=>'<option>'+x+'   /   '+y+'</option>').join('');
  pair.selectedIndex=12;
  function draw(){
    const story=$('njStory').selectedIndex, reverse=Number($('njReverse').checked);
    const row=2*(story*pairs.length+pair.selectedIndex)+reverse;
    const [x,y]=pairs[pair.selectedIndex], family=families[story];
    $('njPrompt').textContent=family[reverse].replace('{x}',x).replace('{y}',y)+' '+family[2]+suffix;
    const method=$('njMethod').value, silent=method==='silence';
    const local=$('njLocal').selectedIndex, prefix=4*$('njStart').selectedIndex;
    const answer=i=>receiver[silent?'silence':'full'][prefix+2*(silent?0:Number(sent[method][i]))+local];
    const expected=i=>alphabet[prefix/2+(Number(sent.oracle[i])^local)];
    const auto=method==='omi'||method==='reversed';
    const swapped=Number(sent.order_omi[row])^reverse^Number(method==='reversed');
    $('njReading').textContent=auto?'Переводчик считает фактом '+(swapped?y:x)+', лимитом '+(swapped?x:y)+'.':'';
    $('njBit').textContent=silent?'Тишина':sent[method][row];
    $('njActual').textContent='{ '+answer(row);
    $('njGoal').textContent='{ '+expected(row);
    let correct=0, here=0;
    for(let i=0;i<sent.oracle.length;i++){
      const ok=Number(answer(i)===expected(i));
      correct+=ok;
      if(Math.floor(i/(2*pairs.length))===story)here+=ok;
    }
    $('njScore').textContent=(answer(row)===expected(row)?'Верно. ':'Ошибка. ')+
      'С этим началом и режимом на выбранном сюжете верно '+here+' из '+2*pairs.length+
      ', на всех четырёх — '+correct+' из '+sent.oracle.length+'.';
  }
  for(const id of ['njStory','njPair','njReverse','njMethod','njLocal','njStart'])$(id).onchange=draw;
  draw();
}

function showLetter(){
  const data=JSON.parse($('nletterData').textContent);
  const noise=JSON.parse($('nletterNoise').textContent);
  const mode=$('nletterMode'), check=$('nletterCheck');
  const input=$('nletterText'), slider=$('nletterIndex'), flip=$('nletterFlip');
  const binary=(n,k)=>n.toString(2).padStart(k,'0');
  function draw(){
    const bytes=new TextEncoder().encode(input.value);
    const bits=Array.from(bytes,b=>binary(b,8)).join('');
    const symbols=(bits.match(/.{1,3}/g)||[]).map(s=>parseInt(s.padEnd(3,'0'),2));
    slider.max=Math.max(1,symbols.length);
    slider.disabled=flip.disabled=!symbols.length;
    const active=Number(slider.value)-1;
    const channel=noise[mode.value]||data;
    const original=symbols.map((v,i)=>2*(v&6)+2*(i&1)+((i^v)&1));
    const codes=original.map((v,i)=>v^Number(flip.checked&&active===i));
    const replies=codes.map(c=>channel.table[c]);
    const readings=replies.map((v,i)=>check.checked&&v!==channel.table[original[i]^3]?-1:data.alphabet.indexOf(v));
    const rejects=readings.filter(x=>x<0).length;
    const silent=readings.filter((x,i)=>x>=0&&x!==symbols[i]).length;
    const decoded=readings.map(v=>v<0?'???':binary(v,3)).join('');
    const raw=Uint8Array.from(decoded.match(/.{8}/g)||[],s=>parseInt(s,2));
    const damaged=decoded.slice(raw.length*8).includes('1');
    $('nletterDecoded').textContent=rejects?'Есть отклонённые символы. Полное письмо не восстановлено.':
      new TextDecoder('utf-8',{ignoreBOM:true}).decode(raw)+(damaged?' [повреждено дополнение]':'');
    $('nletterAudit').textContent='Отклонено · '+rejects+'   /   Принято с ошибкой · '+silent+
      '. Последнее число видно только при сравнении с исходным текстом.';
    $('nletterInfo').textContent='Байт UTF-8 · '+bytes.length+'   /   Команд · '+symbols.length*(check.checked?2:1);
    $('nletterSymbols').innerHTML=symbols.map((s,i)=>i===active?'<mark>'+s+'</mark>':s).join('');
    $('nletterCommand').textContent='';
    $('nletterVectors').replaceChildren();
    if(!symbols.length)return;
    const code=codes[active];
    $('nletterCommand').textContent='№ '+(active+1)+' · '+binary(symbols[active],3)+' → вход '+binary(code,4)+
      ' → { '+replies[active]+(check.checked?' и { '+channel.table[original[active]^3]:'')+
      ' → '+decoded.slice(3*active,3*active+3);
    $('nletterVectors').textContent='Первые 6 из 1280 чисел в каждой позиции блока 16';
    channel.samples[code].forEach((v,i)=>{
      const line=document.createElement('code');
      line.textContent='Шаг '+[0,1,3][i]+'   '+v.map(x=>x.toFixed(3).replace('.',',')).join('  ')+' …';
      $('nletterVectors').append(line);
    });
  }
  input.oninput=()=>{slider.value=1;flip.checked=false;draw()};
  slider.oninput=flip.onchange=mode.onchange=check.onchange=draw;
  draw();
}

function showIntervention(){
  showDictionary();
  showJoint();
  showLetter();
  showStopping();
  const data=JSON.parse($('npData').textContent);
  const source=$('npSource'), depth=$('npDepth'), set=$('npSet'), sample=$('npSample');
  const methods={core:'Core',mantle:'Mantle',both:'Оба',last:'Последний вектор',four:'4 оценки',shuffled:'Пары перемешаны'};
  const mode=$('nbMode');
  mode.onchange=()=>{
    $('nletterView').hidden=mode.value!=='letter';
    $('njView').hidden=mode.value!=='joint';
    $('ndView').hidden=mode.value!=='dictionary';
    $('ngateView').hidden=mode.value!=='stop';
    $('npMessage').hidden=mode.value!=='message';
    $('npInside').hidden=mode.value!=='inside';
    $('npConflict').hidden=mode.value!=='conflict';
    $('nbOutput').hidden=mode.value!=='output';
  };
  mode.onchange();
  const signals=JSON.parse($('nmData').textContent);
  function showMessage(){
    const donor=$('nmDonor').selectedIndex, host=$('nmHost').selectedIndex;
    const msg=signals.examples[donor], dist=msg.distance;
    const ops=['+','−','×','÷'], closest=dist.indexOf(Math.min(...dist));
    const response=signals.examples[host].answers[(donor-host+4)%4];
    $('nmValues').textContent=msg.fragment.map(x=>x.toFixed(3).replace('.',',')).join(' · ')+' …';
    $('nmDistances').innerHTML=dist.map((v,i)=>'<div><b>a '+ops[i]+' b</b><span><i style="width:'+
      100*v/Math.max(...dist)+'%"></i></span><b>'+v.toFixed(2).replace('.',',')+'</b></div>').join('');
    $('nmTranslation').textContent='Ближайшая операция по словарю — «a '+ops[closest]+
      ' b». Получатель до подстановки выбрал «a '+ops[host]+' b», после — «a '+ops[response]+' b».';
    const group=$('nmGroup').value;
    const [n,read,,rest,,pairs,changed]=signals.stats[group];
    $('nmResults').textContent='По четырём головам угадали операцию в '+read+' из '+n+
      ' случаев. При подстановке сеть выбрала ответ донора в '+changed+' из '+pairs+' конфликтов. '+
      'По остальным 16 головам угадали '+rest+' из '+n+'. '+
      (group==='stories'?'Их перенос на сюжетах не проверяли.':'При их подстановке получили ответ донора в '+signals.other[group]+' из '+pairs+' конфликтов.');
  }
  $('nmDonor').onchange=$('nmHost').onchange=$('nmGroup').onchange=showMessage;
  showMessage();
  const examples=JSON.parse($('nmExamples').textContent);
  const task=$('nmTask');
  const channel=JSON.parse($('ncueData').textContent);
  const src=$('ncueSource'), protocol=$('ncueProtocol'), buttons=Array.from($('ncueBits').children);
  let message;
  function drawCues(){
    const table=channel.tables[protocol.value], codes=channel.codes[src.value];
    const answer=table[message], goal=examples[task.selectedIndex][2];
    const chosen=message.toString(2).padStart(3,'0');
    buttons.forEach((button,j)=>{
      const bit=Number(chosen[j]);
      button.textContent=bit+' · '+[['Сначала a','Сначала b'],['Вычесть','Разделить'],['Прибавить c','Вычесть c']][j][bit];
      button.setAttribute('aria-pressed',String(!!bit));
    });
    const manual=message!==codes[task.selectedIndex];
    $('ncueReset').disabled=!manual;
    $('ncueOutput').textContent=(manual?'Изменено вручную · ':'')+chosen+' → '+answer+
      (goal===answer?' · совпало с заданием':' · ожидалось '+goal);
    const correct=codes.filter((n,i)=>table[n]===examples[i][2]).length;
    const received=table.filter((v,i)=>v===examples[i][2]).length;
    $('ncueTotals').textContent='Приёмник воспроизвёл '+received+' из 8 возможных сообщений. С выбранным источником без ручных изменений верно выполнено '+correct+' из 64 заданий.';
  }
  function resetCues(){
    message=channel.codes[src.value][task.selectedIndex];
    drawCues();
  }
  buttons.forEach((button,j)=>button.onclick=()=>{message^=4>>j;drawCues()});
  src.onchange=$('ncueReset').onclick=resetCues;
  protocol.onchange=drawCues;
  task.replaceChildren();
  examples.forEach((row,i)=>task.add(new Option((i+1)+'. '+row[1],String(i))));
  task.selectedIndex=52;
  task.onchange=()=>{
    const [en,,answer,native,s]=examples[task.selectedIndex];
    resetCues();
    $('nmText').textContent=en;
    $('nmFormulas').replaceChildren();
    for(const [name,value] of [['Задано',answer],['Прочитано из Rust 467M',s.large],
      ['Прочитано из Rust 64M',s.small],['Прочитано из Omi RU',s.ru],
      ['Прочитано из Omi EN',s.en],['Сгенерировано Rust 467M',native]]){
      const row=document.createElement('div'), code=document.createElement('code');
      row.textContent=name;
      code.textContent=value;
      row.append(code);
      $('nmFormulas').append(row);
    }
  };
  task.onchange();
  const conflict=JSON.parse($('ncData').textContent);
  const cuts={core13:'После блока 13',before:'До внимания',delta:'Только внимание',
    attention:'После внимания',core14:'После блока 14'};
  function conflictView(){
    const scores=conflict.counts[$('ncSet').value];
    $('ncTotal').textContent='Разных исходных решений — '+scores.before[0]+'.';
    $('ncCounts').innerHTML='<div><b>Подстановка</b><b>Донор</b><b>Свой</b><b>Иной</b></div>'+
      Object.entries(cuts).map(([k,label])=>{
        const [n,a,b]=scores[k];
        return '<div><span>'+label+'</span>'+[a,b,n-a-b].map(v=>
          '<span><i style="width:'+100*v/n+'%"></i><b>'+v+'</b></span>').join('')+'</div>';
      }).join('');
    const i=4*$('ncType').selectedIndex+Number($('ncPair').value);
    $('ncExample').innerHTML=Object.entries(cuts).map(([k,label])=>
      '<div>'+label+' <code>a '+['+','-','*','/'][conflict.example[k][i]]+' b</code></div>').join('');
  }
  $('ncSet').onchange=$('ncType').onchange=$('ncPair').onchange=conflictView;
  conflictView();
  function draw(){
    const n=set.value==='0'?64:128;
    const start=set.value==='0'?0:16;
    const index=Math.max(0,sample.selectedIndex);
    const rows=[['neutral','Без подстановки']];
    for(const [suffix,label] of Object.entries(methods)){
      const key=[depth.value,source.value,suffix].join('/');
      if(data.scores[key])rows.push([key,label]);
    }
    $('npChart').innerHTML='<div><b>Канал</b><b>Оператор</b><b>Код</b><b>Совпало</b></div>'+
      rows.map(([key,label])=>{
        const [op,match,code]=data.scores[key][set.value];
        return '<div><span>'+label+'</span>'+[op,code,match].map(v=>
          '<span><i style="width:'+100*v/n+'%"></i><b>'+v+'</b></span>').join('')+'</div>';
      }).join('');
    sample.replaceChildren();
    for(let i=start;i<start+n/4;i++){
      const text=data.examples[i][source.value==='ru'?0:1];
      sample.add(new Option(text+' → '+['+','−','×','÷'][i%4],String(i)));
    }
    sample.selectedIndex=Math.min(index,sample.options.length-1);
    sample.onchange=()=>{
      $('npCode').replaceChildren();
      for(const [key,label] of rows){
        const item=document.createElement('div'), title=document.createElement('span'), code=document.createElement('code');
        title.textContent=label;
        code.textContent='fn calc(a: i32, b: i32) -> i32 { a'+data.tokens[data.tails[key][sample.value]];
        item.append(title,code);
        $('npCode').append(item);
      }
    };
    sample.onchange();
  }
  source.onchange=depth.onchange=set.onchange=draw;
  draw();
}

function showBridge(){
  const data=JSON.parse($('nbData').textContent);
  const path=$('nbPath'), split=$('nbSplit');
  const labels={full:'Вектор · 24 пары',five:'Вектор · 5 выбранных',random:'Вектор · 5 случайных',
    four:'4 оценки источника',text:'Фрагменты текста',nearest:'Ближайший пример',
    interpolate:'Смесь оценок цели',shuffled:'Пары перемешаны',shuffle:'Перемешаны внутри сюжета',
    majority:'Частый ответ',source:'Сам источник'};
  function draw(){
    const scores=data[path.value][split.value];
    const [n,correct]=scores.native;
    $('nbSummary').textContent='Всего проверок — '+n+'. Получатель с исходным текстом решил верно '+correct+'.';
    const line=values=>values.map(v=>'<span><i style="width:'+100*v/n+'%"></i><b>'+
      v.toLocaleString('ru-RU')+'</b></span>').join('');
    $('nbChart').innerHTML='<div><b>Метод</b><b>Совпало</b><b>Верно</b></div>'+
      Object.entries(labels).filter(([k])=>scores[k]).map(([k,name])=>
        '<div><span>'+name+'</span>'+line(scores[k])+'</div>').join('');
  }
  path.onchange=split.onchange=draw;
  draw();
}

function showRepair(){
  const data=JSON.parse($('nrData').textContent);
  const team=$('nrCase'), shift=$('nrShift'), map=$('nrMap');
  const colors=['#d9e1ef','#e0c3f5','#ffc68f','#f4dd80','#a4cef9','#c9bcff','#79ddc4','#f2a9bf'];
  const xy=([x,y])=>[200*(1+x),200*(1-y)];
  function draw(){
    const d=data[team.value], target=d.target;
    $('nrEdit').hidden=d.shifts.length===1;
    const offset=d.shifts[Number(shift.value)];
    const score=(i,[x,y])=>d.bias[i]+(i===target?offset:0)+x*d.receiver[0][i]+y*d.receiver[1][i];
    function decode(p){
      const logits=d.bias.map((_,i)=>score(i,p));
      return logits.indexOf(Math.max(...logits));
    }
    let svg='';
    for(let i=0;i<8;i++){
      let polygon=[[-1,-1],[1,-1],[1,1],[-1,1]];
      for(let j=0;j<8 && polygon.length;j++){
        if(i===j)continue;
        const margin=p=>score(i,p)-score(j,p);
        const next=[];
        polygon.forEach((p,k)=>{
          const q=polygon[(k+1)%polygon.length],a=margin(p),b=margin(q);
          if(a>=0)next.push(p);
          if((a>=0)!==(b>=0))next.push(p.map((v,l)=>v+(q[l]-v)*a/(a-b)));
        });
        polygon=next;
      }
      if(!polygon.length)continue;
      svg+='<polygon points="'+polygon.map(xy).join(' ')+'" fill="'+colors[i]+'" stroke="#fff"/>';
      const [x,y]=xy([0,1].map(k=>polygon.reduce((s,p)=>s+p[k],0)/polygon.length));
      if(x>15 && x<385 && y>15 && y<385)svg+='<text x="'+x+'" y="'+(y+6)+'" text-anchor="middle" fill="#192741" font-size="18">'+i+'</text>';
    }
    const hits=d.points.map(p=>decode(p)===target);
    d.points.forEach((p,i)=>{
      const [x,y]=xy(p);
      svg+='<g transform="translate('+x+' '+y+')" stroke="'+(hits[i]?'#111932':'#788295')+'" stroke-width="'+(hits[i]?4:1.5)+'" fill="white">'+
        (i<12?'<circle r="5"/>':'<path d="M0 -7L7 0 0 7 -7 0Z"/>')+'</g>';
    });
    let changed=0;
    d.messages.forEach((p,i)=>{
      if(i%2 && decode(p)!==d.original[i]){
        changed++;
        svg+='<path transform="translate('+xy(p)+')" d="M-5 -5L5 5M-5 5L5 -5" stroke="#ad1333" stroke-width="3"/>';
      }
    });
    map.innerHTML=svg;
    const stable=d.points.some(([x,y])=>[-.0005,.0005].every(a=>[-.0005,.0005].every(b=>decode([x+a,y+b])===target)));
    $('nrInfo').textContent='Действие '+target+' найдено в '+hits.filter(Boolean).length+' из 16 проб. '+
      (stable?'Есть сигнал с запасом ±0,0005. ':'Сигнала с запасом ±0,0005 среди проб нет. ')+
      'Изменилось ответов на скрытых примерах — '+changed+' из 21.';
    function inspect(p){
      $('nrPoint').textContent='('+p.map(v=>v.toFixed(5).replace('.',',')).join(' · ')+') → действие '+decode(p);
    }
    inspect(d.points[Math.max(0,hits.indexOf(true))]);
    map.onpointermove=map.onclick=e=>{
      const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(map.getScreenCTM().inverse());
      if(p.x>0&&p.x<400&&p.y>0&&p.y<400)inspect([p.x/200-1,1-p.y/200]);
    };
  }
  team.onchange=()=>{shift.value='0';draw();};
  shift.onchange=draw;
  draw();
}

function showQuestions(){
  const data=JSON.parse($('nqData').textContent);
  const root=$('nqRoot'), mode=$('nqMode'), plan=$('nqPlan');
  const fmt=n=>n.toLocaleString('ru-RU',{maximumFractionDigits:2});
  function update(){
    const scores=data[root.value][mode.value];
    const [,predicted,,delivered,same,,seconds]=scores[plan.value];
    const bars=[['Предсказано решение прежнего В',predicted],['Новый В выполнил то же действие',delivered],
      ['Получен тот же средний срок',same]];
    $('nqBars').innerHTML=bars.map(([label,n])=>
      '<div><span>'+label+'</span><b>'+fmt(n)+' / 336</b><i><em style="width:'+100*n/336+'%"></em></i></div>').join('');
    $('nqCost').textContent='Дополнительное время на партию по сравнению с исходной командой — '+
      fmt(scores.direct[6])+' с без перевода. С переводом — '+fmt(seconds)+' с. При 21 вопросе каждому — '+fmt(scores['21+21'][6])+' с.';
  }
  root.onchange=mode.onchange=plan.onchange=update;
  update();
}

function showSuccession(){
  const short=JSON.parse($('nnGenerations').textContent);
  const long=JSON.parse($('nnFollowup').textContent);
  let data;
  const mode=$('nnMode'),age=$('nnAge');
  const options=Array.from(mode.options);
  const pct=(n,total)=>(100*n/total).toFixed(1).replace('.',',')+'%';
  function update(){
    const g=Number(age.value);
    age.previousElementSibling.value=g;
    const [read,write,match,wrong,exact]=data[mode.value][g-1];
    const measures=[['Новый В читает исходного А',read],['Исходный В читает нового А',write]];
    if(data===short && mode.value!=='reset')measures.push(['Оба с нуля · новый В читает исходного А',data.reset[g-1][0]]);
    if(data===long){
      const slow=mode.value==='V-A-10';
      measures.push([slow?'Новый В при равных шагах':'Новый В при шаге наставника 10%',
        data[slow?'V-A-joint':'V-A-10'][g-1][0]]);
    }
    $('nnBars').innerHTML=measures.map(([name,n])=>
      '<div><span>'+name+'</span><b>'+pct(n,672)+'</b><i><em style="width:'+100*n/672+'%"></em></i></div>').join('');
    $('nnOutcome').textContent='Совпало '+read+' из 672 реакций на исходные сообщения. Внутри новых пар точного среднего срока диспетчера достигли '+exact+' из 16 команд.';
    $('nnMirror').textContent='Исходные реакции совпали в '+pct(match,1344)+' случаев со знаком своей линии и в '+pct(wrong,1344)+' с противоположным знаком.';
  }
  function chooseSeries(series){
    data=series;
    for(const option of options)option.hidden=option.disabled=!Object.hasOwn(data,option.value);
    mode.value=data===long?'V-A-10':'V-A';
    age.max=data[mode.value].length;
    age.value=age.max;
    $('nnShort').setAttribute('aria-pressed',String(data===short));
    $('nnLong').setAttribute('aria-pressed',String(data===long));
    update();
  }
  $('nnShort').onclick=()=>chooseSeries(short);
  $('nnLong').onclick=()=>chooseSeries(long);
  mode.onchange=age.oninput=update;
  chooseSeries(long);
}

function openWorkspace(code){
  const queue=code==='routing';
  const protocol=code==='protocol';
  const neural=code==='neuralese';
  $('wsBalance').hidden=queue||protocol||neural;
  $('wsQueue').hidden=!queue;
  $('wsProtocol').hidden=!protocol;
  $('wsNeural').hidden=!neural;
  document.querySelectorAll('.wsTabs a').forEach(a=>a.classList.toggle('subtle',a.hash===location.hash));
  if(neural)return showNeural();
  if(protocol)return showProtocol();
  if(queue)return showQueue();
  const fields = [...document.querySelectorAll('#wsBalance input')];
  const ids = ['А','Б','В'];
  let result, selected;
  function show(){
    const {peak,winners}=result;
    const {people,transfers}=winners[selected];
    $('wsPeak').textContent=peak+' мин';
    $('wsCount').textContent='Оптимальный вариант '+(selected+1)+' из '+winners.length;
    $('wsPeople').innerHTML=people.map((p,i)=>{
      const bars=p.parts.map(n=>'<i style="width:'+100*n/peak+'%"></i>').join('');
      return '<div class="wsPerson"><b>'+ids[i]+'</b><div><div class="wsTrack">'+bars+
        '</div><div class="wsMeta">Подготовит '+p.drafted+' · Проверит '+p.reviewed+
        ' · Смена ролей и связь '+(p.parts[2]+p.parts[3])+' мин</div></div><strong>'+p.minutes+' мин</strong></div>';
    }).join('');
    $('wsLinks').innerHTML=transfers.map(([a,b,n])=>'<span>'+ids[a]+' → '+ids[b]+' <b>× '+n+'</b></span>').join('');
    const mixed=winners.map(w=>w.people.filter(p=>p.drafted && p.reviewed).length);
    const min=Math.min(...mixed), max=Math.max(...mixed);
    $('wsInsight').textContent=min===3 ? 'Во всех лучших вариантах каждый и готовит, и проверяет.' :
      max===0 ? 'Во всех лучших вариантах роли полностью разделены.' :
      'Сколько участников совмещают роли в лучших вариантах — '+(min===max ? min : min+'–'+max)+'.';
  }
  function update(){
    fields.forEach(input=>input.previousElementSibling.value=input.value);
    result=workspaceAllocations(...fields.map(input=>+input.value));
    selected=0;
    show();
  }
  fields.forEach(input=>input.oninput=update);
  document.querySelectorAll('[data-ws]').forEach(button=>button.onclick=()=>{
    const values=button.dataset.ws.split(',');
    fields.forEach((input,i)=>input.value=values[i]);
    update();
  });
  $('wsPrev').onclick=()=>{selected=(selected+result.winners.length-1)%result.winners.length;show()};
  $('wsNext').onclick=()=>{selected=(selected+1)%result.winners.length;show()};
  update();
}

function route(){
  pause();
  chemistryLab.stop();
  spaceLab.stop();
  causalLab.stop();
  clockLab.stop();
  researchLab.stop();
  listeningLab.stop();
  collisionLab.stop();
  causesLab.stop();
  activeLab.stop();
  logicLab.stop();
  const [key,code,seed,ticks,proof]=location.hash.slice(1).split('/');
  const id=['lab','atlas','evo','saved','observers','geometry','chemistry','workspace'].includes(key)?key:'lab';
  document.querySelectorAll('main>section').forEach(s=>s.hidden=s.id!==id);
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+id));
  if(id==='lab'){
    if(/^[0-8]{8}-[0-8]{8}$/.test(code)&&/^[012]{1,48}$/.test(seed)&&/[12]/.test(seed)&&Number.isInteger(+ticks)&&+ticks>=1&&+ticks<=256){
      const preset=presets.find(w=>w.code===code&&w.seed===seed);
      load({code,seed,ticks:+ticks,name:preset?.name||'Мир по ссылке'});
      if(proof==='proof')$('prove').click();
      history.replaceState(null,'','#lab');
    }
    seek(current);
  }
  if(id==='evo'){lastReport='';refresh()}
  if(id==='atlas')showAtlas().catch(e=>notify(e.message));
  if(id==='workspace')openWorkspace(code);
  experimentMenu.show(id,location.hash.slice(1));
  if(id==='chemistry')chemistryLab.open(code);
  if(id==='saved')favorites();
  if(id==='observers'){if(!universe)observe();else renderSix()}
  if(id==='geometry'){
    const kinds=['face','shear','right'];
    if(kinds.includes(code))$('geoWorld').selectedIndex=kinds.indexOf(code);
    switchGeo(code==='logic'?15:Math.max(0,experimentMenu.keys('geometry').indexOf(code)));
  }
  window.scrollTo(0,0);
}

function proofReport(p){
  if(!p){
    $('proofResult').innerHTML='<p>В пределах поиска замкнутой системы не найдено. Проверены первые 16 тактов, до четырёх видов блоков и циклы начала длиной до восьми. Другие кодировки возможны.</p>';
    return;
  }
  const op=p.operation,law=p.law;
  const title=op.name||'Нет совпадения в библиотеке';
  let html='<p class="verified">Проверено по локальным переходам</p>';
  if(law){
    const c=law.intercept;
    const eq=(law.slope==='1'?'':law.slope+' · ')+'t'+(c===0?'':(c>0?' + ':' − ')+Math.abs(c));
    html+=`<div class="equation">N(t) = ${eq}</div><p>Для всех степеней двойки t ≥ ${law.T}. Начальное состояние ${p.seed}.</p>`;
  }
  html+=`<strong>${title}</strong><p>Коммутативность — ${op.commutative?'да':'нет'}. Ассоциативность — ${op.associative?'да':'нет'}.</p>`;
  if(p.kind==='pairs'){
    html+='<p>После первого полутакта обе клетки каждой обработанной пары равны. Сдвиг границы сводит следующий полутакт к операции над двумя соседними парами. Обе таблицы совпадают.</p>';
  }else{
    html+=`<p>С такта ${p.tick} читаем четвёрки от позиции ${p.offset} − 2t. ${p.cut?'Длина начала в блоках — '+p.cut+', период — '+p.cycle.length+'.':'Префикс пуст.'} Для хвоста проверены все пары блоков и переходы на границе.</p>`;
  }
  const headers=p.alphabet.map(w=>'<th>'+w+'</th>').join('');
  const rows=p.table.map((row,i)=>'<tr><th>'+p.alphabet[i]+'</th>'+row.map(j=>'<td>'+p.alphabet[j]+'</td>').join('')+'</tr>').join('');
  html+=`<div class="table"><table class="mono"><thead><tr><th>↓ левый / правый →</th>${headers}</tr></thead><tbody>${rows}</tbody></table></div>`;
  if(p.kind==='blocks'){
    html+='<details><summary>Основание и шаг индукции</summary>';
    html+='<p>Начальный хвост в индексах таблицы, начиная с нуля — <code>'+p.tail.join('')+'</code>. Справа продолжаются пустые блоки.</p>';
    for(let i=0;i<p.cycle.length;i++)html+='<p>Фаза '+(i+1)+' · начало <code>'+(p.cycle[i].join(' ')||'∅')+'</code>. Выходы на границе по столбцам таблицы — <code>'+p.boundary[i].join(', ')+'</code>.</p>';
    html+='<p>Каждое начало переходит в следующее по циклу. Для любого правого блока выход на границе и внутри хвоста снова принадлежит алфавиту. Поэтому такое разбиение сохраняется на всех следующих тактах.</p>';
    if(law) html+=`<p>На такте T = ${law.T} хвост начинается словом A = <code>${law.A}</code>. За T тактов он складывается по XOR со своей копией, сдвинутой на T, и вкладом границы D = <code>${law.D}</code>. Пусть B = A XOR D = <code>${law.B}</code>.</p>
      <p>На такте mT, где m — степень двойки, получается m − 1 копий B и одна A. Это следует из сокращения одинаковых сдвигов при удвоении числа шагов XOR. Нулевые блоки за словом не учитываются. Подсчёт частиц в начале, B и A даёт формулу выше.</p>`;
    html+='</details>';
  }
  $('proofResult').innerHTML=html+'<button class="small" id="certificate">Скачать свидетельство JSON</button>';
  $('certificate').onclick=()=>download('data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(p,null,2)),'json');
}
$('prove').onclick=async()=>{
  const token=revision;
  $('prove').disabled=true;
  try{
    const p=await request('proof',{code:world.code,seed:world.seed});
    if(token===revision){
      proofReport(p);
      if(!$('lab').hidden)$('proofResult').parentElement.scrollIntoView({block:'nearest'});
    }
  }catch(e){notify(e.message)}finally{if(token===revision)$('prove').disabled=false}
};
let universe,observer=6,point,geo,obsRequest=0;
const sixColors=[...colors,'#ffb866','#ff779e','#75baff'];
const modeNames={6:'Все состояния',2:'По модулю 2',3:'По модулю 3'};
function renderSix(){
  if(!universe||$('observers').hidden)return;
  const dim=setup($('sixMap'));if(!dim)return;
  const {c,w,h}=dim,rows=universe.rows;
  const dx=(w-10)/rows[0].length,dy=(h-10)/rows.length;
  geo={dx,dy};
  const {x,t}=point;
  c.fillStyle=sixColors[0];c.fillRect(0,0,w,h);
  for(let j=0;j<rows.length;j++){
    for(let i=0;i<rows[j].length;i++){
      const v=rows[j][i]%observer;
      if(!v)continue;
      c.fillStyle=sixColors[v];c.fillRect(5+i*dx,5+j*dy,dx,dy);
    }
  }
  const px=5+(x+.5)*dx,py=5+(t+.5)*dy;
  c.fillStyle='#ffffff42';c.fillRect(px,0,1,h);c.fillRect(0,py,w,1);
  c.beginPath();c.arc(px,py,6,0,2*Math.PI);c.strokeStyle='#fff';c.lineWidth=1.6;c.stroke();
  const cell=+rows[t][x];
  $('coord').textContent='Такт '+t+' · позиция '+(x+universe.origin);
  $('readings').innerHTML=[6,2,3].map(n=>`<div class="row"><span>${modeNames[n]}</span><b><i class="dot" style="background:${sixColors[cell%n]}"></i> ${cell%n}${cell%n?'':' · пусто'}</b></div>`).join('');
  $('palette').innerHTML=Array.from({length:observer-1},(_,i)=>`<span><i class="dot" style="background:${sixColors[i+1]}"></i>${i+1}</span>`).join('');
  $('seen').textContent='Частиц на такте '+t+' — '+[...rows[t]].filter(v=>v%observer).length;
  document.querySelectorAll('#modes button').forEach(b=>b.ariaPressed=String(+b.dataset.mode===observer));
}
function pickFour(){
  if(!universe)return;
  const t=universe.rows.findIndex(r=>r.includes('4'));
  if(t===-1)return false;
  point={t,x:universe.rows[t].indexOf('4')};return true;
}
async function observe(){
  const token=++obsRequest;
  const seed=$('sixSeed').value,ticks=+$('sixTicks').value;
  try{
    const coupled=$('coupling').selectedIndex===1;
    const data=await request('observers',{seed,ticks,coupled});
    if(token!==obsRequest)return;
    universe=data;
    point={t:0,x:-data.origin};
    if(!pickFour())point.x+=Math.max(0,seed.search(/[1-5]/));
    document.querySelector('#observers .report details').hidden=coupled;
    if(coupled){
      document.querySelector('#observers .intro .mono').textContent='c = (a + b + контакт) mod 6';
      $('quotients').innerHTML='<p>Если встречаются 3 и любая из частиц 2 или 4, к сумме добавляется единица. В остальных случаях контакт равен нулю. Пока области разделены, в одной возможны только 0 и 3, в другой — 0, 2 и 4.</p><p>Для каждого наблюдателя сохраняем видимый вход и обнуляем скрытый слой. Сравниваем с исходным запуском при том же правиле.</p>'+
        data.controls.map(v=>`<p>mod ${v.mod} · контроль <code>${v.seed}</code> · ${v.first?'первое отличие на такте '+v.first.t+' в позиции '+v.first.x:'различий за время опыта нет'}</p>`).join('');
      renderSix();return;
    }
    document.querySelector('#observers .intro .mono').textContent='c = (a + b) mod 6';
    const {binary,ternary,bridge}=data.proof;
    $('quotients').innerHTML=`<p>Проверены все 36 пар входов. При делении по модулю 3 получается «Троичный каскад» <code>${ternary[0].code}</code>. По модулю 2 действует XOR с дублированием <code>${binary[0].code}</code>.</p>
      <p>Среди всех отображений шести состояний на два, сохраняющих пустоту, только одно даёт самостоятельный закон. Для трёх состояний их два, и они меняются местами при перестановке меток 1 и 2.</p>`;
    $('bridge').innerHTML='<table><thead><tr><th>Контекст</th><th>mod 2</th><th>033-130</th></tr></thead><tbody>'+bridge.map(b=>`<tr><td>${b.context}</td><td>${b.source}</td><td>${b.target}</td></tr>`).join('')+'</tbody></table>';
    renderSix();
  }catch(e){notify(e.message)}
}
$('unified').onsubmit=e=>{e.preventDefault();observe()};
$('coupling').onchange=()=>$('unified').requestSubmit();
$('contact').onclick=()=>{
  $('sixSeed').value='200000000000000003';$('sixTicks').value=32;
  $('coupling').selectedIndex=1;$('unified').requestSubmit();
};
$('blockForm').onsubmit=async e=>{
  e.preventDefault();
  const code=$('blockCode').value;
  try{
    const hits=await request('blocks',{code});
    if(code!==$('blockCode').value)return;
    $('matches').innerHTML=hits.length?hits.map(v=>`<p><b>${v.active}</b> · фаза ${v.phase} · тактов ${v.period} · сдвиг ${v.shift}</p>`).join(''):'<p>В заданных пределах кодировок нет.</p>';
  }catch(err){notify(err.message)}
};
$('blockCode').oninput=()=>$('matches').replaceChildren();
$('findFour').onclick=()=>{if(pickFour())renderSix();else notify('На выбранном интервале состояние 4 не встретилось')};
for(const seed of ['1','4','12','315','12345']){
  const b=document.createElement('button');b.type='button';b.textContent=seed;
  b.onclick=()=>{$('sixSeed').value=seed;$('unified').requestSubmit()};$('starts').append(b);
}
document.querySelectorAll('#modes button').forEach(b=>b.onclick=()=>{observer=+b.dataset.mode;renderSix()});
$('sixMap').onclick=e=>{
  if(!geo)return;
  const coord=(pos,delta,size)=>Math.max(0,Math.min(size-1,Math.floor((pos-5)/delta)));
  point={x:coord(e.offsetX,geo.dx,universe.rows[0].length),t:coord(e.offsetY,geo.dy,universe.rows.length)};
  renderSix();
};
new ResizeObserver(renderSix).observe($('sixMap'));

const faceRule='48486524-43470801', tiltRule='00440000-10400000',rightRule='61787116-34161476';
let selectedGeo, diagramData, geoJob=0, volumeJob=0, volumeData;
let panX=0,panY=0,drag=null;
function switchGeo(tab){
  $('logicLab').hidden=tab!==15;
  $('activeLab').hidden=tab!==14;
  $('causesLab').hidden=tab!==13;
  $('changeLab').hidden=tab!==12;
  $('memoryLab').hidden=tab!==11;
  $('chaosLab').hidden=tab!==10;
  $('listenLab').hidden=tab!==9;
  $('raceLab').hidden=tab!==8;
  $('motionLab').hidden=tab!==7;
  $('sharedLab').hidden=tab!==6;
  $('pairLab').hidden=tab!==5;
  $('clockLab').hidden=tab!==4;
  $('timeless').hidden=tab!==3;
  $('network').hidden=tab!==1;$('pattern').hidden=tab!==0;$('origin').hidden=tab!==2;
  if(tab===15)logicLab.open();
  else if(tab===14)activeLab.open();
  else if(tab===13)causesLab.open();
  else if(tab===12)changeLab.open();
  else if(tab===11)memoryLab.open();
  else if(tab===10)collisionLab.open();
  else if(tab===9)listeningLab.open();
  else if(tab>=7)researchLab.open(tab);
  else if(tab>=5)pairLab.open(tab);
  else if(tab===4)clockLab.open();
  else if(tab===3)causalLab.open();
  else if(tab===2)spaceLab.open();
  else if(tab===1)updateGraph();
  else chooseDiagram();
}
function resetView(){
  panX=panY=0;
  $('sx').value=$('sy').value=1;
  $('geoFilter').selectedIndex=$('guide').selectedIndex=0;
  $('velocity').value=0;
}
function chooseDiagram(seed){
  selectedGeo={...([{name:'Левая грань',code:faceRule,seed:'121'},{name:'Наклон',code:tiltRule,seed:'1'},{name:'Правая грань',code:rightRule,seed:'1'},world][$('geoWorld').selectedIndex])};
  if(typeof seed==='string')selectedGeo.seed=seed;
  for(const b of $('geoStarts').children)b.classList.toggle('active',b.textContent===selectedGeo.seed);
  resetView();
  $('geoCode').textContent=selectedGeo.code;
  $('geoCell').replaceChildren(...Array.from(selectedGeo.seed,(s,i)=>new Option('Позиция '+i+' · '+s+' → '+(s==='1'?2:1),i)));
  $('geoMode').selectedIndex=0;
  measure();
}
async function measure(){
  const job=++geoJob;
  const {code,seed}=selectedGeo;
  try{
    const d=await request('geometry',{code,seed,ticks:255,index:+$('geoCell').value});
    if(job!==geoJob)return;
    diagramData=d;
    $('geoSeeds').textContent=seed+' → '+d.alternate;
    $('scales').innerHTML=d.scales.map(s=>`<tr><td>${s.n}</td><td>${fmt(s.total)}</td><td>${fmt(s.changed)}</td><td>${s.exponent?.toFixed(4)??'—'}</td></tr>`).join('');
    $('geoNote').textContent=code===faceRule&&seed==='121'&&d.alternate==='221'?
      'От такта 2 замена первой частицы меняет ровно 2⌊t/2⌋ + 1 соседних клеток. Выберите «Только различия», чтобы изолировать грань.':
      code===tiltRule&&seed==='1'?'Сдвиг на одну клетку за такт выравнивает центр. В первых 2ᵏ строках занято (3ᵏ⁺¹ − 1) / 2 клеток. Показатель роста рисунка стремится к log₂ 3 ≈ 1,585.':
      code===tiltRule&&seed==='121'?'Начиная с такта 1 это в точности рисунок старта 1, сдвинутый на две клетки вправо. Для выравнивания задайте скорость 1.':
      code===rightRule&&['1','121'].includes(seed)?'Слева повторяется 112001, справа — 01. За два такта граница смещается на две клетки вправо. Выберите «Только 2», чтобы выделить полосы слева.':
      'Различия показывают эффект одной выбранной замены. Число отличий зависит от входа и правила.';
    drawPattern();
  }catch(e){notify(e.message)}
}
function drawPattern(){
  if(!diagramData||$('pattern').hidden||$('geometry').hidden)return;
  const dim=setup($('geoCanvas'));if(!dim)return;
  const {c,w,h}=dim,d=diagramData,t=+$('geoTime').value,v=+$('velocity').value;
  const mode=$('geoMode').selectedIndex;
  const filter=$('geoFilter').value;
  $('sxLabel').textContent=(+$('sx').value).toFixed(2)+'×';
  $('syLabel').textContent=(+$('sy').value).toFixed(2)+'×';
  $('vLabel').textContent=v.toFixed(2);
  $('geoTick').textContent=t;
  $('geoLegend').textContent=['Исходная лента','Изменённая лента','Отличия от исходной'][mode]+' · x′ = x − vt';
  const lines=mode===2?d.differences:mode===1?d.altered:d.rows;
  let left=0,right=1;
  for(let j=0;j<=t;j++){
    const a=lines[j].search(/[12]/);if(a<0)continue;
    const b=Math.max(lines[j].lastIndexOf('1'),lines[j].lastIndexOf('2'));
    left=Math.min(left,d.origin+a-v*j);right=Math.max(right,d.origin+b+1-v*j);
  }
  const dx=Math.min(16,(w-28)/(right-left))*+$('sx').value,dy=Math.min(18,(h-20)/(t+1))*+$('sy').value;
  const x0=(w-dx*(right-left))/2-left*dx+panX,y0=(h-dy*(t+1))/2+panY;
  c.fillStyle=colors[0];c.fillRect(0,0,w,h);
  c.fillStyle='#252b40';
  for(let x=w/2%22;x<w;x+=22)for(let y=6;y<h;y+=22)c.fillRect(x,y,1.3,1.3);
  const gap=dx>3&&dy>3?.4:0;
  for(let j=0;j<=t;j++){
    const row=lines[j];
    for(let i=0;i<row.length;i++){
      if(row[i]==='0')continue;
      if(filter!=='0'&&(mode===2?d.rows[j][i]!==filter&&d.altered[j][i]!==filter:row[i]!==filter))continue;
      c.fillStyle=mode===2?'#ffaf66':colors[row[i]];
      c.fillRect(x0+(i+d.origin-j*v)*dx,y0+j*dy,dx-gap,dy-gap);
    }
  }
  const guide=$('guide').selectedIndex;
  if(guide){
    c.strokeStyle='white';c.lineWidth=1.5;c.setLineDash([5,4]);c.beginPath();
    for(let j=0;j<=t;j++){
      const x=guide===1?4-2*j+2*Math.floor(j/2):guide===2?j+.5+(selectedGeo.seed==='121'?2:0):
        1-2*j+2+6*Math.floor((j-1)/2)+(j%2?0:2);
      c.lineTo(x0+(x-j*v)*dx,y0+(j+.5)*dy);
    }
    c.stroke();
  }
  $('geoStats').textContent='Такт '+t+' · занято в оригинале '+d.mass[t]+' · изменено клеток '+d.changes[t]+'. Положение на экране не меняет эти числа.';
}
$('geoWorld').onchange=chooseDiagram;
for(const b of $('geoStarts').children)b.onclick=()=>chooseDiagram(b.textContent);
$('geoCell').onchange=measure;
for(const id of ['geoTime','velocity','geoMode','guide','sx','sy','geoFilter'])$(id).oninput=drawPattern;
$('geoReset').onclick=()=>{resetView();drawPattern()};
$('geoCanvas').onpointerdown=e=>{
  $('geoCanvas').setPointerCapture(e.pointerId);drag=[e.clientX-panX,e.clientY-panY];
};
$('geoCanvas').onpointermove=e=>{if(drag){panX=e.clientX-drag[0];panY=e.clientY-drag[1];drawPattern()}};
$('geoCanvas').onlostpointercapture=()=>drag=null;
$('still').onclick=()=>{$('velocity').value=0;drawPattern()};
$('align').onclick=()=>{
  const t=+$('geoTime').value;
  if(!diagramData||!t)return;
  const row=diagramData.rows[t],lo=row.search(/[12]/),hi=Math.max(row.lastIndexOf('1'),row.lastIndexOf('2'));
  if(lo<0)return notify('На выбранном такте нет частиц');
  $('velocity').value=(diagramData.origin+(lo+hi)/2-(selectedGeo.seed==='121'&&selectedGeo.code===tiltRule?2:0))/t;drawPattern();
};
$('geoLab').onclick=()=>openWorld({...selectedGeo,ticks:Math.max(1,+$('geoTime').value)});
$('geoPNG').onclick=()=>{
  const a=document.createElement('a');a.href=$('geoCanvas').toDataURL();a.download='geometry-'+selectedGeo.code+'.png';a.click();
};
new ResizeObserver(drawPattern).observe($('geoCanvas'));
async function updateGraph(){
  const id=++volumeJob;
  try{
    const v=await request('volume',{channels:+$('channels').value,stride:+$('stride').value});
    if(id!==volumeJob)return;
    volumeData=v;drawVolume();
  }catch(e){notify(e.message)}
}
function drawVolume(){
  const dim=setup($('volumeChart'));if(!dim||!volumeData)return;
  const {c,w,h}=dim,r=+$('radius').value,v=volumeData;
  const exponent=i=>Math.log2(v[i]/v[i/2]);
  $('netMetrics').innerHTML=[['V(R/2)',fmt(v[r/2])],['V(R)',fmt(v[r])],['Показатель',exponent(r).toFixed(3)]].map(([key,val])=>`<div><span>${key}</span><b>${val}</b></div>`).join('');
  const x=i=>36+(Math.log2(i)-1)*(w-66)/5,y=d=>h-32-d*(h-62)/3;
  c.font='12px Segoe UI';c.textAlign='center';c.fillStyle='#687188';
  for(let j=0;j<=3;j++){
    c.strokeStyle='#e3e5ee';c.beginPath();c.moveTo(28,y(j));c.lineTo(w-10,y(j));c.stroke();
    c.fillText(j,11,y(j)+4);
  }
  c.strokeStyle='#8055ef';c.lineWidth=2.5;c.beginPath();
  for(let i=2;i<=64;i*=2)c.lineTo(x(i),y(exponent(i)));
  c.stroke();
  for(let i=2;i<=64;i*=2){
    c.beginPath();c.arc(x(i),y(exponent(i)),i===r?7:4,0,Math.PI*2);
    c.fillStyle=i===r?'#079781':'#8055ef';c.fill();
    c.fillText(i,x(i),h-9);c.fillText(exponent(i).toFixed(2),x(i),y(exponent(i))-13);
  }
}
$('channels').onchange=$('stride').onchange=updateGraph;
$('radius').onchange=drawVolume;
new ResizeObserver(drawVolume).observe($('volumeChart'));
window.addEventListener('hashchange',route);
load(presets[0]);route();
