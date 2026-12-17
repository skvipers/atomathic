import json
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.logic import nested_batches as batch, nested_damage as damage


class BatchTests(unittest.TestCase):
    def test_strategies(self):
        for d in (1,2,3):
            costs = batch.verify(d)
            for r,expected in enumerate(costs,1):
                for clean in (False,True):
                    self.assertEqual(batch.brute(d,r,clean),expected)
        self.assertEqual(batch.verify(6),[64,15,10,9,8,7,7])

    def test_example(self):
        calls = []
        def check(leaves):
            calls.append([s+1 for s in leaves])
            return [int(s>=22) for s in leaves]
        self.assertEqual(batch.locate(6,2,check),86)
        self.assertEqual(calls,[[1,9,17,25,33,41,49,57],[18,19,20,21,22,23,24]])

    def test_large(self):
        for d in (1,3,6,10,20,30,40):
            self.assertEqual(batch.plan(d,1),(1<<d,))
            self.assertEqual(batch.plan(d,d+1),(2,)+(1,)*(d-1))
            self.assertEqual(sum(batch.plan(d,d)),d+1)
            if d>1:
                self.assertGreater(sum(batch.plan(d,d-1)),d+1)
        n = 1<<40
        for j in (1,n-1,n,n+1,n+123456789,2*n-1,2*n):
            answer = batch.locate(40,8,lambda leaves:[s<j<=s+n for s in leaves])
            self.assertEqual(answer,None if j==2*n else j)

    def test_peaks(self):
        self.assertEqual(list(batch.peak_indices(6)),[*range(74,79),*range(82,87)])
        for d in range(1,11):
            n = 1<<d
            peaks = list(batch.peak_indices(d))
            truth = [j for j in range(1,2*n) if sum(damage.counts(d,j)[1:])==damage.peak(d)]
            self.assertEqual(peaks,truth)
            if d>=3:
                self.assertEqual(len(peaks),(1 if d%2 else 5)*2**((d-3)//2))
                paths = [format(j-n,f'0{d}b')[::-1] for j in peaks]
                self.assertEqual(sum(all(a!=b for a,b in zip(p,p[1:])) for p in paths),1)

    def test_invalid(self):
        for d,r in [(1,0),(0,1),(3,1.5),(1,True)]:
            with self.assertRaises(ValueError):
                batch.plan(d,r)
        for replies in [(),(0,2,0,0),(1,0,1,1)]:
            with self.assertRaises(ValueError):
                batch.locate(6,3,lambda _:replies)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_lab(self):
        js = """
const fs=require('fs'),assert=require('assert'),src=fs.readFileSync('web/tape.js','utf8');
const els={}, $=id=>els[id]??={}, write=(id,value)=>$(id).textContent=value;
eval(src.slice(src.indexOf('  function damageMasks'),src.indexOf('  function driven(')));
const result=[],masks=Array.from({length:128},(_,j)=>damageMasks(j).after.slice(64));
for(let r=1;r<=7;r++){
  let worst=0;
  for(let j=0;j<=127;j++){
    const run=batchRun(r,j);
    let possible=Array.from({length:128},(_,i)=>i+1);
    assert(run.max<=r);
    run.rows.forEach(({checks,low,high},i)=>{
      possible=possible.filter(x=>checks.every(([leaf,b])=>masks[x%128][leaf-1]===b));
      assert.deepEqual(possible,Array.from({length:high-low+1},(_,k)=>low+k));
      drawBatches(run,i);
      assert.equal(($('tapeScene').innerHTML.match(/batchNew/g)||[]).length,checks.length);
    });
    assert.deepEqual(possible,[j||128]);
    worst=Math.max(worst,run.rows[run.max].total);
  }
  result.push(worst);
}
console.log(JSON.stringify(result));
"""
        output = subprocess.check_output(["node"],input=js.encode(),cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(json.loads(output),batch.verify(6))
