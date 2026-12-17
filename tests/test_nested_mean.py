from collections import Counter
from fractions import Fraction
import json
from math import comb
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from experiments.logic import nested_mean as mean
from experiments.logic import nested_mean_check as check
from experiments.logic import nested_mean_median as median
from experiments.logic import nested_mean_work as work
from experiments.logic import nested_threshold as threshold


class MeanTests(unittest.TestCase):
    def test_denominators(self):
        a,b = mean.summary(3)
        self.assertEqual((a.average,b.average),(Fraction(19,10),Fraction(15,8)))
        self.assertEqual(set(range(11))-set(check.profile(3)),{1,5})
        a,b = mean.summary(6)
        self.assertEqual((a.average,b.average),(Fraction(223,84),Fraction(149,52)))
        a,b = mean.summary(20)
        self.assertEqual(a,mean.Stats(1398100,7257847,3728601,823026))
        self.assertEqual(b,mean.Stats(519022,3397903,1489615,257840))
        for d in (True,0,2,6.0):
            with self.assertRaises(ValueError):
                mean.mean(d)
        for t in (0,11):
            with self.assertRaises(ValueError):
                mean.levels(3).cost(t)

    def test_prices_and_bands(self):
        for d in range(3,13):
            check.check(d)
            packed = mean.levels(d)
            w = threshold.weights(d)
            prices = threshold.fixed_costs(w)
            self.assertEqual(check.dyck_prices(d),prices)
            self.assertEqual([packed.cost(t) for t in range(1,len(prices))],prices[1:])
            self.assertEqual(packed.stats(True).adaptive,
                             sum(prices[t].bit_length() for t in set(w)))
            prices[(1<<d)-1] += 1
            by_price = Counter(p for p in prices if 0 < p <= 4)
            self.assertEqual(median.counts(d),by_price)
            if d > 3:
                self.assertTrue(all(c <= prices[2*t-1] and c <= prices[2*t]
                                    for t,c in enumerate(prev) if t))
            prev = prices

    def test_correction(self):
        for d in (99,100,999,1000):
            numerator = 1+sum(2*h*comb(h-1,(h-1)//2) for h in range(1,d+1))
            self.assertEqual(mean.total(d),numerator)
            exact = float(mean.mean(d))
            self.assertLess(abs(exact-mean.estimate(d,True)),mean.estimate(d)/d**2)
            self.assertLess(abs(exact-mean.estimate(d,True)),abs(exact-mean.estimate(d)))

    def test_median_certificate(self):
        bound = median.lower()
        self.assertGreater(bound/median.TOP,Fraction(52838,100000))
        self.assertLess(bound/median.TOP,Fraction(52839,100000))
        self.assertEqual(median.counts(16),Counter({2:52902,4:13490}))
        self.assertEqual(median.excess(median.LEFT),Fraction(1,6))
        self.assertEqual(median.excess(0),Fraction(2,3))
        self.assertEqual(list(median.split(0,0,0)),[(1,0),(1,0)])
        for b in range(1,15):
            for k in range(b):
                self.assertLessEqual(median.risk(b,k,20),median.risk(b,k,10))

    def test_three_moments(self):
        for row in work.moments(13,table=True):
            d = row.depth
            w = threshold.weights(d)
            costs = threshold.fixed_costs(w)
            visits = Counter(w[1:])
            self.assertEqual(visits[(1<<d)-1],1)
            self.assertEqual(row.queries,sum(costs[t] for t in w))
            self.assertEqual(row.squares,sum(c*c for c in costs))
            self.assertEqual(row.coincidences,sum(c*c for c in visits.values()))
            self.assertEqual(row.average,Fraction(row.queries,len(w)-1))
        self.assertEqual(work.moments(20),work.Moments(20,58577231,145810669,67764101,4076))
        self.assertEqual(work.moments(40).queries,1158672778567191)
        for c in range(200):
            self.assertEqual(work.budget(c,"two"),sum(threshold.plan(c,2)))

    def test_different_excursions(self):
        def height(word):
            b = y = 0
            returns = set()
            for step,digit in enumerate(word,1):
                y = 2*y+(b+1)*int(digit)
                b += 1-2*int(digit)
                self.assertGreaterEqual(b,0)
                if b == 0:
                    returns.add(step)
            return y,returns
        self.assertEqual(height("001101001011"),(2208,{4,6,12}))
        self.assertEqual(height("010000011111"),(2208,{2,12}))

    @unittest.skipUnless(shutil.which("g++"),"requires G++")
    def test_cpp_certificates(self):
        Path("build").mkdir(exist_ok=True)
        with TemporaryDirectory(dir="build") as directory:
            for name in ("median","transition","rate"):
                source = f"native/nested_mean_{name}.cpp"
                exe = Path(directory).resolve()/f"{name}.exe"
                subprocess.run(["g++","-O2","-std=c++17",source,"-o",str(exe)],check=True)
                if name == "rate":
                    text = subprocess.check_output([str(exe)],text=True)
                    self.assertIn("checked=75241",text)
                    self.assertIn("rate=[231883580436,231883580438]/200000000000",text)
                    continue
                text = subprocess.check_output([str(exe),"--small"],text=True)
                expected = [(d,mean.summary(d)[0].at_most_two) for d in range(3,21)]
                self.assertEqual([tuple(map(int,line.split())) for line in text.splitlines()],expected)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_lab(self):
        js = r"""
const fs=require('fs'),assert=require('assert'),html=fs.readFileSync('web/index.html','utf8');
const els={}, $=id=>{
  assert(html.includes('id="'+id+'"'),id);
  return els[id]??={options:[]};
};
const modules=['diagnosis','tape-depth','tape'].map(k=>fs.readFileSync('web/'+k+'.js','utf8'));
const tape=eval(modules.join('\n')+'\ntapeLab;');
(async()=>{
  $('tapeMode').value='mean';
  const traces=[];
  for(const prior of ['integer','distinct','calibration']){
    for(const mode of ['fixed','two','adaptive']){
      $('meanPrior').value=prior;
      $('meanRounds').value=mode;
      const run=await tape.setup(()=>{});
      $('tapeSize').options=[1];
      assert.equal(run.config.mode,'mean');
      assert(!$('meanControls').hidden&&$('frontierControls').hidden);
      for(let i=0;i<=run.max;i++){
        tape.draw(run,i);
        const scene=$('tapeScene').innerHTML;
        assert(scene.includes('meanBoard')&&!/NaN|undefined|Infinity/.test(scene));
        const r=run.rows[i];
        const explanation=$('logicExplain').textContent.replace(/\s/g,' ');
        assert.equal(explanation.includes('3√'),prior==='integer'&&mode==='fixed');
        if(prior==='integer'&&mode==='fixed'&&r.depth===20){
          for(const num of ['5,352','5,196','5,191'])assert(explanation.includes(num));
        }
        if(prior==='distinct'&&r.depth===20){
          for(const num of ['1 398 100','519 022','879 078'])assert(explanation.includes(num));
        }
        assert.equal(r.groups.reduce((s,g)=>s+g.count,0),r.count);
        assert.equal(r.groups.reduce((s,g)=>s+g.work,0),r.total);
      }
      traces.push(run.rows);
    }
  }
  console.log(JSON.stringify(traces));
})().catch(err=>{console.error(err);process.exit(1)});
"""
        traces = json.loads(subprocess.check_output(["node","-e",js],encoding="utf-8"))
        self.assertEqual(len(traces),9)
        for d in (*range(3,12),16,20):
            for i,hist in enumerate(work.histograms(d)):
                for j,mode in enumerate(("fixed","two","adaptive")):
                    row = traces[3*i+j][d-3]
                    prices = work.price_histogram(hist,mode)
                    self.assertEqual(row["count"],prices.total())
                    self.assertEqual(row["total"],sum(c*v for c,v in prices.items()))
                    self.assertEqual(row["max"],max(prices))
                    rank = (prices.total()+1)//2
                    for c,v in sorted(prices.items()):
                        rank -= v
                        if rank <= 0:
                            self.assertEqual(c,row["median"])
                            break
                    for k,g in enumerate(row["groups"]):
                        block = {c:v for c,v in prices.items()
                                 if min(5,max(0,(c-1).bit_length()-1)) == k}
                        self.assertEqual(g["count"],sum(block.values()))
                        self.assertEqual(g["work"],sum(c*v for c,v in block.items()))
