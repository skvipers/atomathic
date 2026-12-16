"""An AND feeding an inverter in the 31128803 pair automaton."""
from functools import lru_cache

from experiments.matter import catalyst
from experiments.matter import m_link

CLOCK = '00101110010011001001001111101111101111'
REFERENCES = (314,402,461,511)
CYCLE = ('2','21','221','202','2121','2202')


@lru_cache(maxsize=16384)
def sweep(state,signal):
    """Update a light-cone diagonal u. Each character is a rightward input
    at successive v. The last leftward output enters the next device."""
    right = []
    for value in state:
        signal,next_value = m_link.RULE[3*int(value)+signal]
        right.append(str(next_value))
    if signal==2:  # first empty pair beyond this state: 02 -> 01
        right.append('1')
        signal = 0
    return ''.join(right).rstrip('0'),signal


@lru_cache(maxsize=16384)
def slot(state,mask):
    """Ten consecutive diagonals, signals packed least significant first."""
    outgoing = 0
    for i in range(10):
        state,b = sweep(state,(mask>>i)&1)
        outgoing |= b<<i
    return state,outgoing


def feed(state,positions,length=530):
    outputs = []
    for u in range(length):
        state,out = sweep(state,int(u in positions))
        if out:
            outputs.append(u)
    return state,tuple(outputs)


def certificate(pair):
    message = m_link.encode(pair)+CLOCK
    middle,signals = feed('2202',{10*i for i,b in enumerate(message) if b=='1'})
    last,outputs = feed('221',signals)
    return middle,signals,last,outputs


def find_clock():
    """Bounded breadth-first search after the 15-bit AND block.
    Keep the relative delay of the two possible inverter states."""
    pending = {}
    for phase in CYCLE:
        a,_ = feed(phase,(),150)
        b,_ = feed(phase,(31,),150)
        pending['2202',a,b,0] = (phase,'')
    seen = set(pending)
    for _ in range(38):
        following = {}
        for (middle,a,b,emitted),(start,word) in pending.items():
            for bit in (0,1):
                m,signals = slot(middle,bit)
                x,o = slot(a,signals)
                y,p = slot(b,signals)
                total = emitted+o.bit_count()
                if p or total>1 or not m or not x or not y:
                    continue
                m = m.lstrip('0')
                delay = min(len(x)-len(x.lstrip('0')),len(y)-len(y.lstrip('0')))
                key = (m,x[delay:],y[delay:],total)
                if key in seen or len(m)>12 or max(len(x),len(y))>20:
                    continue
                if total and x==y and m=='2202' and x.lstrip('0')==start:
                    return start,word+str(bit)
                seen.add(key)
                following[key] = (start,word+str(bit))
        pending = following
    raise RuntimeError('No common clock within search bounds')


def layout(operands,control=False):
    """All coordinates are fixed before t=0. No external signal injection."""
    k = len(operands)
    left_gap = 78+60*(k-1)
    right_gap = 124+108*(k-1)
    start = 20+(left_gap+right_gap)//2
    word = ''.join(m_link.encode(p)+CLOCK for p in operands)
    inputs = catalyst.setup('bits',word,1)[0]
    pair = '1000000001'
    seed = (('0'*10 if control else pair)+'0'*(left_gap-10)
            +pair+'0'*(right_gap-10)+catalyst.starting_word(inputs))
    return seed,start,word


def free_m(phase, start, h=0, epoch=0):
    """Horizontal slice of a single freely moving M."""
    row = {}
    for j in range(4):
        v = start+j
        cells = CYCLE[(phase+h-v-epoch) % 6].ljust(4, '0')
        pulse = 0
        for c in cells[:j]:
            pulse = m_link.RULE[3*int(c)+pulse][0]
        if cells[j] != '0':
            row[h-2*v] = int(cells[j])
        if pulse:
            row[h-2*v+1] = pulse
    return row


def frames(seed,end):
    """Direct sparse open-tape simulation. Output only occupied cells."""
    row = {x:int(v) for x,v in enumerate(seed) if v!='0'}
    yield row
    for h in range(end):
        new = {}
        for x in {i-((i-h)&1) for i in row}:
            a,b = m_link.RULE[3*row.get(x,0)+row.get(x+1,0)]
            if a:
                new[x]=a
            if b:
                new[x+1]=b
        yield new
        row = new


def experiment(first='00',second=None,control=False,refs=4):
    if (type(control)!=bool or type(refs)!=int or refs not in (0,2,4)
            or (second is not None and second not in m_link.PAIRS)):
        raise ValueError('Проверьте параметры инвертора.')
    if first in ('0','1') and second is None and not control:
        start = 1
        word = first
        positions = [2*(start+u)+1 for u in REFERENCES[:refs]]
        if first=='1':
            positions.append(2*(start+31)+1)
        seed = catalyst.starting_word(positions) if positions else '1000000001'
    elif first in m_link.PAIRS and refs==4:
        seed,start,word = layout([first,second] if second else [first],control)
    else:
        raise ValueError('Выберите вход НЕ или пару битов для И-НЕ.')
    count = 2 if second else 1
    end = start+534*count
    rows = list(frames(seed,end))
    read = [2*start+807+1060*i-end for i in range(count)]
    lo = min(min(read),0)
    hi = max(len(seed)-1,max(read),max(max(row,default=0) for row in rows))
    return dict(code=catalyst.CODE,seed=seed,word=word,origin=lo,width=hi-lo+1,
                rows=[[[x-lo,v] for x,v in row.items()] for row in rows],
                slots=[x-lo for x in read],outputs=[x-lo for x in read if rows[-1].get(x)==1],
                starts=[start+408+534*i for i in range(count)],
                result=''.join(str(rows[-1].get(x,0)) for x in read),contact=start+31)
