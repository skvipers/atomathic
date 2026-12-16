"""R562, R568 and R571. Move the program between the two parts of one row.

Each step uses three possible small transitions. In spatial mode only the
33-cell diagonal word is selected. In temporal mode only its input changes.
A block of 18 steps implements every function of the seven carriers in
either mode. Programs can mix modes without any translation of the state.
"""
from functools import lru_cache
from itertools import product

from experiments.machines.clean_machine import (BIT, ID, READ, STATES, compose, expected, identity,
                           index, starter, validate)
from experiments.matter.formation import prepare
from experiments.signals.interval_code import verify_chunk
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

WIDTH = 33
PER = 18
PAD = 31
# Each item is (function, diagonal word, binary preparation, binary history).
CLOCK = '111010011111111100111'+'0'*12
SPACE = (
    ('5102634','20200112210111','1010100000001110100000001111',CLOCK),
    ('6315402','0202010212100011','10100000100010011001100000101100',CLOCK),
    ('1430250','221000002121101','100010000010110000000011011011',CLOCK),
)
BASE = ('11000111','000011011010100011011010')
TIME = (
    ('5340126',*BASE,'111101111000101101001011100000000'),
    ('6203154',*BASE,'011110011010101000001110010111000'),
    ('6345520',*BASE,'000000010101110111100001111101100'),
)
KINDS = {'S':SPACE, 'T':TIME}


def _words(mode):
    if type(mode) is not str or mode not in KINDS:
        raise ValueError('Код S выбирает запись на ленте, T — в потоке.')
    return KINDS[mode]


def parts(mode, i):
    f,w,s,h = _words(mode)[i]
    return f,w.ljust(WIDTH,'0'),s.rjust(2*WIDTH,'0'),h


def local():
    require(PAD%6==1 and WIDTH*2%6==0)
    for mode in KINDS:
        for i in range(3):
            f,w,s,h = parts(mode,i)
            require(len(h)==WIDTH and h.count('1')==16)
            require(len(s)==2*WIDTH and s.count('1')==11)
            verify_chunk(s,w,1)
            for x in range(7):
                state,j = identity(x,w,h,11)
                require(j<=WIDTH-11 and state==int(f[x]))
    return True


def powers(mode, n=PER):
    """Cardinalities of exact layers. Reaching the whole monoid is conclusive."""
    tab = [bytes.maketrans(ID.encode(),f.encode()) for f,*_ in _words(mode)]
    layer = {ID.encode()}
    counts = [1]
    for _ in range(n):
        layer = {x.translate(t) for t in tab for x in layer}
        counts.append(len(layer))
    return counts


@lru_cache(maxsize=2)
def first_half(mode):
    layer = {ID:''}
    for _ in range(PER//2):
        layer = {''.join(g[int(i)] for i in f):p+str(j)
                 for j,(g,*_) in enumerate(_words(mode)) for f,p in layer.items()}
    return layer


@lru_cache(maxsize=1024)
def _path(mode, target):
    """Meet at step nine. Invert all three functions as relations."""
    prefix = first_half(mode)
    pre = tuple({v:tuple(str(i) for i,t in enumerate(g) if t==v) for v in ID}
                for g,*_ in _words(mode))

    @lru_cache(None)
    def back(f,d):
        if not d:
            return prefix.get(f)
        for j,t in enumerate(pre):
            for x in product(*(t[v] for v in f)):
                p = back(''.join(x),d-1)
                if p is not None:
                    return p+str(j)
        return None

    recipe = back(target,PER-PER//2)
    back.cache_clear()
    require(recipe is not None and len(recipe)==PER)
    g = ID
    for i in recipe:
        g = compose(g,_words(mode)[int(i)][0])
    require(g==target)
    return recipe


def path(f,mode='S'):
    _words(mode)
    return _path(mode,validate(f))


def emit(program, modes):
    if type(modes) is not str or len(program)!=len(modes):
        raise ValueError('Для каждой команды нужен один способ записи.')
    for f,mode in zip(program,modes):
        for i in path(f,mode):
            yield parts(mode,int(i))


def horizontal(program, modes, initial=0, one_bit=False):
    chunks = list(emit(program,modes))
    memory = ''.join(s for _,_,s,_ in reversed(chunks))+starter(initial,PAD)
    flow = ''.join(h for *_,h in chunks)+(BIT if one_bit else READ)
    return memory+''.join('0'+b for b in flow),len(memory)//2,len(flow)


def trace(program, modes, initial=0):
    state,j = index(initial),5
    log = []
    for f,w,s,h in emit(program,modes):
        leading = ('0'*j+STATES[state]).ljust(WIDTH,'0')
        after,y = block(leading+w,h)
        state = int(f[state])
        require(not y.strip('0') and not after[:WIDTH].strip('0'))
        remaining = after[WIDTH:]
        j = len(remaining)-len(remaining.lstrip('0'))
        require(remaining==('0'*j+STATES[state]).ljust(WIDTH,'0'))
        log.append((f,state,j))
    return log


def check_row(program, modes, initial=0, one_bit=False):
    row,u,n = horizontal(program,modes,initial,one_bit)
    result = initial
    for f in program:
        result = int(f[result])
    target = expected(row,u,n,result,one_bit)
    for image in frames(row,len(row)):
        pass
    require(image==target)
    require(prepare(row)==('',[(x-1+len(row))//2 for x in sorted(target)]))
    return result


if __name__ == '__main__':
    local()
    for mode in KINDS:
        counts = powers(mode)
        require(counts[-1]==7**7)
        print(mode,counts)
        print(path('0246135',mode),check_row(['0246135'],mode,5))
