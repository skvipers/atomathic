import json
from itertools import product
from pathlib import Path
from random import Random
import shutil
import subprocess
import unittest

from experiments.logic import nested_decode as dec, nested_decode_check as check


class DecodeTests(unittest.TestCase):
    def test_examples(self):
        # The adjacent changes at 44 and 45 cancel at the target reading.
        dirs = [0]*63
        dirs[37] = dirs[53] = 1  # physical paths 00110 and 10110
        a = check.start(6,[0]*63,[0]*63,[0]*64)
        b = check.start(6,[0]*63,dirs,[0]*64)
        delta = check.xor(check.observe(a,63),check.observe(b,63))
        self.assertEqual([i+1 for i,b in enumerate(delta) if b],[44,46])
        z = dec.prefix_xor(delta)
        self.assertEqual((delta[44],z[45],z[13],dec.changed(z,45)),(0,1,0,1))
        self.assertEqual([t for t,b in enumerate(dec.arrows(delta)) if b],[44,45])
        self.assertEqual(check.large(8,100)[-1][-1],1)

    def test_all_starts(self):
        self.assertEqual(check.exhaustive(),(8192,131072))
        self.assertEqual(check.masks(3),128)

    def test_general(self):
        rng = Random(757)
        for depth in range(1,10):
            n = 1<<depth
            pos = rng.choices((0,1),k=n-1)
            for _ in range(5):
                d,l,a = check.direct(depth,pos,rng.choices((0,1),k=n-1),rng.choices((0,1),k=n))
                e,m,b = check.direct(depth,pos,rng.choices((0,1),k=n-1),rng.choices((0,1),k=n))
                self.assertEqual(dec.mixed(check.xor(a,b)),(check.xor(d,e),check.xor(l,m)))

    def test_leaf_counterexample(self):
        # Same directions. Leaf 00 changes the parity seen at the first descent.
        traces = [check.direct(2,[0]*3,[0]*3,[b,0,0,0])[2] for b in (0,1)]
        diff = check.xor(*traces)
        self.assertEqual(dec.arrows(diff[:3])[2],1)
        self.assertEqual(dec.mixed(diff),(bytearray(4),bytearray([1,0,0,0])))

    def test_interval(self):
        for delta in product((0,1),repeat=7):
            z = dec.prefix_xor(delta)
            for t in range(1,8):
                size = 1 << (t.bit_length()-1)
                self.assertEqual(dec.changed(z,t),sum(delta[t-size:t])%2)
                for i in range(7):
                    other = list(delta)
                    other[i] ^= 1
                    self.assertEqual(dec.changed(z,t)^dec.changed(dec.prefix_xor(other),t),
                                     int(t-size<=i<t))

    def test_validation(self):
        self.assertEqual(dec.arrows([]),bytearray([0]))
        for t in (0,-1,2,1.0,True):
            with self.assertRaises(ValueError):
                dec.changed([0,1],t)
        for invalid in ([],[1],[0,0],[0,1,0,0],[0,1,2]):
            with self.assertRaises(ValueError):
                dec.mixed(invalid)
            with self.assertRaises(ValueError):
                dec.state(invalid)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_lab(self):
        js = """
const fs=require('fs'),assert=require('assert'),src=fs.readFileSync('web/tape.js','utf8');
const els={}, $=id=>els[id]??={children:[]}, write=(id,value)=>$(id).textContent=value;
eval(src.slice(src.indexOf('  function treeState'),src.indexOf('  function driven('))+`
for(let k=0;k<=64;k++){
  const mask=new Set(Array.from({length:63},(_,i)=>i+1).filter(t=>k===64||t===k));
  const run=decodeRun(mask);
  run.rows.forEach((r,i)=>assert.equal(r.bit,Number(mask.has(i+1))));
}
const run=decodeRun(new Set([44,45]));
drawDecode(run,44);
assert($('logicLegend').textContent.includes('10110'));
assert.equal(run.rows[44].delta,0);
assert.equal(run.rows[44].bit,1);
console.log(JSON.stringify(run.sums));
`);
"""
        output = subprocess.check_output(["node"],input=js.encode(),cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(json.loads(output),[0]*44+[1,1]+[0]*18)
