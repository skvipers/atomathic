import random
import unittest

from experiments.models import emergence as space


class SpaceTests(unittest.TestCase):
    def test_self_similar_family(self):
        for q, steps in space.MAX_STEPS.items():
            for t, (n, edges) in enumerate(space.assemble(q, 100, steps, 7)):
                self.assertEqual(n, q**t)
                self.assertEqual(len(edges), q*(n-1)//2)
                self.assertEqual(space.measure(n, edges)["diameter"], 2**t-1)
                if t:
                    adj = space.adjacency(n, edges)
                    self.assertEqual(sum(len(s)==q-1 for s in adj), q)
                    self.assertTrue(all(len(s) in (q-1,q) for s in adj))

    def test_degree_matched_control(self):
        for q, steps in space.MAX_STEPS.items():
            for p in (1, 50, 90, 100):
                rng = random.Random(q*p)
                for n, edges in space.assemble(q, p, steps, 53):
                    control = space.shuffled(n, edges, rng)
                    self.assertEqual(len(control), len(set(control)))
                    self.assertTrue(all(0 <= a < b < n for a,b in control))
                    g, h = space.adjacency(n, edges), space.adjacency(n,control)
                    self.assertEqual(list(map(len,g)), list(map(len,h)))
                    self.assertNotIn(-1, space.distances(h,0))

    def test_reference_path(self):
        result = space.measure(4, [(0,1),(1,2),(2,3)])
        self.assertEqual(result, dict(diameter=3,mean=1.6667,volume=[1,2.5,3.5,4]))
        with self.assertRaises(ValueError):
            space.measure(3, [(0,1)])

    def test_permutation_and_automaton(self):
        rng = random.Random(12)
        for seed in range(8):
            for t,(n,edges) in enumerate(space.assemble(3,100,6,seed)):
                relabel = list(range(n))
                rng.shuffle(relabel)
                moved = [(relabel[a],relabel[b]) for a,b in edges]
                mapping = space.correspondence(n, moved, t)
                self.assertTrue(mapping["exact"])
                self.assertEqual(len(set(mapping["cells"])), n)
                if t:
                    d = space.distances(space.adjacency(n,moved),mapping["anchors"][0])
                    self.assertEqual(d, [y for _,y in mapping["cells"]])
                    for r in range(1 << t):
                        self.assertEqual(d.count(r), 1 << r.bit_count())
                for x,y in mapping["cells"]:
                    self.assertEqual(x%2,0)
                    self.assertEqual((x//2)&y,x//2)
                    self.assertTrue(0 <= y < 2**t)

    def test_reproducibility(self):
        settings = dict(group=3, probability=70, steps=5, seed=42)
        run = space.experiment(**settings)
        self.assertEqual(run,space.experiment(**settings))
        self.assertEqual(run["frames"][0]["n"],1)
        self.assertEqual(run["frames"][1]["n"],3)
        self.assertNotIn("mapping",run["frames"][-1])
        self.assertLessEqual(run["frames"][-1]["n"],run["pool"])
        self.assertEqual(space.study(**settings,trials=3)["records"][0]["n"],
                         run["frames"][-1]["n"])

    def test_limits(self):
        for args in ({"steps":7},{"probability":0},{"seed":True},{"group":6},{"group":4,"steps":6}):
            with self.assertRaises(ValueError):
                space.experiment(**args)
