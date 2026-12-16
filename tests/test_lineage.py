import json
import unittest

from experiments.logic import branch
from experiments.observers import lineage as l
from experiments.observers import lineage_check as check


class LineageTests(unittest.TestCase):
    def test_graph(self):
        machine = l.Lineage()
        for v,row in machine.graph.items():
            self.assertEqual(len(row),len(set(row)))
            self.assertTrue(all(v in machine.graph[u] for u in row))
        refs = check.verify(machine)
        stats = json.loads(l.DATA.read_text(encoding='utf-8'))
        self.assertEqual(stats['cases'],len(check.CASES)*check.WIDTH)
        self.assertEqual(stats['nodes'],len(machine.graph))
        self.assertEqual(stats['groups'],check.summary(refs))
        self.assertEqual(stats['equal_budget'],check.equal_budget(refs))
        # Compare grouped execution against one uninterrupted labelled queue.
        args = (2,0,True,True,False,True,'origin',None,47)
        q = branch.run(machine.forward,machine.start(*args),machine.span)[0]
        self.assertEqual(machine.state(q,54),check.reference(*args[:-1])[1])
        self.assertEqual(machine.pair(q),args[:2])
        result = l.experiment(*args)
        self.assertEqual(machine.read(q),result['high']+result['low'])

    def test_replays(self):
        self.assertEqual(len(l.catalog()),len(check.CASES))
        for args in check.CASES:
            tape,words,record = check.reference(*args)
            row = l.experiment(*args)
            self.assertEqual(row['tape'][1:],[p[:2] for p in tape])
            self.assertEqual(row['post'],words[6])
            self.assertEqual(row['answers'],[words[1],words[5][:2],words[9][:2]])
            self.assertEqual(row['high']+row['low'],record)
            if args[6]=='always' or (not args[5] and args[6]=='origin'):
                self.assertEqual(row['answers'][2][1]=='1',tape[-1][-1])

    def test_indistinguishable_times(self):
        x,y = [l.experiment(0,0,False,early,False,not early,'origin') for early in (False,True)]
        self.assertEqual(x['post'],y['post'])
        self.assertEqual(x['high'][36:],y['high'][36:])
        self.assertTrue(x['disagreement'] and y['disagreement'])

    def test_verified_can_expire(self):
        for damaged in (None,0,1):
            x = l.experiment(2,2,False,True,True,True,'origin',damaged)
            self.assertEqual(x['post'][4:],'10' if damaged is None else '11')
            self.assertEqual(x['probes'],[True,True,False])
            self.assertEqual(x['answers'],['10','01','01'])

    def test_equal_budget_and_late_rates(self):
        refs = [check.reference(*args) for args in check.CASES]
        rows = check.equal_budget(refs)
        self.assertEqual([(r['unlabelled'],r['labelled']) for r in rows],
                         [(292,0),(876,1168)])
        # If declining an experiment means keeping the received answer, compare
        # the two possible allocations using integral weights for both boundaries.
        losses = [[0,0],[0,0]]
        for args,(_,w,_) in zip(check.CASES,refs):
            a,b,minus,early,_,late,policy,damage = args
            if policy=='origin' and damage is None and (a|b)&1==0:
                losses[int(late)][int(w[6][4])] += (w[6][1]=='1') != (minus^early^late)
        self.assertEqual(losses,[[8,0],[8,16]])
        for p in range(101):
            base,tag = [rows[0][k]*(100-p)+rows[1][k]*p for k in ('unlabelled','labelled')]
            self.assertEqual(base-tag,292*(100-2*p))

    def test_invalid(self):
        args=[0,0,True,True,False,True,'origin',None,None]
        for i,v in [(0,4),(1,False),(2,0),(5,1),(6,'unknown'),(7,2),(8,72),(8,-1)]:
            with self.assertRaises(ValueError):
                l.experiment(*args[:i],v,*args[i+1:])
