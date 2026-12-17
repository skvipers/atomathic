from functools import lru_cache
import json
from math import isqrt
import unittest

from experiments.logic import nested_noisy as noisy
from experiments.logic import nested_noisy_bounds as bounds
from experiments.logic import nested_noisy_check as check


class NoisyTests(unittest.TestCase):
    def test_finite_lemmas(self):
        self.assertEqual(bounds.finite_lemmas(),(
            (27,11,51,10),(-21,27,7),(46,325,147),[6,8,9,10,11,12,14,15,16]))

    def test_line_frontier(self):
        # Direct recursive cuts. Keep the actual sequence of remaining
        # lie budgets, without any recurrence on the maximum left flank.
        @lru_cache(None)
        def possible(t,bits):
            if len(bits)<2:
                return True
            if not t:
                return False
            for i in range(1,len(bits)):
                if (possible(t-1,bits[:i]+(0,)*sum(bits[i:]))
                        and possible(t-1,(0,)*sum(bits[:i])+bits[i:])):
                    return True
            return False

        for t,table in bounds.triangles(14,7):
            for x,row in enumerate(table):
                for q,cap in enumerate(row):
                    self.assertEqual(cap,bounds.frontier(t,x,q))
                    for p in range(15-x-q):
                        bits = (0,)*p+(1,)*x+(0,)*q
                        self.assertEqual(possible(t,bits),p<=cap,(t,p,x,q))

    def test_literal_minimax(self):
        model = check.Literal(4)
        self.assertEqual(model.cost(6),9)
        model = check.Literal(3)
        self.assertEqual([model.cost(r) for r in range(1,9)],[24,11,9,8,8,8,8,8])
        # D=2. Every multiset of leaf checks up to three copies per leaf.
        # Compare all line shapes, the two-query exception and spent subsets.
        model = check.Literal(2)
        n = model.n
        for r in range(1,7):
            self.assertEqual(model.cost(r),noisy.cost(2,r))
            for p in range(n+1):
                for x in range(n-p+1):
                    for q in range(n-p-x+1):
                        a = ((1<<x)-1)<<p
                        b = ((1<<(p+x+q))-1)^a
                        price = model.value(a,b,r)
                        self.assertIsNotNone(noisy._line(price,r,p,x,q))
                        if price:
                            self.assertIsNone(noisy._line(price-1,r,p,x,q))
            for a in range(1,n):
                b = n-a
                spent = (((1<<b)-1)<<a)|(((1<<b)-1)<<(n+a))
                price = model.value((1<<a)-1,spent,r)
                self.assertIsNotNone(noisy._wide(price,r,a,b))
                self.assertIsNone(noisy._wide(price-1,r,a,b))
            for b in range(1,1<<(2*n)):
                price = model.value(0,b,r)
                indices = tuple(i for i in range(2*n) if b>>i&1)
                self.assertIsNotNone(noisy._spent(price,r,n,indices))
                if price:
                    self.assertIsNone(noisy._spent(price-1,r,n,indices))

    def test_batches(self):
        table = [[6,5],[12,7,7,6],[24,11,9,8],[48,17,13,11,10,9]]
        for d,row in enumerate(table,1):
            for r,target in enumerate(row,1):
                self.assertEqual(check.verify(d,r)[0],target)
        self.assertEqual(noisy.cost(6,1),192)
        self.assertEqual(noisy.cost(6,9),11)

    def test_adaptive_replay(self):
        for d,target in enumerate([5,6,8,9,10,11,12,14],1):
            self.assertEqual(check.verify(d,None)[0],target)

    def test_two_rounds(self):
        # Compare the square-root construction against the general gap DP.
        for d in range(1,7):
            n = 1<<d
            target = n+3 if d<=3 else isqrt(20*n)
            self.assertEqual(noisy.cost(d,2),target)
            self.assertIsNone(noisy.first(d,2,target-1))
            self.assertIsNotNone(noisy.first(d,2,target))
        self.assertEqual(check.verify(6,2),(35,4608))

        # Spot checks at a depth where enumerating all j is unnecessary.
        d = 20
        n = 1<<d
        k = len(noisy._two_edges(d))
        for j in (0,1,n//3,n-1,n,2*n-1):
            for lie in (0,1,k,k+1,noisy.cost(d,2)):
                sizes = []

                def probe(leaves):
                    start = sum(sizes)+1
                    sizes.append(len(leaves))
                    return [(s<=j<s+n)^(i==lie) for i,s in enumerate(leaves,start)]

                self.assertEqual(noisy.locate(d,2,probe),j or None)
                self.assertLessEqual(len(sizes),2)
                self.assertLessEqual(sum(sizes),noisy.cost(d,2))

    def test_large_implicit(self):
        for d in (10,20,40,52,53,54,55,56,117,118,121,254,1000):
            n = 1<<d
            t = noisy.cost(d)
            self.assertLessEqual(2*n*(t+4),1<<t)
            self.assertGreater(2*n*(t+3),1<<(t-1))
            for j in (0,1,n//3,n-1,n,n+1,2*n-1):
                for lie in (0,1,3,t//2,t):
                    asked = []

                    def probe(leaves):
                        result = []
                        for s in leaves:
                            asked.append(s)
                            result.append((s<=j<s+n)^(len(asked)==lie))
                        return result

                    self.assertEqual(noisy.locate(d,None,probe),j or None)
                    self.assertLessEqual(len(asked),t)

    def test_certificate(self):
        stored = json.loads(check.PROGRAM.read_text(encoding="utf-8"))
        self.assertEqual(check.certificate(),stored)
        self.assertEqual(check.check_certificate(stored),(1488,11,9))

    def test_invalid(self):
        for d,r in [(0,1),(True,1),(2,0),(2,True),(2,1.5)]:
            with self.assertRaises(ValueError):
                noisy.cost(d,r)
        for r in (1,2,None):
            for answer in (lambda batch:(),lambda batch:[2]*len(batch)):
                with self.assertRaises(ValueError):
                    noisy.locate(3,r,answer)
        with self.assertRaises(ValueError):
            noisy.locate(3,1,lambda batch:[1,0,1]*8)
