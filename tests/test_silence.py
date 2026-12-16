import json
from random import Random
import shutil
import subprocess
import unittest

from experiments.paths import ROOT
from experiments.signals.probe_catalog import check, records
from experiments.signals import read_family
from experiments.signals import silence


class SilenceTest(unittest.TestCase):
    def test_graph(self):
        totals = check(records())
        self.assertEqual(totals['full']-totals['online'], 2157103)
        self.assertEqual(totals['online']-totals['cardinality'], 147257)

    def test_experiment(self):
        for key in silence.COMMANDS:
            for n in (1, 2, 4, 33, 10**6):
                d = silence.experiment(n, key)
                f = read_family.derive(d['word'])
                self.assertEqual(d['response'], f.result(n).response)
                self.assertEqual(d['known'], f.known_after(n))
                self.assertEqual(d['verdicts']['online'], f.verdict())
        self.assertIsNone(silence.experiment()['known'])
        self.assertEqual(silence.experiment(2, 'inside')['known'], 48)
        self.assertEqual(silence.experiment(2, 'single')['known'], 33)
        self.assertEqual(silence.experiment(2, 'custom', '')['response'], ())
        for args in ((True,), (0,), (1000001,), (1,[]), (1,'other'), (1,'silent','1'),
                     (1,'custom','1'*161), (1,'custom',[]), (1,'custom','?')):
            with self.assertRaises(ValueError):
                silence.experiment(*args)

    @unittest.skipUnless(shutil.which('node'), 'Node.js is optional')
    def test_browser_candidates(self):
        rng = Random(454)
        cases = []
        for word in (*silence.COMMANDS.values(), '', '00000000',
                     *(''.join(rng.choices('01', k=rng.randrange(160))) for _ in range(32))):
            for m in (1, 2, 4, 17, 1000000):
                data = silence.experiment(m, 'custom', word)
                f = silence.build(word)
                checks = []
                for t in (0, 5, 57, 98, 330, 1000000, (data['known'] or 1)-1, data['known'] or 0):
                    heard = [v for v in data['response'] if v<t]
                    finite, tails = f.candidates(t, heard)
                    checks.append([t,dict(heard=heard,finite=finite,tails=[a for a,_ in tails])])
                cases.append([data,checks])
        script = """
        const {silenceFamily} = require('./web/silence.js');
        const assert = require('node:assert/strict');
        for (const [data, checks] of JSON.parse(require('node:fs').readFileSync(0,'utf8'))) {
            const f = silenceFamily(data);
            assert.deepEqual(f.trace(data.m), data.response);
            for (const [t,expected] of checks) {
                const opts = f.candidates(t);
                assert.deepEqual(opts,expected);
                const n = f.rival(opts);
                if (n===null) assert.deepEqual([opts.finite,opts.tails],[[data.m],[]]);
                else assert(n!==data.m && f.difference(n)>=t);
            }
        }
        """
        subprocess.run(['node', '-e', script], input=json.dumps(cases), text=True, check=True,
                       cwd=ROOT)

    def test_exact_onset(self):
        for word in (*silence.COMMANDS.values(), '', '1001', '01110'):
            f = silence.build(word)
            for t in (0, 1, 30, 53, 58, 59, 60, 65, 103, 10**6):
                n = f.indistinguishable_from(t)
                def view(m):
                    return [i for i in f.result(m).response if i < t]
                self.assertTrue(all(view(i)==view(n) for i in range(n, n+7)))
                if n>1:
                    self.assertNotEqual(view(n-1), view(n))
        f = silence.build(read_family.SILENT)
        self.assertEqual(f.indistinguishable_from(10**6), 499975)
        self.assertEqual(f.candidates(10**6, ()), ([2], [(499975,3),(499976,3),(499977,3)]))


if __name__ == '__main__':
    unittest.main()
