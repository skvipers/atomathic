from collections import Counter
from itertools import combinations
from pathlib import Path
import tempfile
import unittest

from experiments.logic import nested_pair_lower as lower, nested_pair_optima as optima
from experiments.logic import nested_pairs_check as direct


class PairOptimaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = optima.physical_rows()
        cls.masks = optima.read_packets()

    def test_physical(self):
        # The independent replay starts with actual nonzero positions, arrows and leaves.
        self.assertEqual(self.rows,tuple(value>>1 for _,value in direct.cases(direct.traces(6))))
        self.assertEqual(len(set(self.rows)),8129)
        self.assertIn(optima.word(lower.FIRST),self.masks)

    def test_counts(self):
        counts = Counter(x.bit_count() for x in self.masks)
        self.assertEqual(dict(counts),{14:96,15:825,16:3295,17:119})
        frequencies = optima.frequencies(self.masks)
        for k,table in frequencies.items():
            self.assertEqual(sum(table.values()),k*counts[k])
        self.assertEqual(optima.FREQUENCIES.read_text(encoding="utf-8"),
                         optima.frequency_csv(self.masks))
        mandatory = {k:{t for t,n in table.items() if n==counts[k]}
                     for k,table in frequencies.items()}
        self.assertEqual(mandatory,{14:{6,7,8},15:set(),16:set(),17:{8}})
        all_counts = sum(frequencies.values(),Counter())
        self.assertEqual(all_counts.most_common(1),[(7,4116)])
        self.assertEqual(set(range(1,128))-all_counts.keys(),{1,2,74,79,80})

    def test_every_size(self):
        for k in sorted({mask.bit_count() for mask in self.masks}):
            options = [mask for mask in self.masks if mask.bit_count()==k]
            for mask in (options[0],options[-1]):
                branches,largest = optima.verify_first(mask,self.rows)
                self.assertGreater(branches,0)
                self.assertLessEqual(largest,1<<(26-k))

    def test_independent_cover(self):
        for size in range(1,9):
            for rows in combinations(range(8),size):
                for b in range(4):
                    witness = optima.completion(rows,b)
                    possible = lower.splittable(rows,b)
                    self.assertEqual(witness is not None,possible)
                    if possible:
                        self.assertLessEqual(witness.bit_count(),b)
                        self.assertEqual(len({x&witness for x in rows}),size)

    def test_bad_records(self):
        for bad in ((),(0,),(128,),(1,1),(3,2),(True,)):
            with self.assertRaises(ValueError):
                optima.word(bad)
        with self.assertRaises(ValueError):
            optima.import_runs(["cost 26 b 1..25\ntotal survivors 0"])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"duplicate.json"
            path.write_text("[[4,5],[4,5]]",encoding="utf-8")
            with self.assertRaises(ValueError):
                optima.read_packets(path)

    def test_import_chunks(self):
        examples = self.masks[::100]
        def chunk(lo,hi):
            lines = [f"cost 26 b {lo}..{hi}"]
            total = 0
            for b in range(lo,hi+1):
                subtotal = 0
                for c,a,l,f in lower.profiles(26):
                    if c!=b:
                        continue
                    packets = [q for q in examples if optima._profile(q)==(b,a,f,l)]
                    lines.extend(f"packet {b} {q:032x}" for q in packets)
                    lines.append(f"profile {b} {a} {f} {l} {len(packets)}")
                    subtotal += len(packets)
                lines.append(f"b {b} survivors {subtotal}")
                total += subtotal
            lines.append(f"total survivors {total}")
            return "\n".join(lines)
        first,second = chunk(1,10),chunk(11,25)
        self.assertEqual(optima.import_runs([second,first]),examples)
        for runs in ([first],[first,second,second],[first,second.replace("packet ","",1)]):
            with self.assertRaises(ValueError):
                optima.import_runs(runs)


if __name__=="__main__":
    unittest.main()
