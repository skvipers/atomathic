import itertools
import json
from math import lcm
import shutil
import tempfile
import unittest

from experiments.logic import cascade as c
from experiments.observers import chaos
from experiments.logic import formulas
from experiments.observers import orbit_scan
from experiments.observers import packet_clock as packet
from experiments.observers import relay


class ChainTests(unittest.TestCase):
    def test_isolated_cycles_and_copy(self):
        phases = c.phases()
        self.assertEqual(len(phases), 9912)
        for group in c.groups(c.start([0])):
            self.assertEqual(relay.isolated(c.PORTS, group)['ticks'], [])
        for group in c.groups(c.SYNC)[1:]:
            self.assertEqual(relay.isolated(c.PORTS, group)['ticks'], [])
        ref = c.native(c.PORTS, c.SYNC[:3], 32)
        self.assertEqual(phases[ref], 1494)
        self.assertEqual(c.native(c.PORTS, c.SYNC, 32), ref*3)
        self.assertNotEqual(c.native(c.PORTS, ref*3), c.native(c.PORTS, ref)*3)
        for n in (1, 2, 3, 10, 100):
            blank = ((1, 2),)*3
            source = blank[:2]+((6, 2),)
            target = ((2, 0),)*3
            self.assertNotIn(blank, phases)
            self.assertEqual(c.native(c.PORTS, blank*(n-1)+source), target*n)
            self.assertEqual(c.native(c.PORTS, blank*n), target*(n-1)+c.native(c.PORTS, blank))

    def test_chain_and_controls(self):
        x = c.example()
        self.assertEqual(x, json.loads(json.dumps(c.study())))
        for row in x['cases']:
            q = c.start(row['bits'], row['invert'])
            path = chaos.simulate(c.PORTS, list(q), 2, True, trace=2*len(q))[2]
            self.assertEqual([list(m) for m in path], row['events'])
            self.assertEqual(row['tick'], bool(any(row['bits'])) != row['invert'])
            for i, phase in enumerate(row['phases']):
                # The last group to move must be rotated by its own number of moves.
                if i == 0:
                    state = list(q)
                else:
                    _, v, w, _ = path[i-1]
                    state[(i-1) % len(q)] = v, w
                for j, g in enumerate(c.groups(tuple(state))):
                    r = max(0, min(3, i % len(q)-3*j)) % 3
                    self.assertEqual(c.phases().get(g[r:]+g[:r]), phase[j])
        for i, row in enumerate(x['cuts']):
            self.assertEqual([v is not None for v in row['phases'][18]], [True]*(i+1)+[False]*(5-i))
            self.assertFalse(row['tick'])
        self.assertEqual(x['direct']['events'], x['cases'][1]['events'])
        self.assertEqual(c.native(c.PORTS, c.start([])), c.native(c.PORTS, c.start([0]))[3:])
        self.assertEqual(c.native(c.PORTS, c.start([1]))[:3], c.native(c.PORTS, c.source(1)))

    def test_multiple_inputs(self):
        for n in range(1, 8):
            for bits in itertools.product((0, 1), repeat=n):
                for inv in (False, True):
                    q = c.start(bits, inv)
                    first = c.native(c.PORTS, q)
                    last = c.native(c.PORTS, first)
                    self.assertEqual(last[-3:] == ((4, 5),)*3, bool(any(bits)) != inv)
                    for i, bit in enumerate(bits):
                        self.assertEqual(first[3*i:3*i+3], c.native(c.PORTS, c.source(bit)))

    def test_long_lines(self):
        for row in c.example()['lines']:
            self.assertEqual(row['length'], 2**row['depth']-1)
            for bit, result in enumerate(row['results']):
                self.assertEqual(result, dict(passed=bit*row['length'], corner=bool(bit), output=bool(bit)))
        p, path = c.route(2)
        self.assertIn(c.line(p, path, False)[:3], c.phases())


class FormulaTests(unittest.TestCase):
    def test_sums_and_web_tables(self):
        data = json.loads(formulas.DATA.read_text(encoding="utf-8"))
        for width, sample in enumerate(data, 1):
            self.assertEqual(json.loads(json.dumps(formulas.experiment(width))), sample)
            circuit = formulas.Circuit(formulas.adder(width))
            wire = circuit.wiring()
            self.assertEqual(len(set(v for v, *_ in wire['rows'])), len(wire['rows']))
            for case in sample['cases']:
                bits = case['bits']
                counts = [0]*wire['nodes']
                for v, *_ in wire['rows']:
                    counts[v] += 1
                state = []
                for v, index, *choices in wire['rows']:
                    counts[v] -= 1
                    w = choices[2*(bits[index] if index is not None else 0)+int(counts[v]>0)]
                    counts[w] += 1
                    state.append((v, w))
                self.assertEqual(state, circuit.run(bits))
                self.assertEqual(circuit.read(state), case['result'])

    def test_unbalanced_formulas(self):
        trees = [0, (0, 1), ((0, 1), 2), (1, (0, (2, 0))), (((1, 2), 0), (1, 2))]
        net = formulas.Circuit(trees)
        for bits in itertools.product(range(2), repeat=3):
            self.assertEqual(net.read(net.run(bits)), [formulas.evaluate(t, bits) for t in trees])


class OrbitTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gcc'), 'C compiler required for exhaustive scan')
    def test_small_census(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = orbit_scan.compile_counter(folder)
            ports = c.PORTS
            edges = orbit_scan.table(ports)[0]
            periods = orbit_scan.scan(exe, ports, list(itertools.product(edges, repeat=3)))
            result = orbit_scan.census(periods, c.phases())
            data = json.loads(orbit_scan.DATA.read_text(encoding='utf-8'))
            self.assertEqual(json.loads(json.dumps(result)), data['small'])
            self.assertEqual(result['exchanged'], 98)
            check = orbit_scan.check(orbit_scan.compile_counter(folder, 'orbit_check'), 9)
            self.assertEqual(check['labelled'], lcm(6, result['example']))
            self.assertEqual(sum(m['count'] for m in check['ticks']), len(relay.example()[1]['full_ticks']))

    def test_large_prefix(self):
        large = json.loads(orbit_scan.DATA.read_text(encoding='utf-8'))['large']
        self.assertEqual(large['labelled'], lcm(6, large['period']))
        prefix = relay.trains(relay.network(27), relay.A+relay.B[27], 900358)
        self.assertEqual([t for t, tag, v, w in prefix if (tag, v, w) == ('B', 13, 14)],
                         [64, 900358])
        record = next(m for m in large['ticks'] if (m['slot'], m['corner'], m['target']) == (3, 13, 14))
        self.assertEqual([record['first'], record['second']], [64, 900358])
