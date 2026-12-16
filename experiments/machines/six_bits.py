"""R591, R601. Build six-input programs for the seven-state carrier.

The short search is constructive. A failed search is never used as a
lower bound. The split construction works for every truth table.
"""
from functools import lru_cache
from itertools import combinations, permutations

from experiments.machines.boolean_program import Letter
from experiments.machines import five_bits as bits
from experiments.signals.read_bound import require

NAMES = 'ABCDEF'


def from_hex(mask):
    if type(mask) is not str or len(mask)!=16 or set(mask)-set('0123456789abcdefABCDEF'):
        raise ValueError('Нужно шестнадцать шестнадцатеричных цифр.')
    return f'{int(mask,16):064b}'[::-1]


def cuts(t):
    """For each last pair, the number of distinct four-bit continuations."""
    bits.verify(NAMES,t)
    for pair in combinations(NAMES,2):
        prefix = ''.join(v for v in NAMES if v not in pair)
        order = prefix+''.join(pair)
        yield order,bits.profile(NAMES,t,order)[4]


def compatible(t):
    """Choose repeated bit z and last two unrepeated inputs d,e."""
    bits.verify(NAMES,t)
    for z in NAMES:
        for d,e in combinations(NAMES.replace(z,''),2):
            abc = ''.join(v for v in NAMES if v not in (z,d,e))
            rows = bits.reorder(NAMES,t,z+abc+d+e)
            u,v = (bits.parts(h,8) for h in bits.parts(rows,2))
            if len(set(u))<=7 and len(set(v))<=7:
                yield z,abc,d,e,u,v


def _reduce(slots):
    # After the next bit d, one state has to encode a pair of e-functions.
    # An absent row imposes no requirement on its projection.
    requests = [[tuple(x[2*k:2*k+2] if x is not None else None for x in row)
                 for row in slots] for k in (0,1)]
    needed = {x for line in requests for x in line if None not in x}
    if len(needed)>7:
        return None
    missing = [sorted({r[b] for line in requests for r in line if r[b] is not None}
                      -{q[b] for q in needed}) for b in (0,1)]
    extra = max(map(len,missing))
    if len(needed)+extra>7:
        return None
    for line in missing:
        line.extend(['00']*(extra-len(line)))
    codes = sorted(needed)+list(zip(*missing))
    def resolve(x):
        return next(i for i,c in enumerate(codes)
                    if all(a is None or a==b for a,b in zip(x,c)))
    return [[resolve(x) for x in line] for line in requests],codes


def _finish(z,abc,d,e,rows,slots,pack):
    # At z we can use at most seven states for the eight (a,b,z)
    # combinations. Try all three choices of which input c is next.
    d_moves,codes = pack
    e_moves = [[2*int(u[j])+int(v[j]) for u,v in codes] for j in (0,1)]
    labels = [{row[k]:j for j,row in enumerate(slots)} for k in (0,1)]
    for j,c in enumerate(abc[::-1]):
        a,b = abc.replace(c,'')
        steps = [[(labels[k][seq[i]],labels[k][seq[i+(1<<j)]])
                  for i in range(8) if not i>>j&1] for k,seq in enumerate(rows)]
        unique = sorted(set(steps[0]+steps[1]))
        if len(unique)>7:
            continue
        z_moves = [[unique.index(x) for x in line] for line in steps]
        return (
            bits._gate(a,[0],[1]), bits._gate(b,[0,2],[1,3]),
            bits._gate(z,*z_moves), bits._gate(c,*zip(*unique)),
            bits._gate(d,*d_moves), bits._gate(e,*e_moves),
            bits._gate(z,[0,0,1,1],[0,1,0,1]),
        )
    return None


@lru_cache(maxsize=256)
def one_more(t):
    """Try a,b,z,c,d,e,z. One of the allowed normal forms, not assumed universal."""
    for z,abc,d,e,u,v in compatible(t):
        for swap in range(2):
            if swap:
                u,v = (tuple(x[0]+x[2]+x[1]+x[3] for x in s) for s in (u,v))
                d,e = e,d
            left,right = sorted(set(u)),sorted(set(v))
            for locations in permutations(range(7),len(right)):
                slots = [[None,None] for i in range(7)]
                for i,x in enumerate(left):
                    slots[i][0] = x
                for i,x in zip(locations,right):
                    slots[i][1] = x
                pack = _reduce(slots)
                if pack is None:
                    continue
                p = _finish(z,abc,d,e,(u,v),slots,pack)
                if p is not None:
                    bits.check_program(NAMES,t,p)
                    return p
    return None


def _extend(program,initial,offset,last):
    """Carry one or more already decided outcomes through an inactive branch."""
    out = []
    for j,op in enumerate(program):
        def patch(f):
            v = list(f)
            if j==0:
                for k,x in initial.items():
                    v[k] = f[0] if x is None else str(x)
            else:
                for i in range(offset,7):
                    v[i] = str(i)
            if j+1==len(program):
                for i,x in last.items():
                    v[i] = str(x)
            return ''.join(v)
        out.append(Letter(op.name,patch(op.zero),patch(op.one)))
    return out


def split(t,z='A'):
    """Universal construction with <=13 queries, the other five variables twice
    plus at most one extra query per half. Logical states 5 and 6 can store
    the already known result while evaluating the other branch.
    """
    bits.verify(NAMES,t)
    if type(z) is not str or len(z)!=1 or z not in NAMES:
        raise ValueError('Выберите один из шести входов.')
    rest = NAMES.replace(z,'')
    a,b = bits.parts(bits.reorder(NAMES,t,z+rest),2)
    if bits.optimum(rest,a)[0]<=6:
        p = bits.once(rest,a)
    else:
        p = bits.repeat(rest,a)
    if bits.optimum(rest,b)[0]<=5:
        q = bits.once(rest,b)
    else:
        q = bits.repeat(rest,b)
    # State 6 bypasses the first calculation. States 0 and 1 retain its
    # result, if present, and move to 5 and 6 at the start of the second.
    first = _extend(p,{6:6},6,{})
    second = _extend(q,{0:5,1:6,6:None},5,{5:0,6:1})
    script = (bits._gate(z,[0],[6]),*first,*second)
    require(len(script)<=13)
    bits.check_program(NAMES,t,script)
    return script


def program(t):
    if bits.optimum(NAMES,t)[0]<=7:
        return bits.once(NAMES,t)
    return one_more(t) or split(t)


if __name__ == '__main__':
    for mask in ('8562691c389646a0','8566793c3ad64ea0','85767b7c3ede6ea0','4971bb52538fca28'):
        truth = from_hex(mask)
        p = program(truth)
        print(mask,bits.optimum(NAMES,truth),''.join(o.name for o in p),
              bits.check_program(NAMES,truth,p),len(split(truth)))
