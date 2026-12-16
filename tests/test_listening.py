import unittest

from experiments.observers import causal
from experiments.models import emergence
from experiments.observers import listening as lab
from experiments.observers import local_clock


class ListeningTests(unittest.TestCase):
    def test_exact_trace_and_route(self):
        r = lab.experiment(27,7,1024)
        self.assertEqual(r["passive"]["steps"][:12],[4,7,10,12,21,24,27,28,29,31,32,37])
        self.assertEqual([v+1 for v in r["paths"][2]],[6,8,9,19,20,22,23,18,16,12,10,5,6])
        old = local_clock.experiment(27,5,7)
        self.assertTrue(r["passive"]["trace"].startswith("".join("ABC"[i] for i in old["trace"])))
        self.assertEqual(r["covered"],16)
        self.assertEqual(r["matches"],list(causal.SIZES))

    def test_passive_blind_spot(self):
        for size in causal.SIZES:
            p = lab.network(size)
            self.assertEqual(lab.circuits(p),lab.circuits(lab.network(27)))
            for seed in (0,7,21):
                self.assertEqual(lab.listen(p,seed),lab.listen(lab.network(27),seed))
            self.assertEqual(lab.listen(p,7,70,"queue")["word"],"BABBABC"*10)

    def test_races(self):
        p = lab.network(27)
        self.assertEqual(lab.races(p,7,4096).count("1"),2012)
        self.assertEqual(lab.races(p,7,128,"queue"),"0"*128)
        self.assertEqual(lab.races(p,7,32),lab.races(lab.network(729),7,32))

    def test_active(self):
        self.assertIsNone(lab.estimate("BBB"))
        self.assertEqual(lab.estimate("BBXBBX"),6)
        for size in causal.SIZES:
            p = lab.network(size)
            word,d = lab.echo(p)
            self.assertEqual(d,emergence.distances(p,5))
            self.assertEqual(lab.shells(word),[d.count(i) for i in range(max(d)+1)])
            self.assertEqual(len(word.split("+")),size)
            tape = lab.walk(p,7,16384)
            self.assertEqual(tape.count("B"),16384)
            self.assertTrue(tape.startswith(lab.walk(p,7,1024)))

    def test_indistinguishable_fork(self):
        a,b = lab.twins(False),lab.twins(True)
        self.assertNotEqual(sum(map(len,a)),sum(map(len,b)))
        self.assertEqual(lab.echo(a),lab.echo(b))
        self.assertEqual(lab.circuits(a),lab.circuits(b))
        def block(i):
            return min(i,28)
        for u in range(len(a)):
            for v in range(len(b)):
                if block(u)==block(v):
                    self.assertEqual(list(map(block,a[u]+[u]*(3-len(a[u])))),
                                     list(map(block,b[v]+[v]*(3-len(b[v])))))
        self.assertEqual(lab.walk(a,7,16384),lab.walk(b,7,16384))

    def test_limits(self):
        for args in (dict(size=5),dict(seed=-1),dict(beats=1),dict(order="none")):
            with self.assertRaises(ValueError):
                lab.experiment(**args)


if __name__=="__main__":
    unittest.main()
