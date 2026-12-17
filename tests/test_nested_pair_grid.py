from itertools import combinations
from random import Random
import unittest

from experiments.logic import nested_pair_batches as batches, nested_pair_grid as grid
from experiments.logic import nested_pair_grid_check as direct, nested_pair_shifts as shift
from experiments.logic import nested_pair_hits as hits, nested_pairs_check as controls


class ShiftTests(unittest.TestCase):
    def test_exact_crossings(self):
        for d in range(2,8):
            n = 1<<d
            col = controls.traces(d)
            diff = [u^v for u,v in zip(col,col[1:]+col[:1])]
            for distance in range(1,3*n//2):
                start,stop,size = shift.crossing(d,distance)
                support = []
                for i in range(start,stop):
                    actual = diff[i]^diff[i+distance]
                    self.assertEqual(actual,sum(1<<t for t in shift.changes(d,distance,i)))
                    support.append(actual)
                for i in range(len(support)):
                    acc = 0
                    for j in range(i,min(i+size,len(support))):
                        self.assertFalse(acc&support[j])
                        acc |= support[j]
                    if i+size<len(support):
                        self.assertTrue(acc&support[i+size])
        self.assertEqual(shift.crossing(6,48),(32,64,16))
        for first in hits.FOCUSED:
            for i in range(43,54):
                self.assertEqual(set(first).intersection(shift.changes(6,48,i)),set())

    def test_window_structure(self):
        for d in range(3,8):
            n = 1<<d
            col = controls.traces(d)
            change = [u^v for u,v in zip(col,col[1:])]
            for m in (1<<k for k in range(1,d)):
                for h in range(2,m+1):
                    for r in range(m):
                        starts = range(m+r,n-h+1,m)
                        masks = []
                        for s in starts:
                            bits = 0
                            for row in change[s:s+h]:
                                bits |= row
                            masks.append(bits)
                        # Each varying physical register occurs at just one
                        # offset. Supports on the set of starts are laminar.
                        family = set()
                        relevant = 0
                        for mask in masks:
                            relevant |= mask
                        while relevant:
                            bit = relevant&-relevant
                            relevant -= bit
                            v = sum(1<<i for i,row in enumerate(masks) if bit&row)
                            if v not in (0,(1<<len(masks))-1):
                                self.assertGreaterEqual(bit.bit_length()-1,m)
                                family.add(v)
                        for x,y in combinations(family,2):
                            self.assertIn(x&y,(0,x,y))
                        for x,y in combinations(starts,2):
                            union = 0
                            for i in range(h):
                                row = change[x+i]^change[y+i]
                                self.assertTrue(row)
                                self.assertFalse(row&union)
                                union |= row

    def test_interval_minimum(self):
        for d in range(2,19):
            start = (1<<d)*3//2
            # The positive witness at h near sqrt(n) bounds the search.
            b = 1<<(d//2)
            cap = min(start,b+shift.first_floor(d,b))
            want = min(b+shift.first_floor(d,b) for b in range(1,cap+1))
            self.assertEqual(shift.interval_lower(d)[0],want)
            self.assertLessEqual(shift.interval_lower(d,limit=1)[0],want)
        for d in range(4,97):
            self.assertLessEqual(shift.lower(d),batches.budget(d,2))
            self.assertLessEqual(shift.analytic(d),shift.interval_lower(d)[0])
            self.assertLessEqual(sum(grid.Plan(d).budget()),shift.leading(d)+5*d+1)
        self.assertEqual(shift.lower(40),3669976)
        self.assertEqual(shift.lower(41),5242839)
        self.assertTrue(shift.lower(1000)<shift.leading(1000)<batches.budget(1000,2))

    def test_bad_arguments(self):
        for f,args in ((shift.crossing,(3,12)),(shift.changes,(4,4,0)),
                       (shift.reserve,(3,0)),(shift.first_floor,(6,0)),
                       (shift.interval_lower,(5,0)),(grid.Plan,(3,))):
            with self.assertRaises(ValueError):
                f(*args)


class GridTests(unittest.TestCase):
    def test_every_packet(self):
        for d in range(4,8):
            count,worst,_ = direct.verify(d)
            self.assertEqual(count,(2<<2*d)-(1<<d)+1)
            self.assertLessEqual(worst,sum(grid.Plan(d).budget()))

    def test_offset_count(self):
        for j in range(1,7):
            k = 1<<j
            h = 3*k//2
            for s in (k,2*k,4*k,8*k):
                for low in range(s):
                    offsets = grid._offsets(s,h,low)
                    self.assertLessEqual(len(offsets),k)
                    self.assertEqual(offsets,[u for u in range(s) if (s+(u^low)-u)<h])

    def test_oracle_and_dispatch(self):
        rng = Random(802)
        for d in range(4,17):
            plan = grid.Plan(d)
            n,B = plan.n,plan.block
            first,second = plan.budget()
            self.assertEqual(len(plan.first()),first)
            for x,y in [(0,0),(2*B,2*B+1),(n,n+1),(n-1,n),
                        (0,n-1),(0,2*n-1),(B,2*B-1),(n+1,n+B-1),
                        *[rng.sample(range(2*n),2) for _ in range(120)]]:
                errors = tuple(sorted(j for j in (x,y) if j))
                asked = []

                def probe(packet):
                    asked.append(packet)
                    return [batches.pairs.response(n,t,errors) for t in packet]

                self.assertEqual(grid.locate(d,probe),errors)
                self.assertEqual(len(asked[0]),first)
                self.assertLessEqual(len(asked),2)
                if len(asked)==2:
                    self.assertLessEqual(len(asked[1]),second)
                    self.assertFalse(set(asked[0])&set(asked[1]))
                if d>=11:
                    self.assertEqual(batches.run(d,2,errors),[len(v) for v in asked])


if __name__=="__main__":
    unittest.main()
