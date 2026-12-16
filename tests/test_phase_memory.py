from itertools import product
import unittest

from experiments.matter.formation import classify, settle
from experiments.matter.inverter import frames, sweep
from experiments.matter import phase_memory as pm
from experiments.matter import phase_search as search
from experiments.matter.mass_bound import read_phases


class PhaseMemoryTest(unittest.TestCase):
    def test_tiles(self):
        self.assertEqual(pm.tile_certificate(), 6)
        for n in range(10):
            for x in map(''.join, product('01', repeat=n)):
                x = x.strip('0')
                self.assertEqual(pm.flip(pm.flip(x)), x)
                for command, expected in [('000', pm.flip(x)), ('100000', pm.erase(x)),
                                          ('100', pm.flip(pm.erase(x)))]:
                    s = ''.join('20' if c == '1' else '00' for c in x)
                    for i, b in enumerate(command):
                        s, y = sweep(s, int(b))
                        self.assertEqual(y, int(not x and b == '1'))
                    self.assertEqual(pm.symbols(s), expected)

    def test_read(self):
        for k in range(11):
            for bits in map(''.join, product('01', repeat=k)):
                seed, epoch, state = pm.prepare(bits)
                message, rows = pm.read(state)
                self.assertEqual(message, bits)
                self.assertLessEqual(len(rows), k+2)
                if k <= 5:
                    for q in rows:
                        s = pm.horizontal(seed, epoch, q['pulses'])
                        d = classify(s)
                        self.assertEqual(d['escaped'], [epoch+q['response']])
                        self.assertFalse(d['molecules'] or d['units'])
                        if k <= 3:
                            end = len(s)+40
                            self.assertEqual(list(frames(s, end))[-1],
                                             {2*(epoch+q['response'])+1-end: 1})

    def test_copy_limit(self):
        self.assertEqual(pm.collision_certificate(), 6)

    def test_unrestricted_queries(self):
        for m in search.QUERIES:
            book = search.codebook(m)
            command = search.QUERIES[m]
            self.assertEqual(len(book), 2**(m-1))
            for w in pm.phase_words(m):
                bits = read_phases([int(b)*3 for b in w], 0)
                seed, epoch, state = pm.prepare(bits)
                out = pm.response(state, command)
                self.assertEqual(book[out], w)
                # All pulses are part of the horizontal seed. Examine only the
                # observation window, even if later pulses are released.
                times = [t for t, b in enumerate(command) if b == '1']
                initial = pm.horizontal(seed, epoch, times)
                escaped = classify(initial)['escaped']
                self.assertEqual(out, ''.join(str(int(epoch+i in escaped))
                                              for i in range(len(command))))
        self.assertIsNotNone(search.search(4))

    def test_out_of_step(self):
        left, right = pm.cells('01'), pm.cells('10')
        for s in (left, right):
            for w in (pm.symbols(s), pm.flip(pm.symbols(s))):
                self.assertEqual(pm.erase(w), '11')
        for s, output in [(left, [6]), (right, [])]:
            for c in '001':
                s, y = sweep(s, int(c))
                self.assertFalse(y)
            _, state, _, late = settle(s)
            self.assertEqual(state, '02')
            self.assertEqual([x+3 for x in late], output)
