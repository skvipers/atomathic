import unittest
from itertools import product

from experiments.matter import increment as inc
from experiments.matter import increment_search
from experiments.matter import adder
from experiments.matter.inverter import frames
from experiments.matter.inverter import free_m
from experiments.matter.adder_cost import STATES


class IncrementTest(unittest.TestCase):
    def test_slot_alignment(self):
        for s in STATES:
            self.assertEqual(inc.transmit(s, '0'*6)[:3], (s, 0, ()))
        for s, bit in product(inc.RECEIVER, range(2)):
            signal = inc.waveform(inc.SUPPORT+(inc.DATA,)*bit)
            end, shift, out, _ = inc.transmit(s, signal)
            events, pos = [], 0
            for t in (36, 84, 168, 324, 372, 426, 468, 522):
                s, delta, y, _ = inc.transmit(s, signal[t:t+12].ljust(12, '0'))
                self.assertIn(s, STATES)
                events.extend(t+j for j in y)
                pos += delta
            self.assertEqual((s, pos, tuple(events)), (end, shift, out))

    def test_search(self):
        waves = increment_search.clock()
        for offset, signal in inc.CLOCK.items():
            self.assertEqual(waves[offset].ljust(48, '0'), signal)
        for offset in range(6):
            a, b, word, sizes = increment_search.receiver(offset)
            self.assertEqual(len(word), 8)
            self.assertEqual(sizes, [30, 140, 492, 1349, 2688, 4742, 8850, 17006])
            if offset == 1:
                self.assertEqual((a, b, word), (*inc.RECEIVER, '40?42151'))

    def test_lab(self):
        for plus in (False, True):
            data = adder.experiment(2**32-1, 2**32-1, 1, 32, mode='pair', plus=plus)
            self.assertEqual(data['value'], 2**33-1+plus)
            self.assertEqual(len(data['binary']), 34)
        for args in (dict(plus='0'), dict(width=33), dict(cut=0)):
            with self.assertRaises(ValueError):
                adder.experiment(mode='pair', **args)

    def test_certificate(self):
        self.assertEqual(inc.audit(), dict(clock=12, source=11, receiver=4))

    def test_composition(self):
        for n in range(1, 5):
            for a, b, c in product(range(2**n), range(2**n), range(2)):
                add, inputs, link, out = inc.run(a, b, c, n)
                same, inputs0, link0, _ = inc.run(a, b, c, n, False)
                self.assertEqual((inputs, link), (inputs0, link0))
                self.assertEqual(same['value'], a+b+c)
                self.assertEqual(add['intermediate'], a+b+c)
                self.assertEqual(add['value'], a+b+c+1)
                self.assertEqual(add['count'], 137*n+251)
                self.assertEqual(out, [inc.RESULT+i*inc.DURATION for i in range(n+2)
                                       if (a+b+c+1) >> i & 1])

    def test_horizontal_tape(self):
        for a, b, c, n, plus in [(0, 0, 0, 1, True), (7, 7, 1, 3, True),
                                 (7, 7, 1, 3, False), (5, 6, 0, 3, True)]:
            data, events, link, output = inc.run(a, b, c, n, plus)
            gap = data['distance']
            origin, base = 2*gap+12, 6
            row = free_m(3*c, 0)
            row.update(free_m(4*int(plus), gap))
            row.update({2*(base+t)+1: 1 for t in events})
            seed = ''.join(str(row.get(x, 0)) for x in range(-origin, max(row)+1))
            epoch = base+data['duration']
            last = data['rows'][-1]
            end = epoch+gap+last['shift2']+32
            stream = []
            for h, frame in enumerate(frames(seed, end)):
                t = h-gap-base
                if t >= 0 and frame.get(origin+h-2*gap+1):
                    self.assertEqual(frame[origin+h-2*gap+1], 1)
                    stream.append(t)
            self.assertEqual(stream, link)
            expected = free_m(0, last['shift'], end, epoch)
            expected.update(free_m(0, gap+last['shift2'], end, epoch))
            expected.update({2*(base+t)+1-end: 1 for t in output})
            self.assertEqual({x-origin: v for x, v in frame.items()}, expected)
