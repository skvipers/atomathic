"""R281–283. Joint recovery of M, with no internal binary channel assumed."""
from collections import defaultdict
from functools import lru_cache
from itertools import product

from experiments.paths import CERTIFICATES
from experiments.matter import inverter
from experiments.matter import run_bound as rb

Z = rb.ZERO
PHASES = inverter.CYCLE
TILES = tuple(s.ljust(4,'0') for s in PHASES)


def pair(first, gap, second):
    return PHASES[first].ljust(gap,'0')+PHASES[second]


def split(word):
    """Recognize a silent packing, keeping all offsets including translation."""
    nodes = []
    pos = 0
    while pos<len(word):
        if word[pos]=='0':
            pos += 1
            continue
        block = word[pos:pos+4].rstrip('0')
        if block not in PHASES:
            return None
        nodes.append((pos,PHASES.index(block)))
        pos += 4
    return nodes


def read_certificate(name='collective_weights.txt'):
    lines = (CERTIFICATES / name).read_text('ascii').splitlines()
    amount = int(lines[0])
    if amount<=0:
        raise ArithmeticError('No strict increment')
    p,f = defaultdict(int),defaultdict(int)
    for line in lines[1:]:
        kind,s,x,value = line.split()
        table = {'p':p,'f':f}[kind]
        if (s,x) in table or len(s)+len(x)!=12 or len(s)!=(6 if kind=='p' else 5):
            raise ValueError('Invalid certificate key')
        table[s,x] = int(value)
    return amount,p,f


def boundaries(include_units=False):
    """All six-column windows in arbitrary packings, including internal cuts."""
    alphabet = ('0','1',*TILES) if include_units else ('0',*TILES)
    def extend(s,x):
        if len(s)>=6:
            yield s[:6],x
        else:
            for tile in alphabet:
                yield from extend(s+tile,x)

    roots = set(extend('',Z))
    for i,tile in enumerate(TILES):
        x = Z
        for j,c in enumerate(tile):
            state,x = rb.column(int(c),x)
            if state!=int(c):
                raise ArithmeticError('Silent tile changed')
            if j<3:
                roots.update(extend(tile[j+1:],x))
        if x!=Z or inverter.sweep(PHASES[i],0)!=(PHASES[(i+1)%6],0):
            raise ArithmeticError('Unexpected free cycle')
    return roots


def neutral_columns():
    weight = rb.weights()
    h,_ = rb.build_potential(weight)
    lookup = {}
    for c in '012':
        for digits in product('012',repeat=7):
            x = ''.join(digits)
            before,_ = rb.column(int(c),x[:6])
            after,y = rb.column(int(c),x)
            loss = (weight[int(x,3)]-weight[int(y,3)]
                    +h[x[1:],y[1:],after]-h[x[:6],y[:6],before])
            if not loss:
                lookup[c,x] = str(rb.RULE[3*int(c)+int(x[0])][1]),y
    return lookup


def through(edges, starts, u, v):
    """Remove edges that cannot lie on any directed walk between boundaries."""
    def reach(a,b):
        graph = defaultdict(set)
        for edge in edges:
            graph[edge[a]].add(edge[b])
        reached = set(starts)
        todo = list(starts)
        for x in todo:
            for y in graph[x]-reached:
                reached.add(y)
                todo.append(y)
        return reached

    left,right = reach(u,v),reach(v,u)
    return [edge for edge in edges if edge[u] in left and edge[v] in right]


def windows(include_units=False):
    """Overapproximate all neutral 6-by-7 rectangles. Never bound packet length."""
    columns = neutral_columns()
    roots = boundaries(include_units)
    edges = []
    todo = list(roots)
    seen = set(roots)
    for old in todo:
        s,past = old
        for b in '012':
            x = past+b
            y = x
            updated = ''
            for c in s:
                change = columns.get((c,y))
                if change is None:
                    break
                state,y = change
                updated += state
            else:
                new = updated,x[1:]
                if new not in seen:
                    seen.add(new)
                    todo.append(new)
                # The adjacent rectangle starts one column farther along v.
                edges.append((old,new,(s[:-1],x),(s[1:],columns[s[0],x][1])))
    horizontal = {('00000',''.join(bits)) for bits in product('01',repeat=7)}
    edges = through(edges,roots,0,1)
    while True:
        count = len(edges)
        edges = through(edges,horizontal,2,3)
        edges = through(edges,roots,0,1)
        if len(edges)==count:
            return edges


def score(word, p):
    """Spatial sum for a silent packing. Subtract the empty background."""
    s = '0'*5+word+'0'*10
    x,total = Z,0
    for i,c in enumerate(s[:-5]):
        total += p[s[i:i+6],x]-p[Z,Z]
        _,x = rb.column(int(c),x)
    return total


def verify(certificate=None, include_units=False):
    rb.verify()
    name = 'mixed_weights.txt' if include_units else 'collective_weights.txt'
    amount,p,f = certificate if certificate is not None else read_certificate(name)
    if amount<=0 or any(f['00000',''.join(bits)] for bits in product('01',repeat=7)):
        raise ArithmeticError('Invalid boundary')
    edges = windows(include_units)
    for old,new,left,right in edges:
        s,x = old[0],left[1]
        event = x==Z+'1' and s[:2]=='00' and s[2:] in TILES
        if p[new]-p[old]+f[left]-f[right]<amount*event:
            raise ArithmeticError('Invalid collective inequality')
    roots = boundaries(include_units)
    return dict(boundaries=len(roots),windows=len(edges),increment=amount,
                min_term=min(p[k]-p[Z,Z] for k in roots),
                max_term=max(p[k]-p[Z,Z] for k in roots))


def verify_pairs():
    """Separate exact classification of the two-M endpoints for any initial gap."""
    weight = rb.weights()
    h,_ = rb.build_potential(weight)

    @lru_cache(None)
    def section(s,w):
        total = 0
        for c in s+'0'*7:
            a,y = rb.column(int(c),w)
            total += h[w,y,a]
            w = y
        return total,w

    def change(state,b):
        s,w = state
        a,_ = inverter.sweep(s,int(w[0]))
        v = w[1:]+b
        a = a.lstrip('0')
        left,y = section(s,w)
        right,z = section(a,v)
        loss = weight[int(w+b,3)]-weight[int(y+z[-1],3)]+right-left
        if loss<0 or y[1:]!=z[:5]:
            raise ArithmeticError('Invalid history')
        if loss==0:
            return a,v

    def close(initial):
        todo = list(initial)
        seen = set(initial)
        edges = []
        for state in todo:
            for b in '01':
                nxt = change(state,b)
                if nxt is None:
                    continue
                edges.append((state,nxt))
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen,edges

    def first(words):
        return {target for s in words if (target:=change((s,Z),'1')) is not None}

    # Outside the first 12 columns, the second M is still in free flight.
    isolated,transitions = close({(s,Z) for s in PHASES})
    for s,w in isolated:
        if len(s)>5 or inverter.sweep(s,int(w[0]))[1]:
            raise ArithmeticError('Separation failed')
        for b in '01':
            stream = w+b
            for c in s.ljust(12,'0'):
                _,stream = rb.column(int(c),stream)
            if '2' in stream:
                raise ArithmeticError('Nonbinary distant boundary')
        if w==Z and not (s in PHASES or s.startswith('1')):
            raise ArithmeticError('Unexpected isolated endpoint')
    starts = first(pair(i,d,j) for i,j in product(range(6),repeat=2) for d in range(4,12))
    for (s,w),(t,v) in transitions:
        raw = inverter.sweep(s,int(w[0]))[0]
        shift = len(raw)-len(t)
        if shift>1 or not t:
            raise ArithmeticError('Unexpected drift')
        if shift:
            starts.update((t.ljust(11,'0')+phase,v) for phase in PHASES)

    reached,edges = close(starts)
    def pairs(states):
        return {s for s,w in states if w==Z and len(split(s) or ())==2}
    sync = {pair(i,4,i) for i in range(6)}
    again,_ = close(first(sync))
    if pairs(reached)!=sync or pairs(again):
        raise ArithmeticError('Unexpected lossless pair transition')
    return dict(starts=len(starts),states=len(reached),edges=len(edges),synchronized=len(again))


if __name__=='__main__':
    print(verify())
    print(verify_pairs())
