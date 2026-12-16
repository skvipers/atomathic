from itertools import product
import unittest

from experiments.matter.collective import pair
from experiments.matter.inverter import frames, sweep
from experiments.matter import registers as reg
from tests.support import free_row, slots

# Length, input pulse count, displacements, far outputs for 00,01,10,11.
EXPECTED = {
    'assign': (203, 60, 45, 7, ([36, 37, 38], [38], [126, 127], [5, 6, 7])),
    'silent': (243, 74, 50, 9, ([], [], [], [])),
    'read': (304, 98, 70, 9, ([], [124, 125], [252], [5, 6, 7])),
    'xor': (284, 80, 57, 8, ([], [], [], [5])),
    'flip': (326, 108, 73, 8, ([], [], [], [])),
}


def update(op, a, b):
    if op in ('assign', 'silent'):
        return a
    if op == 'read':
        return b
    return a ^ b


class RegisterTest(unittest.TestCase):
    def test_programs(self):
        for op, (length, count, dx, dy, outputs) in EXPECTED.items():
            data = reg.experiment(op)
            self.assertEqual(len(data['inputs']), length)
            self.assertEqual(data['inputs'].count('1'), count)
            for i, r in enumerate(data['runs']):
                a, b = divmod(i, 2)
                self.assertEqual(r['source'][-1], '0'*dx+pair(0, 4, a))
                self.assertEqual(r['target'][-1], '0'*dy+pair(0, 4, update(op, a, b)))
                self.assertEqual(slots(r['output']), outputs[i])
                if op == 'xor':
                    self.assertEqual(a+b, r['target_bits'][-1]+2*int(r['output'][5]))
                # All four histories also evolve as a single diagonal word.
                s = pair(0, 4, a).ljust(reg.GAP, '0')+pair(0, 4, b)
                for t, pulse in enumerate(data['inputs'], 1):
                    s, y = sweep(s, int(pulse))
                    self.assertEqual(s, r['source'][t].ljust(reg.GAP, '0') + r['target'][t])
                    self.assertEqual(y, int(r['output'][t-1]))

    def test_merges_and_cut(self):
        for op in EXPECTED:
            times = {'assign': [38, 128], 'silent': [154, 108]}.get(op, [None, None])
            data = reg.experiment(op)
            self.assertEqual(data['merges'], times)
            for i, t in zip((0, 2), times):
                if t is not None:
                    a, b = (r['target'] for r in data['runs'][i:i+2])
                    self.assertNotEqual(a[t-1], b[t-1])
                    self.assertEqual(a[t:], b[t:])
            control = reg.experiment(op, cut=True)
            self.assertEqual(control['merges'], [None, None])
            for i, r in enumerate(control['runs']):
                self.assertEqual(r['sent'], data['runs'][i]['sent'])
                self.assertEqual(set(r['target_bits']), {i % 2})
                self.assertNotIn('1', r['output'])

    def test_horizontal_all_programs(self):
        # One initial row, no interventions. Check every command, alone
        # and followed by any other one, with all four initial bit pairs.
        base, gap = 6, reg.GAP
        origin = 2*gap+16
        for op, then in product(EXPECTED, (None, *EXPECTED)):
            data = reg.experiment(op, then)
            inputs = data['inputs']
            epoch = base+len(inputs)
            end = epoch+gap+64
            for i, r in enumerate(data['runs']):
                a, b = divmod(i, 2)
                row = free_row(0, a)
                row.update(free_row(0, b, drift=gap))
                row.update({2*(base+t)+1: 1 for t in slots(inputs)})
                seed = ''.join(str(row.get(x, 0)) for x in range(-origin, max(row)+1))
                channel = []
                for h, frame in enumerate(frames(seed, end)):
                    u = h-gap-base
                    if 0 <= u < len(inputs):
                        channel.append(str(frame.get(origin+h-2*gap+1, 0)))
                self.assertEqual(''.join(channel), r['sent'])
                dx = dy = start = 0
                pulses = []
                for cmd in (op, then) if then else (op,):
                    length, _, x, y, outputs = EXPECTED[cmd]
                    pulses.extend(start+t for t in outputs[2*a+b])
                    dx, dy, start = dx+x, dy+y, start+length
                    b = update(cmd, a, b)
                self.assertEqual(slots(r['output']), pulses)
                expected = free_row(0, a, end, dx, epoch)
                expected.update(free_row(0, b, end, gap+dy, epoch))
                expected.update({2*(base+t)+1-end: 1 for t in pulses})
                self.assertEqual({x-origin: v for x, v in frame.items()}, expected)

    def test_request(self):
        for args in (dict(op=''), dict(op=[]), dict(then='none'), dict(cut=0)):
            with self.assertRaises(ValueError):
                reg.experiment(**args)
