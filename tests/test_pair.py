import unittest

from experiments.observers import causal
from experiments.observers import common
from experiments.observers import two_clocks as pair
from experiments.models import worlds


class CommonTests(unittest.TestCase):
    def test_exhaustive_independent_ring(self):
        # Use the actual 6-cell engine to evaluate every possible three-pair window.
        layers = [{m:list(map(worlds.layer(m,6,shift),range(64))) for m in worlds.MAPS}
                  for shift in (0,1)]
        found = set()
        for mask in range(1,8):
            view = "0"+format(mask,"03b")
            read = [int(view[(s%2)*2+(s//2)%2]) for s in range(64)]
            expected = {tuple(read[s>>2]^read[s>>n] for s in range(64)):side
                        for n,side in [(0,"left"),(4,"right")]}
            for a,x in layers[0].items():
                for b,y in layers[1].items():
                    result = tuple(read[y[z]>>2] for z in x)
                    if result in expected:
                        found.add((a+"-"+b,view,expected[result]))
        self.assertEqual(found,{(r["code"],r["view"],r["side"]) for r in common.projections()})
        self.assertEqual(len({code for code,_,_ in found}),68)

    def test_coordinates_and_edge_recovery(self):
        for size in causal.SIZES:
            sample = causal.experiment(size)
            proof = common.verify(size,sample["edges"])
            self.assertEqual(proof["cells"],sample["cells"])
            self.assertEqual(proof["diagonal"],size-1)
            self.assertEqual(proof["horizontal"],(size-1)//2)
            self.assertIn((1,proof["height"]),common.differences(proof["height"]))
            with self.assertRaises(ArithmeticError):
                common.verify(size,sample["edges"][:-1])

    def test_all_projected_patterns(self):
        data = common.certificate()
        self.assertEqual(data["worlds"],4096)
        for code in ("033-132","220-300"):
            r = common.experiment(81,code)
            self.assertEqual(len(r["marks"]),40)
            self.assertEqual(len(r["cells"]),81)
        with self.assertRaises(ValueError):
            common.experiment(code="000-000")


class PairTests(unittest.TestCase):
    def test_symmetric(self):
        r = pair.experiment(mode="queue")
        self.assertEqual(r["model"]["rate"],1)
        self.assertEqual(r["adjusted"],0)
        self.assertEqual(r["refreshed"],0)
        self.assertEqual(len(r["path"]),16)

    def test_identical_transcripts_different_times(self):
        twins = pair.twins()
        a,b = twins.values()
        for key in ("messages","converted","tracked","model","path","clocks"):
            self.assertEqual(a[key],b[key])
        self.assertEqual(a["messages"][0],(0,19,25))
        self.assertEqual([x-y for x,y in zip(a["audit"],b["audit"])],[15]*64)
        self.assertEqual(a["refreshed"],7.5)
        self.assertEqual(b["refreshed"],7.5)

    def test_learned_different_periods(self):
        r = pair.experiment(27,0,5,8,threshold=4)
        self.assertEqual([len(c["loop"])-1 for c in r["clocks"]],[3,6])
        self.assertEqual(r["target"],0.5)
        self.assertAlmostEqual(r["model"]["rate"],0.5,delta=.03)

    def test_training_is_local_and_no_future_leak(self):
        for mode in pair.MODES:
            r = pair.experiment(81,3,44,37,mode,8,16,-7)
            rows = r["messages"]
            self.assertEqual(pair.fit(rows[:8]),r["model"])
            self.assertEqual(r["tracked"][:8],[None]*8)
            self.assertEqual(r["converted"][:8],[None]*8)
            for i,(s,b,e) in enumerate(rows):
                self.assertLessEqual(s,r["audit"][i])
                self.assertLessEqual(r["audit"][i],e)
                if i:
                    self.assertEqual(s,rows[i-1][2]+pair.GAP)
                if i>=8:
                    x,y,z = rows[i-1]
                    self.assertAlmostEqual(r["tracked"][i],(x+z)/2+(b-y)/r["model"]["rate"])
            self.assertEqual(pair.experiment(81,3,44,37,mode,32,16,-7)["messages"][:16],rows)
            for c in r["clocks"]:
                self.assertEqual(c["counts"][c["selected"]],max(c["counts"]))
            for a,b in zip(r["path"],r["path"][1:]):
                self.assertIn(tuple(sorted((a,b))),r["edges"])

    def test_invalid(self):
        for args in (dict(a=0,b=0),dict(a=True),dict(offset=2000),dict(rounds=10),
                     dict(b=-1),dict(mode="none"),dict(threshold=False)):
            with self.assertRaises(ValueError):
                pair.experiment(**args)


if __name__=="__main__":
    unittest.main()
