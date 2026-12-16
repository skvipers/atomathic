from itertools import product
import unittest

from experiments.matter import adder
from experiments.matter import adder_cost as cost
from experiments.matter.inverter import CYCLE, frames, free_m, sweep


class AdderTest(unittest.TestCase):
    def test_induction(self):
        self.assertEqual(adder.verify(), dict(additions=24, relays=18))

    def test_all_short_inputs(self):
        for n in range(1, 5):
            for a, b, cin in product(range(1 << n), range(1 << n), (0, 1)):
                data, inputs, links = adder.run(a, b, cin, n)
                self.assertEqual(data['value'], a+b+cin)
                self.assertEqual(data['binary'], format(a+b+cin, '0%db' % (n+1)))
                self.assertEqual(len(inputs), adder.groups(n)+cin)
                carry = cin
                for i, row in enumerate(data['rows']):
                    self.assertEqual(row['incoming'], carry)
                    total = ((a >> i) & 1)+((b >> i) & 1)+carry
                    carry, bit = divmod(total, 2)
                    self.assertEqual((row['carry'], row['bit']), (carry, bit))
                    self.assertEqual(len(row['command']), 12)
                    self.assertEqual(len(links[i]), adder.groups(n-i-1)+carry)
                    self.assertEqual(row['moment'] in links[i], bool(carry))

    def test_carry_control(self):
        for i in range(4):
            normal, _, links = adder.run(31, 1, 0, 5)
            cut, _, control = adder.run(31, 1, 0, 5, i)
            self.assertEqual(normal['value'], 32)
            self.assertEqual(cut['value'], 32-(2 << i))
            self.assertEqual(links[:i+1], control[:i+1])
            self.assertEqual(cut['rows'][i+1]['incoming'], 0)
            for x, y in zip(normal['rows'], cut['rows']):
                self.assertEqual(x['command'], y['command'])

    def test_contiguous_tape(self):
        # No splitting into devices and no skipping idle intervals.
        for n, a, b, cin in ((2, 1, 2, 1), (3, 5, 6, 0), (3, 7, 0, 1)):
            data, events, links = adder.run(a, b, cin, n)
            events = set(events)
            starts = list(adder.layout(n))
            word = ''
            for i, pos in enumerate(starts):
                word = word.ljust(pos, '0')+CYCLE[(1+i) % 6]
            out = []
            for t in range(data['duration']):
                word, y = sweep(word, int(t in events))
                if y:
                    out.append(t)
            self.assertEqual(out, links[-1])
            expected = ''
            for i, pos in enumerate(starts):
                phase = (5+i+data['duration']) % 6
                expected = expected.ljust(pos+data['rows'][i]['shift'], '0')+CYCLE[phase]
            self.assertEqual(word, expected)

    def test_horizontal_rows(self):
        for n in (1, 2):
            for a, b, cin in product(range(1 << n), range(1 << n), (0, 1)):
                self.check_row(a, b, cin, n)
        self.check_row(7, 1, 0, 3)

    def check_row(self, a, b, cin, width, packed=False):
        # Preload every input at half-step zero. The only update is frames().
        data, events, links = adder.run(a, b, cin, width, packed=packed)
        starts = list(adder.layout(width, packed))
        base = 6
        origin = 2*starts[-1]+12
        row = {2*(base+t)+1: 1 for t in events}
        for i, pos in enumerate(starts):
            row.update(free_m(1+i, pos))
        seed = ''.join(str(row.get(x, 0)) for x in range(-origin, max(row)+1))
        epoch = base+data['duration']
        end = epoch+starts[-1]+48
        cuts = starts[1:]+[starts[-1]+23]
        streams = [[] for _ in cuts]
        for h, frame in enumerate(frames(seed, end)):
            for cut, stream in zip(cuts, streams):
                t = h-cut-base
                if t >= 0 and frame.get(origin+h-2*cut+1):
                    self.assertEqual(frame[origin+h-2*cut+1], 1)
                    stream.append(t)
        self.assertEqual(streams, links)
        expected = {}
        for i, pos in enumerate(starts):
            bit = ((a+b+cin) >> i) & 1
            shift = adder.reference(width-i-1, packed)-bit
            expected.update(free_m(5+i+data['duration'], pos+shift, end, epoch))
        if a+b+cin >= 2**width:
            expected[2*(base+adder.carry_time(width-1, packed))+1-end] = 1
        self.assertEqual({x-origin: v for x, v in frame.items()}, expected)

    def test_request(self):
        self.assertEqual(adder.experiment()['binary'], '1000')
        for args in (dict(a=8), dict(a=True), dict(cin=2), dict(b=-1), dict(width=0),
                     dict(width=6), dict(cut=2), dict(cut=False)):
            with self.assertRaises(ValueError):
                adder.experiment(**args)

    def test_cost_certificates(self):
        self.assertEqual(cost.audit_relay(), dict(heads=18, bridges=108, tails=18))
        self.assertEqual(cost.audit_serial(), dict(digits=8, flush=2))
        for args in (dict(mode='other'), dict(mode='serial', width=33),
                     dict(mode='serial', cut=0), dict(mode='packed', width=6)):
            with self.assertRaises(ValueError):
                adder.experiment(**args)

    def test_compact_programs(self):
        for n in range(1, 5):
            for a, b, cin in product(range(1 << n), range(1 << n), (0, 1)):
                for mode in ('packed', 'serial'):
                    data = adder.experiment(a, b, cin, n, mode=mode)
                    self.assertEqual(data['value'], a+b+cin)
                    size = cost.packed_groups(n)+cin if mode=='packed' else 16*n+9
                    self.assertEqual(data['count'], size)
                    self.assertEqual(len(data['binary']), n+1)
                if n <= 2:
                    self.check_row(a, b, cin, n, packed=True)
                    self.check_serial(a, b, cin, n)
        self.check_row(7, 1, 0, 3, packed=True)
        for i in range(4):
            data = adder.experiment(31, 1, 0, 5, i, 'packed')
            self.assertEqual(data['value'], 32-(2 << i))

    def check_serial(self, a, b, cin, n):
        data, events, out = cost.serial(a, b, cin, n)
        expected = [192*i+73 for i in range(n+1) if ((a+b+cin) >> i) & 1]
        self.assertEqual(out, expected)
        row = free_m(3*cin, 0)
        row.update({2*(6+t)+1: 1 for t in events})
        seed = ''.join(str(row.get(x, 0)) for x in range(-12, max(row)+1))
        epoch = 6+data['duration']
        shift = 13*n+7
        end = epoch+shift+32
        for frame in frames(seed, end):
            pass
        final = free_m(0, shift, end, epoch)
        final.update({2*(6+t)+1-end: 1 for t in expected})
        self.assertEqual({x-12: v for x, v in frame.items()}, final)

    def test_large_serial(self):
        for a,b,c in ((65535,1,0), (0x1234,0xabcd,1)):
            self.check_serial(a,b,c,16)
        for n in (5, 16, 32):
            data = adder.experiment(2**n-1, 0, 1, n, mode='serial')
            self.assertEqual(data['binary'], '1'+'0'*n)
