import json
from itertools import product
from math import comb
import unittest

from experiments.paths import TRIALS
from experiments.observers import clock_race as race
from experiments.observers import local_clock
from experiments.observers import motion


class RaceTests(unittest.TestCase):
    def test_existing_example_unchanged(self):
        for weight,mode in ((1,"random"),(2,"fast")):
            r = race.history(weight=weight,laps=32)
            old = local_clock.experiment(27,5,7,mode,32)
            self.assertEqual(r["chosen"],8)
            self.assertEqual(r["events"][7],(0,53,4,3,1))
            self.assertEqual(r["events"][7][1],old["learned"])
            self.assertEqual([x for x,y in r["samples"]],old["readings"])
        r = race.history()
        self.assertEqual(r["events"][8][2:],(4,4,1))
        self.assertEqual(r["events"][10][2:],(4,5,2))
        self.assertEqual(race.history(7,1,16)["counts"],[8,16,4])

    def test_longer_wait_can_lose(self):
        self.assertEqual(race.history(33262,1,4)["winner"],1)
        self.assertEqual(race.history(33262,1,16)["counts"],[16,15,5])
        self.assertEqual(race.history(33262,1,16)["winner"],0)

    def test_fast_sampler_and_feedback(self):
        for weight,seed in product((1,2,3),(1,7,17)):
            r = race.history(seed,weight,laps=64)
            self.assertEqual(r["samples"],race.long_run(64,weight,seed))
            self.assertEqual(r["events"][:r["chosen"]],race.history(seed)["events"][:r["chosen"]])

    def test_risk_mass_by_independent_inclusion_exclusion(self):
        result = race.stopping_risk()
        n = result["cutoff"]
        # At this horizon a threshold must have been reached. Failure to
        # stop means at least one of the three letters occurs too rarely.
        lengths = [6,3,12]
        missing = sum(comb(n,k)*2**(n-k) for size in lengths for k in range(size))
        for i,j in ((0,1),(0,2),(1,2)):
            missing -= sum(comb(n,k)*comb(n-k,l)
                           for k in range(lengths[i]) for l in range(lengths[j]))
        self.assertEqual(result["unresolved"],missing)
        for row in result["risks"]:
            self.assertEqual(sum(row["counts"])+missing,3**n)
        self.assertAlmostEqual(result["risks"][3]["probability"],.02212128013438635)
        self.assertAlmostEqual(result["risks"][15]["probability"],.00002551755550877617)
        self.assertLess(missing/(3**n),5e-43)

    def test_inference_without_circuit_metadata(self):
        self.assertEqual(race.infer([(4,4)]*32,8)["estimate"],[None]*3)
        data = json.loads((TRIALS / "race_trials.json").read_text())
        for result in data["seed7"]:
            stats = next(row for row in result["noise"] if row["block"]==8)
            self.assertEqual(list(map(round,stats["estimate"])),[6,3,12])
        self.assertEqual(data["risks"][3]["observed"],[94,4002,0])

    def test_limits(self):
        for args in (dict(seed=-1),dict(threshold=False),dict(weight=0),dict(laps=2000)):
            with self.assertRaises(ValueError):
                race.history(**args)


class MotionTests(unittest.TestCase):
    def test_locality_and_reunion(self):
        for channel,reverse in product(range(3),(True,False)):
            data = motion.experiment(channel=channel,reverse=reverse,laps=8,p=25)
            edges = set(data["edges"])
            for i,loop in enumerate(data["loops"]):
                self.assertEqual(loop[0],i)
                self.assertEqual(loop[-1],i)
                self.assertEqual(len(set(loop)),3)
            for mode,r in data["runs"].items():
                prev = (5,5,5)
                for event,v,h,a,ref,beats,k in r["trace"]:
                    for old,new in zip(prev,(v,h,a)):
                        if new!=old:
                            self.assertIn(tuple(sorted((old,new))),edges)
                    if event=="move":
                        self.assertEqual(prev[0],prev[2])
                        self.assertEqual(a,v)
                    prev = v,h,a
                self.assertEqual(prev[0],5)
                self.assertEqual((ref,beats),r["meetings"][0])
                self.assertEqual(r["meetings"][-1],(r["home"],r["beats"]))
                self.assertEqual(r["moves"],0 if mode=="dummy" else 8*(len(data["route"])-1))

    def test_controls(self):
        for p in motion.PROBS:
            runs = motion.experiment(p=p,laps=8)["runs"]
            self.assertEqual(runs["shared"]["meetings"],runs["dummy"]["meetings"])
            self.assertEqual(runs["shared"]["beats"],runs["separate"]["beats"])
            rev = motion.experiment(p=p,laps=8,reverse=True)["runs"]
            self.assertEqual(rev["shared"]["meetings"],runs["shared"]["meetings"])

    def test_long_runs(self):
        result = motion.study(8,32)
        for row in result["rows"]:
            self.assertAlmostEqual(row["pooled"]["shared"],row["limit"],delta=.035)
            self.assertAlmostEqual(row["pooled"]["separate"],1,delta=.08)

    def test_limits(self):
        for args in (dict(channel=True),dict(p=0),dict(laps=0),dict(reverse="yes"),dict(p=100)):
            with self.assertRaises(ValueError):
                motion.experiment(**args)


if __name__=="__main__":
    unittest.main()
