import json
from itertools import product
import shutil
import subprocess
import unittest

from experiments.paths import ROOT
from experiments.workspace.team import LINKS, optimize, profile


class WorkspaceTests(unittest.TestCase):
    def test_role_changes(self):
        for cost, peak, mixed in [(1, 30, {3}), (2, 32, {1, 2, 3}),
                                  (4, 32, {1}), (7, 36, {0, 1}), (8, 36, {0})]:
            optimum, winners = optimize(switch=cost)
            self.assertEqual(optimum, peak)
            self.assertEqual({sum(d > 0 and r > 0 for d, r, _ in profile(batch))
                              for batch in winners}, mixed)
        self.assertTrue(all(max(r for _, r, _ in profile(b)) == 6
                            for b in optimize(switch=8)[1]))
        self.assertTrue(all(max(d for d, _, _ in profile(b)) == 6
                            for b in optimize(draft=4, switch=8)[1]))

    def test_labelled_jobs(self):
        # Independent check with all 6^6 assignments, including their order.
        costs = {}
        for plan in product(LINKS, repeat=6):
            key = tuple(sorted(plan))
            if key in costs:
                continue
            minutes = []
            for person in range(3):
                roles = [job.index(person) for job in plan if person in job]
                peers = {j for job in plan if person in job for j in job if j != person}
                minutes.append(7 * roles.count(0) + 4 * roles.count(1)
                               + 6 * (len(set(roles)) == 2) + 2 * len(peers))
            costs[key] = max(minutes)
        self.assertEqual(len(costs), 462)
        best, winners = optimize(7, 4, 3, 2)
        self.assertEqual(best, min(costs.values()))
        self.assertEqual(set(winners), {b for b in costs if costs[b] == best})

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_web_model(self):
        cases = [(8, 6, i, 0) for i in range(10)] + [(4, 6, 8, 0), (7, 4, 3, 2), (1, 1, 0, 12)]
        script = """
        const fs = require('fs');
        const src = fs.readFileSync('web/app.js','utf8');
        const model = src.slice(src.indexOf('function workspaceAllocations('),
                                src.indexOf('function openWorkspace('));
        const solve = new Function(model + 'return workspaceAllocations')();
        const results = JSON.parse(fs.readFileSync(0,'utf8')).map(args=>{
          const {peak,winners} = solve(...args);
          return [peak,winners.map(w=>w.transfers.flatMap(([a,b,n])=>Array(n).fill([a,b])))];
        });
        console.log(JSON.stringify(results));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True,
                                      input=json.dumps(cases))
        for args, result in zip(cases, json.loads(raw), strict=True):
            peak, winners = optimize(*args)
            self.assertEqual(result[0], peak)
            self.assertEqual([tuple(map(tuple, plan)) for plan in result[1]], winners)
