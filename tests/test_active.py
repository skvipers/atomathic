import json
from itertools import combinations
import unittest

from experiments.paths import TRIALS
from experiments.observers import active
from experiments.observers import causal
from experiments.observers import causes
from experiments.observers import observer_cover as cover


class ActiveTests(unittest.TestCase):
    def test_all_phases(self):
        data = active.trials()
        self.assertEqual(data,json.loads((TRIALS / 'active_trials.json').read_text()))
        self.assertEqual([r["first"] for r in data], [None]*4+[65,None,65,None,7,4,7,4])
        self.assertEqual([r["timed"] for r in data], [None]*4+[58,None,58,None,58,23,58,23])

    def test_direct_simulation_by_identity(self):
        # Independent update in original ABC slots without rotating the queue.
        for action,event in (("hold",1),("hold",2),("reflect",1),("reflect",2),("pass",4)):
            data = active.experiment(action,event)
            trigger = data["trigger"]
            for name in ("law","move"):
                sample = data["samples"][name]
                state = sample["state"].copy()
                bits = []
                for i,(a,b,c,contact) in enumerate(sample["path"]):
                    u,v = state[i%3]
                    row = data["ports"][v]
                    hit = sum(x==v for _,x in state)>1
                    step = -1 if hit and name=="move" else 1
                    w = row[(row.index(u)+step)%len(row)]
                    if i==trigger-1:
                        self.assertEqual(v,0)
                        if action=="hold":
                            w=v
                        elif action=="reflect":
                            w=u
                    if v==0 and i>=trigger:
                        bits.append(int(hit))
                    self.assertEqual((a,b,c,contact),(u,v,w,hit))
                    if v!=w:
                        state[i%3]=(v,w)
                self.assertEqual(causes.text(bits)[:len(sample["bits"])], sample["bits"])
        for args in (dict(event=True),dict(event=5),dict(action="unknown")):
            with self.assertRaises(ValueError):
                active.experiment(**args)

    def test_first_meeting(self):
        r = active.experiment()
        self.assertEqual((r["trigger"],r["first"],r["timed"]),(63,4,23))
        a,b = (r["samples"][k] for k in active.WORLDS)
        self.assertEqual((a["bits"][:4],b["bits"][:4]),("0000","0001"))
        self.assertEqual((a["answerAt"],b["answerAt"]),(27,26))


class CoverTests(unittest.TestCase):
    def test_real_network(self):
        for size in causal.SIZES:
            self.assertEqual(list(map(list,cover.network(size//3))),
                             causal.run(size,0,"queue")["portOrder"])

    def test_arbitrary_bits_use_only_one_node_per_triangle(self):
        for count in (9,27):
            ports = cover.network(count)
            for ones in (set(),set(range(count)),set(range(0,count,2))):
                row = cover.measure(ports,[cover.place(ports,count,ones)])[0]
                for i in range(count):
                    self.assertEqual(row[3*i:3*i+3],(bytes([0]),bytes([int(i in ones)]),b""))

    def test_small_graphs(self):
        data = json.loads((TRIALS / 'cover_trials.json').read_text())
        self.assertEqual(data["trials"],cover.exhaustive())
        self.assertEqual(sum(r["graphs"] for r in data["trials"]),1099)

    def test_web_witness(self):
        example = cover.example()
        records = cover.measure(cover.network(6),example["starts"])
        self.assertEqual(len(example["solution"]),5)
        self.assertTrue(cover.verifies(records,example["solution"],5))
        self.assertFalse(cover.verifies(records,example["solution"],4))
        for selection in combinations(example["nodes"],4):
            self.assertFalse(cover.verifies(records,selection,4))
        self.assertIsNone(cover.minimum([records[0],records[0]]))
