from collections import Counter
from fractions import Fraction
import json
from math import comb
import shutil
import subprocess
import unittest

from experiments.logic import nested_mean_density as density
from experiments.logic import nested_mean_residues as residues
from experiments.logic import nested_threshold as threshold


class ResiduesTests(unittest.TestCase):
    def test_overlap_certificate(self):
        self.assertEqual(residues.overlap(6), (64, 2, Fraction(32, 189)))
        self.assertEqual(residues.overlap(20), (1009899, 104084, Fraction(336633, 1915714)))

    def test_from_reconstruction(self):
        for d in range(3, 10):
            samples = [v for v, _ in threshold.decoded(d) if v]
            self.assertEqual(len(samples), (2 << d) - 1)
            self.assertEqual(sum(v % 2 for v in samples), residues.odd_indices(d))
            for mod in (1, 2, 3, 4, 5, 6, 8, 24, 127):
                for repeated in (True, False):
                    values = samples if repeated else set(samples)
                    counts = Counter(v % mod for v in values)
                    self.assertEqual(residues.exact(d, mod, repeated=repeated),
                                     tuple(counts[i] for i in range(mod)))
        r = residues.compare(20, 8)
        self.assertEqual((r.count, r.odd, r.next_count, r.next_odd),
                         (519022, 116742, 1072863, 390031))
        self.assertAlmostEqual(float(r.tv), .0839066, places=6)
        self.assertEqual(r.success, r.parity_success)
        r = residues.compare(4, 8)
        self.assertGreater(r.success, r.parity_success)

    def test_residue_law_from_all_terminal_grids(self):
        for k in range(1, 9):
            m = 1 << k
            for sigma in (0, 1):
                counts = Counter()
                # A high initial tilt keeps every piece strictly increasing.
                for tilt in range(2*m+(sigma-k) % 2, 3*m, 2):
                    grid = density.leaf_grid(tilt, 3, k)
                    counts.update(v % m for v in grid)
                self.assertEqual(tuple(counts[i] for i in range(m)),
                                 tuple(v*m for v in residues.two_part(k, sigma)))
            products = Counter(i*j % m for i in range(m) for j in range(m))
            self.assertEqual(residues.paired(m),
                             tuple(Fraction(products[i], m*m) for i in range(m)))
        self.assertEqual(residues.two_part(3, 0), (3, 0, 1, 0, 3, 0, 1, 0))
        self.assertEqual(residues.two_part(3, 1), (2, 1, 1, 1, 0, 1, 1, 1))
        self.assertEqual(residues.paired(3), (Fraction(1, 3),)*3)

    def test_mix_and_decisions(self):
        for mod in (*range(1, 75), 128, 512, 3*256):
            even, odd = (residues.component(mod, i) for i in range(2))
            target = residues.paired(mod)
            self.assertEqual(residues.half_sum(even, odd), target)
            self.assertEqual(residues.distance(even, odd),
                             Fraction(1, 2) if not mod % 2 else 0)
            a, b = [residues.calibration(d, mod) for d in (6, 7)]
            self.assertEqual(residues.half_sum(a, b), target)
            self.assertEqual(residues.accuracy(a, b), Fraction(7 if not mod % 2 else 6, 12))
            flat = (Fraction(1, mod),)*mod
            self.assertEqual(residues.accuracy(target, flat),
                             Fraction(5 if not mod % 2 else 4, 8))
        for bad in (False, 0, -2, 3.5):
            with self.assertRaises(ValueError):
                residues.paired(bad)
        with self.assertRaises(ValueError):
            residues.two_part(1, 2)
        with self.assertRaises(ValueError):
            residues.mixing_graph(3, 2)

    def test_odd_mixing(self):
        for k in range(5):
            for q in (1, 3, 5, 7, 9, 15):
                graph = residues.mixing_graph(k, q)
                parents = Counter(v for group in graph.values() for v in group)
                self.assertEqual(set(parents), set(graph))
                self.assertTrue(all(count == 4 for count in parents.values()))
                for parity in (0, 1):
                    component = {p for p in graph if p[0] % 2 == parity}
                    self.assertTrue(any(v in graph[v] for v in component))
                    stack = [next(iter(component))]
                    reached = set(stack)
                    while stack:
                        for node in graph[stack.pop()]:
                            if node not in reached:
                                reached.add(node)
                                stack.append(node)
                    self.assertEqual(component, reached)

    def test_three_bits_and_active_frequencies(self):
        for b in range(-13, 14):
            shifts = []
            for word in ('001', '010', '100'):
                z, a = 0, b
                for bit in word:
                    z = 2*z + int(bit)*(a+1)
                    a += 1-2*int(bit)
                self.assertEqual(a, b+1)
                shifts.append(z)
            self.assertEqual(shifts, [b+3, 2*b+4, 4*b+4])
        for q in (*range(3, 130, 2), 511, 513, 4611):
            h = ((q-1).bit_length()+2)//3
            patterns = Counter()
            for r in range(1, q):
                num, active = 2*r % q, 0
                for _ in range(h):
                    active += 16*min(num, q-num) >= q
                    num = 8*num % q
                self.assertGreaterEqual(active, 1)
                patterns[active] += 1
            for w, count in patterns.items():
                self.assertLessEqual(count, 2*16**w*comb(h, w))

    @unittest.skipUnless(shutil.which("node"), "requires Node")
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
  $('tapeMode').value='residues';
  const traces=[];
  for(const prior of ['distinct','calibration','integer','work']){
    for(const modulus of [2,3,4,5,6,8,10,12]){
      for(const view of ['product','guess']){
        $('residuePrior').value=prior;$('residueMod').value=String(modulus);$('residueView').value=view;
        const run=await tape.setup(()=>{});
        $('tapeSize').options=[1];
        assert.equal(run.config.mode,'residues');
        assert(!$('residueControls').hidden&&$('meanControls').hidden);
        for(let i=0;i<=run.max;i++){
          tape.draw(run,i);
          const scene=$('tapeScene').innerHTML;
          assert(scene.includes('residueBoard')&&!/NaN|undefined|Infinity/.test(scene));
          const r=run.rows[i];
          assert.equal(r.counts.reduce((x,y)=>x+y),r.size);
          assert(Math.abs(r.pair.reduce((x,y)=>x+y)-1)<1e-12);
          assert(r.success>=(r.parity??.5)-1e-12);
          assert(r.success<=1+1e-12);
        }
        if(view==='guess')traces.push([prior,modulus,run.limit,run.target,
          run.rows.map(r=>[r.counts,r.next.counts,r.tv,r.success,r.parity])]);
      }
    }
  }
  console.log(JSON.stringify(traces));
})().catch(err=>{console.error(err);process.exit(1)});
"""
        data = json.loads(subprocess.check_output(["node", "-e", js], encoding="utf-8"))
        self.assertEqual(len(data), 32)
        for prior, mod, limit, target, rows in data:
            self.assertEqual(len(rows), 18)
            expected = (residues.paired(mod) if prior in ("calibration", "distinct")
                        else (Fraction(1, mod),)*mod)
            for x, y in zip(expected, limit, strict=True):
                self.assertAlmostEqual(float(x), y)
            products = Counter(i*j % mod for i in range(mod) for j in range(mod))
            self.assertEqual(target, [products[i]/(mod*mod) for i in range(mod)])
            for d in range(3, 10):
                w = threshold.weights(d)
                levels = range(1, max(w)+1)
                if prior == 'work':
                    counts = [0]*mod
                    for i, c in enumerate(threshold.fixed_costs(w)):
                        counts[i % mod] += c
                else:
                    values = dict(integer=levels, distinct=set(w[1:]), calibration=w[1:])[prior]
                    hist = Counter(t % mod for t in values)
                    counts = [hist[i] for i in range(mod)]
                self.assertEqual(rows[d-3][0], counts)
            if prior == 'distinct' and mod == 8:
                r = residues.compare(20, 8)
                for x, y in zip(rows[-1][2:], (r.tv, r.success, r.parity_success), strict=True):
                    self.assertAlmostEqual(x, float(y))
