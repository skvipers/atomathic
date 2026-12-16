"""R504, R524, R530. Read the spent adder only through its far open edge.

Each candidate query is one fixed binary stream, with no advice from
previous outputs. Its length includes waiting until the receiver knows
the answer. The count of ones does not charge for arbitrary idle periods.
"""
from functools import lru_cache
from itertools import product

from experiments.matter.inverter import sweep
from experiments.machines.pulse_adder import cascade, local
from experiments.signals.read_bound import require

# Four tasks. One section has six distinct residues, including all carries.
# One complete adder includes the cap and has four inputs, with carry-in 0.
PROBES = {
    'bit': ('1111010000','0000100100100000000010000'),
    'section': (
        '11011011101111','1111010000100011','101000010010010011',
        '000011100000110000010','00001110001000000000010000',
        '10000010000000001000000000010000',
    ),
    'sum': ('1101111111111','00101111110111','0001001101000001000000'),
    'operands': ('00101111110111','0001001101000001000000'),
}


def samples(task):
    if task in ('bit','section'):
        words = dict.fromkeys(local(a,b,c)[0] for a,b,c in product(range(2),repeat=3))
        return [(s,int(s[8]) if task=='bit' else i) for i,s in enumerate(words)]
    if task not in ('sum','operands'):
        raise ValueError('Unknown readout task')
    return [(cascade(a,b,1)[1],a+b if task=='sum' else (a,b))
            for a,b in product(range(2),repeat=2)]


def read(s,bits):
    out = []
    for c in bits:
        s,y = sweep(s,int(c))
        out.append(str(y))
    return ''.join(out)


def lookup(task,bits):
    table = {}
    for w,label in samples(task):
        out = read(w,bits)
        if table.setdefault(out,label)!=label:
            return None
    return table


def verify(task):
    """Prove the full Pareto frontier by excluding every strict improvement.

    A pair in the state represents two remaining cases that require different
    answers but have equal output so far. Once the output differs the pair
    disappears forever. Distinct states of the open tape are interned.
    """
    frontier = [(len(w),w.count('1')) for w in PROBES[task]]
    require(all(lookup(task,w) for w in PROBES[task]))
    for (a,b),(x,y) in zip(frontier,frontier[1:]):
        require(a<x and b>y)
    ids = {}
    tapes = []

    def store(s):
        s = s.strip('0')
        if s not in ids:
            ids[s] = len(tapes)
            tapes.append(s)
        return ids[s]

    @lru_cache(None)
    def advance(i,c):
        v,y = sweep(tapes[i],c)
        return store(v),y

    def successor(pairs,c):
        active = []
        for i,j in pairs:
            s,a = advance(i,c)
            t,b = advance(j,c)
            if a!=b:
                continue
            if s==t:
                return None  # equal residues cannot ever give different answers
            active.append((min(s,t),max(s,t)))
        return tuple(sorted(set(active)))

    inputs = samples(task)
    root = tuple((store(x),store(y)) for k,(x,u) in enumerate(inputs)
                 for y,v in inputs[k+1:] if u!=v)
    pending = {root:0}
    seen = {}
    t = 0
    while pending:
        t += 1
        limit = min((k for stop,k in frontier if stop<=t),default=t+1)
        next_layer = {}
        for state,cost in pending.items():
            for c in (0,1):
                k = cost+c
                if k>=limit:
                    continue
                new = successor(state,c)
                if new is None:
                    continue
                require(new, 'A strictly better fixed query exists')
                if k<seen.get(new,k+1):
                    next_layer[new] = k
                    seen[new] = k
        pending = next_layer
    advance.cache_clear()
    return tuple(frontier),len(seen),t


if __name__ == '__main__':
    for name in PROBES:
        print(name, verify(name))
