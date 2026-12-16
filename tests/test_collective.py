from itertools import product
import unittest

from experiments.matter import collective as co
from experiments.matter import inverter
from experiments.matter import phase_bit as pb
from experiments.signals import read_proof as proof
from tests.support import free_row


class CollectiveTest(unittest.TestCase):
    def test_integer_certificate(self):
        self.assertEqual(co.verify(), dict(boundaries=401, windows=10917,
                         increment=454, min_term=-338, max_term=42))
        _, p, f = co.read_certificate()
        self.assertEqual(co.score('0020002', p) - co.score(pb.START, p), 454)
        with self.assertRaises(ArithmeticError):
            co.verify((455, p, f))

    def test_two_body_closure(self):
        self.assertEqual(co.verify_pairs(), dict(starts=486, states=7476,
                         edges=8660, synchronized=307))

    def check_tape(self, packet, pulses, drift, phases=(5, 0)):
        # Put every pulse on the original horizontal row, then evolve only
        # nearest-neighbour pairs. Compare the entire final row, including zeros.
        base = 6
        row = free_row(5, 0)
        for t, b in enumerate(packet):
            if b == '1':
                row[2*(base+t)+1] = 1
        seed = ''.join(str(row.get(x, 0)) for x in range(-16, max(row)+1))
        epoch = base + len(packet)
        end = epoch + drift + 32
        for frame in inverter.frames(seed, end):
            pass
        expected = free_row(*phases, end, drift, epoch)
        expected.update({2*(base+t)+1-end: 1 for t in pulses})
        self.assertEqual({x-16: v for x, v in frame.items()}, expected)

    def test_group_equality(self):
        a, b = pb.experiment('sync')['runs']
        self.assertEqual(a['output'], b['output'])
        self.assertEqual([co.rb.runs(r['inputs']) for r in (a, b)], [1, 2])
        self.assertEqual(a['nodes'][10], [(2, 0), (6, 0)])
        self.assertEqual(b['nodes'][12], [(2, 5), (6, 0)])
        self.check_tape(a['inputs'], [0], 2, (2, 2))
        self.check_tape(b['inputs'], [0], 2)

    def test_memory(self):
        for wait in (0, 1, 5, 100):
            for bit in (0, 1):
                r = pb.trace(pb.packet(bit, wait))
                self.assertEqual(r['inputs'][:24].count('1'), 5)
                self.assertEqual(co.rb.runs(r['inputs'][:24]), 3)
                for t in range(24, 25+6*wait, 6):
                    self.assertEqual(r['nodes'][t], [(3, 0), (7, bit)])
                pulses = [i for i, b in enumerate(r['output']) if b == '1']
                self.assertEqual(pulses, [0] + [34+6*wait]*bit)
                self.assertEqual(r['rows'][-1], '0'*11 + pb.START)
                self.check_tape(r['inputs'], pulses, 11)

    def test_repeated_memory(self):
        for length in (2, 3):
            for bits in product((0, 1), repeat=length):
                inputs, pulses = '', []
                for i, bit in enumerate(bits):
                    pulses.extend([len(inputs)] + [len(inputs)+34+6*i]*bit)
                    inputs += pb.packet(bit, i)
                self.check_tape(inputs, pulses, 11*length)

    def test_request(self):
        self.assertEqual(len(pb.experiment(wait=10)['runs'][1]['rows']), 112)
        for args in (dict(mode='other'), dict(wait=True), dict(wait=-1), dict(wait=11),
                     dict(reads=0), dict(reads=7), dict(reads=True), dict(phase=6),
                     dict(phase=False), dict(phase=-1)):
            with self.assertRaises(ValueError):
                pb.experiment(**args)

    def test_minima(self):
        self.assertEqual(proof.closure(pulses=2), (None, 338))
        self.assertEqual(proof.closure()[0], '1100010')
        self.assertEqual(proof.closure(cycle=True)[0], pb.PROBE)
        self.assertEqual(pb.PROBE.count('1'), 3)
        for bit, word in enumerate(proof.ROOTS[0]):
            restored, output = proof.result(word, pb.PROBE)
            self.assertEqual(restored, '00'+word)
            self.assertEqual(output, '1'.rjust(12-6*bit, '0').ljust(12, '0'))

    def test_nondestructive(self):
        for reads, wait in ((1, 0), (3, 5), (64, 0)):
            for bit in (0, 1):
                inputs = pb.repeated(bit, reads, wait)
                r = pb.trace(inputs)
                start = 24+6*wait
                pulses = [0]+[start+12*j+11-6*bit for j in range(reads)]
                self.assertEqual([i for i,b in enumerate(r['output']) if b == '1'], pulses)
                for j in range(reads+1):
                    self.assertEqual(r['nodes'][start+12*j], [(3+2*j, 0), (7+2*j, bit)])
                self.check_tape(inputs, pulses, 3+2*reads, (0, bit))

    def test_unknown_phase(self):
        query = proof.blind_query()
        self.assertEqual(query, '1001010011011')
        self.assertEqual([{proof.result(s, query)[1].count('1') for s in group}
                          for group in (proof.ZEROS, proof.ONES)], [{1, 3}, {0, 8}])
        shifts = ((20, 14, 21, 18, 16, 18), (22, 14, 16, 15, 17, 18))
        for phase in range(6):
            data = pb.experiment('align', phase=phase, reads=2)
            self.assertEqual(data['start'], 84+phase)
            for bit, r in enumerate(data['runs']):
                t = data['start']
                self.assertEqual(r['rows'][t-21].lstrip('0'), ('2', '1')[bit])
                drift = 3+shifts[bit][phase]
                self.assertEqual(r['nodes'][t], [(drift, 0), (drift+4, bit)])
                self.assertEqual(r['output'][t:], ('0'*(11-6*bit)+'1'+'0'*(6*bit))*2)
                pulses = [i for i,b in enumerate(r['output']) if b == '1']
                self.check_tape(r['inputs'], pulses, drift+4, (0, bit))

    def test_read_reset_rewrite(self):
        for bits in product((0, 1), repeat=3):
            inputs, pulses, drift = '', [], 0
            for j, bit in enumerate(bits):
                reads = j+1
                start = len(inputs)+24+6*j
                pulses.append(len(inputs))
                pulses.extend(start+12*k+11-6*bit for k in range(reads))
                if bit:
                    pulses.append(start+12*reads+10)
                inputs += pb.packet(bit, wait=j, reads=reads)
                drift += 11+2*reads
            self.check_tape(inputs, pulses, drift)
