import json
from random import Random
import unittest

from experiments.logic import nested_pair_fast as fast, nested_pair_search as search
from experiments.logic import nested_pairs_check as controls


class PairSearchTests(unittest.TestCase):
    def test_exact(self):
        for d in range(1,5):
            self.assertIsNone(search.solve(d,2*d))
            self.assertEqual(max(search.verify(d,search.solve(d,2*d+1))),2*d+1)
        self.assertEqual(max(search.verify(5,search.solve(5,12))),12)

    def test_certificate(self):
        result = json.loads(search.PROGRAM.read_text(encoding="utf-8"))
        self.assertEqual((result["depth"],result["budget"]),(6,14))
        self.assertEqual(search.verify(6,result["tree"]),{12:330,13:7265,14:534})
        with self.assertRaises(ValueError):
            search.verify(6,0)
        with self.assertRaises(ValueError):
            search.verify(6,[1,0,0])

    def test_every_event(self):
        for d in range(1,8):
            n = 1<<d
            bound = fast.budget(d)
            for errors,v in controls.cases(controls.traces(d)):
                calls = []

                def probe(t):
                    self.assertTrue(1<=t<2*n)
                    calls.append(t)
                    return (v>>t)&1

                self.assertEqual(fast.locate(d,probe),errors)
                self.assertLessEqual(len(calls),bound)
                self.assertEqual(len(calls),len(set(calls)))

    def test_coarse_ambiguity(self):
        for k in range(2,10):
            for h in (0,1):
                for rho in range(k):
                    for sigma in range(-1,k):
                        for y in range(1<<max(0,min(rho,sigma))):
                            options = list(fast._options(k,h,y,rho,sigma))
                            self.assertLessEqual(len(options),2)

    def test_sparse_deep_cases(self):
        rng = Random(785)
        for d,bound in ((12,31),(40,88),(64,136),(100,208),(1000,2009)):
            self.assertEqual(fast.budget(d),bound)
            n = 1<<d
            for event in ((),(n,), (1,2),(2,3),(n,2*n-1),(n//2, n+n//2),
                          (2,n//2),(3,n//2),(n//2-1,n//2),(n//2+1, 3*n//4+1)):
                fast.run(d,event)
            # Stress unequal leading exponents and the lost high digit. Uniform
            # random pairs almost never hit the long common prefixes here.
            for _ in range(80):
                h = rng.choice([0,1,2,rng.randrange(d-1)])
                k = d-h
                a = rng.randrange(int(h==0),k)
                b = a if a==k-1 else rng.randrange(-1,k-1)
                z = rng.randrange(1<<max(0,min(a,b)))
                x = (((1<<a)+z)*2+1)<<h
                y = ((1<<b)+z)<<(h+1) if b>=0 else 0
                x += rng.randrange(1<<h)
                y += rng.randrange(1<<(h+(b<0 or (b==0 and h==0))))
                fast.run(d,tuple(j for j in (x,y) if j))

    def test_invalid(self):
        for event in ((1,1),(3,2,1),(0,),(16,)):
            with self.assertRaises(ValueError):
                fast.run(3,event)
        with self.assertRaises(ValueError):
            fast.locate(6,lambda t:2)
        with self.assertRaises(ValueError):
            search.solve(7,14)


if __name__=="__main__":
    unittest.main()
