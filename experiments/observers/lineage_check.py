"""Cross-check three generations, including every single read fault, in one queue."""
import json
from collections import defaultdict
from itertools import product

from experiments.logic import fibonacci as fib
from experiments.observers import inheritance_check as previous
from experiments.observers import lineage as l
from experiments.observers import researcher_check as batch

READY = (10,14,18,28,28,32,36,46,46,50)
CASES = list(product(range(4),range(4),(False,True),(False,True),(False,True),
                     (False,True),l.POLICIES,(None,0,1)))
WIDTH = 73
MASK = (1<<WIDTH)-1


def reference(a,b,minus,change,audit,late,policy,damage):
    tape,words,record = previous.reference(a,b,minus,change,audit,damage)
    current = minus ^ change ^ late
    blind = (a|b)&1 == 0
    verified = not blind or audit or damage is not None
    active = blind and (policy=='always' or (policy=='origin' and not verified))
    received = words[5][:2]
    law = ('01' if current else '10') if active or not blind else received
    words += [received+words[2][2:]+str(int(verified))+str(int(damage is not None)),
              '10'+str(a//2)+str(b//2) if blind else '0'+str(int(current))+'00',
              str(int(active)),law+str(int(law!=received))+'0']
    values = []
    for i in range(18):
        if active and i in (10,16):
            a ^= 1
        values.append(str(b//2))
        a,b = b,(b-a if current else a+b)%4
        tape.append((a,b,current))
    return tape,words,record[:36]+''.join(values)+record[36:]


def packed(m):
    # The common prefix of each queue is independent of the optional fault pulse.
    slots = []
    for j,args in enumerate(CASES):
        clean = m.start(*args)
        split = len(clean)-int(args[5])-int(args[6]!='trust')
        for i,edge in enumerate(clean[:split]):
            if i>=len(slots):
                slots.append({})
            slots[i][edge] = slots[i].get(edge,0) | MASK<<(j*WIDTH)
        for k in range(WIDTH):
            tail = m.start(*args,k-1)[split:] if k else clean[split:]
            for i,edge in enumerate(tail,split):
                if i>=len(slots):
                    slots.append({})
                slots[i][edge] = slots[i].get(edge,0) | 1<<(j*WIDTH+k)
    return slots


class Reverse:
    def __init__(self,table):
        self.table = table

    def __getitem__(self,edge):
        return self.table[edge][::-1]


def verify(m):
    initial = packed(m)
    slots = initial.copy()
    refs = [reference(*args) for args in CASES]
    at = len(m.readers)+len(m.outputs)
    for step in range(1,l.STEPS+1):
        batch.advance(m.forward,slots,l.TICK)
        for j,(tape,words,_) in enumerate(refs):
            a,b,r = tape[step-1]
            edges = fib.encode(m.edges,a,b)+[row[fib.LANES+int(r)] for row in m.edges]
            for i,edge in enumerate(edges,at+len(m.slots)):
                if slots[i].get(edge,0)>>(j*WIDTH)&MASK != MASK:
                    raise ValueError(('tape',step,CASES[j]))
            if step not in READY and step!=l.STEPS:
                continue
            i = len(m.readers)
            for (name,n),word,ready in zip(l.REG,words,READY):
                for k,bit in enumerate(word if step>=ready else '0'*n):
                    edge = tuple(l.h.rail(name,k,t,m.span).replace('.1.','.'+bit+'.')
                                 for t in (step*l.TICK-1,step*l.TICK))
                    if slots[i].get(edge,0)>>(j*WIDTH)&MASK != MASK:
                        raise ValueError(('register',step,name,k,CASES[j]))
                    i+=1
        if step%6==0:
            print('step',step,flush=True)
    for j,(_,_,record) in enumerate(refs):
        for i,bit in enumerate(record):
            for value,edge in enumerate(m.slots[i]):
                expected = 2<<i
                if value==int(bit):
                    expected ^= MASK
                if slots[at+i].get(edge,0)>>(j*WIDTH)&MASK != expected:
                    raise ValueError(('history',CASES[j],i))
    inverse = batch.invert(slots)
    batch.advance(Reverse(m.forward),inverse,m.span,reverse=True)
    if batch.invert(inverse)!=initial:
        raise ValueError('Full inverse failed')
    return refs


def summary(refs):
    groups = []
    for policy,late,broken in product(l.POLICIES,(False,True),(False,True)):
        rows = [ref for args,ref in zip(CASES,refs)
                if (args[6],args[5],args[7] is not None)==(policy,late,broken)]
        groups.append(dict(policy=policy,late=late,damage=broken,cases=len(rows)*WIDTH,
                           probes=sum(w[8]=='1' for _,w,_ in rows)*WIDTH,
                           stale=sum((w[-1][1]=='1')!=t[-1][-1] for t,w,_ in rows)*WIDTH))
    return groups


def equal_budget(refs):
    """Give the unlabelled receiver even the full start, but no private history."""
    rows = []
    for late in (False,True):
        groups = defaultdict(list)
        used = errors = baseline = baseline_used = 0
        for args,(tape,w,_) in zip(CASES,refs):
            a,b,_,_,_,switched,policy,damage = args
            if damage is not None or switched!=late or policy!='origin' or (a|b)&1:
                continue
            stale = (w[6][1]=='1') != tape[-1][-1]
            groups[a,b,w[6][:2]].append(stale)
            used += w[8]=='1'
            errors += (w[9][1]=='1') != tape[-1][-1]
            # A tag-free rule achieving the bound. A is recoverable on even starts.
            baseline_used += a==0
            baseline += a!=0 and stale
        wrong = 3 if late else 1
        if len(groups)!=8 or any(len(g)!=4 or sum(g)!=wrong for g in groups.values()):
            raise ValueError('Nonuniform uncertainty')
        if used!=baseline_used or 4*baseline!=(32-used)*wrong:
            raise ValueError('Unmatched intervention budget')
        rows.append(dict(late=late,blind=32*WIDTH,probes=used*WIDTH,
                         unlabelled=baseline*WIDTH,labelled=errors*WIDTH))
    return rows


def main():
    m = l.Lineage()
    refs = verify(m)
    stats = dict(cases=len(CASES)*WIDTH,nodes=len(m.graph),degree=max(map(len,m.graph.values())),
                 sweeps=m.span,groups=summary(refs),equal_budget=equal_budget(refs))
    print(stats)
    l.DATA.write_text(json.dumps(stats,indent=2)+'\n',encoding='utf-8')
    # One verified trajectory per group of 73 possible reading histories.
    catalog = {}
    for args,(tape,words,record) in zip(CASES,refs):
        path = ''.join(str(a)+str(b) for a,b,_ in tape)
        catalog[l.key(*args)] = [path,words,record]
    l.CATALOG.write_text(json.dumps(catalog,separators=(',',':'))+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
