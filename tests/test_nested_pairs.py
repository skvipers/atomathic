import unittest

from experiments.logic import nested_pairs as pairs, nested_pairs_check as check


class PairTests(unittest.TestCase):
    def test_from_physical_starts(self):
        self.assertEqual(check.physical(1),16*7)
        self.assertEqual(check.physical(2),1024*29)
        self.assertEqual(check.physical(3,3),3*121)

    def test_all_error_sets(self):
        for d in range(1,7):
            n = 1<<d
            total,groups,imitations,worst = check.exhaustive(d)
            self.assertEqual(total,2*n*n-n+1)
            self.assertEqual((groups,imitations),(n*(n-1)+2,3*(n-1)))
        self.assertEqual(worst,[32,11,8,7,6,6])

    def test_optimal(self):
        for d,target in enumerate(((2,3,3),(4,6,6),(7,8,12)),1):
            self.assertEqual(check.brute_fixed(d),target)
            self.assertEqual(check.brute_rounds(d),[sum(pairs.direction_plan(d,r)) for r in range(1,d+1)])
        for d in range(3,17):
            cost = [len(pairs.fixed(d,task)) for task in ("detect","count","repair")]
            self.assertEqual(cost,[2*d+1,2*d+2,3<<(d-1)])

    def test_direct_singletons_and_large_depth(self):
        for d in (6,40,1000):
            n = 1<<d
            for event in ((),(1,),(2,),(3,),(4,),(n//2+31,),(n,),(n+1,),(2*n-1,),
                          (1,n+1),(n//2,n),(n-1,n+1)):
                def probe(batch):
                    return tuple(pairs.response(n,t,event) for t in batch)
                self.assertEqual(any(probe(pairs.fixed(d,"detect"))),bool(event))
                self.assertEqual(pairs.classify(d,probe),event if len(event)<2 else None)
            self.assertEqual(sum(pairs.direction_plan(d,d)),d)

    def test_special_masks(self):
        self.assertEqual(pairs.candidates([0]*8),[()])
        self.assertEqual(pairs.candidates([1,1,1,0,0,0,0,0]),[(3,),(8,11)])
        self.assertEqual(pairs.candidates([1,0,0,1]),[(1,7),(3,5)])
        for mask in ([],[1],[1,1,0],[1,2],[0,1,0,1]):
            with self.assertRaises(ValueError):
                pairs.candidates(mask)
        with self.assertRaises(ValueError):
            pairs.resolve([1]*4,1,lambda ts:[])
        with self.assertRaises(ValueError):
            pairs.resolve([0]*8,0,lambda ts:[])
        with self.assertRaises(ValueError):
            pairs.fixed(1,"unknown")
        with self.assertRaises(ValueError):
            pairs.column(4,8,1)


if __name__=="__main__":
    unittest.main()
