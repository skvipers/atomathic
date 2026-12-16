from itertools import product
import unittest

from experiments.matter import interface as edge
from experiments.matter import rhythm as r
from experiments.matter.check_rhythm import horizontal
from experiments.matter.formation import classify, settle
from experiments.matter.inverter import frames
from experiments.matter.inverter import free_m


class RhythmTest(unittest.TestCase):
    def test_periods(self):
        self.assertEqual(r.audit()['cases'], 108)
        self.assertTrue(r.uniform_audit())
        for d in (19, 20, 21, 22, 23, 24, 58, 130):
            for phase in range(6):
                a, b = r.orbit(phase, d), r.orbit(phase, d+6)
                if a[0] == 'cycle':
                    self.assertEqual(a[:4], b[:4])
                else:
                    self.assertEqual(a,b)

    def test_horizontal(self):
        for m, d in ((1,4), (2,4), (2,10), (2,16), (2,22), (2,28), (3,4)):
            with self.subTest(depth=m,d=d):
                horizontal(m,d)
        self.assertEqual(horizontal(2, 40, repeats=2)[1], [14, 2])

    def test_contact(self):
        for d in (4,10,16,22):
            for k in (1, 2, 3):
                bound = r.threshold(2, k)
                good = r.combined(2,d,bound,k)
                streams, nodes = r.predicted(good,2,d,bound)
                self.assertEqual(good['outputs'],streams[-1])
                self.assertEqual(good['nodes'],nodes)
                bad = r.combined(2,d,bound-6,k)
                self.assertEqual(bad['outputs'][:k], streams[-1])
                self.assertEqual(len(bad['nodes']),1)
                t = (49*k-1)*d+4
                self.assertEqual(bad['outputs'][k:], [t,t+1,t+2])

    def test_uniform_rows(self):
        for gap, n, start in product(range(1,14),range(1,36), (0,1)):
            w='0'*start+('1'+'0'*(gap-1))*n
            w += '0'*(len(w)%2)
            d = classify(w)
            if gap%2==0:
                self.assertEqual((len(d['molecules']),len(d['units']),len(d['escaped'])),
                                 (0,n*(1-start),n*start))
                continue
            k=(n-start)//2
            count = k if gap>3 else min(k,1)
            extra = max(0,k-3) if gap==1 else 3*max(0,k-1) if gap==3 else 0
            self.assertEqual((len(d['molecules']),len(d['units']),len(d['escaped'])),
                             (count,(n-start)%2,start+extra))

    def test_api(self):
        self.assertEqual(r.experiment()['outputs'],[354])
        self.assertEqual(r.experiment(3,130)['outputs'],[14823])
        self.assertEqual(r.experiment(2,4)['outputs'],[])
        for args in [(0,), (2,3), (3, True), (2,4,0), (3,166)]:
            with self.assertRaises(ValueError):
                r.experiment(*args)


class InterfaceTest(unittest.TestCase):
    def test_proof(self):
        info = edge.audit()
        self.assertEqual(info['peak'],195)
        self.assertTrue(edge.small_audit())
        for i in [0,1,7,10**70]:
            self.assertTrue(edge.scatter(22*i,195*i)['empty'])
            self.assertTrue(edge.scatter(22*i+20,195*i+194)['empty'])
            self.assertFalse(edge.scatter(22*i+21,195*i+194)['empty'])

    def test_compact_formula(self):
        for m in (0,1,2,3,7,18,19,20,21,22,23,24,43,44,47):
            s = edge.seed(m)
            outputs = []
            for n in range(421):
                if n%31==0 or n%195 in (0,1,193,194):
                    t, _, (nodes, units), late = settle(s)
                    data = edge.scatter(m,n)
                    self.assertEqual(data['empty'],edge.vanished(m,n))
                    self.assertEqual(data['wait'],t)
                    self.assertEqual(edge.expand(data), (nodes,units,outputs+[4*n+i for i in late]))
                s, out, _ = r.interval(s, 4)
                outputs.extend(4*n+i for i in out)

    def test_horizontal(self):
        for m, n in [(0,1), (2,10), (4,38), (20,194), (21,194), (22,195),
                     (22,196), (23,202), (24,206), (44,390)]:
            info=edge.scatter(m,n)
            nodes, units, out=edge.expand(info)
            positions=edge.positions(m,n)
            left=min(0,min(positions))
            seed=['0']*(max(positions)-left+1)
            for x in positions:
                seed[x-left]='1'
            epoch=8+4*n+info['wait']
            end=epoch+9*m+50
            for row in frames(''.join(seed),end):
                pass
            goal={2*(t+8)+1-end:1 for t in out}
            goal.update({end-2*v:1 for v in units})
            for v,phase in nodes:
                goal.update(free_m(phase,v,end,epoch))
            self.assertEqual({x+left:c for x,c in row.items()}, goal)

    def test_subtraction(self):
        for a,b,large in product(range(13),range(13),(False, True)):
            self.assertEqual(edge.experiment(a,b,large)['result'],a-b)
        for a,b,d in product(range(7),range(7),(5,11,17)):
            data=edge.subtract(a,b,d)
            B=data['pitch']
            pos=[B*i for i in range(2-2*a,2)]+[B+2*d*i for i in range(1,3*b+1)]
            left=min([0]+pos)
            seed=['0']*(max([0]+pos)-left+1)
            for x in pos:
                seed[x-left]='1'
            row=classify(''.join(seed).ljust(len(seed)+len(seed)%2,'0'))
            self.assertEqual(len(row['molecules']),max(a-b,0))
            self.assertEqual(len(row['escaped']),3*max(b-a,0))
            self.assertFalse(row['units'])
        for args in [(-1,2), (1,20), (0,0,1), (True,0)]:
            with self.assertRaises(ValueError):
                edge.experiment(*args)
