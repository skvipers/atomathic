from functools import lru_cache
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.logic import nested_threshold as th


class ThresholdTests(unittest.TestCase):
    def test_examples(self):
        w = th.weights(6)
        self.assertEqual(th.four_leaves(),([],[(10,15,18,23)]))
        self.assertEqual(th.boundaries(w,63),[43,107])
        self.assertEqual(th.boundaries(w,64),[44,107])
        self.assertEqual(th.boundaries(w,65),[45,48,49,64,65,96,97,104])
        self.assertEqual(th.plan(4,2),(2,1))
        self.assertEqual(th.plan(4,3),(1,1,1))

    def test_closed_forms(self):
        for d in range(3,12):
            n = 1<<d
            self.assertEqual(th.verify(d)[:4],[2]*4)
            self.assertEqual(sum(th.plan(1<<((d-1)//2),d)),(d+1)//2)
            old = {j-n for j in th.peak_indices(d)}
            self.assertEqual({j-4*n for j in th.peak_indices(d+2)},
                             {k+offset for k in old for offset in (n//2,n)})

    def test_every_threshold_and_transcript(self):
        for d in range(3,7):
            n = 1<<d
            w = th.weights(d)
            masks = [bits for _,bits in th.decoded(d)]
            for t,c in enumerate(th.fixed_costs(w)+[0]):
                self.assertEqual(len({j%n for j in th.boundaries(w,t)}),c)
                for r in range(1,c.bit_length()+2):
                    worst = 0
                    for j,mask in enumerate(masks):
                        asked = []

                        def probe(batch):
                            asked.append(batch)
                            return [mask[s-1] for s in batch]

                        self.assertEqual(th.diagnose(w,t,r,probe),w[j]>=t)
                        self.assertLessEqual(len(asked),r)
                        worst = max(worst,sum(map(len,asked)))
                    self.assertEqual(worst,sum(th.plan(c,r)))

    def test_minimax(self):
        # No geometry assumptions. Partition by every possible batch of R757 replies.
        data = list(th.decoded(3))
        masks = [sum(b<<i for i,b in enumerate(bits)) for _,bits in data]

        @lru_cache(None)
        def price(group,t,r):
            if len({data[j][0]>=t for j in group})==1:
                return 0
            if not r:
                return 100
            best = 8
            for batch in range(1,256):
                k = batch.bit_count()
                if k>=best:
                    continue
                groups = {}
                for j in group:
                    groups.setdefault(masks[j]&batch,[]).append(j)
                if len(groups)>1:
                    best = min(best,k+max(price(tuple(g),t,r-1) for g in groups.values()))
            return best

        for t,c in enumerate(th.fixed_costs(th.weights(3))):
            for r in range(1,4):
                self.assertEqual(price(tuple(range(16)),t,r),sum(th.plan(c,r)))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            th.plan(-1,2)
        with self.assertRaises(ValueError):
            th.diagnose(th.weights(6),84,0,lambda _:())
        with self.assertRaises(ValueError):
            th.diagnose(th.weights(6),84,2,lambda _:[2,2])
        with self.assertRaises(ValueError):
            th.diagnose(th.weights(6),84,1,lambda _:[1,0,1,0])

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_lab(self):
        js = """
const fs=require('fs'),src=fs.readFileSync('web/tape.js','utf8');
const els={}, $=id=>els[id]??={}, write=(id,value)=>$(id).textContent=value;
eval(src.slice(src.indexOf('  function damageMasks'),src.indexOf('  function batchRun(')));
const run=thresholdRun();
run.rows.forEach((row,i)=>drawThreshold(run,i));
console.log(JSON.stringify(run));
"""
        raw = subprocess.check_output(["node"],input=js.encode(),cwd=Path(__file__).resolve().parents[1])
        run = json.loads(raw)
        w = th.weights(6)
        self.assertEqual(run["weights"],w)
        self.assertEqual(len(run["rows"]),85)
        for t,row in enumerate(run["rows"],1):
            edges = th.boundaries(w,t)
            self.assertEqual(row["ranges"],[[a,b-1] for a,b in zip(edges[::2],edges[1::2])])
            leaves = sorted({(e-1)%64+1 for e in edges})
            self.assertEqual(row["leaves"],leaves)
            self.assertEqual(row["adaptive"],len(leaves).bit_length())
