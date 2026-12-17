import unittest

from experiments.logic import nested_pair_access as access, nested_pair_minors as minors


class PairMinorsTests(unittest.TestCase):
    def test_counts(self):
        for d,(trees,terms,packets) in enumerate((
                (1,1,1),
                (3,1,3),
                (27,3,21),
                (4563,21,2409),
                (142954227,987,35094477)),1):
            check = minors.audit(d)
            self.assertEqual((check.trees,check.terms,check.packets),(trees,terms,packets))
            self.assertEqual(check.packets,access.plans(d))

    def test_without_parity_factorization(self):
        # Enumerate each feasible set of forbidden pairs, using the full minor.
        for d in range(2,6):
            lap,pairs = minors._graph(d)
            masks = [(frozenset(),1)]
            for pair in pairs:
                masks += [(chosen|pair,-sign) for chosen,sign in masks if chosen.isdisjoint(pair)]
            total = 0
            for chosen,sign in masks:
                ids = [t for t in range(1,len(lap)) if t not in chosen]
                total += sign*minors._determinant([[lap[v][w] for w in ids] for v in ids])
            check = minors.audit(d)
            self.assertEqual(len(masks),check.terms)
            self.assertEqual(total,check.packets)

    def test_bounds(self):
        for d in (0,-1,7,True,2.0):
            with self.assertRaises(ValueError):
                minors.audit(d)


if __name__=="__main__":
    unittest.main()
