"""Exhaustive grouped queue simulation with an independent arithmetic reference."""
from itertools import product,combinations
import json

from experiments.logic import branch
from experiments.logic import fibonacci as fib
from experiments.observers import inheritance as h
from experiments.observers import researcher_check as batch
from experiments.observers import witness


def distances(size):
    rows = [(a,b,r,witness.signals(2,a,b,size,r)[0])
            for a,b,r in product(range(4),range(4),range(2)) if (a|b)&1]
    full,tag = size+1,size+1
    for (a,b,r,u),(x,y,s,v) in combinations(rows,2):
        if r==s or (a^x)&1 or (b^y)&1:
            continue
        d = sum(i!=j for i,j in zip(u,v))
        if (a,b)==(x,y):
            full = min(full,d)
        tag = min(tag,d)
    return full,tag


def reference(a,b,minus,change,audit,damage):
    blind = (a|b)&1==0
    retry = blind and (audit or damage is not None)
    old = '01' if minus else '10'
    mail = list(old)
    if damage is not None:
        mail[damage] = str(1-int(mail[damage]))
    sent = ''.join(mail)+str(a%2)+str(b%2)
    current = minus ^ change
    result = minus if blind and not retry else current
    plan = f'{int(blind)}{int(minus and not blind)}{a:02b}{b:02b}'
    final = ('01' if result else '10')+str(int(change and damage is None and (not blind or retry)))+str(int(damage is not None))
    fresh = '10'+str(a//2)+str(b//2) if blind else '0'+str(int(current))+'00'
    tape,values = [],[]
    for t in range(h.STEPS):
        r = minus if t<h.HALF else current
        if (blind and t in (10,16)) or (retry and t in (28,34)):
            a ^= 1
        values.append(b)
        a,b = b,(b-a if r else b+a)%4
        tape.append((a,b,r))
    record = ''.join(str(v//2) for v in values)+''.join(str(v%2) for v in values[:h.HALF])
    return tape,[plan,old,sent,fresh,str(int(retry)),final],record


def check(machine):
    cases = list(product(range(4),range(4),(False,True),(False,True),(False,True),(None,0,1)))
    faults = [None,*range(h.NSLOTS)]
    runs = [(*args,fault) for args in cases for fault in faults]
    initial = batch.pack([machine.start(*args) for args in runs])
    slots = [slot.copy() for slot in initial]
    refs = [reference(*args) for args in cases]
    width = len(faults)
    # Compare every register and tape edge for the entire block of fault positions.
    mask = (1<<width)-1
    for step in range(1,h.STEPS+1):
        batch.advance(machine.forward,slots,h.TICK)
        for j,(tape,registers,_) in enumerate(refs):
            a,b,r = tape[step-1]
            edges = fib.encode(machine.edges,a,b)+[row[fib.LANES+int(r)] for row in machine.edges]
            for slot,edge in zip(slots[h.NREAD+len(machine.outputs)+h.NSLOTS:],edges):
                if (slot.get(edge,0)>>(j*width))&mask != mask:
                    raise ValueError(('tape',cases[j],step))
            offset = h.NREAD
            for (name,_),word,ready in zip(h.REG,registers,(10,14,18,28,28,32)):
                for i,bit in enumerate(word):
                    if step<ready:
                        bit='0'
                    edge = tuple(h.rail(name,i,t).replace('.1.','.'+bit+'.')
                                 for t in (step*h.TICK-1,step*h.TICK))
                    if (slots[offset].get(edge,0)>>(j*width))&mask != mask:
                        raise ValueError(('register',cases[j],step,offset,bit))
                    offset+=1
    for j,(_,_,record) in enumerate(refs):
        for i,bit in enumerate(record):
            at = h.NREAD+len(machine.outputs)+i
            correct = slots[at].get(machine.slots[i][int(bit)],0)
            wrong = slots[at].get(machine.slots[i][1-int(bit)],0)
            if ((correct>>(j*width))&mask)!=mask^(2<<i) or ((wrong>>(j*width))&mask)!=2<<i:
                raise ValueError(('history',cases[j],i))
    inverse = batch.invert(slots)
    batch.advance(branch.turn_table(machine.graph,reverse=True),inverse,h.SPAN,reverse=True)
    if batch.invert(inverse)!=initial:
        raise ValueError('Reverse failed')
    groups = []
    for audit,broken,change in product((False,True),repeat=3):
        group = [reg for args,(_,reg,_) in zip(cases,refs)
                 if (args[4],args[5] is not None,args[3]) == (audit,broken,change)]
        groups.append(dict(audit=audit,damage=broken,change=change,cases=len(group)*width,
                           repeated=sum(reg[4]=='1' for reg in group)*width,
                           detected=sum(reg[5][2]=='1' for reg in group)*width,
                           stale=sum((reg[5][:2]==reg[1])==change for reg in group)*width))
    return dict(cases=len(runs),reversed=len(runs),groups=groups,
                distances=[distances(k) for k in range(1,11)],
                nodes=len(machine.graph),sweeps=h.SPAN,degree=max(map(len,machine.graph.values())))


if __name__=='__main__':
    data=check(h.Inheritance())
    h.DATA.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print(data)
