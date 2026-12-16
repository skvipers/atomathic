import copy
import unittest
from fractions import Fraction
from itertools import product

from experiments.models import evolution
from experiments.models import proofs
from experiments.models import resonance
from experiments.models import unification
from experiments.models import worlds


class Certificates(unittest.TestCase):
    def test_discovered_law(self):
        p = proofs.discover(resonance.CODE, resonance.SEED)
        self.assertTrue(proofs.verify(p))
        self.assertEqual(p["alphabet"], ["0000", "1211"])
        self.assertEqual(p["table"], [[0, 1], [1, 0]])
        self.assertEqual(len(p["cycle"]), 2)
        self.assertEqual(p["law"], dict(T=8, A="10110000", B="10110010",
                                        D="00000010", slope="2", intercept=6))
        for field in ("alphabet", "boundary", "cycle", "table", "tail"):
            bad = copy.deepcopy(p)
            bad[field].pop()
            self.assertFalse(proofs.verify(bad))
        for field in p["law"]:
            bad = copy.deepcopy(p)
            bad["law"][field] = "incorrect"
            self.assertFalse(proofs.verify(bad))

    def test_distinct_rules(self):
        for code in ("210-330", "330-330", "331-330"):
            p = proofs.discover(proofs.binary_code(code), "1")
            self.assertTrue(proofs.verify(p))
            law = p["law"]
            for t, frame in enumerate(worlds.line(code, "1", 1024)):
                if t >= law["T"] and not t & (t-1):
                    self.assertEqual(Fraction(law["slope"])*t+law["intercept"], frame.bit_count())
        self.assertIsNone(proofs.discover("48486524-43470801", "121"))
        self.assertFalse(proofs.verify(None))

    def test_pairs_and_unclassified(self):
        p = proofs.discover(evolution.DEFAULT, "1")
        self.assertTrue(proofs.verify(p))
        self.assertEqual(p["table"], [[0,1,2], [1,2,0], [2,0,1]])
        p = proofs.discover(proofs.binary_code("030-110"), "111")
        self.assertIsNone(p["operation"]["name"])
        self.assertTrue(proofs.verify(p))

    def test_moving_frame_replay(self):
        for code, seed in ((resonance.CODE, "12"), (proofs.binary_code("030-110"), "111"),
                           (proofs.binary_code("331-330"), "1")):
            p = proofs.discover(code, seed)
            tail = p["tail"] + [0]*100
            for t, frame in enumerate(evolution.simulate(code, seed, 96)):
                if t < p["tick"]:
                    continue
                phase = (t-p["tick"]) % len(p["cycle"])
                blocks = p["cycle"][phase] + [p["alphabet"][i] for i in tail]
                start = 2*96+2 + p["offset"] - 2*t
                row = bytes(start) + bytes(map(int, "".join(blocks)))
                self.assertEqual(row.rstrip(b"\0"), frame.rstrip(b"\0"), t)
                tail = [p["boundary"][phase][tail[0]]] + [
                    p["table"][l][r] for l, r in zip(tail, tail[1:])]


class Projections(unittest.TestCase):
    def test_exhaustive_maps(self):
        proof = unification.quotient_proof()
        self.assertEqual([x["view"] for x in proof["binary"]], ["010101"])
        self.assertEqual([x["view"] for x in proof["ternary"]], ["012012", "021021"])
        for layer in ("binary", "ternary"):
            for p in proof[layer]:
                f = list(map(int, p["view"]))
                for a,b in product(range(6), repeat=2):
                    self.assertEqual(p["table"][f[a]][f[b]], f[(a+b)%6])
        self.assertEqual(len({(v%2, v%3) for v in range(6)}), 6)

    def test_same_coordinates(self):
        for seed in ("1", "11", "12345", "421105", "32145"):
            ternary = "".join(str(int(x)%3) for x in seed)
            binary = "".join(str(int(x)%2) for x in seed)
            full = unification.rows(seed, 64)
            mod3 = evolution.simulate(evolution.DEFAULT, ternary, 64)
            mod2 = worlds.line("330-330", binary, 64)
            for row, tri, two in zip(full, mod3, mod2, strict=True):
                self.assertEqual(bytes(x%3 for x in row), tri)
                self.assertEqual(worlds.encode("".join(str(x%2) for x in row)), two)
        self.assertEqual(unification.experiment("000", 1)["rows"], ["000", "000"])

    def test_reencoding_033_130(self):
        self.assertEqual(len(unification.bridge()), 8)
        ticks = 245
        source = unification.rows("1", ticks)
        next(source)
        target = worlds.line("033-130", "111", 2*(ticks-1))
        for n, row in enumerate(source):
            start = 2*ticks + 2 + 1 - 2*(n+1)
            bits = "".join(str(v%2) for v in row)
            self.assertNotIn("1", bits[:start]+bits[start+4*(n+1):])
            pattern = ""
            for i in range(start, start+4*(n+1), 4):
                pattern += {"1111":"1110", "0000":"0000"}[bits[i:i+4]]
            self.assertEqual(worlds.encode(pattern) << (4*(ticks-1)+2), next(target))
            if n < ticks-1:
                next(target)

    def test_limits(self):
        for seed, ticks in (("6", 10), ("", 10), ("10", 257), ("1", 0)):
            with self.assertRaises(ValueError):
                unification.experiment(seed, ticks)
