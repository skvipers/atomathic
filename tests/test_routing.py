import json
from pathlib import Path
import shutil
import subprocess
import unittest

from experiments.paths import ROOT
from experiments.workspace.coordination import benchmark
from experiments.workspace.routing import (EVENTS, SEPARATE, compare, evaluate,
                                           plans, run, sweep)
from experiments.workspace.schedule import schedule


class RoutingTests(unittest.TestCase):
    def test_fifo_baseline_and_independence(self):
        for plan in list(plans())[::401]:
            for r, p in EVENTS:
                self.assertEqual(run(plan, "fixed", 0, r, p),
                                 (schedule(plan, 8, 6, 8, returned=r, late=p)[0], 0))
                for rule in ("signal", "wait", "finish"):
                    events = []
                    t, n = run(plan, rule, 3, r, p, trace=events)
                    self.assertEqual(n * 3, sum(e.context for e in events))
                    self.assertEqual(t, max(e.end for e in events))
                    for e in events:
                        self.assertEqual(e.person == plan[e.job][0], e.stage % 2 == 0)
                    for i in range(3):
                        line = [e for e in events if e.person == i]
                        self.assertTrue(all(x.end <= y.start for x, y in zip(line, line[1:])))

    def test_local_cost(self):
        costs = [evaluate(SEPARATE, "signal", c).worst for c in range(17)]
        self.assertEqual(costs, [66, 66, 66, *range(67, 81)])
        self.assertEqual(compare("signal", 0), (4, 3))
        self.assertEqual(compare("finish", 0), (5, 6))
        self.assertEqual(evaluate(SEPARATE, "wait", 0).worst, 72)
        self.assertEqual(evaluate(SEPARATE, "finish", 0).worst, 66)
        self.assertEqual(evaluate(SEPARATE, "fixed", 0).worst, 70)
        self.assertEqual([k for k in range(1, 33)
                          if evaluate(SEPARATE, "signal", 0, threshold=k).worst == 66],
                         [17, 18])

    def test_one_minute(self):
        for delay, expected, job in [(15, 71, 5), (16, 66, 4)]:
            trace = []
            self.assertEqual(run(SEPARATE, "signal", 0, 2, 1, delay=delay, trace=trace),
                             (expected, 1))
            self.assertEqual([e.job for e in trace if e.owner != e.person], [job])

    def test_global_benchmark(self):
        frontier, limits = benchmark()
        self.assertEqual(set(frontier), {(36, 372), (38, 306)})
        self.assertEqual(len(limits), 3 ** 5)
        self.assertEqual(min(t[0] for t in limits.values()), 56)
        self.assertEqual(min(map(max, limits.values())), 66)
        self.assertEqual(limits[0, 0, 0, 1, 1, 1], (62, 64, 64, 66))
        self.assertEqual(min(score.worst for score, _ in sweep("wait", 0)), 66)

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_web(self):
        source = (ROOT / "web/app.js").read_text(encoding="utf-8")
        code = source[source.index("function workspaceQueue("):source.index("function showQueue(")]
        script = code + """
        const input = JSON.parse(require("fs").readFileSync(0,"utf8"));
        console.log(JSON.stringify(input.map(args=>workspaceQueue(...args))));
        """
        args = [(rule, d, c, k, -1 if r is None else r, -1 if p is None else p)
                for rule in ("fixed", "wait", "finish", "signal", "paired")
                for d, c, k in [(16, c, 18) for c in range(17)] + [(15, 0, 18), (30, 7, 9),
                                                                  (0, 0, 1), (24, 2, 1), (24, 3, 1)]
                for r, p in EVENTS]
        values = subprocess.check_output(["node", "-e", script], input=json.dumps(args), text=True)
        for (rule, d, c, k, r, p), end in zip(args, json.loads(values), strict=True):
            self.assertEqual(run(SEPARATE, rule, c, None if r == -1 else r,
                                 None if p == -1 else p, delay=d, threshold=k)[0], end)
        examples = [("manual", 23, 0, 18, 0, 1, jobs) for jobs in ([4], [], [0, 4], [0])]
        values = subprocess.check_output(["node", "-e", script], input=json.dumps(examples), text=True)
        self.assertEqual(json.loads(values), [64, 65, 64, 56])
