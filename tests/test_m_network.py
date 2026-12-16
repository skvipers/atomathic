import unittest
from collections import Counter
from itertools import product

from experiments.matter import inverter
from experiments.matter import junction
from experiments.matter import m_network as m
from experiments.observers import relay


class NetworkTests(unittest.TestCase):
    def test_closed_channel(self):
        def check(state, pulses, width):
            emitted = []
            for t in range(106):
                state, out = inverter.sweep(state, int(t in pulses))
                self.assertLessEqual(len(state), width)
                self.assertIn(out, (0, 1))
                if out:
                    emitted.append(t)
            self.assertEqual(inverter.feed(state, (), 6), (state, ()))
            return tuple(emitted)

        for port, hit in product(range(3), (False, True)):
            train = check('202', junction.inputs(port, hit, 0, 'chain'), 26)
            self.assertEqual(train, m.START[junction.graph_turn(port, hit)])
        seen, pending = {m.START}, [m.START]
        for trains in pending:
            for i, phase in enumerate(inverter.CYCLE):
                outputs = tuple(check(phase, t, 13) for t in trains)
                self.assertEqual(outputs, m.receive(i, trains)[1])
                if outputs not in seen:
                    seen.add(outputs)
                    pending.append(outputs)
        self.assertEqual(len(seen), 25)
        self.assertEqual(len({t for triple in seen for t in triple}), 11)
        for i in range(6):
            self.assertEqual(m.receive(i, ((),)*3)[1], ((),)*3)

    def test_reach(self):
        rows = list(m.propagation())
        for name, counts in dict(strict=[1,0,0,0,0], full=[5,24,6,0,0],
                                 surviving=[2,15,4,0,0], forwards=[4,1,0,0,0],
                                 partial=[6,36,84,78,36], emits=[6,14,13,6,0]).items():
            self.assertEqual([r[name] for r in rows], counts)
        for word in product(range(6), repeat=3):
            code = ''.join(m.TYPES[k] for k in word)
            route = list(m.path([216+2*k for k in word]))
            self.assertEqual(tuple(i for i,(_,s,_) in enumerate(route,1) if len(set(s))==3),
                             m.hops(code,0))
            self.assertEqual(route[0][2]==m.REPLIES, word[0]==4)

    def test_tape(self):
        for name, gaps in m.LAYOUTS.items():
            r = m.experiment(name)
            for i, label in enumerate(m.LABELS):
                trials = {}
                for p, hit in product(range(3), (False, True)):
                    row = m.snapshot(gaps, {i:(p,hit)}, r['ring'])
                    k = junction.graph_turn(p,hit)
                    # The sender itself may retain the input used to encode k.
                    receivers = row[:i] + (None,) + row[i+1:]
                    self.assertEqual(trials.setdefault(k,receivers),receivers)
                for j, target in enumerate(m.LABELS):
                    if i==j:
                        continue
                    data = next((x for x in r['observations']
                                 if x['source']==label and x['target']==target), None)
                    expected = data['states'] if data else ('',)*3
                    actual = [trials[k][j] for k in range(3)]
                    for a,b in product(range(3), repeat=2):
                        self.assertEqual(actual[a]==actual[b], expected[a]==expected[b])
                    if name=='ring' and data['memory']:
                        self.assertTrue(all(actual))
                        self.assertTrue(all(expected))

    def test_parallel(self):
        solo = {(i,k):m.snapshot(m.PATTERN,{i:(k,False)})
                for i in (0,3,6) for k in range(3)}
        records = set()
        for ports in product(range(3), repeat=3):
            sources = {3*i:(p,False) for i,p in enumerate(ports)}
            row = m.snapshot(m.PATTERN, sources)
            self.assertEqual(row, tuple(solo[i-i%3,ports[i//3]][i] for i in range(9)))
            records.add(row[1::3])
            self.assertEqual(m.tape(m.PATTERN,sources), m.tape(m.PATTERN,sources,steps=1206))
        self.assertEqual(len(records), 27)

    def test_layouts(self):
        for name, counts in dict(ring=(27,3,12,18), line=(12,3,11,15), grouped=(27,3,12,18),
                                 uniform=(27,9,18,18), straight=(15,8,15,15)).items():
            data = m.experiment(name)
            rows = data['observations']
            self.assertEqual(tuple(sum(r[k] for r in rows)
                                   for k in ('alone','strict','memory','partial')), counts)
            edges = {tuple(sorted((r['source'],r['target']))) for r in rows if r['memory']}
            if name in ('ring','line'):
                self.assertEqual(edges,set(data['old']) - ({(1,3)} if name=='line' else set()))
        with self.assertRaises(ValueError):
            m.experiment('invalid')

    def test_topology(self):
        self.assertEqual(m.search9(False),(30,[]))
        count, matches = m.search9(True)
        self.assertEqual((count,len(matches)),(366,24))
        self.assertEqual([w for w in matches if 'Z' not in w], [s*3 for s in ('XYY','YXY','YYX')])
        old = [set(row) for row in relay.network(27)]
        self.assertTrue(all(m.admissible(old,i) for i in range(27)))
        self.assertEqual(sum(map(len,old)),78)
        self.assertEqual(m.diameter(old),7)
        self.assertEqual(Counter(m.diameter(m.adjacency(w)) for w in m.candidates27()), {9:720})

    def test_edit_gaps(self):
        rotated = m.experiment(distances=[220,224,220]*3)
        self.assertEqual(rotated['equivalent'], dict(memory=True,partial=False,strict=False,alone=False))
        self.assertFalse(m.experiment('grouped')['equivalent']['memory'])
        self.assertFalse(m.experiment('line')['equivalent']['memory'])
        for invalid in ([], 1, [216]*8, [215]*9, [224.0]*9, [True]*9, [228]*9):
            with self.assertRaises(ValueError):
                m.experiment(distances=invalid)
