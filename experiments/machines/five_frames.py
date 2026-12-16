"""R579, R592, R597. Verify all exceptional tables at three physical widths."""
import argparse

from pathlib import Path
import subprocess
import tempfile

from experiments.paths import NATIVE
from experiments.machines import compact_machine as compact
from experiments.machines import small_machine as small
from experiments.machines.boolean_program import instructions, launch
from experiments.machines.five_bits import HARD, four, from_hex, orbit, repeat
from experiments.signals.read_bound import require


def tables():
    seen = set()
    for mask in HARD:
        members = orbit(mask)
        require(not seen.intersection(members))
        seen.update(members)
        yield from sorted(members)
    require(len(seen)==8064)


def template(program,capacity=7):
    """Replace each differing site by its single input variable or negation."""
    def row(value):
        assignment = {s.name:value for s in program}
        if capacity==7:
            return launch(program,assignment)
        return small.horizontal(capacity,instructions(program,assignment))[0]
    off,on = row(0),row(1)
    if capacity==7:
        start = 2*compact.PITCH*(2*len(program)+1)
        size = 4*compact.STEPS
    else:
        units,d,cost,pitch,gap = small.shape(capacity)
        start = 2*(max(18,pitch)+pitch*len(program))
        size = 2*d
    require(len(off)==len(on)==start+size*len(program)+4)
    codes = list(off)
    for i,(a,b) in enumerate(zip(off,on)):
        if a!=b:
            require(start<=i<len(off)-4)
            x = program[(i-start)//size].name
            codes[i] = x if b=='1' else x.lower()
    return ''.join(codes)


def expand(row,bits):
    return ''.join(x if x in '01' else str(int(bits[x.upper()])^int(x.islower())) for x in row)


def verify(capacities=(4,5,7)):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        exe = path/'five_frames.exe'
        source = NATIVE / 'five_frames.cpp'
        subprocess.run(['g++','-std=c++17','-O3','-Wall','-Wextra',str(source),'-o',str(exe)],
                       check=True)
        for capacity in capacities:
            data = path/'cases.txt'
            with data.open('w',encoding='ascii') as f:
                for i,mask in enumerate(tables(),1):
                    h = format(mask,'08x')
                    compiler = four if capacity==4 else repeat
                    p = compiler('ABCDE',from_hex(h))
                    print(h,template(p,capacity),file=f)
                    if i%1024==0:
                        print('Compiled',capacity,i,flush=True)
            with data.open('r',encoding='ascii') as f:
                subprocess.run([str(exe),str(capacity)],stdin=f,check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',required=True)
    parser.add_argument('--width',type=int,choices=(4,5,7))
    args = parser.parse_args()
    verify((args.width,) if args.width else (4,5,7))
