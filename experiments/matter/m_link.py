"""Two copies of the travelling pattern M on the same open tape."""
from functools import lru_cache
from itertools import product

from experiments.matter import catalyst
from experiments.matter import chemistry

RULE = chemistry.pairs(chemistry.MOLECULE)
PHASES = ('2222','11022','20122','222222','1101022','2100122')
PAIRS = ('00','01','10','11')
FIRST = ('10','01')
SECOND = ('1011101110110','1110011110110')


def encode(pair):
    return FIRST[int(pair[0])]+SECOND[int(pair[1])]


@lru_cache(maxsize=16384)
def advance(state,bit):
    """Receiver in coordinates x-h <= 0. Supply x-h = 1 for one slot.
    Return the residue and x+h of departing units relative to the slot."""
    row = bytes(map(int,state+bit))
    row = bytes(len(row)%2)+row
    for _ in range(10):
        row = b'\0'+chemistry.apply_pairs(RULE,row)+b'\0'
    row = row[:-1].lstrip(b'\0')
    signals = []
    # A leftmost single 1 on the right of an active pair escapes forever.
    while row and row[0]==1 and len(row)%2==0:
        signals.append(21-len(row))
        row = row[1:].lstrip(b'\0')
    return ''.join(map(str,row)),tuple(signals)


def process(state,bits):
    signals = []
    for i,bit in enumerate(bits):
        state,out = advance(state,bit)
        signals.extend(x+20*i for x in out)
    return state,tuple(signals)


def clean_resets():
    """Exhaust the reachable tuples under common suffixes with no new outputs."""
    initial = tuple(process('11022',p)[0] for p in PAIRS)
    pending = {initial:''}
    seen = {}
    while pending:
        states,suffix = pending.popitem()
        if states in seen:
            continue
        seen[states] = suffix
        for bit in '01':
            results = [advance(w,bit) for w in states]
            if not any(out for _,out in results):
                pending[tuple(w for w,_ in results)] = suffix+bit
    return len(seen),[s for ws,s in seen.items() if len(set(ws))==1]


def search_codes():
    """Fix the two first words. Group second words by common final state."""
    groups = {}
    prefixes = [process('20122',part)[0] for part in FIRST]
    for digits in product('01',repeat=13):
        word = ''.join(digits)
        (a,x),(b,y) = [process(s,word) for s in prefixes]
        if a!=b or x or len(y)>1:
            continue
        core = a.rstrip('0')
        delay = len(a)-len(core)
        if (core not in PHASES or delay%2
                or PHASES[(PHASES.index(core)+delay//2)%6]!='20122'):
            continue
        groups.setdefault(a,[[],[]])[len(y)].append(word)
    return {s:v for s,v in groups.items() if all(v)}


def tape(bits,distance,steps,receiver=True):
    inputs = catalyst.setup('bits',bits,1)[0]
    prefix = '1000000001' if receiver else '0'*10
    seed = prefix+'0'*(distance-10)+catalyst.starting_word(inputs)
    return seed,list(catalyst.cells(seed,steps))


def experiment(first='11',second=None,encoded=False,control=False):
    if (first not in PAIRS or (second is not None and second not in PAIRS)
            or type(encoded)!=bool or type(control)!=bool or (second is not None and not encoded)):
        raise ValueError('Выберите два бита для каждой операции.')
    operands = [first] if second is None else [first,second]
    if encoded:
        bits = ''.join(map(encode,operands))
        distance = 40+36*(len(operands)-1)
        contact = 20+distance//2
        end = contact+159*len(operands)
        read = [2*contact+63+300*i-end for i in range(len(operands))]
        starts = [contact+38+159*i for i in range(len(operands))]
    else:
        bits,distance,contact,end = first,38,39,61
        read,starts = [40],[55]
    seed,rows = tape(bits,distance,end,not control)
    lo = min(min(read),min(min(row) for row in rows))
    hi = max(max(row) for row in rows)
    # Keep the same coordinates and read the actual tape even in the control.
    result = ''.join(str(rows[-1].get(x,0)) for x in read)
    return dict(code=catalyst.CODE,seed=seed,word=bits,distance=distance,
                contact=contact,starts=starts,origin=lo,
                result=result,slots=[x-lo for x in read],
                outputs=[x-lo for x in read if rows[-1].get(x)==1],
                rows=[''.join(str(row.get(i,0)) for i in range(lo,hi+1)) for row in rows])


if __name__=='__main__':
    print('Clean suffix search:',clean_resets())
    print('Second operand codes:',search_codes())
