from collections import defaultdict
from itertools import combinations
import unittest

from experiments.logic import nested_pair_blocked as blocked, nested_pair_hits as hits
from experiments.logic import nested_pair_lower as lower, nested_pair_optima as opt
from experiments.logic import nested_pairs_check as direct


class PairBlockedTests(unittest.TestCase):
    def test_all_pairs(self):
        packets = opt.read_packets()
        short = [packets[i-1] for i in hits.SHORT]
        extra = set()
        for u,v in combinations(range(1,128),2):
            first = blocked.fallback(u,v)
            self.assertEqual(first,blocked.fallback(v,u))
            available = any(not q&opt.word((u,v)) for q in short)
            self.assertEqual(first is None,available)
            if first is not None:
                self.assertIsInstance(first,tuple)
                self.assertEqual(len(first),16)
                self.assertFalse(opt.word(first)&opt.word((u,v)))
                extra.add((u,v))
        self.assertEqual(extra,set(hits.mandatory(packets)))
        self.assertEqual(len(extra),9)
        for args in [(0,2),(4,128),(6,6),(True,6),(4.0,12)]:
            with self.assertRaises(ValueError):
                blocked.fallback(*args)

    def test_physical(self):
        data = blocked.verify()
        self.assertEqual([(n,k) for n,k,_ in data],[(3733,24),(4336,18),(3925,22)])
        for n,k,costs in data:
            self.assertEqual(sum(costs.values()),n)
            self.assertEqual(max(costs),11)

    def test_independent_cover_and_tight_branch(self):
        columns = direct.traces(6)
        for packet,start in zip(blocked.PACKETS,(32,32,43),strict=True):
            groups = defaultdict(list)
            q = opt.word(packet)<<1
            for _,row in direct.cases(columns):
                groups[row&q].append(row)
            self.assertTrue(all(lower.splittable(rows,11) for rows in groups.values()))
            line = [columns[i]^columns[i+64] for i in range(start,start+12)]
            self.assertEqual(groups[line[0]&q],line)
            for i,(x,y) in enumerate(zip(line,line[1:]),start):
                self.assertEqual(x^y,1<<i)
            self.assertFalse(lower.splittable(line,10))
            self.assertEqual(opt.completion(line,11),sum(1<<t for t in range(start,start+11)))


if __name__=="__main__":
    unittest.main()
