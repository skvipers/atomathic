import json
import shutil
import subprocess
import unittest
from collections import Counter
from fractions import Fraction

from experiments.paths import ROOT
from experiments.workspace.agents import HOLDOUT, STRESS, TRAIN
from experiments.workspace.protocol import (CODES, DELAYS, RETURNS, Channel, adapt,
                                            alphabet, dominates, outcomes, sampled)
from experiments.workspace.schedule import schedule


class ProtocolTests(unittest.TestCase):
    def test_committed_schedules(self):
        for d in (10, 12, 19, 23, 39, 51, 70, 99):
            for a, b in CODES:
                plan = tuple((author, 2 - author if mask & (1 << j) else 1)
                             for author, mask in ((0, a), (2, b)) for j in range(3))
                self.assertEqual(outcomes(d, a, b), tuple(
                    schedule(plan, 8, 6, 8, returned=r, late=1, delay=d)[0]
                    for r in RETURNS))
        self.assertEqual(outcomes(99, 7, 7), (50, 76, 76, 76, 76, 76, 76))
        self.assertEqual(outcomes(23, 0, 2)[1], 64)
        self.assertEqual(outcomes(23, 1, 0)[1], 56)
        self.assertEqual(sum(outcomes(23, 0, 2)), sum(outcomes(23, 1, 0)))

    def test_price_and_priority(self):
        for order, silent, director, limit in (
                ("A", 6125, 6069, Fraction(9, 7)),
                ("V", 6081, 6069, Fraction(6, 7)),
                ("coin", 6103, 6103, 0)):
            ch = Channel(priority=order)
            self.assertEqual(ch.silent()[0], silent)
            self.assertEqual(ch.director(), director)
            self.assertEqual(min(ch.totals().values()), director)
            self.assertEqual(ch.threshold(), limit)
            self.assertTrue(all(dominates(d, order) for d in DELAYS))
            for delta in (-1, 0, 1):
                price = limit + Fraction(delta, 1000)
                if price >= 0:
                    best = min(Channel(priority=order, price=price).totals().values())
                    self.assertEqual(best < silent, delta < 0)
                    self.assertLessEqual(best, silent)
        fair = Channel(priority="coin", risk=Fraction(1, 2))
        self.assertEqual(fair.silent()[0] - fair.director(), 28)

    def test_semantics_and_alphabet(self):
        for seconds, quiet, sent in ((0, 0, range(12, 19)), (60, 0, range(12, 19)),
                                     (61, 4, range(21, 25)), (77, 4, range(22, 25)),
                                     (78, 0, ())):
            ch = Channel(price=Fraction(seconds, 60))
            scores = ch.totals()
            code = min(CODES, key=scores.get)
            self.assertEqual(code[0], quiet)
            self.assertEqual([d for d, s in zip(DELAYS, ch.respond(code)) if s.signal],
                             list(sent))
        for end, n in ((11, 1), (12, 2), (38, 2), (39, 3), (50, 3), (51, 4), (70, 4)):
            self.assertEqual(len(alphabet(end)), n)
        for d, allowed in ((10, {0}), (12, {4}), (39, {3, 5, 6}), (51, {7})):
            row = Channel([d]).best[0]
            self.assertEqual({i for i, (v, _) in enumerate(row) if v == min(row)[0]}, allowed)

    def test_private_training_and_transfer(self):
        ch = Channel()
        scores = ch.totals()
        self.assertEqual(Counter(scores[ch.alternate(code)[0]] for code in CODES),
                         {6069: 2, 6081: 32, 6125: 13, 6132: 17})
        self.assertEqual(sum(scores[adapt(scores, c, True)[0]] == 6069 for c in CODES), 30)
        for env in (ch, Channel(TRAIN)):
            scores = env.totals()
            for start in CODES:
                code, steps = adapt(scores, start)
                self.assertLessEqual(steps, 2)
                self.assertEqual(scores[code], env.director())
        train = Channel(TRAIN)
        for target, total, optimum in ((Channel(HOLDOUT), 2838, 2835), (Channel(STRESS), 2677, 2677)):
            self.assertEqual(train.transfer((0, 4), target), total)
            self.assertEqual(target.director(), optimum)

    def test_matched_histories(self):
        target = Channel()
        balanced = Channel(histories={d: (2,) * 7 for d in DELAYS})
        self.assertEqual(balanced.tables, target.tables)
        self.assertEqual(sampled(0, 7, target), (6146, 6172))
        self.assertEqual(sampled(0, 112, target), (6079, 6127))

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_web(self):
        src = (ROOT / "web/app.js").read_text(encoding="utf-8")
        script = src[src.index("function workspaceQueue("):src.index("function showProtocol(")]
        script += """
        const input = JSON.parse(require("fs").readFileSync(0,"utf8"));
        console.log(JSON.stringify(input.map(args=>workspaceProtocol(...args))));
        """
        args = [(d, s, p, w) for d, s in ((10, 0), (24, 0), (24, 61), (24, 78),
                                           (39, 0), (51, 60), (60, 78))
                for p in ("A", "V", "coin") for w in (1, 6)]
        results = json.loads(subprocess.check_output(
            ["node", "-e", script], input=json.dumps(args), text=True))
        for (limit, seconds, priority, weight), result in zip(args, results, strict=True):
            ch = Channel(range(10, limit + 1), priority, Fraction(seconds, 60),
                         Fraction(6, 6 + weight))
            scores = ch.totals()
            code = min(CODES, key=scores.get)
            for field, score in (("silent", ch.silent()[0]), ("best", scores[code]),
                                 ("director", ch.director())):
                self.assertAlmostEqual(result[field], float(score * 60 / (7 * len(ch.delays))))
            self.assertEqual(result["choices"], [
                dict(bit=bool(x.signal), a=x.action, b=code[x.signal]) for x in ch.respond(code)])
            if priority == "A" and weight == 1:
                self.assertEqual(result["symbols"], len(alphabet(limit)))
