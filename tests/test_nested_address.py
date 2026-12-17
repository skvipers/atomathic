import json
from itertools import product
from pathlib import Path
import random
import shutil
import subprocess
import unittest

from experiments.logic import nested_address as addr, nested_arrows as arrows
from experiments.logic import nested_world as world, nested_tape as nt


class AddressTests(unittest.TestCase):
    def test_running_graft(self):
        rng = random.Random(748)
        tree = nt.Nested(2,1,feedback=True)
        for depth in range(1,8):
            for _ in range(11):
                tree.step()
            n = 1<<depth
            block = tuple(rng.randrange(2) for _ in range(n))
            root = tree.root
            prefix = addr.graft(tree,block)
            self.assertIs(tree.root,root)
            self.assertEqual(tree.depth,depth+1)
            self.assertEqual(tuple(arrows.obs.observe(tree,2*n-1)),prefix+block)
        with self.assertRaises(ValueError):
            addr.graft(tree,(0,1))

    def test_arrival(self):
        for d in range(1,8):
            for path in product(range(2),repeat=d-1):
                t = addr.first(path)
                self.assertEqual(addr.address(t),path)
                self.assertEqual(t,2**(d-1)+sum(b<<i for i,b in enumerate(path)))
                tree = nt.Nested(2,d,feedback=True)
                addr.compare(tree,[path],2**(d+1))
        self.assertEqual(addr.first((1,0,0)),9)
        self.assertEqual(addr.first((0,0,1)),12)
        self.assertEqual(addr.first((1,)*99),2**100-1)
        self.assertEqual(addr.exhaustive(),7168)

    def test_late_multiple_inputs(self):
        rng = random.Random(750)
        for d in range(2,8):
            n = 1<<d
            tree = arrows.from_prefix([rng.randrange(2) for _ in range(n-1)],d,
                                      [rng.randrange(2) for _ in range(n)])
            stack = [tree.root]
            while stack:
                node = stack.pop()
                node.pos = rng.randrange(2)
                stack.extend(node.children.values())
            for _ in range(8):
                paths = rng.sample([addr.address(t) for t in range(1,n)],min(n-1,5))
                addr.compare(tree,paths,2*n)
                tree.step()
            zero = nt.Nested(2,d,feedback=True)
            for s in range(n):
                path = rng.choice(paths)
                size = 1<<len(path)
                self.assertEqual(addr.first(addr.relative(zero,path)),size+(addr.first(path)-s)%size)
                zero.step()

    def test_ring(self):
        self.assertEqual(world.exhaustive(2,8),1024)
        self.assertEqual(world.exhaustive(4,8),4096)
        rng = random.Random(751)
        for m in (2,4,8,16,32):
            word = tuple(rng.randrange(2) for _ in range(m))
            inputs = tuple(rng.randrange(2) for _ in range(3*m))
            y = world.verify(word,inputs)
            z = world.verify(word,(0,)*len(inputs))
            for k in range(len(inputs)+1):
                self.assertEqual(y[k]^z[k],sum(inputs[k-m//2::-m])%2 if k>=m//2 else 0)
        for invalid in [(),(0,),(1,0,1),(1,2)]:
            with self.assertRaises(ValueError):
                world.encode(invalid)

    def test_affine(self):
        for path1,path2 in product([(),(0,),(1,),(1,0)],repeat=2):
            answers = []
            for u,v in product((0,1),repeat=2):
                tree = world.encode((1,0,0,1))
                if u:
                    addr.flip(tree,path1)
                tree.step()
                if v:
                    addr.flip(tree,path2)
                answers.append(tuple(arrows.obs.observe(tree,16)))
            for bits in zip(*answers):
                self.assertEqual(sum(bits)%2,0)

    def test_periods(self):
        from collections import Counter
        for m in (2,4,8):
            periods = Counter(world.closed_period(w) for w in product(range(2),repeat=m))
            expected = {1:1,3:3}
            g = 2
            while 2*g<=m:
                expected[3*g] = 2**(2*g)-2**g
                g *= 2
            self.assertEqual(periods,expected)

    @unittest.skipUnless(shutil.which("node"),"requires Node")
    def test_web(self):
        js = """
const fs=require('fs'),assert=require('assert'),src=fs.readFileSync('web/tape.js','utf8');
eval(src.slice(src.indexOf('  function treeState'),src.indexOf('  function drawArrival'))+`
for(let d=2;d<=6;d++)for(let i=0;i<2**(d-1);i++){
  const path=Array.from({length:d-1},(_,j)=>(i>>j)&1);
  const a=arrivals(path);
  assert.equal(a.number,i+2**(d-1));
  assert.deepEqual(a.rows.flatMap(([l,r],t)=>l!==r?[t+1]:[]),
    [a.number,a.number+1,a.number+a.cycle,a.number+1+a.cycle]);
}
for(const size of [2,4,8])for(let i=0;i<2**size;i++){
  const start=Array.from({length:size},(_,j)=>(i>>j)&1);
  const bits=Array.from({length:32},(_,j)=>(j+i)%3?1:0);
  for(const loop of [false,true])driven(start,bits,loop);
}
console.log(JSON.stringify(driven([1,0,0,0],[0,1,0,0,1,1,0,0],false).rows.map(r=>r.decoded[0])));
`);
"""
        output = subprocess.check_output(["node"],input=js.encode(),cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(tuple(json.loads(output)),world.verify((1,0,0,0),(0,1,0,0,1,1,0,0)))
