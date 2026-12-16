"""R557, R559, R597. One physical section per read for two to five states.

Only current labels 0..n-1 are admissible. A table of n entries is
compiled without assuming any particular prefix or input assignment.
See small_lower.cpp for the exact search at each fixed fresh word.
"""
from functools import lru_cache
from itertools import product

from experiments.paths import CERTIFICATES
from experiments.machines import clean_machine as cm
from experiments.matter.formation import prepare
from experiments.signals.interval_code import verify_chunk
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

# Fresh units, duration, control weight, pitch, clearance.
SHAPES = {2: (2,10,5,7,4), 3: (2,16,8,16,8),
          4: (3,22,10,19,10), 5: (5,29,14,27,14)}
GATES = CERTIFICATES / 'small_gates.txt'


# An alternative binary machine changes only the fresh word. The same
# six units and the same erasing pulse place the new carrier at offset 14.
SPACE = {
    '00': '1010000111001', '01': '1111101',
    '10': '10011110001', '11': '1010111000001',
}


def spatial_tile(f):
    if type(f) is not str or f not in SPACE:
        raise ValueError('Нужны два двоичных образа.')
    v = SPACE[f]
    offset = {'00':0,'01':5,'10':4,'11':2}[f]
    return ('0'*offset+v).ljust(18,'0')


def spatial(commands,initial=0):
    from experiments.machines.eraser import PERIOD
    if cm.index(initial)>1:
        raise ValueError('Начальное состояние должно быть битом.')
    v = ''.join(spatial_tile(f) for f in commands)
    seed = ''.join(x+'0' for x in reversed(v))+cm.starter(initial,18)
    k = PERIOD*(len(v)//18)+cm.BIT
    return seed+''.join('0'+x for x in k)


def spatial_certificate():
    from experiments.machines.eraser import PERIOD
    for f in SPACE:
        w = spatial_tile(f)
        require(len(w)==18 and w.count('1')==6)
        for i in range(2):
            require(cm.identity(i,w,PERIOD,4)==(int(f[i]),14))
    return True


def shape(n):
    if type(n) is not int or n not in SHAPES:
        raise ValueError('Нужно от двух до пяти состояний.')
    return SHAPES[n]


def section(n):
    units,d,cost,pitch,gap = shape(n)
    cells = ('1'*units).ljust(pitch,'0')
    seed = ''.join(c+'0' for c in reversed(cells))
    return cells,seed


@lru_cache(maxsize=1)
def library():
    found = {}
    for line in GATES.read_text(encoding='ascii').splitlines():
        f,w = line.split()
        n = len(f)
        units,d,cost,pitch,gap = shape(n)
        require(not set(f)-set(cm.ID[:n]) and f not in found)
        require(len(w)==d and w.count('1')==cost and set(w)==set('01'))
        found[f] = w
    require(len(found)==sum(n**n for n in SHAPES))
    return found


def emit(n,commands):
    """Accept an n-letter table or its seven-letter extension."""
    cells,seed = section(n)
    for f in commands:
        if type(f) is not str or len(f) not in (n,7) or set(f)-set(cm.ID) or f[:n] not in library():
            raise ValueError('Команда выходит за пределы выбранной памяти.')
        yield f[:n],cells,seed,library()[f[:n]]


def horizontal(n,commands,initial=0,one_bit=True):
    units,d,cost,pitch,gap = shape(n)
    if cm.index(initial)>=n:
        raise ValueError('Недопустимое начальное состояние.')
    seq = tuple(emit(n,commands))
    memory = section(n)[1]*len(seq)+cm.starter(initial,max(18,pitch))
    control = ''.join(x[3] for x in seq)+(cm.BIT if one_bit else cm.READ)
    return memory+''.join('0'+b for b in control),len(memory)//2,len(control)


def certificate():
    sizes = {}
    for n,(units,d,cost,pitch,gap) in SHAPES.items():
        w,seed = section(n)
        verify_chunk(seed,w,0)
        require(block(w,'0')==(w,'0'))
        require(max(18,pitch)>=5+gap)
        offsets = set()
        for f in map(''.join,product(cm.ID[:n],repeat=n)):
            k = library()[f]
            images = [cm.identity(i,w,k,gap) for i in range(n)]
            require(f==''.join(str(x) for x,j in images))
            offsets.update(j for x,j in images)
        sizes[n] = (n**n,max(offsets),pitch-gap)
    return sizes


def check(n,commands,initial=0,one_bit=True):
    seq = tuple(commands)
    row,u,m = horizontal(n,seq,initial,one_bit)
    result = initial
    for cmd in seq:
        result = int(cmd[result])
    target = cm.expected(row,u,m,result,one_bit)
    require(prepare(row)==('',[(x-1+len(row))//2 for x in sorted(target)]))
    for h,state in enumerate(frames(row,len(row))):
        if one_bit and h<len(row):
            require(-1 not in state)
    require(state==target)
    return result


if __name__ == '__main__':
    print(certificate())
    for n in SHAPES:
        print(n,check(n,['1'+'0'*(n-1)]*5))
