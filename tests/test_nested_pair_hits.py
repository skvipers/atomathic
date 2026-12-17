from itertools import combinations
import unittest

from experiments.logic import nested_pair_hits as hits, nested_pair_optima as opt


PAIRS = ((4,5),(4,6),(4,8),(4,12),(5,6),(5,7),(5,8),(5,9),(6,10))


class PairHitsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.masks = opt.read_packets()
        cls.rows = opt.physical_rows()

    def test_all_pairs(self):
        exc = hits.exceptions(self.masks)
        self.assertEqual(len(exc),8001)
        self.assertEqual(tuple(p for p,r in exc.items() if not r),PAIRS)
        self.assertEqual(exc[(4,7)],1<<(4218-1))
        self.assertEqual([len(hits.mandatory(m for m in self.masks if m.bit_count()==k))
                          for k in (14,15,16,17)],[392,20,12,141])
        with self.assertRaises(ValueError):
            hits.exceptions([])

    def test_short_witness(self):
        short = hits.certificate(self.masks)
        self.assertEqual(len(short),10)
        # Directly check all 8,001 propositions on just the ten packets.
        fixed = tuple(p for p in combinations(range(1,128),2)
                      if all(q&opt.word(p) for q in short))
        self.assertEqual(fixed,PAIRS)
        for mask in short:
            opt.verify_first(mask,self.rows)
        self.assertEqual(self.masks[89]&self.masks[925]&self.masks[4217],0)
        self.assertTrue(all((m&opt.word((4,5,6))).bit_count()>=2 for m in self.masks))

    def test_conflict_bound(self):
        # A packet witnesses at most two points of these 19 units of demand.
        targets = {opt.word(p):2 for p in hits.EIGHT}
        targets.update({opt.word(p):1 for p in hits.EXTRA})
        self.assertEqual(sum(targets.values()),19)
        self.assertTrue(all(sum(w for p,w in targets.items() if not p&m)<=2
                            for m in self.masks))

    def test_relaxations(self):
        summary = hits.controls(PAIRS,self.rows)
        self.assertEqual([(i,j) for _,i,j in summary],
                         [(14,25),(13,27),(15,30),(15,29),(15,31),(15,30),(15,28),(15,30)])
        for packet in hits.GAPS+hits.FOCUSED:
            self.assertNotIn(opt.word(packet),self.masks)


if __name__=="__main__":
    unittest.main()
