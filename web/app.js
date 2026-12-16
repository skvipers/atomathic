'use strict';
const $ = id => document.getElementById(id);
const paths = {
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
  const id=['lab','atlas','evo','saved','observers','geometry','chemistry'].includes(key)?key:'lab';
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
