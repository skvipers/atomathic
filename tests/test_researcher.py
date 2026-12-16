import json
import unittest

from experiments.logic import branch
from experiments.observers import researcher as r
from experiments.observers import researcher_check as check
from experiments.observers import witness


class ResearcherTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        r.model.cache_clear()

    def test_book(self):
        self.assertEqual(len(r.histories(10)),28)
        self.assertEqual(len(r.decisions()),28*21)
        self.assertEqual([r.distance(k)[0] for k in range(1,11)], [0,0,0,1,1,2,2,2,2,3])
        first = ''.join(witness.signals(2,1,0,9,False))
        second = ''.join(witness.signals(2,3,0,9,True))
        self.assertEqual(sum(a!=b for a,b in zip(first,second)),2)

    def test_early_trigger(self):
        self.assertEqual([r.distance(k,'probe')[0] for k in range(1,6)], [0,1,2,2,4])
        for a,b,minus in r.STARTS:
            low = witness.signals(2,a,b,5,minus)[1]
            for fault in range(-1,5):
                ones = sum((bit=='1') ^ (i==fault) for i,bit in enumerate(low))
                self.assertEqual(ones <= 1, (a|b)&1 == 0)

    def test_graph(self):
        m = r.model(False)
        other = r.model(True)
        self.assertEqual(m.start(0,0),other.start(0,0))
        for name,row in m.graph.items():
            self.assertEqual(len(row),len(set(row)))
            self.assertTrue(all(name in m.graph[n] for n in row))
            if row!=other.graph[name]:
                self.assertIn(name.split(':')[0], ('0','1'))
        self.assertEqual(set(m.graph),set(other.graph))

    def test_all_histories_and_inverse(self):
        record = json.loads(r.DATA.read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(check.results())),record)
        for row in record['runs']:
            self.assertEqual(row['cases'],16*37)
            self.assertEqual(row['active'],4*37)
            self.assertEqual(row['reversed'],row['cases'])

    def test_single_queue(self):
        for minus in (False,True):
            m = r.model(minus)
            cases = [(0,0,11),(2,0,19),(1,3,None),(3,2,32)]
            initial = [m.start(*args) for args in cases]
            slots = check.pack(initial)
            check.advance(m.forward,slots,r.SPAN)
            ends = check.unpack(slots,len(cases))
            for start,end in zip(initial,ends):
                self.assertEqual(branch.run(m.forward,start,r.SPAN)[0],end)
            back = branch.turn_table(m.graph,reverse=True)
            self.assertEqual(branch.run(back,ends[0],r.SPAN,reverse=True)[0],initial[0])

    def test_display(self):
        for a,b,minus,fault in [(2,2,True,12),(1,0,False,18)]:
            run = r.experiment(a,b,minus,fault)
            frames = run['frames']
            self.assertEqual(frames[10]['start'],(a,b))
            self.assertEqual(frames[10]['active'],minus)
            self.assertIsNone(frames[13]['law'])
            self.assertEqual(frames[14]['law'],'minus' if minus else 'plus')
            self.assertEqual(frames[18]['law'],frames[14]['law'])
            self.assertEqual([i for i,f in enumerate(frames) if f['reference']!=f['tape']],
                             list(range(11,17)) if minus else [])

    def test_validation(self):
        for args in [(4,0,False),(1,0,0),(0,True,False),(0,0,False,-1),(0,0,False,36)]:
            with self.assertRaises(ValueError):
                r.experiment(*args)
