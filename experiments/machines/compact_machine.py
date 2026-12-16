"""R573. Exactly two identical sections for every seven-state transition.

Only the binary control stream encodes the instructions. The two packets
for each transition have the same weight. Shorter common durations are
ruled out within this format by clean_lower.cpp.
"""
from functools import lru_cache

from experiments.paths import CERTIFICATES
from experiments.machines.clean_machine import BIT, ID, READ, compose, identity, index, starter, validate
from experiments.signals.interval_code import verify_chunk
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

PITCH = 28
STEPS = 32
COST = 14
FRESH = '111111'.ljust(PITCH,'0')
FUEL = ''.join(c+'0' for c in reversed(FRESH))
GATES = CERTIFICATES / 'compact_gates.txt'


@lru_cache(maxsize=1)
def library():
    data = {}
    for line in GATES.read_text(encoding='ascii').splitlines():
        f,k = line.split()
        require(validate(f) not in data and len(k)==STEPS and set(k)==set('01'))
        require(k.count('1')==COST)
        data[f] = k
    require(len(data)==2636)
    return data


@lru_cache(maxsize=1)
def selector():
    # mask[x,y] marks all possible second instructions sending x to y.
    mask = {(x,y):0 for x in ID for y in ID}
    for i,f in enumerate(library()):
        for x,y in zip(ID,f):
            mask[x,y] |= 1<<i
    return tuple(library()),mask


@lru_cache(maxsize=4096)
def _route(target):
    functions,mask = selector()
    for f in functions:
        possible = -1
        for x,y in zip(f,target):
            possible &= mask[x,y]
            if not possible:
                break
        if possible:
            j = (possible&-possible).bit_length()-1
            g = functions[j]
            require(compose(f,g)==target)
            return f,g
    raise ArithmeticError('No two-stage program')


def route(f):
    return _route(validate(f))


def coverage():
    words = [f.encode('ascii') for f in library()]
    total = set()
    for f in words:
        t = bytes.maketrans(b'0123456',f)
        total.update(w.translate(t) for w in words)
    require(len(total)==7**7)
    return len(words),len(total)


def certificate():
    verify_chunk(FUEL,FRESH,0)
    require(block(FRESH,'0')==(FRESH,'0'))
    for f,k in library().items():
        states = [identity(i,FRESH,k,14) for i in range(7)]
        require(f==''.join(str(s) for s,j in states))
    return coverage()


def emit(program):
    for f in program:
        for g in route(f):
            yield g,FRESH,FUEL,library()[g]


def horizontal(program, initial=0, one_bit=False):
    """The input state, every gate and the terminal all have fixed addresses."""
    index(initial)
    control = ''.join(k for g,w,s,k in emit(program))
    memory = FUEL*(len(control)//STEPS)+starter(initial,PITCH)
    flow = control+(BIT if one_bit else READ)
    return memory+''.join('0'+b for b in flow),len(memory)//2,len(flow)


if __name__ == '__main__':
    print(certificate())
    for f in (ID,'1234560','0000000','0246135','1000000'):
        print(f,route(f))
