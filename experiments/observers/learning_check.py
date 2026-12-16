"""Bit-parallel verification of every thirteen-bit personal mismatch pattern."""
import json
from itertools import product

from experiments.logic import fibonacci as fib
from experiments.observers import learning as l
from experiments.observers.lineage_check import Reverse
from experiments.observers import researcher_check as batch


def cases():
    for mask in range(1<<l.ROUNDS):
        rows = []
        for i in range(l.ROUNDS):
            bit = lambda offset: mask>>((i+offset)%l.ROUNDS)&1
            r,v = bit(3),bit(6)
            rows.append(((r,v),(r^bit(9),v^bit(0))))
        for explore in (False,True):
            yield rows,explore
    # Cover all four claim pairs and both relay outcomes independently
    # across a deterministic change, including the examples in the lab.
    for pattern in ('0001111111111','1110000000000','0000000000000','1111111111111'):
        for r,v,y,explore in product(range(2),repeat=4):
            yield [((r,v),(r^y,v^int(z))) for z in pattern],bool(explore)


def verify():
    m = l.Learner()
    for v,row in m.graph.items():
        if len(set(row))!=len(row) or any(v not in m.graph[u] for u in row):
            raise ValueError(('wiring',v))
    starts = list(cases())
    initial = batch.pack([m.start(*args) for args in starts])
    slots = initial.copy()
    expected = [l.simulate(rows,'learn' if explore else 'greedy') for rows,explore in starts]
    count = len(starts)
    base = 2+9*l.ROUNDS
    for i in range(l.ROUNDS):
        batch.advance(m.forward,slots,l.ROUND)
        for k,source in enumerate(m.sources):
            for j,edge in enumerate(fib.encode(source,0,0)):
                if slots[base+7*k+j]!={edge:(1<<count)-1}:
                    raise ValueError(('tape',k,i,j))
            for col in (0,1):
                bits = slots[base+7*k+5+col]
                for n,(rows,_) in enumerate(starts):
                    if not bits.get(source[col][fib.LANES+rows[i][1][k]],0)>>n&1:
                        raise ValueError(('mode',k,i,n))
        print('round',i+1,flush=True)
    for n,q in enumerate(batch.unpack(slots[:base],count)):
        if m.read(q)!=expected[n]:
            raise ValueError(('mismatch',n,m.read(q),expected[n]))
    back = batch.invert(slots)
    batch.advance(Reverse(m.forward),back,l.SPAN,reverse=True)
    if batch.invert(back)!=initial:
        raise ValueError('Inverse failed')
    return dict(cases=count,patterns=1<<l.ROUNDS,rounds=l.ROUNDS,nodes=len(m.graph),
                degree=max(map(len,m.graph.values())),sweeps=l.SPAN,reversed=count)


if __name__=='__main__':
    data = verify()
    l.DATA.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print(data)
