"""Cross-check the certificates and the initial rows in R543–554."""
from itertools import product
import unittest

from experiments.machines import eraser as e
from experiments.matter.formation import energy, prepare


class EraserTests(unittest.TestCase):
    def test_graphs(self):
        self.assertEqual(e.certificate(), (390, 50974))
        self.assertEqual(e.extremal(), (37, 753))

    def test_all_short_tapes(self):
        for size in range(6):
            for cells in product('012', repeat=size):
                word = ''.join(cells).rstrip('0')
                b = energy(word)
                self.assertEqual(bool(b), bool(word))
                s, _ = e.fire(word, e.PERIOD)
                self.assertLessEqual(energy(s), max(0, b - 1))
                limit = e.deadline(b)
                self.assertFalse(e.fire(word, (e.PERIOD*b)[:limit])[0])
        self.assertEqual(e.erase('', 1), e.PERIOD)

    def test_worst_case(self):
        for b in range(1, 21):
            word = e.slow(b)
            self.assertEqual(energy(word), b)
            end = 15 if b == 1 else 23*b - 10
            prefix = (e.PERIOD*b)[:end]
            self.assertTrue(e.fire(word, prefix[:-1])[0])
            self.assertEqual(e.fire(word, prefix), ('', '0'*end))

    def test_silent_messages(self):
        seen = set()
        for n in range(4):
            for chars in product('01', repeat=n):
                message = ''.join(chars)
                row, _, _ = e.message(message)
                self.assertNotIn(row, seen)
                seen.add(row)
                self.assertEqual((len(row), row.count('1')), (164*n+62, 28*n+7))
                self.assertEqual(prepare(row), ('', []))
                self.assertEqual(e.silent_check(message), 82*n+33 if n else 24)
        self.assertEqual(e.silent_check('101101'), 525)

    def test_horizontal_and_invalid(self):
        for seed, count in (('111000', 55), ('21210012', 89), ('200222', 67)):
            self.assertEqual(e.check_frame(seed), count)
        for word in ('2', '00x1', 42):
            with self.assertRaises(ValueError):
                e.horizontal(word)
        with self.assertRaises(ValueError):
            e.erase('1', 0)
        with self.assertRaises(ValueError):
            e.message('2')
        with self.assertRaises(ValueError):
            e.deadline(-1)
