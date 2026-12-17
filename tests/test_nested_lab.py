import json
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.logic import nested_lab as ui, nested_threshold as th


class DiagnosisLabTests(unittest.TestCase):
    def test_windows(self):
        for d in range(3,10):
            costs = th.fixed_costs(th.weights(d))
            for focus in ('half','seven','two','worst','custom'):
                run = ui.window(depth=d,focus=focus,target="0")
                self.assertEqual(int(run["worst"]),max(costs))
                self.assertEqual(run["rows"][run["focus"]]["t"],run["config"]["center"])
                for row in run["rows"]:
                    t = int(row["t"])
                    c = costs[t] if t<len(costs) else 0
                    self.assertEqual((row["cost"],row["adaptive"]),(str(c),c.bit_length()))
        run = ui.window(128,focus="custom",target=str((2<<128)-1))
        self.assertEqual(run["rows"][-1]["cost"],"0")
        self.assertEqual(run["size"],str((2<<128)-1))

    def test_invalid(self):
        for d in (1,129,6.0,None,True):
            with self.assertRaises(ValueError):
                ui.window(d)
        for t in (None,1.0,{},"1e3","0x20","-1","١","0"*41,"128"):
            with self.assertRaises(ValueError):
                ui.window(6,"custom",t)
        for choice in (None,[],"unknown"):
            with self.assertRaises(ValueError):
                ui.window(6,choice)
        for args in ((13,13),(0,-1),(True,0),(0,128),(0,0,"unknown")):
            with self.assertRaises(ValueError):
                ui.pair_trace(*args)
        for args in ((False,0),(0,25),(0,0,85),(0,1,77,8)):
            with self.assertRaises(ValueError):
                ui.verdict(*args)
        for args in ((True,7),(4,4),(1,128),(4,7,"first",2),(4,5,"bad")):
            with self.assertRaises(ValueError):
                ui.access_trace(*args)
        for args in ((11,1),(3,4),(2,0),(2,1,{}),(7,4,"bad"),(7,4,"clean",65536)):
            with self.assertRaises(ValueError):
                ui.depth_trace(*args)
        for args in ((40,),(0,),(-1,),(True,),(4,65536)):
            with self.assertRaises(ValueError):
                ui.block_trace(*args)

    def test_access_examples(self):
        extra = ui.access_trace()
        self.assertEqual(extra["errors"],(32,96))
        self.assertEqual(extra["batches"][1],tuple(range(32,43)))
        self.assertEqual(extra["budget"],27)
        self.assertEqual(ui.access_trace(4,7)["planId"],4218)
        self.assertEqual(ui.access_trace(68,70)["matches"],4321)
        for a,b in ((4,5),(6,10),(4,7),(64,96),(68,70),(1,3),(66,67)):
            for period in ("first","always"):
                p = ui.access_trace(a,b,period)
                self.assertEqual(p,ui.access_trace(b,a,period))
                self.assertTrue({a,b}.isdisjoint(p["batches"][0]))
                if period=="always" and p["conflict"]:
                    self.assertIsNone(p["budget"])
                    self.assertEqual(len(p["batches"][0]),125)
                else:
                    self.assertEqual(sum(map(len,p["batches"])),p["budget"])

    def test_depth_examples(self):
        for channel,m in zip(ui.CHANNELS,(256,511,768,513,1280)):
            for segments in (False,True):
                run = ui.depth_trace(channel=channel,segments=segments)
                self.assertEqual(run["max"],m)
                self.assertEqual(run["cuts"][-1],m)
                self.assertEqual(run["mixed"].count("1"),run["ordered"].count("1"))
                self.assertEqual(run["weight"],5)
        self.assertEqual(ui.depth_trace(channel="loss")["mixed"].count("1"),79)
        self.assertEqual(ui.depth_trace(channel="clean")["mixed"].count("1"),40)

    def test_long_common_prefix(self):
        for d in range(1,40):
            for sample in (0,99,65535):
                run = ui.block_trace(d,sample)
                a,b = run["rows"][-1],run["twin"]
                self.assertEqual((a["tag"],b["tag"]),(d,40))
                self.assertEqual((a["parity"],b["parity"]),(0,1))
                self.assertEqual(b["weight"],1+a["weight"])
                self.assertEqual(a["weight"],run["rows"][-2]["weight"])
                self.assertTrue(all(0<=row["code"]<row["available"]<=128
                                    for row in [*run["rows"],b]))
                self.assertEqual(len(run["rows"]),run["max"]+1)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_tape_integration(self):
        js = """
const fs=require('fs'),assert=require('assert'),html=fs.readFileSync('web/index.html','utf8');
const els={}, $=id=>{
  assert(html.includes('id="'+id+'"'),id);
  return els[id]??={options:[]};
};
const {archives,traces,blocks}=JSON.parse(fs.readFileSync(0,'utf8'));
let current;
const request=async(tag,data)=>{
  assert.equal(tag,current.batches?'tape-access':current.twin?'tape-blocks':'tape-depth');
  return current;
};
const moduleSource=['diagnosis','tape-depth','tape'].map(k=>fs.readFileSync('web/'+k+'.js','utf8'));
const main=eval(moduleSource.join('\\n')+'\\ntapeLab;');
(async()=>{
  $('tapeMode').value='access';
  for(const plan of archives){
    current=plan;
    const run=await main.setup(()=>{});
    $('tapeSize').options=[1];
    assert.equal(run.config.mode,'access');
    assert.equal($('scopeControls').hidden,true);
    for(let i=0;i<=run.max;i++){
      main.draw(run,i);
      const scene=$('tapeScene').innerHTML;
      assert(scene.includes('pairCompare'));
      assert(!scene.includes('NaN')&&!scene.includes('undefined'));
      assert.equal((scene.match(/ blocked|class="blocked/g)||[]).length,i<=1?2:0);
    }
    if(plan.budget===null){
      assert(run.rows.at(-1).live.length>=2);
      assert($('tapeScene').innerHTML.includes('Неразличимые версии'));
      assert($('tapeScene').innerHTML.includes('Скрытые ответы'));
    }else assert.equal(run.rows.at(-1).live.length,1);
  }
  $('tapeMode').value='memory';
  for(const trace of traces){
    current=trace;
    const run=await main.setup(()=>{});
    assert.equal(run.config.mode,'memory');
    assert.equal($('scopeControls').hidden,false);
    assert.equal($('accessControls').hidden,true);
    assert.equal(run.answer,trace.config.depth);
    assert.equal(run.recovered,trace.weight*2**(trace.config.maximum-trace.config.depth));
    for(const [t] of run.stops){
      main.draw(run,t);
      const scene=$('tapeScene').innerHTML;
      assert(scene.includes('scopeBoard'));
      assert(!scene.includes('NaN')&&!scene.includes('undefined'));
    }
    assert($('logicLegend').textContent.endsWith(' '+trace.config.depth));
  }
  $('tapeMode').value='blocks';
  for(const plan of blocks){
    current=plan;
    const run=await main.setup(()=>{});
    assert.equal(run.config.mode,'blocks');
    assert.equal($('scopeControls').hidden,true);
    assert.equal($('blocksControls').hidden,false);
    run.rows.forEach((row,t)=>{
      main.draw(run,t);
      const scene=$('tapeScene').innerHTML;
      assert(scene.includes('scopeChart'));
      assert(!scene.includes('NaN')&&!scene.includes('undefined'));
      assert.equal(scene.includes('changed'),t===33);
      assert(scene.includes(row.code.toString(2).padStart(7,'0')));
    });
    assert($('logicLegend').textContent.endsWith('40'));
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        archives = [ui.access_trace(a,b,how) for how in ("first","always")
                    for a,b in ((4,5),(4,7),(68,70),(32,64),(64,96),(66,67))]
        archives.append(ui.access_trace(68,70,rank=4321))
        traces = [ui.depth_trace(h,d,c,seed,segments) for c in ui.CHANNELS for segments in (False,True)
                  for h,d,seed in ((2,1,0),(7,4,0),(7,7,811),(10,1,9))]
        data = dict(archives=archives,traces=traces,blocks=[ui.block_trace(d) for d in (4,31,39)])
        subprocess.run(["node","-e",js],input=json.dumps(data).encode(),check=True,
                       cwd=Path(__file__).resolve().parents[1])

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_trap_search_and_all_five_bit_inputs(self):
        js = r"""
const fs=require('fs'),assert=require('assert'),html=fs.readFileSync('web/index.html','utf8');
const els={}, $=id=>{
  assert(html.includes('id="'+id+'"'),id);
  return els[id]??={options:[]};
};
const sources=['diagnosis','tape-depth','tape'].map(k=>fs.readFileSync('web/'+k+'.js','utf8'));
const main=eval(sources.join('\n')+'\ntapeLab;');
const step=eval(sources[1].slice(sources[1].indexOf('  function five('),
    sources[1].indexOf('  function trap('))+'\nfive;');
// All orderings and weights, retaining just one code per weight whenever
// the paths agree. Include impossible histories in the width check.
function complete(initial,offset){
  let codes=[initial];
  for(let i=1;i<=256;i++){
    const next=[];
    for(let w=0;w<codes.length;w++)for(const bit of [0,1]){
      const state=step(codes[w],offset+i,bit);
      assert(Number.isInteger(state)&&state>=0&&state<32);
      if(next[w+bit]!==undefined)assert.equal(state,next[w+bit]);
      next[w+bit]=state;
    }
    codes=next;
  }
  return codes;
}
const first=complete(0,0),second=new Map();
let legal=0;
for(const [x,q] of first.entries()){
  if(!second.has(q))second.set(q,complete(q,256));
  for(const [y,d] of second.get(q).entries()){
    if((x+y)%2){assert.equal(d,8);legal++}
    else if(x===y&&x%128){assert.equal(d,7-Math.log2(x&-x));legal++}
  }
}
assert.equal(legal,33278);
(async()=>{
  $('tapeMode').value='trap';$('trapRule').value='counter';$('trapExtra').checked=false;
  const sample=await main.setup(()=>{});
  $('tapeSize').options=[1];
  assert.deepEqual(sample.pair.map(x=>x.depth),[1,4]);
  assert.equal($('trapControls').hidden,false);
  assert.equal($('blocksControls').hidden,true);
  async function example(render){
    $('trapExtra').checked=false;
    const short=await main.setup(()=>{});
    $('trapExtra').checked=true;
    const long=await main.setup(()=>{});
    const [a,b]=short.pair;
    assert.equal(a.end,b.end);
    assert.notEqual(a.depth,b.depth);
    for(const [i,row] of short.pair.entries()){
      const extended=long.pair[i];
      assert.equal(row.word.length,512);
      assert.equal(row.word,extended.word);
      assert.equal(row.x,row.word.slice(0,256).split('1').length-1);
      assert.equal(row.y,row.word.slice(256).split('1').length-1);
      assert.equal(row.end,row.states[512]);
      assert(row.states.every(x=>Number.isInteger(x)&&x>=0&&x<16));
      assert.equal(extended.states[512],row.depth);
      assert.equal(row.depth,second.get(first[row.x])[row.y]);
    }
    if(render)for(const run of [short,long])for(const [t] of run.stops){
      main.draw(run,t);
      const svg=$('tapeScene').innerHTML;
      assert(svg.includes('trapBoard')&&svg.includes('<polyline'));
      assert(!svg.includes('undefined')&&!svg.includes('NaN'));
    }
  }
  for(let i=2;i<=16;i++)for(let j=2;j<=16;j++){
    $('trapFirst').value=i;$('trapLast').value=j;
    await example(i===14&&j===16);
  }
  for(let i=0;i<32;i++){$('trapNext').onclick();await example(i===0)}
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node","-e",js],check=True,cwd=Path(__file__).resolve().parents[1])

    def test_strategies(self):
        for a,b in ((13,77),(64,0),(0,0)):
            trace = ui.pair_trace(a,b)
            self.assertEqual(len(trace["batches"][0]),64)
            self.assertEqual(len(trace["batches"]),6 if a else 1)
            self.assertEqual(sum(map(len,trace["batches"])),70 if a else 64)
            self.assertEqual(ui.pair_trace(b,a,"adaptive"),ui.pair_trace(a,b,"adaptive"))
        for limit in (1,63,64,65,84):
            for r in range(1,8):
                for j in (0,1,64,86,127):
                    for lie in (0,1,3,5,8,24):
                        data = ui.verdict(j,lie,limit,r)
                        self.assertLessEqual(len(data["batches"]),r)
                        self.assertLessEqual(sum(map(len,data["batches"])),data["budget"])
        self.assertEqual(ui.verdict()["budget"],6)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_ui_replay(self):
        js = """
const fs=require('fs'),assert=require('assert'),src=fs.readFileSync('web/tape.js','utf8');
const els={}, $=id=>els[id]??={},policy=JSON.parse(fs.readFileSync('data/certificates/nested_noisy6.json'));
eval(src.slice(src.indexOf('  function damageMasks'),src.indexOf('  function drawDamage')));
const {windows,pairs,verdicts}=JSON.parse(fs.readFileSync(0,'utf8'));
let current;
const request=async(tag,data)=>tag==='nested-noisy6'?policy:tag==='tape-frontier'?windows[data.depth]:current;
const main=eval(fs.readFileSync('web/diagnosis.js','utf8')+'\\ndiagnosisLab;');
main.bind(()=>{});
(async()=>{
  let budget=0,steps=0;
  for(let j=0;j<128;j++)for(let lie=0;lie<=11;lie++){
    $('noisyError').value=j;$('noisyLie').value=lie;
    const run=await main.setup('noisy',damageMasks);
    let alive=128;
    const actual=damageMasks(j).after;
    run.rows.forEach((row,i)=>{
      const remaining=row.strikes.filter(v=>v<=1).length;
      assert(remaining<=alive);
      alive=remaining;
      assert.equal(row.strikes[j],Number(lie>0&&lie<=row.total));
      for(const check of row.checks)assert.equal(check.value,actual[63+check.leaf]^(lie===check.number));
      if(j===86)main.draw(run,i);
    });
    assert.equal(alive,1);
    budget=Math.max(budget,run.rows.at(-1).total);steps=Math.max(steps,run.max);
  }
  assert.equal(budget,11);assert.equal(steps,9);
  $('noisyGoal').value='verdict';$('noisyGoal').onchange();
  for(const [j,lie,plan] of verdicts){
    current=plan;
    $('noisyError').value=j;$('noisyLie').value=lie;
    const run=await main.setup('noisy',damageMasks);
    run.rows.forEach((row,i)=>main.draw(run,i));
    assert.equal(run.targets[j],plan.answer);
    assert($('tapeScene').innerHTML.includes(plan.answer?'Порог достигнут':'Ущерб ниже порога'));
  }
  const starts=[];
  for(const plan of pairs){
    current=plan;
    const run=await main.setup('pairs',damageMasks);
    assert.equal(run.rows[0].live.length,8129);
    let active=8129;
    run.rows.forEach((row,i)=>{
      assert(row.live.includes(run.actual));
      assert(row.live.length<=active);active=row.live.length;
      main.draw(run,i);
      assert($('tapeScene').innerHTML.includes('pairPlot'));
      assert(!$('tapeScene').innerHTML.includes('NaN'));
    });
    if(plan.strategy==='leaves'&&[64,13*128+77].includes(run.actual))starts.push(run.rows[1].live);
    if(plan.strategy==='adaptive')assert.equal(active,1);
  }
  assert.equal(starts.length,2);
  assert.equal(starts[0].length,64);
  assert.deepEqual(starts[0],starts[1]);
  for(const d of [6,40,128]){
    $('frontierDepth').value=d;$('frontierFocus').value='seven';$('frontierValue').value='';
    const run=await main.setup('frontier');
    run.rows.forEach((row,i)=>{
      main.draw(run,i);
      const html=$('tapeScene').innerHTML;
      assert(html.includes(BigInt(row.t).toLocaleString('ru-RU')));
      assert(html.includes(BigInt(row.cost).toLocaleString('ru-RU')));
      assert(!html.includes('NaN'));
    });
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        windows = {d:ui.window(d) for d in (6,40,128)}
        pairs = [ui.pair_trace(a,b,mode) for mode in ("leaves","adaptive","batch","fixed","count","detect")
                 for a,b in ((0,0),(1,0),(13,77),(64,0),(64,65),(1,127))]
        verdicts = [(j,lie,ui.verdict(j,lie,t,r)) for j in (0,86,127)
                    for t,r in ((63,1),(64,2),(65,4),(84,3)) for lie in (0,1,5,20)]
        data = dict(windows=windows,pairs=pairs,verdicts=verdicts)
        subprocess.run(["node","-e",js],input=json.dumps(data).encode(),check=True,
                       cwd=Path(__file__).resolve().parents[1])
