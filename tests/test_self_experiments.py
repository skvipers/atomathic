import unittest

from experiments.matter.formation import classify
from experiments.signals import self_experiments as lab


class WebExperimentsTest(unittest.TestCase):
    def test_assembly(self):
        for bits in ('0', '1', '101101', '1'*16, '1011011001100001'):
            for view in ('assembly', 'copies'):
                d = lab.phases(bits, view, 17)
                self.assertEqual(d['decoded'], bits)
                self.assertEqual(d['seed'].count('1'), len(bits)+2)
                if view == 'copies':
                    self.assertEqual(classify(d['initial'])['escaped'],
                                     [d['epoch']+d['outputs'][0]])
                else:
                    self.assertEqual(d['relative'], bits[1:])
                    self.assertEqual(d['steps'][-1], 6*len(bits)+3*bits.count('1'))
        d = lab.phases('101101', 'single')
        self.assertEqual((d['candidates'][0], d['candidates'][-1]), (64, 1))
        self.assertEqual(d['candidates'], sorted(d['candidates'], reverse=True))

    def test_price(self):
        for m in range(1, 7):
            for goal in ('mass', 'sync'):
                d = lab.price(m, goal)
                self.assertTrue(d['success'])
                self.assertEqual(d['partner'], m+1)
                self.assertEqual(len(d['target']['rows']), d['end']+1)
                self.assertEqual(len(d['other']['rows']), d['end']+1)
                self.assertEqual(d['minimum'], d['word'].count('1'))
                self.assertEqual(d['diff'], min(set(d['target']['response']) ^
                                                set(d['other']['response'])))
        self.assertIsNone(lab.price(6, partner=9)['diff'])
        self.assertFalse(lab.price(2, 'sync', '1001')['success'])
        self.assertTrue(lab.price(2, 'mass', '1001')['success'])
        self.assertEqual(lab.price(word='')['end'], 0)
        for goal in ('both', 'common', 'trio'):
            for m in range(1, 7):
                self.assertTrue(lab.price(m, goal)['success'])
        triple = lab.price(4, 'trio')
        self.assertEqual((triple['diff'], triple['minimum']), (48, 9))
        self.assertIsNone(lab.price(5, 'trio')['minimum'])
        self.assertFalse(lab.price(1, 'trio', word='')['success'])
        self.assertFalse(lab.price(1, 'common', word='10001')['success'])
        for args in [dict(m=0), dict(m=7), dict(m=True), dict(word='2'), dict(word='0'*161),
                     dict(partner=2), dict(goal='scale', m=1000001), dict(goal='x')]:
            with self.assertRaises(ValueError):
                lab.price(**args)

    def test_repeated_series(self):
        for kind, costs in (('3', [6, 7, 7]), ('4', [10, 11, 11]),
                            ('5', [13, 14, 15]), ('any', [9, 10, 10])):
            for tier in (2, 3, 4):
                first = lab.price(48, 'series', kind=kind, tier=tier)
                self.assertEqual(first['costs'], costs)
                self.assertEqual(first['word'].count('1'), costs[tier-2])
                self.assertTrue(first['recovered'])
                self.assertFalse(first['matches'])
                twice = lab.price(48, 'series', kind=kind, tier=tier, repeat=True)
                self.assertEqual(twice['recovered'], tier > 2)
                if tier == 4:
                    self.assertTrue(twice['aligned'])
                    for a, b in zip(first['tapes'], twice['tapes']):
                        self.assertEqual(b['offset'], 2*a['offset'])
                        self.assertEqual(b['response'], a['response']+
                                         [t+first['period'] for t in a['response']])
        test = lab.price(goal='series', outside=True)
        self.assertIn([5, 6], test['matches'])
        self.assertEqual(test['tapes'][-1]['amount'], 4)
        self.assertEqual(test['samples'], (17, 66, 70))
        for bad in [dict(kind='any', outside=True), dict(kind='6'), dict(tier=True),
                    dict(repeat=1), dict(m=49), dict(outside=1)]:
            with self.assertRaises(ValueError):
                lab.price(goal='series', **bad)

    def test_recorded_bits(self):
        for tier, kind, n, pulses in ((1, '5', 3, 15), (2, '5', 6, 15), (3, '5', 9, 30),
                                      (3, 'protected', 8, 22), (3, 'fused', 6, 56)):
            data = lab.price(goal='readcode', tier=tier, kind=kind)
            self.assertEqual((len(data['times']), data['cost']), (n, pulses))
            self.assertEqual(lab.sample_code.separation(data['words']), tier)
            self.assertLess(max(data['times']), data['period']*data['repeats'])
        for bad in (dict(tier=0), dict(tier=True), dict(tier=1, kind='fused')):
            with self.assertRaises(ValueError):
                lab.price(goal='readcode', **bad)

    def test_price_return(self):
        for mode in ('counter', 'mark', 'wave'):
            for m in (1, 5, 12):
                d = lab.price(m, 'return', protocol=mode)
                self.assertEqual(len(d['rows']), d['steps']+1)
                self.assertEqual(d['rows'][-1].lstrip('0'), '2121'*m)
                self.assertEqual(len(d['inputs']), d['options'][mode]['pulses'])
                self.assertEqual(d['duration'], d['inputs'][-1]+1)
        with self.assertRaises(ValueError):
            lab.price(49, 'return')

    def test_price_formula(self):
        for m in range(48, 57):
            d = lab.price(m, 'scale')
            real = lab.probe.measure(m)
            self.assertEqual((d['retained'], d['units'], d['reply']),
                             (len(real['molecules']), len(real['units']), real['response'][-1]))
            self.assertGreaterEqual(m-d['retained'], d['lost'])
        d = lab.price(4800, 'scale')
        self.assertEqual((d['cap'], d['retained'], d['lost']), (4582, 1600, 218))
        d = lab.price(10**6, 'scale')
        self.assertEqual((d['minimum'], d['floor']), (71428, 71428))
        self.assertEqual(len(d['costs']), 18)
        d = lab.price(10**6, 'scale', max_ratio=3)
        self.assertEqual(d['costs'][:4], [230209, 115105, 76737, 71428])
        self.assertEqual(d['minimum'], 76737)
        self.assertEqual(d['costs'], sorted(d['costs'], reverse=True))
        for bad in (True, 0, 1.5, 9):
            with self.assertRaises(ValueError):
                lab.price(4800, 'scale', max_ratio=bad)

    def test_wave_from_minimal_seed(self):
        for n in range(49):
            d = lab.division(n)
            self.assertEqual((d['quotient'], d['remainder']), divmod(n, 3))
            word = classify(d['seed'])
            self.assertFalse(word['units'])
            self.assertEqual(word['escaped'], [d['epoch']+t for t in d['outputs']])
            self.assertEqual(len(word['molecules']), d['quotient']+1)
            offset = word['molecules'][0][0]
            self.assertEqual([x-offset for x, p in word['molecules']],
                             [i-1 for i in d['columns']])

    def test_length_readout(self):
        for mode in ('last', 'first', 'uniform_first', 'fewer', 'light', 'last_mark', 'first_mark'):
            epochs = set()
            for n in (0, 1, 2, 3, 10, 11, 12, 37, 48):
                d = lab.division(n, mode)
                epochs.add(d['epoch'])
                self.assertEqual(d['decoded'], n+1)
                self.assertTrue(d['stamp'] <= d['known'] < len(d['rows']))
                self.assertEqual(d['stamp'], d['outputs'][0 if d['first'] else -1])
                word = classify(d['seed'])
                self.assertEqual(word['escaped'], [d['epoch']+t for t in d['outputs']])
                self.assertEqual(len(word['molecules']), len(d['columns']))
                self.assertEqual(len(word['units']), len(d['units']))
            self.assertEqual(len(epochs), 1)

    def test_frequencies(self):
        self.assertEqual(lab.frequency(4)['limit'][2], [1, 3456])
        self.assertEqual(lab.frequency(4, True)['limit'][2], [0, 1])
        self.assertEqual(lab.frequency(4, True, 5)['limit'][2], [1, 576])
        self.assertIsNone(lab.frequency(1, True)['limit'])
        self.assertEqual(lab.frequency()['curves']['all'][-1][3], 1696036)
        d = lab.frequency(4, True, 5, True)
        self.assertEqual(d['curves']['all'][29][3], 12)
        self.assertEqual(d['curves']['sparse'][29][3], 8)
        self.assertEqual(d['exact']['all'][29], (9, 0, 4, 7, 0, 12))
        self.assertEqual(d['exact']['sparse'][29], (9, 0, 4, 7, 0, 8))

    def test_validation(self):
        for f, args in [(lab.phases, ('',)), (lab.phases, (None,)),
                        (lab.phases, ('1'*16, 'single')), (lab.phases, ('12',)),
                        (lab.division, (True,)), (lab.division, (49,)),
                        (lab.division, (32, [])), (lab.division, (0, 'test')),
                        (lab.frequency, (11,)), (lab.frequency, (True,))]:
            with self.assertRaises(ValueError):
                f(*args)
