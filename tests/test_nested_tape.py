import json
from itertools import product
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.logic import nested_tape as nested, tape


class NestedTests(unittest.TestCase):
    def test_graph(self):
        starts = (nested.two_level(b, regs) for b in range(16) for regs in product(range(4), repeat=3))
        self.assertEqual(nested.verify(2, 2, starts), (1024, 4088, 146))
        for n, depth, count in [(2, 1, 4), (2, 3, 16), (3, 2, 48)]:
            _, _, lanes, stride = nested.layout(n, depth)
            self.assertEqual(nested.verify(n, depth, nested.orbit(n, depth, count)),
                             (count, lanes*stride, stride))

    def test_period(self):
        for d in range(1, 11):
            a = nested.Nested(2, d)
            for i in range(2**(d+1)):
                path = a.step()
                self.assertEqual(sum(b << j for j, b in enumerate(path)), i % (2**d))
                self.assertEqual(a.blank(), i+1 == nested.period(d))
                if i+1 == 2**d and d >= 2:
                    self.assertEqual(a.state(), ("00", 0, 0))

    def test_each_state_at_depth_two(self):
        for b in range(16):
            for regs in product(range(4), repeat=3):
                a = nested.two_level(b, regs)
                seen = set()
                for _ in range(9):
                    key = (a.state(), tuple((v.pos, v.direction, tuple(sorted(v.marked)))
                                           for v in (a.root.children.get(i, nested.Node()) for i in range(2))))
                    if key in seen:
                        break
                    seen.add(key)
                    a.step()
                self.assertEqual(len(seen), 8)

    def test_sparse(self):
        tree = nested.Nested(10, 10000)
        self.assertEqual(tree.step(), (0,)*10000)
        self.assertEqual(tree.size(), 10000)
        self.assertEqual(tree.step(True), (0,)*10000)
        self.assertTrue(tree.blank())
        for n in (2, 3, 5, 10):
            a = nested.Nested(n, 6)
            seq = []
            for _ in range(200):
                predicted = tape.prediction(*a.state())[:3]
                seq.append(a.step())
                self.assertEqual(a.state(), predicted)
            for address in reversed(seq):
                self.assertEqual(a.step(True), address)
            self.assertTrue(a.blank())

    @unittest.skipUnless(shutil.which("node"), "requires Node")
    def test_web(self):
        js = """
const fs=require('fs'), src=fs.readFileSync('web/tape.js','utf8');
const arrows=['→','←'];
eval(src.slice(src.indexOf('  function nestedRows'),src.indexOf('  function drawNested'))+
  ';console.log(JSON.stringify(Array.from({length:65},(_,t)=>nestedRows(5,t,[]))))');
"""
        records = json.loads(subprocess.check_output(["node"], input=js.encode(),
                                                       cwd=Path(__file__).resolve().parents[1]))
        tree = nested.Nested(2, 5)
        for t, rows in enumerate(records):
            node = tree.root
            for row in rows:
                self.assertEqual(row["bits"], [int(i in node.marked) for i in range(2)])
                self.assertEqual(row["current"], node.pos)
                self.assertEqual(row["arrow"], "→←"[node.direction])
                node = node.children.get(node.pos, nested.Node())
            tree.step()
