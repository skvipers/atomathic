import json
import unittest
from unittest.mock import patch

from experiments.paths import TRIALS
from experiments.observers import causal
from experiments.observers import chaos
from experiments.observers import law_change as lc
from experiments.observers import memory


class LawChangeTests(unittest.TestCase):
    def test_change_does_not_restart_the_world(self):
        ports = causal.run(27, 0, "queue")["portOrder"]
        initial = chaos.initial(ports, "2")
        for before in (False, True):
            logs, period, path, cycle, cuts = chaos.simulate(
                ports, initial, 53, before, trace=53*len(initial), checkpoint=31, after=not before)
            first, _, moves, _, _ = chaos.simulate(
                ports, initial, 31, before, trace=31*len(initial))
            continuation = [(v,w) for _,v,w,_ in moves[-len(initial):]]
            second = chaos.simulate(ports, continuation, 22, not before)[0]
            self.assertEqual(path[:len(moves)], moves)
            self.assertEqual(cuts, list(map(len,first)))
            self.assertEqual(logs, [a+b for a,b in zip(first,second)])
            self.assertIsNone(period)
            self.assertIsNone(cycle)

    def test_window_counts_and_sufficient_history(self):
        bits = bytes(int(i.bit_count()%2) for i in range(3300))
        agent = lc.WindowObserver()
        scores = []
        for i,b in enumerate(bits):
            g = agent.predict()
            scores.append([guess == b for guess in g])
            agent.observe(b,g)
            if i in (0, 1024, 1029, 2047, 3299):
                self.assertEqual(agent.wins, list(map(sum,zip(*scores[-lc.WINDOW:]))))
                for d,table in enumerate(agent.votes):
                    direct = [0]*len(table)
                    for j in range(max(d,i+1-lc.WINDOW),i+1):
                        key = 0
                        for bit in bits[j-d:j]:
                            key = key*2+bit
                        direct[key] += 2*bits[j]-1
                    self.assertEqual(table,direct)
        a = lc.predict(bytes(977)+bits, True)
        b = lc.predict(bytes([1])*977+bits, True)
        bound = 2*lc.WINDOW+memory.DEPTH+memory.BLOCK-1
        self.assertEqual(a[977+bound:], b[977+bound:])

    def test_no_access_to_future_or_cut(self):
        prefix = bytes([0,1,1,1,1,1,0,1]*257)
        a = lc.compare(prefix+bytes(512),prefix,1234,True)
        b = lc.compare(prefix+bytes([1])*512,prefix,1999,True)
        for key in lc.MODES:
            self.assertEqual(a[key]["predictions"][:len(prefix)+1],
                             b[key]["predictions"][:len(prefix)+1])
            self.assertEqual(a[key]["controlAlerts"], b[key]["controlAlerts"])
        self.assertIsNone(lc.compare(prefix,prefix,len(prefix))["full"]["delay"])

    def test_threshold_detection_and_rearming(self):
        for count in (102,103):
            errors = bytes(384)+bytes([1])*count+bytes(640-count)
            self.assertEqual(bool(lc.detect(errors)), count==103)
        errors = bytes(1024)+bytes([1])*1024+bytes(1024)
        self.assertEqual([a["event"] for a in lc.detect(errors)], [1056,2080])

    def test_recovery_excludes_reference_tail(self):
        self.assertIsNone(lc.recovery(bytes(2815),2048))
        self.assertEqual(lc.recovery(bytes(2816),2048),768)
        self.assertEqual(lc.recovery(bytes([1])*13+bytes(3059),2048),1024)
        self.assertIsNone(lc.recovery(bytes(1024),None))

    def test_example_miss_and_reproduction(self):
        archive = json.loads((TRIALS / 'change_trials.json').read_text())
        with patch("random.Random",side_effect=AssertionError):
            data = lc.experiment(before=True,node=1)
        self.assertEqual(data["full"]["peak512"],102)
        self.assertIsNone(data["full"]["delay"])
        self.assertEqual(data["full"]["lastError"],914)
        self.assertEqual(data["window"]["delay"],180)
        for k in lc.MODES:
            for field,value in archive["results"][12][k].items():
                self.assertEqual(data[k][field],value)
        self.assertEqual(len(archive["results"]),24)

    def test_validation(self):
        for args in (dict(size=7),dict(node=28),dict(node=True),dict(before=1),
                     dict(rounds=1),dict(reverse=1)):
            with self.assertRaises(ValueError):
                lc.experiment(**args)
