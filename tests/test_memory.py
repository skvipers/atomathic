import json
import unittest
from unittest.mock import patch

from experiments.paths import TRIALS
from experiments.observers import memory


class ObserverTests(unittest.TestCase):
    def test_future_and_split_cannot_change_predictions(self):
        prefix = bytes([0,1,1,1,1,1,0,1]*103)
        a = memory.evaluate(prefix+bytes(100), 257, True)
        b = memory.evaluate(prefix+bytes([1])*100, 598, True)
        self.assertEqual(a["predictions"][:len(prefix)+1], b["predictions"][:len(prefix)+1])
        self.assertEqual(a["trace"][:-1], b["trace"][:-1])
        self.assertEqual(a["trace"][0]["depth"], 0)
        self.assertEqual(a["trace"][1]["depth"], 5)
        self.assertEqual(a["predictions"][256:len(prefix)], a["bits"][256:len(prefix)])

    def test_reference_counts_and_decisions(self):
        # Independent implementation with explicit string keys and two counts.
        bits = ("10111110"*41 + "001011"*93 + "11101000"*101)
        cut = 397
        result = memory.evaluate(bytes(map(int, bits)), cut, True)
        scores = [0]*13
        seen = {}
        active = slow = slow_hits = changes = 0
        predictions = []
        for i,b in enumerate(bits):
            if i == cut:
                before = scores.copy()
            if i % 256 == 0:
                active = scores.index(max(scores))
                if scores[active]-scores[slow] >= 16:
                    slow = active
                    changes += i >= cut
                row = result["trace"][i//256]
                self.assertEqual((row["wins"], row["depth"], row["cautious"]), (scores, active, slow))
            base = int(bits[:i].count("1")*2 > i)
            for d in range(13):
                guess = base
                if d <= i:
                    counts = seen.setdefault(bits[i-d:i], [0,0])
                    if counts[1] != counts[0]:
                        guess = int(counts[1] > counts[0])
                    counts[int(b)] += 1
                scores[d] += guess == int(b)
                if d == active:
                    predictions.append(str(guess))
                if d == slow and i >= cut:
                    slow_hits += guess == int(b)
        s = result["summary"]
        self.assertEqual(result["predictions"], "".join(predictions))
        self.assertEqual(s["wins"], [x-y for x,y in zip(scores,before)])
        self.assertEqual(s["correct"], sum(x==y for x,y in zip(predictions[cut:],bits[cut:])))
        self.assertEqual((s["cautiousHits"],s["cautiousSwitches"]), (slow_hits,changes))
        self.assertEqual(sum(s["used"]), len(bits)-cut)

    def test_control_certificate(self):
        with patch("random.Random", side_effect=AssertionError):
            data = memory.experiment(scatter=False, check=4096)
        proof = data["certificate"]
        self.assertEqual((proof["depth"], proof["conflict"]), (5, "1111"))
        self.assertEqual((proof["rule"]["01111"], proof["rule"]["11111"]), (1,0))
        self.assertEqual(data["summary"]["correct"], data["test"])
        self.assertEqual(memory.exact_depth("111")["depth"], 0)
        self.assertEqual(memory.exact_depth("10")["depth"], 1)

    def test_empty_and_invalid_inputs(self):
        for bad in (dict(size=True),dict(node=28),dict(start="x"),dict(check=0),
                    dict(reverse=1),dict(scatter=0),dict(extension=True,check=4096)):
            with self.assertRaises(ValueError):
                memory.experiment(**bad)
        result = memory.experiment(node=27, start="abc", scatter=False, check=4096)
        self.assertEqual(result["bits"], "")
        self.assertIsNone(result["certificate"])
        self.assertIsNone(result["summary"])
        for cut in (0, 3):
            self.assertIsNone(memory.evaluate(bytes(3),cut)["summary"])

    def test_main_experiment_matches_archive(self):
        data = json.loads((TRIALS / 'memory_trials.json').read_text())
        output = memory.experiment()
        expected = data["main"]["results"][1]
        self.assertEqual(output["summary"], expected["summary"])
        self.assertEqual(output["train"], 45382+45491)
        self.assertEqual(output["test"], data["extension"]["results"][1]["train"]-output["train"])
        row = output["trace"][111616//256]
        self.assertEqual((row["depth"], row["wins"][4], row["wins"][6]), (6,58832,58833))
