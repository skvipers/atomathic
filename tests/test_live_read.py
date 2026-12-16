import unittest

from experiments.matter.formation import classify, prepare
from experiments.signals.length_probe import horizontal, measure
from experiments.signals.live_read import A, OPEN_END, CLOSED_END, certificate, feasible, first, feedback, listen, plan


class LiveTest(unittest.TestCase):
    def test_exact_bounds(self):
        self.assertTrue(certificate())
        for n,d,adaptive in ((11,7,True), (22,9,False)):
            self.assertEqual(feasible(n,d,adaptive)[0], False)
            self.assertEqual(feasible(n-1,d,adaptive)[0], True)

    def test_real_receivers(self):
        for adaptive in (True,False):
            for m in [*range(1,36), 99, 130]:
                n,w,h,tape = listen(m,adaptive)
                self.assertEqual((n,w), (m,plan(m,adaptive).word()))
                self.assertEqual(w.count('1'),plan(m,adaptive).pulses)
                if not adaptive:
                    self.assertEqual(h, '0'*(len(h)-1)+'1')
                actual = measure(m,w)
                self.assertEqual([u for u in actual['response'] if u<len(w)],
                                 [u for u,b in enumerate(h) if b=='1'])
        self.assertEqual(listen(4)[2], '0'*16)
        with self.assertRaises(ValueError):
            feedback(lambda _b:1)
        with self.assertRaises(ValueError):
            first(lambda _b:1)

    def test_space_time(self):
        for m in (1,4,7,9,10,14,18,24):
            for adaptive in (False,True):
                n,w,h,_ = listen(m,adaptive)
                seed, epoch = horizontal(m, capacity=24, word=w)
                state, events = prepare(seed[:2*epoch])
                self.assertEqual((state.lstrip('0'),bool(events)), (A*m,False))
                points = classify(seed)['escaped']
                self.assertEqual([u-epoch for u in points if u<epoch+len(w)],
                                 [i for i,b in enumerate(h) if b=='1'])

    def test_no_expansion(self):
        for adaptive, ends in ((False,OPEN_END),(True,CLOSED_END)):
            for r,k in enumerate(ends,1):
                m=10**100*len(ends)+r
                p = plan(m,adaptive)
                self.assertEqual(p.duration,2*(m-r)+k)
                self.assertEqual(p.pulses,10**100*(12 if adaptive else 4)+plan(r,adaptive).pulses)
        for bad in (0,-1,'2',True):
            with self.assertRaises(ValueError):
                plan(bad)


if __name__ == '__main__':
    unittest.main()
