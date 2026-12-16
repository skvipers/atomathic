"""R450. Independent unlimited-tail screen of all binary inputs through width 53.

The default mode compares the scanner against the direct Python propagation.
Use --full to additionally repeat both large scans. It takes tens of minutes
on a single core. The graph used by probe_catalog.py is deliberately absent
from this first, unrestricted calculation.
"""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from experiments.paths import NATIVE
from experiments.signals.length_search import lower_bound
from experiments.signals.read_bound import require

SOURCE = NATIVE / 'probe_scan.cpp'
CASES = {52: (4386821726850987, 116777900519509, 0),
         53: (8206186655908412, 801012598832580, 16846512)}


def verify(exe, width, batch):
    proc = subprocess.run([str(exe), str(width), str(batch)],
                          stdout=subprocess.PIPE, text=True, check=True)
    fields = proc.stdout.splitlines()[-1].split()
    row = {k:int(v) for k,v in zip(fields[::2], fields[1::2])}
    print(row, flush=True)
    require(row['width'] == width and row['stationary']+row['wave'] == 1 << width)
    if width in CASES:
        steady, moving, n = CASES[width]
        require((row['stationary'],row['wave']) == (steady,moving))
        require(row['possible_full'] == row['possible_last'] == n)
        require(not row['possible_first'])
    else:
        expected = lower_bound(width)
        require(not expected.pop('undecided'))
        del expected['shapes']
        require(all(row[k] == v for k,v in expected.items()))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true')
    parser.add_argument('--batch', type=int, default=540000)
    args = parser.parse_args()
    require(args.batch > 0)
    with TemporaryDirectory() as root:
        exe = Path(root)/'probe_scan.exe'
        subprocess.run(['g++', '-O3', '-std=c++17', str(SOURCE), '-o', str(exe)], check=True)
        for width in (0, 5, 11, 14, 17):
            verify(exe, width, 87)
        if args.full:
            for width in CASES:
                verify(exe, width, args.batch)


if __name__ == '__main__':
    main()
