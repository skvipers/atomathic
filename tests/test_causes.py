import json
import unittest
from unittest.mock import patch

from experiments.paths import DATA_DIR, TRIALS
from experiments.observers import causal
from experiments.observers import cause_cycles
from experiments.observers import causes
from experiments.observers import chaos


class CauseTests(unittest.TestCase):
    def setUp(self):
        self.ports = causal.run(27,0,"queue")["portOrder"]

    def test_interventions_are_distinct_permutations(self):
        edges = [(u,v) for v,row in enumerate(self.ports) for u in row]
        moved, changed = set(), set()
        for edge in edges:
            initial = [edge, (2,0), (0,1)]
            worlds = causes.interventions(self.ports, initial, True)
            self.assertEqual(worlds["law"], (initial,False))
            self.assertEqual(worlds["queue"], (initial[::-1],True))
            for key in ("move","input"):
                self.assertEqual(worlds[key][0][1:],initial[1:])
                self.assertTrue(worlds[key][1])
            moved.add(worlds["move"][0][0])
            changed.add(worlds["input"][0][0])
        self.assertEqual(moved,set(edges))
        self.assertEqual(changed,set(edges))

    def test_permanent_match_including_times(self):
        with patch("random.Random",side_effect=AssertionError):
            data = causes.experiment()
        proof = data["proof"]
        self.assertEqual(proof["periods"],[42,21])
        self.assertEqual(proof["local"][0],proof["local"][1])
        self.assertEqual([i for i,item in enumerate(proof["local"][0],1) if item],
                         [2,60,62,63,65,123,125,126])
        for name in ("law","move"):
            self.assertEqual(data["samples"][name]["bits"],"01"*128)
        self.assertEqual(data["samples"]["control"]["bits"][:4],"0001")
        self.assertIsNone(data["first"])
        neighbor = causes.experiment(node=2)
        self.assertEqual(neighbor["first"],3)
        self.assertEqual(neighbor["proof"]["firstTrafficDifference"],3)
        self.assertEqual(neighbor["samples"]["law"]["bits"][2],"1")
        self.assertEqual(neighbor["samples"]["move"]["bits"][2],"0")

    def test_queue_requires_discarding_time(self):
        data = causes.experiment(case="queue")
        self.assertEqual(data["proof"]["periods"],[21,21])
        self.assertEqual(data["proof"]["firstTrafficDifference"],1)
        self.assertEqual(data["samples"]["law"]["bits"][:12],"100"*4)
        self.assertIsNone(data["first"])

    def test_primitive_period_and_phase(self):
        words = cause_cycles.Words()
        rotations = words.phases(bytes([0,0,1]*3))
        self.assertEqual(words.phases(bytes([0,1,0])),rotations[1:]+rotations[:1])
        self.assertEqual([words.decode(k) for k in rotations],["001","010","100"])
        self.assertEqual(words.phases(b""),[0])
        self.assertNotEqual(words.phases(bytes([0])),[0])
        self.assertNotEqual(rotations,words.phases(bytes([0,1,1])))
        self.assertIsNone(causes.difference("00","001"))
        self.assertEqual(causes.compare({"a":"01","b":"0"}),[[],None,None,None,None])

    def test_full_census_and_distinct_causes(self):
        rows = json.loads((DATA_DIR / 'cause_cycles.json').read_text())
        for archive in rows:
            self.assertEqual(cause_cycles.census(archive["node"]),archive)
            self.assertEqual(archive["states"],78**3)
            lengths = (2,3,9) if archive["node"]==1 else (5,7,9)
            self.assertEqual(set(archive["commonWords"]),
                             {"0"*i+"1"+"0"*(p-i-1) for p in lengths for i in range(p)})
            for result in archive["results"]:
                self.assertEqual(result["triple"],0)
                for pair in result["pairs"]:
                    self.assertTrue(0 <= pair["distinct"] <= pair["mixed"]
                                    <= pair["active"] <= pair["same"] <= 78**3)

    def test_trial_continuation_and_archive(self):
        state = causes.boundary(self.ports,True,False)
        continued = chaos.simulate(self.ports,state,causes.FOLLOW,True)[0]
        all_logs,_,_,_,cuts = chaos.simulate(self.ports,chaos.initial(self.ports,"2"),
                                               causes.WARMUP+causes.FOLLOW,True,checkpoint=causes.WARMUP)
        self.assertEqual(continued,[a[k:] for a,k in zip(all_logs,cuts)])
        data = json.loads((TRIALS / 'cause_trials.json').read_text())
        self.assertEqual(len(data["results"]),24)
        row = data["results"][7]
        trial = causes.experiment(case="trial",node=6)
        self.assertEqual(row["words"],{k:x["bits"] for k,x in trial["samples"].items()})
        self.assertEqual(row["unique"],trial["unique"])
        self.assertIsNone(trial["proof"])

    def test_bad_settings(self):
        for args in (dict(node=28),dict(node=True),dict(case="all"),dict(size=0),
                     dict(other="law"),dict(reverse=1),dict(before=1)):
            with self.assertRaises(ValueError):
                causes.experiment(**args)
