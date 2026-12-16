import unittest

from experiments.matter.formation import classify, prepare, split
from experiments.matter.inverter import frames, sweep
from experiments.matter.m_counter import block
from experiments.matter.inverter import free_m

from experiments.machines import phase_machine as pm


class MachineTest(unittest.TestCase):
    def test_graph(self):
        self.assertEqual(pm.basics(), (('123450','351240','353120'),12,15))
        self.assertEqual(pm.certificate(), (1,72,4337,38572,3674))
        for f,path in pm.routes().items():
            self.assertEqual(pm.compile_program([f]), path+(pm.ID,)*(4-len(path)))
        self.assertEqual(pm.compile_program([pm.ID], None), ())
        self.assertEqual(pm.compile_program([pm.ID], 1), (pm.ID,))

    def test_all_basic_blocks_as_open_tapes(self):
        for f,tile in pm.library().items():
            for i,c in enumerate(f):
                h = pm.pulse(i,pm.DELAY+6)
                final,y = block(tile.cells,h)
                s = tile.cells
                times = []
                for t,b in enumerate(h):
                    s,bit = sweep(s,int(b))
                    if bit:
                        times.append(t)
                self.assertEqual(s,final.rstrip('0'))
                self.assertIsNotNone(split(final))
                self.assertEqual(times,[pm.DELAY+int(c)])
                self.assertEqual(y.index('1'),times[0])

    def test_compose(self):
        examples = [('123450','543210'), ('200042','100041'), ('111111','222222')]
        for a,b in examples:
            w = pm.compile_program([a,b])
            self.assertEqual(len(w),8)
            for i in range(6):
                t = 8*pm.DELAY+int(b[int(a[i])])
                self.assertEqual(pm.arrival(w,i), t)
                self.assertEqual(pm.arrival(pm.compile_program([pm.compose(a,b)]),i), t-312)
        self.assertEqual(pm.arrival((),4),4)

    def test_rectangle(self):
        w = pm.compile_program(['024024','135135','024024'])
        for i in (0,5):
            histories,remaining = pm.direct(w,i)
            t = pm.arrival(w,i)
            self.assertEqual(histories[-1],pm.pulse(t,len(w)*pm.DELAY+6))
            self.assertEqual(t,78*len(w)+(8*i+2)%6)
            self.assertEqual(pm.diagonal(w),''.join(pm.library()[c].cells for c in w))
            final,y = block(pm.diagonal(w),histories[0])
            self.assertEqual((remaining,histories[-1]),(final,y))
            self.assertIsNotNone(split(remaining))

    def test_horizontal_independent(self):
        # The last comparison uses only horizontal updates of neighboring pairs.
        for f,i in (('123450',5),('543210',1),('352104',3)):
            program = pm.compile_program([f])
            seed,u = pm.horizontal(program,i)
            self.assertEqual((len(seed),seed.count('1'),u),(756,233,372))
            initial,escaped = prepare(seed[:-12])
            self.assertEqual(escaped,[])
            self.assertEqual(initial.lstrip('0'),pm.diagonal(program).strip('0'))
            t = u+312+int(f[i])
            self.assertEqual(classify(seed)['escaped'],[t])
            wire,tape = pm.direct(program,i)
            start = 1-4*pm.WIDTH
            epoch = u+len(wire[0])
            stop = epoch+80
            expected = {2*t+1-stop:1}
            ms,units = split(tape)
            for j in units:
                expected[stop-2*(start+j)] = 1
            for j,p in ms:
                expected.update(free_m(p,start+j,stop,epoch))
            for actual in frames(seed,stop):
                pass
            self.assertEqual(actual,expected)

    def test_applications(self):
        for x,y in (('0','0'),('01','1'),('11','0111'),('11001','0101'),
                    ('111111111111','000000000001')):
            a,b = int(x,2),int(y,2)
            v = pm.experiment('binary',x)
            self.assertEqual(v['final'],a%6)
            self.assertEqual(len(v['seed']),720*len(x)+36)
            self.assertEqual(v['seed'].count('1'),232*len(x)+1)
            self.assertEqual(pm.experiment('compare',x,y)['final'],
                             0 if a==b else 1 if a<b else 2)
            t = pm.experiment('layers',x,y)['final']
            self.assertEqual((t%2,t%3),(x.count('1')%2,y.count('1')%3))
        self.assertNotEqual(pm.experiment('layers','10','01')['final'],
                            pm.experiment('layers','10','01',linked=True)['final'])
        self.assertEqual(pm.experiment('custom',custom='123450 543210',initial=5)['final'],5)
        for kwargs in (dict(left=''), dict(mode='compare',right='3'), dict(mode='test'),
                       dict(mode='custom',custom='abc'), dict(mode='custom',custom=5),
                       dict(mode='binary',initial=3), dict(mode='custom',custom='123450 '*13)):
            with self.assertRaises(ValueError):
                pm.experiment(**kwargs)

    def test_invalid(self):
        for bad in [None,True,6,'',pm.ID+'0','123456','-12345','01234１']:
            with self.assertRaises(ValueError):
                pm.compile_program([bad])
        for bad in [-1,6,'1',True]:
            with self.assertRaises(ValueError):
                pm.horizontal((),bad)
        with self.assertRaises(ValueError):
            pm.compile_program(['123450'],1)
        with self.assertRaises(ValueError):
            pm.compose('12',pm.ID)


if __name__ == '__main__':
    unittest.main()
