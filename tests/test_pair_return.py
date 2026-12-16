from collections import deque
import unittest

from experiments.matter.formation import classify, split
from experiments.matter.inverter import sweep
from experiments.signals.length_probe import horizontal, measure
from experiments.matter.m_counter import A
from experiments.signals import pair_return as pr


def small_graph(start, budget):
    """Independent two-tape graph, ordered by ordinary time instead of total cost."""
    root = A*start, A*(start+1), False
    todo = deque([(root, 0)])
    seen = {root: 0}
    best = [budget+1]*2
    while todo:
        (s, t, diff), p = todo.popleft()
        if diff:
            a, b = split(s), split(t)
            if a and b:
                k = min(pr.level(start, *a), pr.level(start+1, *b))
                for j in range(k):
                    best[j] = min(best[j], p)
        for c in (0, 1):
            if p+c > budget:
                continue
            x, u = sweep(s, c)
            y, v = sweep(t, c)
            key = x.lstrip('0'), y.lstrip('0'), diff or u != v
            if key[0] and key[1] and seen.get(key, budget+1) > p+c:
                seen[key] = p+c
                todo.append((key, p+c))
    return best


class PairReturnTest(unittest.TestCase):
    def test_examples(self):
        self.assertTrue(pr.audit())
        self.assertEqual([pr.query(m).count('1') for m in range(1, 7)], [3, 5, 7, 9, 9, 12])
        self.assertEqual([pr.MASS[m].count('1') for m in range(1, 7)], [2, 2, 6, 7, 9, 10])
        self.assertEqual(small_graph(1, 3), [2, 3])
        self.assertEqual(small_graph(2, 5), [2, 5])
        self.assertEqual(pr.replay(1, 3, pr.MIXED, strict=False)[0], [(5,), (11, 12), ()])
        self.assertEqual([measure(m, pr.MIXED)['molecules'][0][1] for m in (1, 2, 3)], [3, 0, 0])

    def test_triplets_and_pairs(self):
        for size in (2, 3):
            for m in (1, 2, 3, 4, 5, 6, 9, 17):
                word = pr.query(m, size)
                outputs, shift = pr.replay(m, size, word, repeats=2)
                self.assertEqual(len(set(outputs)), size)
                if m >= 6:
                    self.assertEqual(shift, 7+5*(m-(7-size)))
                    self.assertEqual(word.count('1'), 9+3*(m-(7-size)))

    def test_distinct_return_conditions(self):
        for size, w, cost, tier in (
                (3, pr.MIXED, 6, 2), (3, pr.THREE, 7, 4),
                (4, pr.QUAD_MIXED, 10, 2), (4, pr.QUAD, 11, 4),
                (5, pr.FIVE_MIXED, 13, 2), (5, pr.FIVE_DRIFT, 14, 3),
                (5, pr.QUINT, 15, 4)):
            self.assertEqual(w.count('1'), cost)
            self.assertEqual(pr.tier_of(1, size, w), tier)
            outputs, _ = pr.replay(1, size, w, strict=tier == 4)
            self.assertEqual(len(set(outputs)), size)
        for size in (4, 5):
            for start in (1, 2, 6, 13):
                w = pr.query(start, size)
                outputs, shift = pr.replay(start, size, w, repeats=2)
                self.assertEqual(shift, size+4+5*(start-1))
                self.assertEqual(len(set(outputs)), size)
        for m in range(1, 6):
            w = pr.FIVE_DRIFT
            d = measure(m, w*4)
            self.assertEqual(d['final'], '0'*(4*(10 if m == 1 else 7))+A*m)
            self.assertEqual(d['response'], [i*len(w)+t for i in range(4)
                                              for t in measure(m, w)['response']])
        self.assertEqual(measure(4, pr.QUINT)['final'], measure(6, pr.QUINT)['final'])
        self.assertEqual(measure(5, pr.QUINT)['response'], measure(6, pr.QUINT)['response'])

    def test_classification_without_a_promise(self):
        for m in list(range(1, 20))+[64, 130]:
            for w, shift, reply in (
                (pr.IS_ONE_DRIFT, 4 if m == 1 else 5, [21, 22, 23] if m == 1 else []),
                (pr.IS_ONE, 5, [22, 23] if m == 1 else []),
                (pr.IS_TWO, 8 if m == 1 else 7, [] if m == 2 else [31]),
                (pr.LIMIT, 7, [22, 23, 43] if m == 1 else [] if m == 2 else [43])):
                d = measure(m, w*2)
                self.assertEqual(d['final'], '0'*(2*shift)+A*m)
                self.assertEqual(d['response'], reply+[len(w)+t for t in reply])
            self.assertEqual(measure(m, pr.IS_TWO_MIXED)['response'], [25] if m == 2 else [])
            self.assertEqual(measure(m, pr.LIMIT_MIXED)['response'],
                             [35] if m == 1 else [30] if m == 2 else [])
        with self.assertRaises(ArithmeticError):
            pr.universal(pr.IS_ONE, [(5, 4, (22,)), (5, 4, ())])
        for arg in ((True, 3), (0, 3), (1, 2.0), (1, 6)):
            with self.assertRaises(ValueError):
                pr.query(*arg)

    def test_horizontal_repetition(self):
        for start, size, w in ((1, 3, pr.THREE), (4, 3, pr.SIX),
                               (1, 4, pr.QUAD), (1, 5, pr.QUINT),
                               (1, 5, pr.FIVE_DRIFT), (1, 6, pr.LIMIT)):
            for m in range(start, start+size):
                events = measure(m, w)['response']
                seed, epoch = horizontal(m, capacity=6, word=w*3)
                products = classify(seed)
                self.assertEqual(len(products['molecules']), m)
                self.assertFalse(products['units'])
                self.assertEqual(products['escaped'], [epoch+t+i*len(w)
                                                       for i in range(3) for t in events])
        self.assertEqual(len(measure(4, pr.THREE)['molecules']), 2)
        self.assertEqual(len(measure(7, pr.SIX)['molecules']), 6)


if __name__ == '__main__':
    unittest.main()
