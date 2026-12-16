'use strict';
const networkLab = (() => {
  const el = key => document.getElementById('nt'+key);
  const corners = [[215,34],[158,132],[272,132],[101,230],[44,328],[158,328],[329,230],[272,328],[386,328]];
  const descriptions = {
    memory:'У получателя остаются три разных рисунка. По ним можно узнать, какое сообщение было отправлено.',
    partial:'Достаточно отличить хотя бы одно сообщение от остальных. Два сообщения могут дать одинаковый след.',
    strict:'После получателя должен пройти ровно один импульс. Для A нужен шаг 80, для B — 70, для C — 90.',
    alone:'Оставляем только отправителя и получателя на прямой на том же расстоянии вдоль пути. Проверяем шаги 80, 70 и 90.'
  };
  let data, along=false, source=1, revision=0;
  const key = (a,b) => Math.min(a,b)*10+Math.max(a,b);

  function draw(){
    if(!data)return;
    const {observations,order,old,gaps,ring}=data;
    const metric=el('Metric').value;
    el('Description').textContent=descriptions[metric];
    const actual=observations.filter(r=>r[metric]);
    const reference=new Set(old.map(([a,b])=>key(a,b)));
    const edges=new Set(actual.map(r=>key(r.source,r.target)));
    const missing=old.filter(([a,b])=>!edges.has(key(a,b)));
    const common=old.length-missing.length;
    const targets=actual.filter(r=>r.source===source).map(r=>r.target);
    const points=along?corners.map((_,i)=>{
      const n=order.indexOf(i), angle=n*2*Math.PI/9;
      if(ring)return [215+158*Math.sin(angle),181-150*Math.cos(angle)];
      return [39+88*(n<5?n:9-n),n<5?108:252];
    }):corners;

    function link(a,b,kind){
      const [x,y]=points[a], [u,v]=points[b];
      const dx=u-x, dy=v-y, length=Math.hypot(dx,dy);
      const bend=kind==='extra'||(along&&!ring&&dy===0&&Math.abs(dx)>100)?length*.24:0;
      const cx=(x+u)/2-dy*bend/length, cy=(y+v)/2+dx*bend/length;
      const k=25/Math.hypot(u-cx,v-cy);
      const endX=u+(cx-u)*k, endY=v+(cy-v)*k;
      const marker=kind==='missing'?'':'marker-end="url(#nt-'+kind+')"';
      return `<path class="${kind}" d="M${x} ${y}Q${cx} ${cy} ${endX} ${endY}" ${marker}/>`;
    }
    const lines=missing.map(([a,b])=>link(a,b,'missing'));
    for(const r of actual){
      const kind=reference.has(key(r.source,r.target))?'match':'extra';
      lines.push(link(r.source,r.target,kind));
    }
    const nodes=points.map(([x,y],i)=>`<g transform="translate(${x} ${y})" data-node="${i}" role="button"
      aria-label="Источник № ${i+1}" aria-pressed="${source===i}" tabindex="0"
      class="${source===i?'origin':targets.includes(i)?'target':''}">
      <circle r="20"/><text y="6" text-anchor="middle">${i+1}</text></g>`);
    el('Graph').innerHTML=`<svg viewBox="0 0 430 363" aria-label="Направления передачи"><defs>
      ${['match','extra'].map(cls=>`<marker id="nt-${cls}" markerWidth="7" markerHeight="7" refX="5" refY="3" orient="auto"><path fill="${cls==='match'?'#50dfc8':'#ffaf62'}" d="M0 0L6 3L0 6Z"/></marker>`).join('')}
      </defs>${lines.join('')}${nodes.join('')}</svg>`;
    el('Graph').querySelectorAll('[data-node]').forEach(g=>{
      g.onclick=()=>{source=+g.dataset.node;draw()};
      g.onkeydown=e=>{
        if(e.key==='Enter'||e.key===' '){
          e.preventDefault();
          g.onclick();
          el('Graph').querySelector('[aria-pressed=true]').focus();
        }
      };
    });
    const same=data.equivalent[metric];
    const verdict=same?(common===old.length?'Графы совпадают':'Совпадут после перенумерации'):'Графы различаются при любой нумерации';
    el('Stats').innerHTML=`<span>Общие рёбра</span><strong>${common} <small>/ ${old.length}</small></strong>
      <div>Не хватает <b>${missing.length}</b></div><div>Лишние <b>${edges.size-common}</b></div>
      <section><i></i> Совпадение<br><i class="missing"></i> Нет связи<br><i class="extra"></i> Новая связь</section>
      <p id="ntVerdict">${verdict}</p>
      <p>Выберите узел на карте. Подсветятся его получатели.</p>`;
    const records=observations.filter(r=>r.source===source);
    const field=metric==='alone'?'isolated':metric==='strict'?'outgoing':'states';
    const title=field==='states'?'Остатки на диагонали после 106 шагов. Нули слева сохраняют смещение.':'Номера выходных импульсов для каждого сообщения.';
    const rows=records.map(r=>`<tr class="${r[metric]?'ntYes':''}"><td>${r.source+1} → ${r.target+1}</td>
      <td>${r.distance}</td>${r[field].map(x=>`<td>${(Array.isArray(x)?x.join(' '):x)||'∅'}</td>`).join('')}
      <td>${r[metric]?'Да':'—'}</td></tr>`).join('');
    el('Details').innerHTML=`<h2>Источник № ${source+1} → ${targets.length?targets.map(i=>'№ '+(i+1)).join(', '):'нет получателей'}</h2>
      ${records.length?`<p>${title} ∅ означает пустой результат.</p>
      <div><table><thead><tr><th>Путь</th><th>Клеток</th><th>A</th><th>B</th><th>C</th><th>Связь</th></tr></thead><tbody>${rows}</tbody></table></div>`:'<p>Здесь лента заканчивается. Впереди нет других молекул.</p>'}`;
  }
  function controls(){
    const {order,gaps,ring}=data;
    el('Route').innerHTML=order.map((n,i)=>{
      if(!gaps[i])return `<span><b>${n+1}</b>конец</span>`;
      const options=[216,218,220,222,224,226].map(d=>`<option ${d===gaps[i]?'selected':''}>${d}</option>`);
      return `<span><b>${n+1}</b><select aria-label="Расстояние от № ${n+1} до № ${order[(i+1)%9]+1}">${options.join('')}</select></span>`;
    }).join('')+(ring?'<span>↪ к № '+(order[0]+1)+'</span>':'');
    const picks=[...el('Route').querySelectorAll('select')];
    for(const pick of picks)pick.onchange=()=>open(picks.map(s=>+s.value));
  }
  async function open(distances){
    const token=++revision;
    el('Layout').onchange=el('Reset').onclick=()=>open();
    if(!distances)el('Route').replaceChildren();
    el('Metric').onchange=draw;
    [...el('Shape').children].forEach((b,i)=>b.onclick=()=>{
      along=i===1;
      for(const button of el('Shape').children){
        button.classList.toggle('active',b===button);
        button.setAttribute('aria-pressed',b===button);
      }
      draw();
    });
    try{
      const result=await request('m_network',{layout:el('Layout').value,distances});
      if(token!==revision)return;
      data=result;
      if(!distances)controls();
      draw();
    }catch(e){
      if(token===revision){
        data=null;
        for(const key of ['Graph','Stats','Route','Details'])el(key).replaceChildren();
        el('Description').textContent=e.message;
      }
    }
  }
  return {open};
})();
