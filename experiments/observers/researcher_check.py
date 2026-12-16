"""Exhaustive forward and reverse check. One bit of a mask per independent run."""
from itertools import product
import json

from experiments.logic import branch
from experiments.observers import researcher as r
from experiments.observers import witness


def pack(queues):
    slots = [{} for _ in range(max(map(len,queues)))]
    for i,queue in enumerate(queues):
        for slot,edge in zip(slots,queue):
            slot[edge] = slot.get(edge,0) | 1<<i
    return slots


def advance(table,slots,rounds,reverse=False):
    """Same ordered port rule as branch.run, grouping cases at equal edges."""
    pos = 0 if reverse else 1
    order = range(len(slots)-1,-1,-1) if reverse else range(len(slots))
    occupied = {}

    def add(j,slot):
        for edge,mask in slot.items():
            row = occupied.setdefault(edge[pos],{})
            row[j] = row[j] | mask if j in row else mask

    for j,slot in enumerate(slots):
        add(j,slot)
    for _ in range(rounds):
        for j in order:
            slot = slots[j]
            for edge in slot:
                occupied[edge[pos]].pop(j,None)
            out = {}
            for edge,mask in slot.items():
                free,hit = table[edge]
                contact = 0
                if free != hit and edge[1] in occupied:
                    for other in occupied[edge[1]].values():
                        contact |= other & mask
                if contact:
                    out[hit] = out[hit] | contact if hit in out else contact
                if contact != mask:
                    remaining = mask ^ contact if contact else mask
                    out[free] = out[free] | remaining if free in out else remaining
            slots[j] = out
            add(j,out)


def unpack(slots,count):
    queues = [[] for _ in range(count)]
    for slot in slots:
        for edge,mask in slot.items():
            while mask:
                bit = mask & -mask
                queues[bit.bit_length()-1].append(edge)
                mask ^= bit
    return queues


def invert(slots):
    return [{(v,u):mask for (u,v),mask in slot.items()} for slot in slots]


def expected(a,b,minus):
    active = (a|b)&1 == 0
    pairs,values = [(a,b)],[]
    for step in range(r.STEPS):
        if active and step in (r.WATCH,r.WATCH+6):
            a ^= 1
        values.append(b)
        a,b = b,(b-a if minus else a+b)%4
        pairs.append((a,b))
    return pairs,''.join(str((b>>k)&1) for k in (1,0) for b in values)


def check(minus):
    m = r.Researcher(minus)
    cases = list(product(range(4),range(4),[None,*range(2*r.STEPS)]))
    initial = [m.start(*args) for args in cases]
    slots = pack(initial)
    refs = {(a,b):expected(a,b,minus) for a,b in product(range(4),repeat=2)}
    active = 0
    for step in range(1,r.STEPS+1):
        advance(m.forward,slots,r.TICK)
        for (a,b,fault),q in zip(cases,unpack(slots,len(cases))):
            pairs,word = refs[a,b]
            probe = (a|b)&1 == 0
            regs = m.registers(q,step)
            if m.pair(q) != pairs[step]:
                raise ValueError(('tape',step,a,b,fault))
            if step >= r.WATCH and (regs['start'] != (a,b) or regs['active'] != probe
                                     or regs['passive'] != (minus and not probe)):
                raise ValueError(('plan',step,a,b,fault))
            if regs['law'] != (('minus' if minus else 'plus') if step >= r.WATCH+4 else None):
                raise ValueError(('memory',step,a,b,fault))
            if step == r.STEPS:
                row = m.read(q)
                if fault is not None:
                    word = word[:fault]+str(1-int(word[fault]))+word[fault+1:]
                if row['high']+row['low'] != word or m.pair(q) != (a,b):
                    raise ValueError(('return',a,b,fault))
                active += probe
    backwards = invert(slots)
    advance(branch.turn_table(m.graph,reverse=True),backwards,r.SPAN,reverse=True)
    if invert(backwards) != pack(initial):
        raise ValueError('Full inverse failed')
    return dict(minus=minus, cases=len(cases), active=active, passive=len(cases)-active,
                reversed=len(cases), nodes=len(m.graph), degree=max(map(len,m.graph.values())),
                pulses=len(initial[0]), sweeps=r.SPAN)


def results():
    signals = [{witness.signals(2,a,b,6,minus)[0] for a,b in product(range(4),repeat=2)}
               for minus in (False,True)]
    if signals[0] != signals[1] or len(signals[0]) != 16:
        raise ValueError('High-bit language mismatch')
    return dict(highWords=sorted(signals[0]), distances=[r.distance(i) for i in range(1,11)],
                probeDistances=[r.distance(i,'probe')[0] for i in range(1,11)],
                pairDistances=[r.distance(i,'pair')[0] for i in range(1,11)],
                runs=[check(False),check(True)])


if __name__ == '__main__':
    data = results()
    r.DATA.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print(data)
