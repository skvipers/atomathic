from collections import Counter,defaultdict
from decimal import Decimal,localcontext
from fractions import Fraction
from itertools import combinations
from math import exp
from random import Random
import unittest

from experiments.logic import nested_pair_access as access, nested_pairs_check as direct
from experiments.logic import nested_decode_check as physical


def mask(registers):
    return sum(1<<t for t in registers)


def difference(rows,conflict):
    if not conflict:
        raise AssertionError("A conflict was expected")
    a,b = conflict
    if a==b or any(len(set(v))!=len(v) or len(v)>2 for v in conflict):
        raise AssertionError("Invalid errors")
    return rows[a]^rows[b]


def forbidden(d):
    """Minimum masks which collapse two real translations, independent of the graph."""
    n = 1<<d
    table = dict(direct.cases(direct.traces(d)))
    groups = defaultdict(list)
    # Differences which touch a last direction already contain a
    # singleton obstruction. Verify the singleton directly for every T.
    critical = 0
    for t in range(n//2,n):
        if len({v&~(1<<t) for v in table.values()})==len(table):
            raise AssertionError("Expected two indistinguishable histories")
        critical |= 1<<t
    for v in table.values():
        groups[v&critical].append(v)
    raw = {x^y for g in groups.values() for x,y in combinations(g,2)}
    ordered = sorted(raw,key=int.bit_count)
    result = [1<<t for t in range(n//2,n)]
    for v in ordered:
        if not any((v&c)==c for c in result):
            result.append(v)
    return table,result


class AccessTests(unittest.TestCase):
    def test_all_8001_pairs_by_physical_trees(self):
        rng = Random(808)
        positions = rng.choices((0,1),k=63)
        initial = rng.choices((0,1),k=127)

        def experiment(data):
            root = physical.start(6,positions,data[:63],data[63:])
            dirs,leaf = physical.original(root)
            return dirs+leaf,physical.observe(root,127)

        start,record = experiment(initial)
        changes = {}
        for i in range(127):
            other = initial.copy()
            other[i] ^= 1
            regs,trace = experiment(other)
            t = physical.xor(start,regs).index(1)
            changes[t] = mask(j for j,b in enumerate(physical.xor(record,trace)) if b)
        # A nonzero change of the unavailable coordinates must correspond
        # to a difference of two sets of at most two reading errors.
        self.assertEqual(len(changes),127)
        for u,v in combinations(changes,2):
            weights = [x.bit_count() for x in (changes[u],changes[v],changes[u]^changes[v])]
            self.assertEqual(bool(access.collision(6,[u,v])),min(weights)<=4)

    def test_exact_obstructions(self):
        for d in range(1,6):
            table,bad = forbidden(d)
            mandatory = [x.bit_length()-1 for x in bad if x.bit_count()==1]
            self.assertEqual(len(mandatory),access.mandatory_count(d))
            pairs = set(access.critical_pairs(d))
            self.assertEqual({mask(p) for p in pairs},{v for v in bad if v.bit_count()==2})
            if d>=3:
                self.assertEqual(len(pairs),(1<<d)+3)
            for x in bad:
                lost = [t for t in range(1,2<<d) if x>>t&1]
                self.assertEqual(difference(table,access.collision(d,lost)),x)
                for t in lost:
                    self.assertIsNone(access.collision(d,set(lost)-{t}))

    def test_count_all_and_extend(self):
        for d in range(1,5):
            n = 1<<d
            table,bad = forbidden(d)
            by_bit = defaultdict(list)
            for v in bad:
                by_bit[v.bit_length()-1].append(v)
            totals = Counter()

            def extend(first,lost):
                totals[len(lost)] += 1
                packet = access.packet(d,lost)
                self.assertEqual(len(packet),3*n//2)
                self.assertTrue(set(packet).isdisjoint(lost))
                observed = mask(packet)
                self.assertEqual(len({v&observed for v in table.values()}),len(table))
                current = mask(lost)
                for t in range(first,2*n):
                    missing = current|(1<<t)
                    if not any((v&missing)==v for v in by_bit[t]):
                        extend(t+1,lost+(t,))
            extend(1,())
            self.assertEqual(access.reliable_sets(d),sum(totals.values()))
            self.assertEqual(access.plans(d),totals[n//2-1])
            for p in (Fraction(1,2),Fraction(4,5),Fraction(1)):
                prob = sum(v*p**(2*n-1-k)*(1-p)**k for k,v in totals.items())
                self.assertEqual(access.reliability(d,p),prob)
                self.assertEqual(access.reliability(d,p,True),prob/p**access.mandatory_count(d))

    def test_sparse_losses(self):
        d = 1000
        n = 1<<d
        self.assertIsNone(access.collision(d,[4,5,7,n+4]))
        self.assertTrue(access.collision(d,[n+2]))
        self.assertTrue(access.collision(d,[n+7,n+7+n//2]))
        self.assertTrue(access.collision(d,[1,n]))
        rng = Random(805)
        for d in (5,6):
            n = 1<<d
            rows = dict(direct.cases(direct.traces(d)))
            pool = [*range(1,n//2),n,n+1,*range(n+4,2*n)]
            for _ in range(120):
                lost = rng.sample(pool,rng.randrange(1,n//2+2))
                clash = access.collision(d,lost)
                if clash:
                    self.assertEqual(difference(rows,clash)&~mask(lost),0)
                else:
                    p = mask(access.packet(d,lost))
                    self.assertEqual(p&mask(lost),0)
                    self.assertEqual(len({v&p for v in rows.values()}),len(rows))

    def test_large_counts(self):
        self.assertEqual(access.plans(6),7474815512911329)
        self.assertEqual(access.reliable_sets(6),21166622759592775872)
        self.assertEqual(len(list(access.critical_pairs(6))),67)
        self.assertEqual(access.mandatory_count(6),34)
        for d in (40,80,200):
            with localcontext() as c:
                c.prec = d+20
                n = Decimal(2)**d
                self.assertAlmostEqual(float(access.reliability(d,1-1/n)),exp(-.5),places=7)
                self.assertAlmostEqual(float(access.reliability(d,1-1/n.sqrt(),True)),exp(-1),places=5)

    def test_invalid(self):
        for t in (0,-1,128,True,3.0):
            with self.assertRaises(ValueError):
                access.collision(6,[t])
        with self.assertRaises(ValueError):
            access.packet(6,[66])
        with self.assertRaises(ValueError):
            access.reliability(3,1.1)

    def test_float_rounding_does_not_hide_rare_failures(self):
        p = .9999999999
        self.assertAlmostEqual(access.reliability(70,p,True),7.460275891098935e-6,places=18)
        self.assertEqual(access.reliability(1025,.99),0.)
        self.assertEqual(access.reliability(1025,1.),1.)
        self.assertAlmostEqual(float(access.reliability(80,Decimal("0.9999999999990905052982270717620849609375"),True)),
                               exp(-1),places=9)


if __name__=="__main__":
    unittest.main()
