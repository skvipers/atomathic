from itertools import product
import unittest

from experiments.matter.formation import classify, prepare
from experiments.matter.inverter import frames

from experiments.signals import interval_code as ic
from experiments.matter.inverter import free_m


class IntervalTest(unittest.TestCase):
    def test_equalities(self):
        self.assertTrue(ic.certificate())
        for a,b in product(range(8),repeat=2):
            for mode in ic.TILES:
                rows, outputs = ic.measure(a,b,mode)
                self.assertEqual(ic.decode(*outputs,mode), (a,b))
                self.assertEqual(outputs[1]-outputs[0], 6*b+2)
                self.assertEqual(len(rows), outputs[1]+2)
        for k in (0,1,7,10**70):
            self.assertEqual(ic.decode(*ic.predict(2*k,3*k)), (2*k,3*k))

    def test_binary_start(self):
        for a,b in product(range(6),repeat=2):
            for mode in ic.TILES:
                seed,clock = ic.horizontal(a,b,mode)
                if mode=='dense':
                    self.assertEqual(len(seed),108+24*(a+b))
                    self.assertEqual(seed.count('1'),21+5*(a+b))
                    self.assertEqual(clock,49+12*(a+b))
                state, early = prepare(seed[:-10])
                self.assertFalse(early)
                self.assertEqual(state.lstrip('0'),ic.initial(a,b,mode).rstrip('0'))
                c = classify(seed)
                self.assertEqual(c['escaped'],[clock+t for t in ic.predict(a,b,mode)])
                self.assertFalse(c['units'])
                self.assertEqual(len(c['molecules']),len(ic.products(a,b,mode)))

    def test_horizontal_rule_alone(self):
        for a,b in ((0,0),(1,0),(0,1),(3,2),(2,3),(10,9)):
            for mode,marker in (('dense',True),('dense',False),('compact',False)):
                seed,clock = ic.horizontal(a,b,mode,marker)
                times = [clock+t for t in ic.predict(a,b,mode)]
                if marker:
                    times.insert(0,0)
                    self.assertEqual(ic.marked_decode(*(t-370 for t in times)),(a,b))
                end = 2*clock+2*times[-1]+100
                exact = {2*u+1-end:1 for u in times}
                offset = 1-clock+ic.BINARY[mode][0]
                for v,phase in ic.products(a,b,mode):
                    exact.update(free_m(phase,offset+v,end,times[-1]+1))
                for actual in frames(seed,end):
                    pass
                self.assertEqual(actual,exact)

    def test_lab(self):
        for mode in ic.TILES:
            for a,b in ((0,0),(2,3),(8,1),(24,24)):
                d=ic.experiment(a,b,mode)
                self.assertEqual(d['decoded'],(a,b))
                self.assertEqual(len(d['sections']),a+b+2+(mode=='dense'))
                self.assertTrue(all(len(item['history'])==len(d['rows'])-1
                                    for item in d['sections']))
        for args in ((True,),(-1,),(1,0.5),(1,2,[]),(0,0,'other'),(25,1)):
            with self.assertRaises(ValueError):
                ic.experiment(*args)
        for args in ((18,21),(11,19),(True,20),(18,14)):
            with self.assertRaises(ValueError):
                ic.decode(*args)
        for args in ((1,1,1),(0,61,70),(False,68,70)):
            with self.assertRaises(ValueError):
                ic.marked_decode(*args)


if __name__ == '__main__':
    unittest.main()
