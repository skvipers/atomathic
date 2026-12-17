from itertools import combinations_with_replacement
from random import Random
import unittest

from experiments.logic import nested_depth_two as two
from experiments.logic import nested_observer as observer


class TwoBlockTests(unittest.TestCase):
    def test_subset_lemma(self):
        a = 8
        count = maximal = 0
        for row in combinations_with_replacement(range(1, a + 1), a):
            masks = two.representatives(a, row)
            if masks:
                residues = {sum(d for i, d in enumerate(row) if mask >> i & 1) % (a*a // 2)
                            for mask in masks}
                self.assertEqual(len(residues), a)
            else:
                maximal += 1
                self.assertEqual(row, (a,)*a)
            count += 1
        self.assertEqual((count, maximal), (6435, 1))

    def test_distinguishing_every_pair_including_endpoints(self):
        s = 64
        for x in (0, 1, s-1, s, s+1, 2*s-1, 2*s):
            weights = [x] + [y for y in range(10, 30) if y % s != x % s][:7]
            entries = tuple(two.profiles(s, weights))
            self.assertEqual(len(entries), 17)
            for i, (z, change) in enumerate(entries[:-1]):
                p = weights[i // 2]
                tail = p - change
                self.assertTrue(0 <= tail <= 2*s)
                self.assertIn(z + p, (s, 3*s))
                for other, d in entries[i+1:]:
                    self.assertTrue(0 <= other <= 2*s)
                    self.assertTrue(0 <= other+d <= 2*s)
                    if d == change:
                        self.assertEqual(other + d + tail, other + p)
                        self.assertNotEqual((other+p) % s, 0)
                    else:
                        self.assertEqual((p + other + other + d + tail) % 2, 1)

    def test_clocked_order_sensitive_table(self):
        rng = Random(818)
        kinds = set()
        for h in (8, 10, 12):
            w, k = 1 << (h // 2), 1 << h
            for mod in range(1, w + 1):
                def step(state, t, bit):
                    if t <= k//2:
                        return (state + bit) % mod
                    if t <= k:
                        return (3*state + bit + t) % w
                    return (state + bit) % (2 * (1 + t // w % (w // 2)))
                kind, (x, y) = two.witness(h, step)
                kinds.add(kind)
                self.assertEqual(two.run(step, x), two.run(step, y))
                self.assertNotEqual(two.label(h, x), two.label(h, y))
            for _ in range(4):
                # The first half preserves parity but reacts to the input order.
                salt = rng.choices(range(w), k=2*k + 1)
                def changing(state, t, bit):
                    return (state * (1 + 2*salt[t]) + (2*salt[t-1]+1)*bit) % w
                u = bytes([1]) + bytes(k-1)
                v = bytes(k-1) + bytes([1])
                kind, (x, y) = two.witness(h, changing)
                self.assertNotEqual(kind, "odd")
                self.assertEqual(sum(u), sum(v))
                self.assertTrue(any(two.run(changing, u[i:]+u[:i]) != two.run(changing, v)
                                    for i in range(10)))
                self.assertEqual(two.run(changing, x), two.run(changing, y))
        self.assertEqual(kinds, {"odd", "diagonal", "maximal"})

    def test_real_tree_construction_and_both_anchors(self):
        h, k, w = 8, 256, 16
        examples = [(lambda q,t,x: (q+x) % 15),
                    (lambda q,t,x: (q+x) % (14 if t <= 160 else 16)),
                    (lambda q,t,x: (q+x) % w)]
        for mod in range(1, w + 1):
            # On every w-th step merge the all-ones word with weight w-m.
            # Small m forces the lower prefix above the first anchor.
            def example(q, t, x, m=mod):
                if t <= k:
                    return (q + x) % w
                if (t - k - 1) % w == 0:
                    q = 0
                y = q + x
                if (t - k) % w == 0 and y == w:
                    return w - m
                return y
            examples.append(example)
        tested = set()
        for step in examples:
            kind, records = two.witness(h, step)
            self.assertEqual(len({two.run(step, r) for r in records}), 1)
            for record in records:
                d = two.label(h, record)
                if kind == "maximal":
                    tested.add(sum(record[:k]))
                if d == h:
                    word = record
                else:
                    p = 2 << d
                    weight = sum(record[:k]) // (k // p)
                    word = bytes([1])*weight + bytes(p-weight)
                tree = observer.from_word(word)
                original = list(observer.observe(tree, 2*k))
                for start in (0, k):
                    self.assertEqual(sorted(original[start:start+k]), sorted(record[start:start+k]))
        self.assertTrue({64, 192} <= tested)

    def test_width_error(self):
        with self.assertRaises(ValueError):
            two.witness(8, lambda q,t,x: q+x)


if __name__ == "__main__":
    unittest.main()
