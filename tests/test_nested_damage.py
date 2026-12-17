import json
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.logic import nested_damage as damage, nested_decode as dec, nested_decode_check as direct


class DamageTests(unittest.TestCase):
    def test_examples(self):
        for j,expected in [(1,(7,1,1)),(2,(12,0,2)),(3,(16,0,3)),(4,(20,0,4)),
                           (8,(32,0,8)),(16,(48,0,16)),(32,(64,0,32)),(64,(64,0,64)),
                           (86,(42,42,42)),(127,(1,5,1))]:
            self.assertEqual(damage.counts(6,j),expected)
        self.assertEqual([i for i,b in enumerate(damage.supports(6,127)[1],1) if b],
                         [3,7,15,31,63,127])

    def test_decoders(self):
        self.assertEqual(damage.physical_check(2),896)
        self.assertEqual(damage.inverse_check(6),127)
        for depth in range(1,9):
            n = 1<<depth
            unit = bytearray(2*n-1)
            for i in range(len(unit)):
                unit[i] = 1
                before,after = damage.supports(depth,i+1)
                self.assertEqual(dec.arrows(unit)[1:],before)
                d,b = dec.mixed(unit)
                self.assertEqual(d[1:]+b,after)
                self.assertEqual(damage.counts(depth,i+1),(sum(before),sum(d),sum(b)))
                self.assertFalse(any(x&y for x,y in zip(before[1:n-1],after[1:n-1])))
                unit[i] = 0

    def test_bounds(self):
        for depth in range(1,12):
            n = 1<<depth
            weights = [damage.counts(depth,j) for j in range(1,2*n)]
            self.assertEqual(max(w[0] for w in weights),n)
            self.assertEqual([j for j,w in enumerate(weights,1) if w[0]==n],list(range(n//2,n+1)))
            peak = damage.peak(depth)
            self.assertEqual(max(a+b for _,a,b in weights),peak)
            self.assertEqual(sum(weights[peak-1][1:]),peak)
        self.assertEqual(sum(damage.counts(100,damage.peak(100))[1:]),damage.peak(100))

    def test_leaf_search(self):
        for depth in range(1,8):
            n = 1<<depth
            d,b,trace = direct.direct(depth,[1]*(n-1),[i%2 for i in range(n-1)],[i%3==0 for i in range(n)])
            patterns = set()
            for j in range(2*n):
                corrupted = trace.copy()
                if j:
                    corrupted[j-1] ^= 1
                dirs,leaves = dec.state(corrupted)
                calls = []
                def query(i):
                    calls.append(i)
                    return leaves[i]^b[i]
                found = damage.locate(depth,query)
                self.assertEqual(found,j or None)
                self.assertEqual(len(set(calls)),depth+1)
                patterns.add(bytes(direct.xor(leaves,b)))
                if found:
                    self.assertEqual(direct.xor(dirs[1:]+leaves,d[1:]+b),damage.supports(depth,j)[1])
                    corrupted[found-1] ^= 1
                self.assertEqual(dec.state(corrupted),(d,b))
            self.assertEqual(len(patterns),2*n)

    def test_continuous(self):
        self.assertEqual(damage.repair_check(2),1920)
        for parity in (0,1):
            p = 8
            w = bytearray([parity]+[0]*7)
            record = w+w[:-1]
            self.assertEqual(damage.repair(record,p,parity),(None,w))
            for j in range(1,2*p):
                noisy = record.copy()
                noisy[j-1] ^= 1
                self.assertEqual(damage.repair(noisy,p,parity),(j,w))
            # At 2P-2 the last two phases occur only once.
            other = w.copy()
            other[-2] ^= 1
            other[-1] ^= 1
            a,b = w+w[:-2],other+other[:-2]
            a[p-2] ^= 1
            b[p-1] ^= 1
            self.assertEqual(a,b)

    def test_invalid(self):
        for d,j in [(0,1),(3,0),(3,16),(True,1),(2,1.5)]:
            with self.assertRaises(ValueError):
                damage.counts(d,j)
        for data,p in [([1],2),([2,0,0],2),([0]*5,3),([1,1,0,0,0,0,0],4)]:
            with self.assertRaises(ValueError):
                damage.repair(data,p)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_lab(self):
        js = """
const fs=require('fs'),assert=require('assert'),src=fs.readFileSync('web/tape.js','utf8');
const els={}, $=id=>els[id]??={}, write=(id,value)=>$(id).textContent=value;
eval(src.slice(src.indexOf('  function damageMasks'),src.indexOf('  function driven(')));
const result=[],rows=Array.from({length:127},(_,i)=>damageMasks(i+1));
for(let j=1;j<=127;j++){
  const {before,after}=rows[j-1];
  result.push([before.slice(1),after.slice(1)]);
  for(const spatial of [false,true]){
    drawDamage({rows,config:{spatial}},j-1);
    const cells=[...$('tapeScene').innerHTML.matchAll(/<i class="(lit|)" title="№ (\\d+)/g)];
    assert.equal(cells.length,254);
    cells.forEach(([,lit,t],i)=>assert.equal(+!!lit,(i<127?before:after)[+t]));
    assert.equal(+cells[8][2],spatial?12:9);
  }
}
console.log(JSON.stringify(result));
"""
        output = subprocess.check_output(["node"],input=js.encode(),cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(json.loads(output),[[list(a) for a in damage.supports(6,j)] for j in range(1,128)])
