import unittest

from experiments.logic import nested_depth_blocks as blocks
from experiments.logic import nested_depth_total as total


class TotalAnswerTests(unittest.TestCase):
    def test_all_period_pairs(self):
        for h in range(7, 18, 2):
            a = 1 << (h // 2)
            self.assertEqual(total.check(h), {"period": a*a-4, "full": 3, "spare": 1})
            for c in (a//2-1, a-2, a-1):
                self.assertEqual(total.row_obstruction(a, c, a), ("full", ()))
                self.assertEqual(total.full_slots(a, c), a+1)
            self.assertEqual(total.spare_slots(a), 2*a+2)

    def test_weight_formula(self):
        for h in range(2, 102):
            self.assertEqual(total.price(h), blocks.two_blocks(h, h-1)[0])
        self.assertEqual([total.price(h) for h in range(2, 10)], [1, 2, 3, 3, 4, 5, 5, 6])
        self.assertEqual(total.price(41), 22)
        for h in (7, 9, 11):
            a = 1 << (h // 2)
            for x in range(1, 2*a*a):
                if x == a*a:
                    continue
                d = h-1-blocks.order(x)
                for case, expected in (((x, x), d), ((x, x+1), h), ((x-1, x), h)):
                    self.assertEqual(blocks.general_recover(h, h-1, case, "two"), expected)

    def test_exceptional_middle(self):
        for a in (8, 16, 128, 512):
            key, (x, y) = total.row_obstruction(a, a, a//2-1)
            self.assertEqual(key, "period")
            self.assertEqual(x, 4*a)
            self.assertEqual(y, a*a + 2*a)
            self.assertNotEqual(blocks.order(x), blocks.order(y))
        for args in ((4, 4, 4), (8, 9, 1), (12, 1, 1)):
            with self.assertRaises(ValueError):
                total.row_obstruction(*args)


if __name__ == "__main__":
    unittest.main()
