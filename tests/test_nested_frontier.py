from fractions import Fraction
import unittest

from experiments.logic import nested_frontier as ff, nested_frontier_check as check
from experiments.logic import nested_threshold as th


class FrontierTests(unittest.TestCase):
    def test_base_tables(self):
        for d in range(1,13):
            check.compare(d,3<=d<=8)
        self.assertEqual(ff.hardest(16),ff.Hardest(130,((76449,76450),(76457,76458))))
        for p in range(1,12):
            values = check.parity_sums(p)
            top = (2<<p)//3
            best = 1<<((p-1)//2)
            self.assertEqual(max(values),best)
            self.assertEqual(len(values),top+1)
            if p>=5:
                expected = [top-4,top] if p%2 else [top-9,top-8,top-1,top]
                self.assertEqual([q for q,v in enumerate(values) if v==best],expected)
                self.assertTrue(all(v==best or 4*v<=3*best for v in values))

    def test_tilted_crossings(self):
        for p in range(9):
            for b in range(p+3):
                f = check.triangle(p,b)
                counts = {}
                for q in range(max(f)+2):
                    exact = sum((x>=q)!=(y>=q) for x,y in zip(f,f[1:]))
                    self.assertEqual(ff._count((p,b,q),counts),exact)

    def test_all_queries(self):
        for d in range(3,7):
            records = list(th.decoded(d))
            weights = [v for v,_ in records]
            for t,c in enumerate(th.fixed_costs(weights)+[0]):
                index = ff.Frontier(d,t)
                self.assertEqual(index.cost,c)
                for rounds in range(1,c.bit_length()+2):
                    worst = 0
                    for damage,mask in records:
                        calls = []

                        def probe(batch):
                            calls.append(batch)
                            return [mask[s-1] for s in batch]

                        self.assertEqual(index.diagnose(rounds,probe),damage>=t)
                        self.assertLessEqual(len(calls),rounds)
                        flat = [s for q in calls for s in q]
                        self.assertEqual(len(set(flat)),len(flat))
                        worst = max(worst,len(flat))
                    self.assertEqual(worst,sum(th.plan(c,rounds)))

    def test_deep(self):
        self.assertEqual(check.large(40)[1],20)
        d = 1000
        n = 1<<d
        for frac in (3,4,5,6):
            index = ff.Frontier(d,(frac*(2*n-1)+9)//10)
            self.assertEqual(index.cost,2)
        hard = ff.Frontier(d,ff.hardest(d).intervals[0][0])
        self.assertEqual(hard.cost,(1<<499)+2)
        self.assertLess(hard.edge(0),hard.edge(hard.edges-1))
        self.assertTrue(hard.diagnose(d,lambda ss:[s<=5*n//4<s+n for s in ss]))

    def test_limit_at_thirds(self):
        # A dyadic denominator times three. Once only thirds remain, the
        # Takagi tail at either nonzero third is 2/3 by summing the series.
        def takagi(x):
            x %= 1
            scale = Fraction(1)
            total = 0
            while x.denominator%2==0:
                total += scale*min(x,1-x)
                scale /= 2
                x = (2*x)%1
            self.assertIn(x.denominator,(1,3))
            return total+(scale*Fraction(2,3) if x else 0)

        def profile(x):
            if not x or x>=Fraction(1,2):
                return takagi(x)
            a = Fraction(1,4)
            while a>x:
                a /= 2
            return x+a*takagi(x/a-1)

        self.assertEqual(profile(Fraction(5,12)),Fraction(7,12))
        self.assertEqual(profile(Fraction(2,3)),Fraction(2,3))
        for d in range(3,8):
            n = 1<<d
            w = th.weights(d)+[0]
            deviations = []
            for i in range(6*n):
                x = Fraction(i,6*n)
                j,r = divmod(i,3)
                interpolated = Fraction(w[j]*(3-r)+w[j+1]*r,6*n)
                difference = profile(x)-interpolated
                if x>=Fraction(1,n):
                    self.assertEqual(difference,takagi(n*x)/n)
                deviations.append(abs(difference))
            self.assertEqual(max(deviations),Fraction(2,3*n))

    def test_fractional_thresholds_and_steps(self):
        for d in (*range(3,40),63,64,127,128,255,256):
            n = 1<<d
            a,b = (7*(2*n-1)+11)//12,(2*(2*n-1)+2)//3

            def cost(t):
                return ff.Frontier(d,t).cost

            self.assertEqual(cost(a),2)
            self.assertEqual(cost(a-1),2+(1<<((d-2)//2)) if d>3 else 2)
            self.assertEqual(cost(b),1<<((d-1)//2) if d%2 else 0)
            limit = ff.hardest(d)
            for lo,hi in limit.intervals:
                self.assertEqual(cost(lo),limit.cost)
                self.assertEqual(cost(hi),limit.cost)
            steps = ff.jumps(d)
            for i in steps.up_at:
                self.assertEqual(cost(i+1)-cost(i),steps.rise)
            for i in steps.down_at:
                self.assertEqual(cost(i)-cost(i+1),steps.fall)

    def test_invalid(self):
        for d,t in [(1,1),(3,0.5),(True,1)]:
            with self.assertRaises(ValueError):
                ff.Frontier(d,t)
        index = ff.Frontier(6,84)
        for i in (-1,4,1.0,True):
            with self.assertRaises(IndexError):
                index.edge(i)
        with self.assertRaises(ValueError):
            index.diagnose(1,lambda ss:[2]*len(ss))
        with self.assertRaises(ValueError):
            index.diagnose(0,lambda _:())
        for t in (0,-1,85,200):
            self.assertEqual(ff.Frontier(6,t).diagnose(1,self.fail),t<=0)
