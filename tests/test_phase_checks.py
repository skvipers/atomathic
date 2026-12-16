"""Independent regressions for phase boundaries and repeated pulses."""
import unittest

from experiments.machines import phase_checks as checks, pulse_reuse as reuse
from experiments.machines.phase_machine import ID, library
from experiments.matter.formation import energy


class PulseTests(unittest.TestCase):
    def test_widths_and_immunity(self):
        self.assertEqual(checks.witnesses(), ((29, 27, 27, 26, 27, 29), (0, 12, 8, 8, 12, 12)))
        self.assertEqual(checks.certificate(), ((26, 88), (169, 3984, 6416), (8, 59)))

    def test_fourth_pulse(self):
        cells = library()[ID].cells
        for period in (180, 192, 600):
            hits = (0, period+4, 2*period+5, 3*period)
            self.assertEqual(checks.times(cells, hits, 4*period),
                             (78, 3*period+23, 3*period+24))

    def test_reuse(self):
        self.assertEqual(reuse.certificate(), (1, 2, 1, 1, 1, 0, 1))
        self.assertEqual([(i, j, energy(w)) for i, j, _, w in reuse.series()],
                         [(4, 8, 3), (13, 21, 2), (25, 26, 2), (32, 33, 1)])
        starts, tails, table = reuse.mixed_certificate()
        self.assertEqual((starts, tails, table['windows'], table['increment']),
                         (7, 126, 12989, 10))
