"""R555–566. A seven-state machine with an empty trail in 31128803.

Each small instruction consumes one copy of 11000111 in a 26-column
interval. The next interval has the same initial contents. The carrier
is either an isolated unit (0) or a free molecule in phase i-1 (1..6).
Nothing crosses the far edge of an interval before the next instruction.
"""
from functools import lru_cache
from itertools import product

from experiments.paths import CERTIFICATES
from experiments.machines.eraser import fire
from experiments.matter.formation import BLOCKS, prepare
from experiments.signals.interval_code import verify_chunk
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.signals.read_bound import require

ID = '0123456'
STATES = ('1',) + BLOCKS
PITCH = 26
STEPS = 31
COST = 15
FRESH = '11000111'.ljust(PITCH,'0')
FUEL = ''.join(c+'0' for c in reversed(FRESH))
READ = '110110111'
BIT = '11'
REPLIES = ('000110111','010110111','000000000','000000001',
           '000000111','000010111','000000011')
# The starter occupies the last 36 cells after any even left padding.
START = (
    '000000000000000000000000001100010000',
    '000000000000000000000010110000000000',
    '000000000000000000000010100000000001',
    '000000000000000000000000001001000001',
    '000000000000000000000000001100000100',
    '000000000000000000000010100001000000',
    '000000000000000000000010100100000000',
)
GATES = CERTIFICATES / 'clean_gates.txt'


def validate(f):
    if type(f) is not str or len(f)!=7 or set(f)-set(ID):
        raise ValueError('Команда должна состоять из семи цифр от 0 до 6.')
    return f


def index(i):
    if type(i) is not int or not 0<=i<7:
        raise ValueError('Требуется состояние от 0 до 6.')
    return i


def compose(f,g):
    """Apply f first, then g."""
    validate(f)
    validate(g)
    return ''.join(g[int(c)] for c in f)


def identity(i, cells, k, clearance):
    """Check all allowed offsets in one step by factoring out the blank gap.

    The old marker sees at least 'clearance' columns of storage counting
    from its leftmost site. Once the history is binary the rest of the
    gap is transparent, regardless of its length.
    """
    s = STATES[i]
    require(len(s)<=clearance)
    empty,y = block(s.ljust(clearance,'0'),k)
    require(not empty.strip('0') and '2' not in y)
    z,out = block(cells,y)
    require(not out.strip('0'))
    j = len(z)-len(z.lstrip('0'))
    new = z[j:].rstrip('0')
    require(new and j+clearance<=len(cells))
    label = ('1','2','21','221','202','2121','2202').index(new)
    return label,j


@lru_cache(maxsize=1)
def library():
    """Reconstruct every small transition from the pair rule."""
    data = {}
    for line in GATES.read_text(encoding='ascii').splitlines():
        f,k = line.split()
        require(validate(f) not in data and len(k)==STEPS and set(k)==set('01'))
        require(k.count('1')==COST)
        states = [identity(i,FRESH,k,11) for i in range(7)]
        require(f==''.join(str(s) for s,j in states))
        data[f] = k
    return data


@lru_cache(maxsize=1)
def pairs():
    """Compact meet-in-the-middle index, not a table of 823543 programs."""
    d = {}
    words = [f.encode('ascii') for f in library()]
    for g,b in zip(library(),words):
        table = bytes.maketrans(b'0123456',b)
        for f,a in zip(library(),words):
            d.setdefault(a.translate(table),(f,g))
    return d


@lru_cache(maxsize=1024)
def _route(target):
    d = pairs()
    for c in library():
        if not set(target)<=set(c):
            continue
        pre = [tuple(48+j for j,b in enumerate(c) if b==a) for a in target]
        for x in product(*pre):
            pair = d.get(bytes(x))
            if pair is not None:
                return (*pair,c)
    raise ArithmeticError('No three-stage program')


def route(f):
    return _route(validate(f))


def coverage():
    """Exact cardinality proof. Only functions on seven symbols can occur."""
    a = pairs()
    total = set()
    for g in library():
        table = bytes.maketrans(b'0123456',g.encode('ascii'))
        total.update(x.translate(table) for x in a)
    require(len(total)==7**7)
    return len(library()),len(a),len(total)


def certificate():
    require(len(library())==354)
    for i,s in enumerate(STATES):
        verify_chunk(START[i],('00000'+s).ljust(18,'0'),0)
        require(START[i].count('1')==3)
        require(fire(s,READ)==('',REPLIES[i]))
    for i in range(2):
        require(fire(STATES[i],BIT)==('','0'+str(i)))
    verify_chunk(FUEL,FRESH,0)
    require(block(FRESH,'0')==(FRESH,'0'))
    return coverage()


def starter(i, width=PITCH):
    if width<18:
        raise ValueError('Пусковой участок слишком короток.')
    return START[index(i)].rjust(2*width,'0')


def horizontal(program, initial=0, one_bit=False):
    """Assemble a raw horizontal row, epoch and length of the control stream.

    one_bit assumes the final value is guaranteed to be in {0,1}.
    No result or intermediate state is used when compiling the row.
    """
    w = ''.join(library()[g] for f in program for g in route(f))
    memory = FUEL*(len(w)//STEPS)+starter(initial)
    signal = w+(BIT if one_bit else READ)
    return memory+''.join('0'+b for b in signal),len(memory)//2,len(signal)


def trace(program, initial=0):
    """Simulate every used rectangle from the incoming history, including gaps."""
    state,j = index(initial),5
    log = []
    for f in program:
        incoming = state
        for g in route(f):
            k = library()[g]
            u = ('0'*j+STATES[state]).ljust(PITCH,'0')
            before,wire = block(u,k)
            cells,y = block(FRESH,wire)
            require(not before.strip('0') and not y.strip('0'))
            j = len(cells)-len(cells.lstrip('0'))
            state = int(g[state])
            require(cells==('0'*j+STATES[state]).ljust(PITCH,'0'))
            log.append((g,state,j))
        require(state==int(f[incoming]))
    return log


def expected(row, epoch, elapsed, answer, one_bit=False):
    """An independent prediction of the entire final horizontal frame."""
    index(answer)
    if one_bit and answer>1:
        raise ValueError('Конечный ответ не является битом.')
    out = '0'+str(answer) if one_bit else REPLIES[answer]
    start = epoch+elapsed-len(out)
    require(len(row)==2*(epoch+elapsed))
    return {2*(start+j)+1-len(row):1 for j,c in enumerate(out) if c=='1'}


def check_row(program, initial=0, one_bit=False):
    cmds = tuple(program)
    row,u,n = horizontal(cmds,initial,one_bit)
    result = index(initial)
    for f in cmds:
        result = int(f[result])
    target = expected(row,u,n,result,one_bit)
    for image in frames(row,len(row)):
        pass
    require(image==target)
    require(prepare(row)==('',[(x-1+len(row))//2 for x in sorted(target)]))
    return result


if __name__ == '__main__':
    print('Exact ordered products of lengths 1, 2 and 3',certificate())
    for f in (ID,'1234560','0000000','0246135','1000000'):
        print(f,route(f),check_row([f],3))
