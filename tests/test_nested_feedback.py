import json
from itertools import product
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.logic import nested_feedback as feedback, nested_tape as nt


class FeedbackTests(unittest.TestCase):
    def test_graph(self):
        starts = (nt.two_level(b,r,feedback=True) for b in range(16) for r in product(range(4),repeat=3))
        self.assertEqual(nt.verify(2,2,starts,feedback=True), (1024,4536,162))
        for n, depth, count in [(2,3,16),(3,2,816)]:
            _,_,lanes,period = nt.layout(n,depth,feedback=True)
            self.assertEqual(nt.verify(n,depth,nt.orbit(n,depth,count,feedback=True),feedback=True),
                             (count,lanes*period,period))

    def test_binary(self):
        for b in range(16):
            for regs in product(range(4),repeat=3):
                tree = nt.two_level(b,regs,feedback=True)
                direction = []
                for i in range(8):
                    direction.append(tree.root.direction)
                    tree.step()
                self.assertEqual(sum(direction)%2,1)
                self.assertNotEqual(direction[:4],direction[4:])
        tree = nt.Nested(2,10000,feedback=True)
        for i in range(7):
            tree.step()
        for i in range(7):
            tree.step(True)
        self.assertTrue(tree.blank())

    def test_periods(self):
        self.assertEqual(feedback.measured(3,2,False),(24,72,[8]*3))
        self.assertEqual(feedback.measured(3,2),(272,816,[96,80,96]))
        self.assertEqual(feedback.measured(3,3,False),(24,216,[8]*3))
        self.assertEqual(feedback.measured(3,3),(10085216,30255648,[3363824,3357568,3363824]))

    @unittest.skipUnless(shutil.which("node"), "requires Node")
    def test_web(self):
        js = """
const fs=require('fs'), src=fs.readFileSync('web/tape.js','utf8');
const arrows=['→','←'];
eval(src.slice(src.indexOf('  function nestedRows'),src.indexOf('  function drawNested'))+
  ';console.log(JSON.stringify([Array.from({length:513},(_,t)=>nestedRows(8,t,[],true)),Array.from({length:817},(_,t)=>ternaryRows(t,[],true).rows)]))');
"""
        records = json.loads(subprocess.check_output(["node"], input=js.encode(),
                                                       cwd=Path(__file__).resolve().parents[1]))
        for frames, width, depth in zip(records,(2,3),(8,2)):
            tree = nt.Nested(width,depth,feedback=True)
            for rows in frames:
                node = tree.root
                for r in rows:
                    self.assertEqual(r["bits"],[int(i in node.marked) for i in range(width)])
                    self.assertEqual(r["current"],node.pos)
                    self.assertEqual(r["arrow"],"→←"[node.direction])
                    node = node.children.get(node.pos,nt.Node())
                tree.step()
            tree.step(True)
            self.assertTrue(tree.blank())
