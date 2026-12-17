from functools import lru_cache
from itertools import combinations_with_replacement
import unittest

from experiments.logic import nested_damage as damage
from experiments.logic import nested_noisy_threshold as nt
from experiments.logic import nested_noisy_bounds as exact
from experiments.logic.nested_frontier import Frontier


def literal(c):
    """Direct minimax on all column multisets. No arc or run compression."""
    labels = sum(1<<j for j in range(1,c,2))
    columns = tuple(((1<<c)-1)<<i for i in range(1,c+1))

    @lru_cache(None)
    def possible(a,b,t,r):
        s = a|b
        if not s&labels or not s&~labels:
            return True
        if not t or not r:
            return False
        probes = tuple(sorted({min(s&v,s&~v) for v in columns}-{0}))
        if r==1:
            pairs = [(j,h,1+(a>>j&1)+(a>>h&1))
                     for j in range(2*c) if s&labels&1<<j
                     for h in range(2*c) if s&~labels&1<<h]

            def cover(pairs,t):
                if not pairs:
                    return True
                if not t:
                    return False
                j,h,_ = min(pairs,key=lambda item:sum(
                    (v>>item[0]^v>>item[1])&1 for v in probes))
                for v in probes:
                    if (v>>j^v>>h)&1:
                        rest = [(u,w,n) for u,w,d in pairs
                                if (n:=d-((v>>u^v>>w)&1))]
                        if cover(rest,t-1):
                            return True
                return False

            return cover(pairs,t)
        for k in range(1,2 if r>=t else t+1):
            for batch in combinations_with_replacement(probes,k):
                children = {(a,b)}
                for v in batch:
                    children = {(x&q,(y&q)|(x&~q)) for x,y in children for q in (v,~v)}
                if all(possible(x,y,t-k,min(r-1,t-k)) for x,y in children):
                    return True
        return False

    return possible


class NoisyThresholdTests(unittest.TestCase):
    def test_literal_minimax(self):
        for c,prices in ((2,[6,5]),(4,[12,7,6]),(6,[18,9,7,7,7,6])):
            can = literal(c)
            for r,t in enumerate(prices,1):
                self.assertEqual(nt.cost(c,r),t)
                full = (1<<(2*c))-1
                self.assertTrue(can(full,0,t,r))
                self.assertFalse(can(full,0,t-1,r))

    def test_line_and_spent(self):
        c = 4
        can = literal(c)
        for r in range(1,7):
            for m in range(2,c+2):
                for x in range(m+1):
                    for p in range(m-x+1):
                        q = m-x-p
                        a = ((1<<x)-1)<<p
                        b = ((1<<m)-1)^a
                        t = next(t for t in range(3*m+1) if nt._line(t,r,p,x,q) is not None)
                        self.assertTrue(can(a,b,t,r))
                        self.assertFalse(can(a,b,t-1,r))
            for spent in range(1,1<<(2*c)):
                t = next(t for t in range(c+1) if can(0,spent,t,r))
                self.assertIsNotNone(nt._state(c,0,spent,t,min(r,t)))
                if t:
                    self.assertIsNone(nt._state(c,0,spent,t-1,min(r,t-1)))

    def test_finite_lemmas(self):
        self.assertEqual(nt.finite_lemmas(),
                         ([1,1,2,2,4,7,12,22,42,78,146,272,510],(146064,13,328,164)))
        # Nine comparisons can distinguish the verdict without identifying j.
        self.assertGreaterEqual(nt.frontier(9,41,0),0)
        self.assertEqual(exact.frontier(9,41,0),-1)
        self.assertEqual(nt.cost(40),9)
        nt.frontier.cache_clear()

    def test_replay(self):
        # The model here is the original R757 decoder, including the clean trace.
        for d in (3,4):
            for t in range(damage.peak(d)+2):
                c = Frontier(d,t).cost
                for r in range(1,max(1,nt.cost(c))+1):
                    nt.verify(d,t,r)
        for t in (63,64,65,84):
            for r in (1,2,3,None):
                nt.verify(6,t,r)

    def test_batch_prices(self):
        self.assertEqual([nt.cost(8,r) for r in range(1,6)],[24,10,8,8,7])
        self.assertEqual([nt.cost(16,r) for r in range(1,7)],[48,16,11,10,9,8])
        for r in (1,2,3,None):
            self.assertEqual(nt.cost(0,r),0)
            self.assertEqual(nt.cost(1,r),3)

    def test_large_adaptive(self):
        for d,target in ((7,7),(17,12),(19,14),(40,24),(49,30),(100,55)):
            n = 1<<d
            index = Frontier(d,damage.peak(d))
            c = index.cost
            self.assertEqual(nt.cost(c),target)
            edge = index.edge(c//2)
            for j in (0,edge-1,edge,index.edge(c-1)-1,2*n-1):
                expected = bool(j and sum(damage.counts(d,j)[1:])>=index.threshold)
                for lie in (0,1,3,target//2,target):
                    checks = []

                    def probe(batch):
                        values = []
                        for s in batch:
                            checks.append(s)
                            values.append((s<=j<s+n)^(len(checks)==lie))
                        return values

                    self.assertEqual(nt.diagnose(index,None,probe),expected)
                    self.assertLessEqual(len(checks),target)

    def test_exact_equalities(self):
        # 2^t = C(t+3) is insufficient even when C is enormous.
        for k in range(3,14):
            t = (1<<k)-3
            c = 1<<(t-k)
            self.assertEqual(1<<t,c*(t+3))
            self.assertEqual(nt.cost(c),t+1)

    def test_invalid(self):
        for c,r in ((-1,1),(3,None),(True,1),(2,0),(2,True)):
            with self.assertRaises(ValueError):
                nt.cost(c,r)
        for r in (1,2,3,None):
            with self.assertRaises(ValueError):
                nt.diagnose(Frontier(6,84),r,lambda batch: [2]*len(batch))
