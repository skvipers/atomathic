import unittest

from experiments.matter import inverter
from experiments.matter import run_bound as r


class RunBoundTests(unittest.TestCase):
    def test_integer_certificate(self):
        self.assertEqual(r.verify(),dict(columns=6561,contexts=2187,states=159,
                                         neutral=193,strict=125,width=5))
        for window in ('1000000','2222222'):
            weights = list(r.weights())
            weights[int(window,3)] += 100
            with self.assertRaises(ArithmeticError):
                r.verify(weights)

    def test_word_dynamics(self):
        self.assertEqual(inverter.CYCLE,('2','21','221','202','2121','2202'))
        for i,phase in enumerate(inverter.CYCLE):
            self.assertEqual(inverter.sweep(phase,0),(inverter.CYCLE[(i+1)%6],0))
        for initial in ('', '0','2100221','0012121','22121200212121'):
            for bits in ('000011', '101101', '000000'):
                # Transport binary inputs across a finite word in both orders.
                actual = initial
                events = ''
                for b in bits:
                    actual,y = inverter.sweep(actual,int(b))
                    events += str(y)
                incoming = bits
                final = ''
                for c in initial+'0'*7:
                    z,incoming = r.column(int(c),incoming)
                    final += str(z)
                self.assertEqual((final.rstrip('0'),incoming),(actual,events))

    def test_horizontal_tape(self):
        for phase in inverter.CYCLE:
            base = 14+(inverter.CYCLE.index(phase)-3)%6
            for bits in ('10010000001','10001','111','1','101110101','000'):
                result = r.experiment(bits,phase)
                occupied = {0,9}|{2*(base+i)+1 for i,b in enumerate(bits) if b=='1'}
                seed = ''.join(str(int(x in occupied)) for x in range(max(occupied)+1))
                cut = 40
                rows = list(inverter.frames(seed,base+cut+63))
                observed = ''.join(str(rows[base+j+cut].get(base+j-cut+1,0)) for j in range(64))
                self.assertEqual(observed,result['output'].ljust(64,'0'))

    def test_counterexamples_and_sharpness(self):
        z = r.experiment()
        self.assertEqual((z['output'],z['before'],z['after'],z['status']),
                         ('0000000000111',3,1,'restored'))
        for phase in inverter.CYCLE:
            result = r.experiment(z['output'],phase)
            if result['status']=='restored':
                self.assertEqual(result['after'],0)
        z = r.experiment('10001')
        self.assertEqual((z['before'],z['after'],z['status']),(2,1,'restored'))
        z = r.experiment('111','2')
        self.assertEqual((z['before'],z['after'],z['status']),(1,1,'lost'))
        self.assertEqual(r.experiment('1','21')['status'],'other')
        self.assertEqual(r.experiment('000')['after'],0)

    def test_short_packets(self):
        counts = {}
        for i in range(1,1024):
            for phase in inverter.CYCLE:
                r0 = r.experiment(bin(i)[2:],phase)
                state = r0['status']
                counts[state] = counts.get(state,0)+1
                if state=='restored':
                    self.assertLess(r0['after'],r0['before'])
                elif state=='lost':
                    self.assertLessEqual(r0['after'],r0['before'])
        self.assertEqual(counts,dict(restored=2146,lost=2994,other=998))

    def test_invalid(self):
        for bits in ('',None,1,'1012','1'*33):
            with self.assertRaises(ValueError):
                r.experiment(bits)
        with self.assertRaises(ValueError):
            r.experiment('1','22')
