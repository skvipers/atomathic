"""R599, R603. Horizontal verification of every cyclic six-bit truth table."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from experiments.paths import NATIVE
from experiments.machines import five_bits as bits
from experiments.machines.five_frames import template
from experiments.signals.read_bound import require
from experiments.machines import ring_lab
from experiments.machines import ring_width
from experiments.machines import six_bits


def sections(n):
    if n==6:
        for i,v in enumerate(ring_width.possible(6)):
            if not i%512:
                print('Compiling',i*2,flush=True)
            for x in (v,v^((1<<64)-1)):
                t = f'{x:064b}'[::-1]
                p = six_bits.program(t)
                bits.check_program('ABCDEF',t,p)
                yield x,template(p)
        return
    base,row = ring_lab.compiled(n,'')
    t = base['truth']
    # Fix the leading inputs. Rename the last six in the order expected
    # by the independent 64-bit horizontal simulator.
    for i,part in enumerate(bits.parts(t,1<<(n-6))):
        fixed = format(i,f'0{n-6}b')
        rename = {}
        for j,c in enumerate(ring_width.NAMES[:n]):
            if j<n-6:
                rename[c] = fixed[j]
                rename[c.lower()] = str(1-int(fixed[j]))
            else:
                rename[c] = chr(65+j-n+6)
                rename[c.lower()] = rename[c].lower()
        yield int(part[::-1],2),row.translate(str.maketrans(rename))


def verify():
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        exe = path/'rings.exe'
        source = NATIVE / 'ring_frames.cpp'
        subprocess.run(['g++','-std=c++17','-O3','-Wall','-Wextra',str(source),'-o',str(exe)],
                       check=True)
        data = path/'cases.txt'
        with data.open('w',encoding='ascii') as f:
            for n in (7,8,6):
                for answer,row in sections(n):
                    require(set(row)<=set('01ABCDEFabcdef'))
                    print(n,format(answer,'016x'),row,file=f)
        with data.open('r',encoding='ascii') as f:
            subprocess.run([str(exe)],stdin=f,check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',required=True)
    parser.parse_args()
    verify()
