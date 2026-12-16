"""R584–587. One vacancy in a triple selects a seven-state instruction.

The only varying part of a section is 011, 101 or 110. A fixed word
of 25 binary inputs drives every section. The labels 0,1,2 below are
vacancy positions. They are never ternary states on the initial row.
"""
from functools import lru_cache
from itertools import product

from experiments.machines.clean_machine import (BIT, ID, READ, STATES, compose, expected, identity,
                           index, starter, validate, REPLIES)
from experiments.matter.formation import prepare
from experiments.signals.interval_code import verify_chunk
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

PITCH = 27
PULSE = '1101101111110111010111000'
HOLES = ('011','101','110')
TABLES = ('4310562','4610522','4610532')
TILES = tuple((w+'00111011').ljust(PITCH,'0') for w in HOLES)
SEEDS = tuple(''.join(c+'0' for c in reversed(w)) for w in TILES)
TRANS = tuple(bytes.maketrans(ID.encode(),f.encode()) for f in TABLES)
SIZE = 25
HALF = 12


def word(w):
    if type(w) is not str or set(w)-set('012'):
        raise ValueError('Укажите позиции пустых клеток цифрами 0, 1, 2.')
    return w


def table(w):
    y = ID.encode()
    for c in word(w):
        y = y.translate(TRANS[int(c)])
    return y.decode()


@lru_cache(maxsize=1)
def local():
    require(len(PULSE)==25 and PULSE.count('1')==17)
    out = []
    for j,w in enumerate(TILES):
        require(len(w)==PITCH and w.count('1')==7)
        verify_chunk(SEEDS[j],w,0)
        require(block(w,'0')==(w,'0'))
        r = [identity(i,w,PULSE,7) for i in range(7)]
        require(TABLES[j]==''.join(str(x) for x,t in r))
        out.append(tuple(t for x,t in r))
    # Every reachable marker position, every choice of the next hole.
    for i,j in {(int(f[x]),r[x]) for f,r in zip(TABLES,out) for x in range(7)}:
        old = ('0'*j+STATES[i]).ljust(PITCH,'0')
        for f,r,w in zip(TABLES,out,TILES):
            expected_word = '0'*(PITCH+r[i])+STATES[int(f[i])]
            require(block(old+w,PULSE)==(expected_word.ljust(2*PITCH,'0'),'0'*25))
    return tuple(out)


@lru_cache(maxsize=1)
def first_half():
    """Forward index for all exact short lengths."""
    layers = [{ID.encode():''}]
    for _ in range(HALF):
        layers.append({f.translate(t):w+str(j) for f,w in layers[-1].items()
                       for j,t in enumerate(TRANS)})
    return layers


@lru_cache(maxsize=4096)
def _path(f,n):
    k = min(n,HALF)
    d = first_half()[k]
    pre = [{v:tuple(48+j for j,b in enumerate(g) if b==v) for v in ID} for g in TABLES]
    # At most 13 steps of inverse relations; repeated subgoals are shared.
    @lru_cache(None)
    def back(target,r):
        if not r:
            return d.get(target)
        for i in (0,2,1):
            for x in product(*(pre[i][chr(v)] for v in target)):
                p = back(bytes(x),r-1)
                if p is not None:
                    return p+str(i)
        return None

    w = back(f.encode(),n-k)
    back.cache_clear()
    require(w is None or (len(w)==n and table(w)==f))
    return w


def route(f, n=SIZE):
    """Fixed size by default. With n=None use the shortest available program."""
    validate(f)
    if n is None:
        for i in range(24):
            w = _path(f,i)
            if w is not None:
                return w
        raise ArithmeticError('No short program')
    if type(n) is not int or not 0<=n<=SIZE:
        raise ValueError('Для поиска нужна длина от 0 до 25.')
    return _path(f,n)


def compile_program(commands):
    return ''.join(route(f) for f in commands)


def emit(w):
    for c in word(w):
        j = int(c)
        yield TABLES[j],TILES[j],SEEDS[j],PULSE


def horizontal(w, initial=0, one_bit=False):
    """Build every cell of a binary seed. Only the vacancy positions vary."""
    word(w)
    memory = ''.join(SEEDS[int(c)] for c in reversed(w))+starter(initial,PITCH)
    flow = PULSE*len(w)+(BIT if one_bit else READ)
    return memory+''.join('0'+b for b in flow),len(memory)//2,len(flow)


def trace(w, initial=0):
    i,j = index(initial),5
    log = []
    for f,fresh,seed,k in emit(w):
        old = ('0'*j+STATES[i]).ljust(PITCH,'0')
        new,out = block(old+fresh,k)
        require(not out.strip('0') and not new[:PITCH].strip('0'))
        j = len(new)-len(new.lstrip('0'))-PITCH
        i = int(f[i])
        require(new==('0'*(PITCH+j)+STATES[i]).ljust(2*PITCH,'0'))
        log.append((f,i,j))
    return log


def widths():
    """Exact pitches with the same intermediate landing positions.

    Rows give the current letter, columns the next one. Column 3 is
    the terminal reader, which also needs enough room to erase phase 5.
    The next tile may absorb a final 2 in its first zero column.
    """
    offsets = local()
    result = []
    for a in range(3):
        data = []
        for b in range(4):
            allowed = []
            for n in range(11,PITCH+1):
                for i in range(7):
                    y = block(STATES[i].ljust(7,'0'),PULSE)[1]
                    j = int(TABLES[a][i])
                    old = ('0'*offsets[a][i]+STATES[j].rstrip('0')).ljust(n,'0')
                    if block(TILES[a][:n],y)!=(old,'0'*25):
                        break
                    if b==3:
                        if block(old,READ)!=('0'*n,REPLIES[j]):
                            break
                    else:
                        q = int(TABLES[b][j])
                        expect = ('0'*(n+offsets[b][j])+STATES[q]).ljust(n+PITCH,'0')
                        if block(old+TILES[b],PULSE)!=(expect,'0'*25):
                            break
                else:
                    allowed.append(n)
            require(allowed==list(range(allowed[0],PITCH+1)))
            data.append(allowed[0])
        result.append(tuple(data))
    return tuple(result)


def packed(w,initial=0):
    """The next letter's leading zero can replace one blank of the current section."""
    word(w)
    cells = []
    for j,c in enumerate(w):
        n = PITCH-3*(c=='2')-(w[j+1:j+2]=='0')
        cells.append(TILES[int(c)][:n])
    seed = ''.join(v+'0' for v in reversed(''.join(cells)))+starter(initial,18)
    flow = PULSE*len(w)+READ
    row = seed+''.join('0'+b for b in flow)
    require(len(row)==54+104*len(w)-6*w.count('2')-2*w[1:].count('0'))
    return row,len(seed)//2,len(flow)


def check_row(w, initial=0, one_bit=False):
    row,u,n = horizontal(w,initial,one_bit)
    result = int(table(w)[initial])
    target = expected(row,u,n,result,one_bit)
    for image in frames(row,len(row)):
        pass
    require(image==target and prepare(row)==('',[(x-1+len(row))//2 for x in sorted(target)]))
    return result


def powers():
    layer = {ID.encode()}
    seen = set(layer)
    counts = [(1,1)]
    for i in range(1,SIZE+1):
        layer = {x.translate(t) for t in TRANS for x in layer}
        if i<=23:
            seen.update(layer)
        counts.append((len(layer),len(seen)))
        if i==24:
            missing = (b'3444446',b'6444443')
            require(len(layer)==7**7-2 and not layer.intersection(missing))
    require(counts[-1][0]==counts[23][1]==7**7)
    require(max(counts[i][0] for i in range(25))<7**7 and counts[22][1]<7**7)
    return counts


if __name__ == '__main__':
    print('Offsets',local())
    print('Exact and cumulative',powers())
    for f in ('3444446','6444443',ID,'0000000','1234560'):
        print(f,route(f),route(f,None),check_row(route(f),2))
