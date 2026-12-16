import unittest

from experiments.models import block_search
from experiments.models import geometry
from experiments.models import unification
from experiments.models.evolution import simulate
from experiments.models.proofs import binary_code


class GeometryTests(unittest.TestCase):
    def test_left_edge_induction(self):
        self.assertTrue(geometry.verify_face())
        data = geometry.measurement(geometry.FACE, "121", 255, 0)
        self.assertEqual(data["alternate"], "221")
        for t in range(2, 256):
            row = data["differences"][t]
            self.assertEqual(row.index("1")+data["origin"], 3-2*t)
            self.assertEqual(row.strip("0"), "1"*(2*(t//2)+1))
        self.assertEqual(data["scales"][-1]["changed"], 32769)

    def test_right_edge_induction(self):
        self.assertTrue(geometry.verify_right())
        for seed in ("1", "121"):
            for t, r in enumerate(simulate(geometry.RIGHT,seed,256)):
                expected = bytes(map(int, geometry.right_row(t,seed)))
                offset = 514 + (1-2*t if t else 0)
                self.assertEqual(r.rstrip(b"\0"), bytes(offset) + expected)
                if t:
                    self.assertEqual(len(expected)-expected.count(0),
                                     5*(t//2)+(3 if t%2 else 1)+(seed=="121"))

    def test_shift_and_mass(self):
        self.assertEqual(binary_code("033-130"), geometry.SHEAR)
        single = simulate(geometry.SHEAR, "1", 2048)
        triple = simulate(geometry.SHEAR, "121", 2048)
        total = 0
        for t, (a, b) in enumerate(zip(single, triple, strict=True)):
            if t:
                self.assertEqual(b, bytes(2)+a)
                self.assertEqual(a.count(1), 3 << (t.bit_count()-1))
            total += a.count(1)
            if (t+1)&t == 0:
                self.assertEqual(total, (3**((t+1).bit_length())-1)//2)

    def test_graph(self):
        self.assertEqual(geometry.volumes(1, 4), [2*i+1 for i in range(65)])
        for k in (2, 3):
            values = geometry.volumes(k, 32)
            for r in range(17):
                expected = 1+2*r*(r+1) if k == 2 else (4*r**3+6*r*r+8*r+3)//3
                self.assertEqual(values[r], expected)
        self.assertEqual(geometry.volumes(3, 32)[64], 99391)
        with self.assertRaises(ValueError):
            geometry.volumes(4, 33)

    def test_search(self):
        cases = block_search.atlas()
        self.assertEqual((len(cases),sum(map(len,cases.values()))), (107,435))
        self.assertIn(dict(active="1110",phase=0,period=2,shift=0),cases["033-130"])
        self.assertTrue(block_search.counterexample("000-000","1110",0,2,0))

    def test_coupling(self):
        for seed in ("30303", "22404"):
            self.assertEqual(list(unification.rows(seed,32)),list(unification.rows(seed,32,True)))
        data = unification.experiment("2"+"0"*16+"3", 32, True)
        for control in data["controls"]:
            self.assertEqual(control["first"], dict(t=5,x=7))
        self.assertNotIn("proof",data)

    def test_limits(self):
        for index in (-1,3):
            with self.assertRaises(ValueError):
                geometry.measurement(geometry.FACE, "121", 32, index)
        with self.assertRaises(ValueError):
            geometry.measurement(geometry.FACE, "121", 257, 0)
