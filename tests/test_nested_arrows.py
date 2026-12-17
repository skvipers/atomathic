import random
import unittest
from itertools import product

from experiments.logic import nested_arrows as arrows
from experiments.logic import nested_observer as obs


class ArrowTests(unittest.TestCase):
    def test_fixed_leaves(self):
        for d in (1,2):
            self.assertEqual(arrows.exhaustive(d),2**((2<<d)-1))
        for leaves in product(range(2),repeat=4):
            words = [word for word in product(range(2),repeat=8)
                     if arrows.compatible(word,leaves)]
            self.assertEqual(len(words),8)
            self.assertTrue(all(sum(w)%2 for w in words))
            for w in words:
                tree = arrows.from_prefix(w[:3],2,leaves)
                self.assertEqual(tuple(obs.observe(tree,8)),w)

    def test_empty(self):
        rng = random.Random(744)
        for depth in range(1,10):
            n = 1<<depth
            prefix = tuple(rng.randrange(2) for _ in range(n-1))
            tree = arrows.from_prefix(prefix)
            self.assertEqual(tree.depth,depth)
            stack = [tree.root]
            while stack:
                node = stack.pop()
                self.assertFalse(node.marked or node.pos)
                stack.extend(node.children.values())
            out = tuple(obs.observe(tree,2*n))
            self.assertEqual(out[:n-1],prefix)
            self.assertEqual(out[n:-1],prefix)
            self.assertNotEqual(out[n-1],out[-1])
            self.assertEqual(sum(out[:n])%2,int(depth>=2))
        self.assertFalse(arrows.compatible((1,0,0,0)))
        self.assertTrue(arrows.compatible((0,0,0,1)))

    def test_extend(self):
        rng = random.Random(745)
        bits = [rng.randrange(2) for _ in range(511)]
        deep = arrows.from_prefix(bits)
        for d in range(1,9):
            old = arrows.from_prefix(bits[:(1<<d)-1])
            for i in range(1,d+1):
                self.assertEqual(arrows.directions(old,i),arrows.directions(deep,i))
        self.assertEqual(list(obs.observe(deep,len(bits))),bits)

    def test_example_and_validation(self):
        tree = arrows.from_prefix(map(int,'1011010'))
        self.assertEqual([arrows.directions(tree,i) for i in (1,2,3)],
                         [(1,),(1,1),(0,0,1,1)])
        self.assertEqual(''.join(map(str,obs.observe(tree,16))),'1011010110110100')
        for args in [([1,1],1),([2],),([1],2,[0,1]),([],1,[0,3])]:
            with self.assertRaises(ValueError):
                arrows.from_prefix(*args)
