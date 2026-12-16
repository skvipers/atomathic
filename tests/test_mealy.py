from collections import Counter
import unittest

from experiments.machines import balanced_program as balanced
from experiments.machines import mealy as m
from experiments.machines import phase_machine as pm
from experiments.machines import program_trace as trace
from experiments.matter.m_counter import block


class MealyTest(unittest.TestCase):
    def test_equal_cost(self):
        self.assertEqual(balanced.lower()[-1],720)
        costs = balanced.costs()
        self.assertEqual(len(balanced.tables()[1][-1]),6**6)
        for f in ('123450','001122','111111','222131',pm.ID,'351204','524301'):
            for budget in (212,213,215,216):
                p = balanced.instruction(f,budget)
                self.assertEqual(len(p),5)
                self.assertEqual(tuple(map(sum,zip(*(costs[c] for c in p)))),(10,budget))
                for i in range(6):
                    self.assertEqual(pm.arrival(p,i),390+int(f[i]))
        for s,b in ((pm.ID,214), ('123456',212), ('',215)):
            with self.assertRaises(ValueError):
                balanced.instruction(s,b)

    def test_upper_and_lower(self):
        self.assertEqual(m.upper(), (2985984,371))
        self.assertEqual(m.upper(True), (2985984,200))
        self.assertEqual(m.lower(), (10080,43517,45987,42833,9360))
        self.assertEqual(m.contact_limit(),(6,4,6,5))
        self.assertEqual(m.literal_limit(),3)

    def test_transition_and_mark(self):
        for f,g in [(pm.ID,'111111'),('351204','000000'),('523401','001011'),
                    ('223010','101010'),('002135','111100'),('000000','000010')]:
            for robust in (False,True):
                p = m.instruction(f,g,robust)
                for i in range(6):
                    self.assertEqual(m.evaluate(p,i,robust),(g[i],int(f[i])))
        self.assertEqual(m.evaluate((),5),('',5))
        for f,g in [('234561','101010'),('111111','012345'),(pm.ID,'00')]:
            with self.assertRaises(ValueError):
                m.instruction(f,g)
        with self.assertRaises(ValueError):
            m.evaluate((pm.ID,))
        with self.assertRaises(ValueError):
            m.original((pm.ID,)*6,late=1)

    def test_horizontal_signals(self):
        for robust,word,d,div in [(False,'1',5,False),(False,'11',2,True),
                                   (True,'101',6,True),(True,'10',3,False)]:
            p = m.compile_steps(m.arithmetic(word,d,div),robust)
            expect = m.evaluate(p,robust=robust)
            for late in ((0,1,7) if robust else (0,6)):
                self.assertEqual(m.original(p,robust=robust,late=late),expect)
        p = m.instruction('534210','011001',True)
        for late in range(6):
            self.assertEqual(m.original(p,3,True,late),('0',2))

    def test_word_arithmetic(self):
        # Exhaust the local arithmetic tables, then cross section boundaries.
        for d in range(1,7):
            for x in range(2):
                for div in (False,True):
                    f,g = m.arithmetic(str(x),d,div)[0]
                    for i in range(d):
                        v,u = int(f[i]),int(g[i])
                        self.assertLess(v,d)
                        if div:
                            self.assertEqual(u*d+v,2*i+x)
                        else:
                            self.assertEqual(2*v+u,x*d+i)
        for x,d in ((0,1),(3,2),(13,3),(15,4),(45,5),(279,6)):
            for robust in (False,True):
                word = format(x,'04b')
                self.assertEqual(m.calculate(word,d,False,robust=robust),x*d)
                self.assertEqual(m.calculate(word,d,True,robust=robust),divmod(x,d))
        for args in (('',3,True),('x',2,False),('1',7,True),('1',True,False)):
            with self.assertRaises(ValueError):
                m.arithmetic(*args)

    def test_occupancy_only(self):
        self.assertEqual(Counter(map(len,trace.catalogue().values())),
                         {1:1806,2:174,3:90,4:42,6:6})
        program = ('000341','001234','001432')
        for late in (0,5):
            photo,offset = trace.take(program,2,late)
            result = pm.arrival(program,2)%6
            expect = [(program,2,offset,result)]
            self.assertEqual(trace.recover(photo,offset),expect)
            self.assertEqual(trace.recover(photo,incoming=2),expect)
            self.assertEqual(trace.recover(photo,outgoing=result),expect)
        photo,offset = trace.take((pm.ID,)*2,0)
        self.assertEqual(len(trace.recover(photo)),6)
        self.assertEqual(len(trace.recover(photo,offset)),1)
        self.assertEqual(trace.recover('0'*180),[])
        for bad in ('',None,'010000','2'*180):
            with self.assertRaises(ValueError):
                trace.recover(bad)

    def test_program_ambiguity(self):
        w,_ = block(pm.library()['003135'].cells,pm.pulse(0,84))
        choices = trace.recover(trace.footprint(w)[0])
        self.assertIn((('003135',),0,0,0),choices)
        self.assertIn((('011424',),1,1,1),choices)


if __name__ == '__main__':
    unittest.main()
