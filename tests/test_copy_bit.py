import unittest

from experiments.matter import copy_bit as cp
from experiments.matter.collective import pair, split
from experiments.matter.inverter import frames, sweep
from experiments.signals.read_proof import result
from tests.support import free_row, slots


class CopyTest(unittest.TestCase):
    def test_timing_and_controls(self):
        for bit in (0, 1):
            r = cp.trial(bit, 'support')
            self.assertEqual(slots(r['sent']), [11-6*bit])
            self.assertEqual(slots(r['support']), [14, 15, 18, 20, 23])
            self.assertEqual(split(r['source'][-1]), [(2, 0), (6, bit)])
            self.assertEqual(split(r['target'][-1]), [(4, 2), (8, 2+bit)])
            self.assertEqual(slots(r['output']), [])
            bare = cp.trial(bit, 'bare')
            self.assertEqual(bare['target'][-1], '02210000202')
            self.assertIsNone(bare['target_bits'][-1])
            for mode in ('auto', 'support'):
                cut = cp.trial(bit, mode, cut=True)
                self.assertEqual(cut['target'], cp.trial(1-bit, mode, cut=True)['target'])
                self.assertEqual(cut['received'], cut['support'])

    def test_source_blocks(self):
        for bit in (0, 1):
            start = pair(0, 4, bit)
            for block, zero, one in ((cp.E, [20], [5, 6, 7]), (cp.B, [6], []),
                                     (cp.J, [], [9]), (cp.I, [6], [])):
                state, out = result(start, block)
                self.assertEqual(state.lstrip('0'), start)
                self.assertEqual(slots(out), one if bit else zero)

    def test_copy_and_read(self):
        for bit in (0, 1):
            r = cp.trial(bit, reads=2)
            self.assertEqual(len(cp.COPY), 90)
            self.assertEqual(cp.COPY.count('1'), 22)
            self.assertEqual(slots(r['sent'][:90]), [5, 6, 7, 74, 75, 76] if bit
                             else [20, 27, 43, 59, 89])
            self.assertEqual(r['sent'], r['received'])
            self.assertEqual(slots(r['output']), [95, 96, 97, 181, 182, 183]*bit)
            for k in range(3):
                t = 90+86*k
                for key, shift in (('source', 12+19*k), ('target', 4+4*k)):
                    state = r[key][t]
                    self.assertEqual(state, '0'*shift + pair(0, 4, bit))
                    self.assertEqual(result(state, cp.PROBE), ('00'+state,
                                     '000001000000' if bit else '000000000001'))

    def test_independent_horizontal_tape(self):
        # Both free pairs and the complete program are present at h=0.
        # No diagonal sweep or intermediate intervention in this evolution.
        base = 6
        origin = 2*cp.GAP+16
        for bit in (0, 1):
            for count in (0, 1, 2):
                inputs = cp.COPY + cp.READ_BOTH*count
                row = free_row(0, bit)
                row.update(free_row(0, 0, drift=cp.GAP))
                row.update({2*(base+i)+1: 1 for i in slots(inputs)})
                seed = ''.join(str(row.get(x, 0)) for x in range(-origin, max(row)+1))
                epoch = base+len(inputs)
                end = epoch+cp.GAP+40
                channel = []
                for h, frame in enumerate(frames(seed, end)):
                    u = h-cp.GAP-base
                    if 0 <= u < len(inputs):
                        channel.append(str(frame.get(origin+h-2*cp.GAP+1, 0)))
                self.assertEqual(''.join(channel), cp.trial(bit, reads=count)['sent'])
                expected = free_row(0, bit, end, 12+19*count, epoch)
                expected.update(free_row(0, bit, end, cp.GAP+4+4*count, epoch))
                if bit:
                    for j in range(count):
                        for t in (95, 96, 97):
                            expected[2*(base+t+86*j)+1-end] = 1
                self.assertEqual({x-origin: v for x, v in frame.items()}, expected)

    def test_unbroken_diagonal(self):
        for bit in (0, 1):
            for mode, reads in (('auto', 2), ('bare', 0)):
                r = cp.trial(bit, mode, reads)
                s = r['source'][0].ljust(cp.GAP, '0')+r['target'][0]
                for i, c in enumerate(r['inputs'], 1):
                    s, out = sweep(s, int(c))
                    self.assertEqual(s, r['source'][i].ljust(cp.GAP, '0')+r['target'][i])
                    self.assertEqual(out, int(r['output'][i-1]))

    def test_mismatched_copies(self):
        for a, b, pulses, target in (
                (0, 0, [], '20002'), (0, 1, [11, 12, 13], '2'),
                (1, 0, [36, 37], '200021'), (1, 1, [5, 6, 7], '200021')):
            word = pair(0, 4, a).ljust(cp.GAP, '0')+pair(0, 4, b)
            final, output = result(word, cp.READ_BOTH)
            source = '0'*19+pair(0, 4, a)
            self.assertEqual(final, source.ljust(cp.GAP+4, '0')+target)
            self.assertEqual(slots(output), pulses)

    def test_request(self):
        self.assertEqual(cp.experiment()['copy_end'], 90)
        for args in (dict(reads=3), dict(reads=True), dict(mode='other'), dict(cut=1),
                     dict(mode='support', reads=1), dict(cut=True, reads=1)):
            with self.assertRaises(ValueError):
                cp.experiment(**args)
