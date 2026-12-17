from itertools import combinations
from random import Random
import unittest

from experiments.logic import nested_pair_zero as zero, nested_pairs_check as direct
from experiments.logic.nested_pairs import column


class PairZeroTests(unittest.TestCase):
    def test_equal_edges_force_comparisons(self):
        rng = Random(815)
        for d in range(1,6):
            cols = direct.traces(d)
            n = 1<<d
            versions = {v for _,v in direct.cases(cols)}
            steps = [cols[i]^cols[i+1] for i in range(n)]
            packets = list(range(0,1<<(2*n),2)) if d<=2 else [
                sum(1<<t for t in rng.sample(range(1,2*n),count))
                for count in range(1,8) for _ in range(5)]
            for first in packets:
                silent = {v for v in versions if not v&first}
                keys = [zero.edge(first&cols[i],first&cols[i+1]) for i in range(n)]
                for i,key in enumerate(keys):
                    if not key:
                        self.assertIn(steps[i],silent)
                for i,j in combinations(range(n),2):
                    if keys[i]==keys[j]:
                        target = steps[i]^steps[j]
                        self.assertTrue(target and any(v^target in silent for v in silent))

    def test_family(self):
        for k,weights,floor in ((12,(3541,),6649),(15,(28384,41427),53239)):
            report = zero.audit(k)
            self.assertEqual(report.merged_weights,weights)
            self.assertEqual(report.zero_floor,floor)
            self.assertEqual(report.first_size+report.second_budget,
                             report.leading+1-report.triples)
            self.assertGreater(floor,report.second_budget)
        with self.assertRaises(ValueError):
            zero.audit(11)

    def test_repaired_zero_branch(self):
        # Direct R760 responses, in every small interval and at the dummy index.
        for k in (12,15):
            B = 1<<k
            n,L = B*B,B//4
            packet = {*zero.first(k),*zero.extra(k)}
            second = set(zero.zero_tests(k))
            self.assertEqual(len(second),9*B//8)
            self.assertEqual(zero.decode_zero(k,()),())
            checks = [(a*L+16,(a+1)*L-8) for a in range(8)]
            checks += [(a*L+17,a*L+21) for a in range(8)]
            if k==15:
                checks.append((0,1))
            for x,y in checks:
                self.assertFalse(any(column(n,q,x)^column(n,q,y) for q in packet))
                on = [q for q in second if column(n,q,x)^column(n,q,y)]
                self.assertEqual(zero.decode_zero(k,on),(x,y) if x else (y,))


if __name__=="__main__":
    unittest.main()
