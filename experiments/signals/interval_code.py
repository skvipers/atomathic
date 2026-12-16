"""R474–475. Two independent natural numbers encoded by two output pulses.

The diagonal clock u starts at the beginning of 00011. Everything, including
the two incident units, can be prepared on a single horizontal binary row.
Only measure(), not the prediction formula, generates the pictures.
"""
from functools import lru_cache

from experiments.matter.formation import prepare, split
from experiments.matter.inverter import sweep
from experiments.matter.m_counter import A, block
from experiments.signals.read_bound import require

B = '2020'
C = '2202'
TRIGGER = '00011'
TILES = {
    # prefix repeated a times, junction, section repeated b times, suffix.
    'compact': (A*3, A+'10'+C, '2000'*3, '210012000'),
    'dense': (A*3, A*2+'2100'+C, '2000'*3, '20202000'),
}
# In the dense format there is one more triple in the second section.
# Binary chunks below follow the order of the diagonal sections. A horizontal
# row uses them in reverse order, without reversing bits in any chunk.
BINARY = {
    'compact': (16, '000000001000000010000011', '00001011001000000011',
                '000000001000000000101011', '001111111000111111'),
    'dense': (13, '000000100000000001100011', '00000010000100100001000000100011',
              '000000001000000010001011', '0000000011111011'),
}


def check(a, b, mode):
    if any(type(n) is not int or n < 0 for n in (a,b)):
        raise ValueError('Нужны два неотрицательных целых числа.')
    if type(mode) is not str or mode not in TILES:
        raise ValueError('Выберите плотную или короткую цепочку.')


def predict(a, b, mode='dense'):
    check(a,b,mode)
    t = (18 if mode == 'dense' else 12)+6*a
    return t, t+2+6*b


def decode(first, second, mode='dense'):
    """Only the output times and the selected format. No chain length."""
    check(first,second,mode)
    a, r = divmod(first-predict(0,0,mode)[0], 6)
    b, s = divmod(second-first-2, 6)
    if a < 0 or r or b < 0 or s:
        raise ValueError('Эти моменты не соответствуют коду.')
    return a,b


def marked_decode(zero, first, second):
    """Three absolute timestamps with any clock offset. Dense format only."""
    if any(type(n) is not int for n in (zero,first,second)):
        raise ValueError('Нужны три целых отсчёта.')
    total, r = divmod(second-zero-70, 18)
    b, s = divmod(second-first-2, 6)
    if r or s or not 0 <= b <= total:
        raise ValueError('Эти моменты не соответствуют метке и двум импульсам.')
    return total-b,b


def initial(a, b, mode='dense'):
    check(a,b,mode)
    left, start, right, end = TILES[mode]
    return left*a+start+right*(b+(mode=='dense'))+end


def horizontal(a, b, mode='dense', marker=False):
    """A finite binary row. Return the row and its trigger epoch, counted in u."""
    check(a,b,mode)
    if type(marker) is not bool or (marker and mode!='dense'):
        raise ValueError('Метка времени доступна в плотном формате.')
    wait, left, start, right, end = BINARY[mode]
    seed = ('01' if marker else '')+end+right*(b+(mode=='dense'))+start+left*a+'00'*wait
    return seed+'0000000101', len(seed)//2


def products(a, b, mode='dense'):
    """Positions on the diagonal and phases immediately after the second pulse."""
    check(a,b,mode)
    v = 1+12*a
    left = [(1+12*i,4) for i in range(a+1)]
    middle = [(v+(10 if mode=='dense' else 4),0)]
    start = v+(19 if mode=='dense' else 13)
    return left+middle+[(start+12*i,0) for i in range(b+(mode=='dense'))]


def measure(a, b, mode='dense'):
    """Direct open-boundary evolution. Rows include all intermediate states."""
    tape = initial(a,b,mode)
    width = len(tape)
    word = TRIGGER
    rows = [tape]
    outputs = []
    for u in range(len(word)+9*width+1):
        if u >= len(word) and split(tape) is not None:
            break
        tape, out = sweep(tape, int(word[u]) if u<len(word) else 0)
        if out:
            outputs.append(u)
        rows.append(tape)
    else:
        raise ArithmeticError('Relaxation bound failed')
    require(tuple(outputs)==predict(a,b,mode))
    require(len(rows) == outputs[-1]+2 and split(tape) == (products(a,b,mode),[]))
    return rows,outputs


def verify_chunk(seed, target, wait):
    """An isolated binary chunk on the initial horizontal row.

    Every possible interaction through its right cut is checked from the
    first pair to the target slice. Further idle periods repeat exactly.
    """
    state = ''
    require(len(seed) == 2*len(target))
    for j in range(0,len(seed),2):
        state, out = block(seed[j]+state,seed[j+1])
        require(out == '0')
    require(block(state,'0'*wait) == (target,'0'*wait))
    require(block(target,'0'*6) == (target,'0'*6))


@lru_cache(maxsize=1)
def certificate():
    """Finite identities for all nonnegative a and b. No fitted constants."""
    z, two, last = '0'*6, '2'*6, '2011'
    for mode,tiles in TILES.items():
        wait, *chunks = BINARY[mode]
        offset = 0
        for word, bits in zip(tiles,chunks):
            verify_chunk(bits,word,wait+offset)
            if len(word) != 12:
                offset += len(word)
    # The first A is the only one to receive the trigger.
    require(block(A,TRIGGER)==('0200','00000'))
    for src,dst in ((A,B),('10'+C,'10'+A),('2100'+C,'2000'+A),
                    ('2000',C),('210012000','200012202'),('20202000','2210'+C)):
        require(block(src,'00000')==(dst,'00000'))
    require(block('200'+B*3,z)==('2'+'0'*11+'200',z))
    require(block('2'+'0'*11,z)==('2'+'0'*11,z))
    # Both junctions launch the same signal after six quiet steps.
    for src,dst in (('200102121','212120000'),
                    ('200'+B+'2000'+A, A+'0'*6+'20000')):
        require(block(src,'0'*10)==(dst,z+last))
        require(block(dst,z)==(dst,z))
    # A triple lengthens a run of twos by exactly six. After a sextet
    # the internal state is independent of the number already processed.
    transient = '2022'*3
    for v in (C*3,transient):
        require(block(v,two)==(transient,two))
        require(block(v,last+z)==('000020000000',two+last))
    require(block('000020000000',z)==('000020000000',z))
    # One or zero compulsory triples, then any additional number.
    for i,edge,active,fixed in ((0,'200012202','200012202','202021210'),
                                (1,'2210'+C,'20012202','20221210')):
        require(block(edge,z)==(edge,z))
        if i:
            require(block(edge,two)==(active,z))
        require(block(active,two)==(fixed,'010000'))
        require(block(fixed,two)==(fixed,z))
        require(block(active,last)==('0'*len(edge),'0101'))
        require(block(fixed,last)==('0'*len(edge),'0001'))
    return True


def experiment(a=3, b=5, mode='dense'):
    check(a,b,mode)
    if max(a,b)>24:
        raise ValueError('На рисунке можно выбрать от 0 до 24 групп каждого вида.')
    rows,outputs = measure(a,b,mode)
    seed,epoch = horizontal(a,b,mode)
    tape,escaped = prepare(seed[:-10])
    require(not escaped and tape.lstrip('0')==rows[0].rstrip('0'))
    # True histories at the boundaries of whole groups, including the output.
    raw = rows[0]
    h = TRIGGER.ljust(len(rows)-1,'0')
    sections = []
    for i,chunk in enumerate(TILES[mode]):
        for _ in range((a,1,b+(mode=='dense'),1)[i]):
            _,h = block(raw[:len(chunk)],h)
            raw = raw[len(chunk):]
            sections.append(dict(kind=i,history=h))
    require(not raw and [i for i,c in enumerate(h) if c=='1']==outputs)
    return dict(a=a,b=b,mode=mode,seed=seed,epoch=epoch,rows=rows,
                sections=sections,outputs=outputs,decoded=decode(*outputs,mode),
                count=len(products(a,b,mode)),trigger=TRIGGER)


if __name__ == '__main__':
    certificate()
    for mode in TILES:
        for a,b in ((0,0),(2,3),(3,2),(12,19)):
            rows,times = measure(a,b,mode)
            print(mode, a,b, times, decode(*times,mode), split(rows[-1]))
