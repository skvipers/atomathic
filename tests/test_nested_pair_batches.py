import unittest
from random import Random

from experiments.logic import nested_pair_batches as batch, nested_pairs_check as controls


class PairBatchTests(unittest.TestCase):
    def test_all_small_rounds(self):
        for d in range(1,7):
            n = 1<<d
            columns = controls.traces(d)
            for r in range(1,d+1):
                worst = 0
                for errors,value in controls.cases(columns):
                    calls = []

                    def probe(ts):
                        calls.append(ts)
                        return [(value>>t)&1 for t in ts]

                    self.assertEqual(batch.locate(d,r,probe),errors)
                    self.assertLessEqual(len(calls),r)
                    flat = [t for ts in calls for t in ts]
                    self.assertTrue(all(1<=t<2*n for t in flat))
                    self.assertEqual(len(set(flat)),len(flat))
                    worst = max(worst,len(flat))
                self.assertLessEqual(batch.lower(d,r),worst)
                self.assertLessEqual(worst,batch.budget(d,r))
                if r<=2:
                    self.assertEqual(worst,batch.budget(d,r))

    def test_early_adjacent_subsets(self):
        for d in range(1,8):
            n = 1<<d
            columns = controls.traces(d)
            diff = [u^v for u,v in zip(columns[:n],columns[1:n+1])]
            sets = [sum(((v>>t)&1)<<i for i,v in enumerate(diff)) for t in range(1,2*n)]
            for i,a in enumerate(sets):
                for b in sets[:i]:
                    self.assertIn(a&b,(0,a,b))

    def test_mixed_and_same_shell(self):
        rng = Random(788)
        for d,r in [(8,2),(11,3),(20,4),(40,10),(64,20),(1000,333)]:
            n = 1<<d
            for event in ((),(n,), (1,2),(2,3),(n,2*n-1),(n//2, n+n//2),
                          (2,n//2),(3,n//2),(n//2-1,n//2),(n//2+1, 3*n//4+1)):
                batch.run(d,r,event)
            for _ in range(10 if d==1000 else 100):
                size = 1<<rng.randrange(1,d)
                q = rng.randrange(2*n//size)
                x = q*size+rng.randrange(size//2)
                y = q*size+size//2+rng.randrange(size//2)
                batch.run(d,r,tuple(j for j in (x,y) if j))
        self.assertEqual(batch.budget(6,2),26)
        self.assertEqual(batch.lower(6,2),26)
        self.assertEqual(batch._two(64)[0],34)
        self.assertEqual(batch.lower(1000,1000),2001)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            batch.run(4,0,())
        with self.assertRaises(ValueError):
            batch.run(4,1,(0,))
        with self.assertRaises(ValueError):
            batch.locate(5,2,lambda ts:[0])


if __name__=="__main__":
    unittest.main()
