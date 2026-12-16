from copy import deepcopy
import unittest

from experiments.matter.formation import classify, prepare
from experiments.matter.inverter import frames
from experiments.signals.length_probe import horizontal, measure
from experiments.matter.m_counter import A
from experiments.signals import pulse_budget as pb
from experiments.matter.inverter import free_m


class PulseBudgetTest(unittest.TestCase):
    def test_record(self):
        answers = pb.check(pb.records())
        self.assertEqual(list(answers), list(range(1, 7)))
        self.assertEqual(list(pb.maxima(answers).values()),
                         [(0, 0), (0, 0), (2, 1), (2, 1), (3, 2),
                          (4, 3), (4, 4), (4, 4), (5, 4), (6, 6)])
        self.assertEqual([x['mass']['pulses'] for x in answers.values()], [2, 2, 4, 5, 8, 9])
        self.assertEqual([x['sync']['pulses'] for x in answers.values()], [2, 4, 5, 6, 9, 9])

    def test_clean_return(self):
        self.assertEqual(pb.level(2, [(5, 0), (9, 0)], []), 2)
        for nodes, units in [([(5, 0), (9, 1)], []), ([(0, 0), (5, 0)], []),
                             ([(0, 0), (4, 0)], [9]), ([(0, 0), (4, 0), (8, 0)], [])]:
            self.assertEqual(pb.level(2, nodes, units), 1)
        self.assertEqual(pb.level(2, [(0, 0)], [7, 8]), 0)

    def test_reference(self):
        for row in pb.records():
            m = row['m']
            if m in (1, 2):
                result = pb.reference(m, row['limit'], row['more'])
                self.assertEqual(result, {k: row[k].count('1') if row[k] else None for k in result})
        self.assertFalse(any(pb.reference(3, 3).values()))
        # Without explicit partners a different internal signal is only a possibility.
        self.assertIsNotNone(pb.reference(1, 2, more=0)['uncertain_sync'])

    def test_reject_incomplete_certificates(self):
        records = pb.records()
        with self.assertRaises(ArithmeticError):
            pb.check(records[1:])
        incomplete = deepcopy(records)
        incomplete[-2]['uncertain_sync'] = incomplete[-2]['found_mass']
        with self.assertRaises(ArithmeticError):
            pb.check(incomplete)
        with self.assertRaises(ArithmeticError):
            pb.parse_line('prefix 15 possible 127', 9, -1)

    def test_independent_horizontal_rule(self):
        for m, opts in pb.examples().items():
            for opt in opts.values():
                w = opt['word']
                partner = opt['partner']
                histories = []
                for n in (m, partner):
                    seed, epoch = horizontal(n, capacity=12, word=w)
                    start, escaped = prepare(seed[:2*epoch])
                    self.assertFalse(escaped)
                    self.assertEqual(start.lstrip('0'), A*n)
                    answer = measure(n, w)
                    d = classify(seed)
                    histories.append(d['escaped'])
                    self.assertEqual(d['escaped'], [epoch+t for t in answer['response']])
                    self.assertEqual(len(d['molecules']), len(answer['molecules']))
                    self.assertEqual(len(d['units']), len(answer['units']))
                    end = 2*(epoch+answer['end'])+130
                    final = {end-2*v: 1 for v in d['units']}
                    final.update({2*u+1-end: 1 for u in d['escaped']})
                    for v, p in d['molecules']:
                        final.update(free_m(p, v, end, len(seed)//2))
                    self.assertEqual(list(frames(seed, end))[-1], final)
                self.assertNotEqual(*histories)


if __name__ == '__main__':
    unittest.main()
