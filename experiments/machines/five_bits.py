"""R577–583, R589, R592. Single-read and repeated-input programs.

Truth table t[x] is the output for the binary expansion of x, with
argument 0 on the left. The hex masks use bit x as the coefficient.
Widths count reachable logical states at instruction boundaries.
"""
from functools import lru_cache
from itertools import permutations, product

from experiments.machines.boolean_program import Letter, instructions
from experiments.signals.read_bound import require

HARD = ('0673ead2','067ad198','067ad398')


def from_hex(mask):
    if type(mask) is not str or len(mask)!=8 or set(mask)-set('0123456789abcdefABCDEF'):
        raise ValueError('Нужно восемь шестнадцатеричных цифр.')
    return format(int(mask,16),'032b')[::-1]


def verify(names, t):
    if (type(names) is not str or not 1<=len(names)<=8 or len(names)!=len(set(names))
        or type(t) is not str or len(t)!=2**len(names) or set(t)-set('01')):
        raise ValueError('Проверьте имена входов и таблицу истинности.')


def reorder(names, t, order):
    """Index the same truth table by the new order, not by the seed layout."""
    weights = [1<<(len(names)-names.index(c)-1) for c in order]
    return ''.join(t[sum(x*y for x,y in zip(bits,weights))]
                   for bits in product((0,1),repeat=len(names)))


def parts(t, count):
    size = len(t)//count
    return tuple(t[j:j+size] for j in range(0,len(t),size))


def profile(names,t,order):
    w = reorder(names,t,order)
    return tuple(len(set(parts(w,1<<k))) for k in range(len(names)+1))


@lru_cache(maxsize=256)
def optimum(names,t):
    """DP on subsets. Relabeling processed or future bits does not change rank."""
    verify(names,t)
    n = len(names)
    best = {0:(1,'')}
    for s in range(1,1<<n):
        done = ''.join(v for i,v in enumerate(names) if s>>i&1)
        rest = ''.join(v for v in names if v not in done)
        width = len(set(parts(reorder(names,t,done+rest),1<<len(done))))
        before,order = min((best[s^(1<<j)][0],best[s^(1<<j)][1]+x)
                           for j,x in enumerate(names) if s>>j&1)
        best[s] = max(before,width),order
    return best[(1<<n)-1]


def _gate(x, a, b):
    def pad(v):
        assert len(v)<=7
        return ''.join(map(str,v)).ljust(7,'0')
    return Letter(x,pad(a),pad(b))


def once(names,t,order=None):
    """Compile the quotient by equality of the remaining truth tables."""
    width,preferred = optimum(names,t)
    if order is None:
        order = preferred
    if type(order) is not str or sorted(order)!=sorted(names):
        raise ValueError('Порядок должен включать каждый аргумент ровно один раз.')
    widths = profile(names,t,order)
    if max(widths)>7:
        raise ValueError('В этом порядке нужно восемь или более состояний.')
    rows = (reorder(names,t,order),)
    program = []
    for i,x in enumerate(order):
        pairs = [parts(r,2) for r in rows]
        rows = (('0','1') if i+1==len(order) else
                tuple(sorted({r for pair in pairs for r in pair})))
        program.append(_gate(x,*([rows.index(p[j]) for p in pairs] for j in (0,1))))
    return tuple(program)


def _mapping(rows,width):
    """Fit the two sets of residuals (z=0, z=1) into a common alphabet."""
    u,v = (tuple(sorted(set(r))) for r in rows)
    # By symmetry the first list occupies 0,1,... . The other may use
    # any distinct positions, including previously unused slots.
    for indices in permutations(range(width),len(v)):
        locations = (dict(zip(u,range(len(u)))),dict(zip(v,indices)))
        slots = [[None,None] for _ in range(width)]
        for z,side in enumerate(locations):
            for w,j in side.items():
                slots[j][z] = parts(w,2)
        requests = [[tuple(x[c] if x is not None else None for x in slot)
                     for slot in slots] for c in (0,1)]
        want = {t for r in requests for t in r if None not in t}
        missing = [sorted({t[z] for r in requests for t in r if t[z] is not None}
                          -{t[z] for t in want}) for z in range(2)]
        extra = max(map(len,missing))
        if len(want)+extra>width:
            continue
        for line in missing:
            line.extend(['00']*(extra-len(line)))
        codes = sorted(want)+list(zip(*missing))
        def resolve(p):
            return next(i for i,t in enumerate(codes)
                        if all(x is None or x==y for x,y in zip(p,t)))
        c_actions = [[resolve(r) for r in q] for q in requests]
        z_actions = [[locations[z][w] for w in rows[z]] for z in range(2)]
        return z_actions,c_actions,codes
    return None


@lru_cache(maxsize=256)
def repeat(names,t):
    """One variable twice, all others once. At most five states suffice.

    For single-read width >4 the search also decides if width four
    suffices. For easier tables use once() directly when minimizing length.
    """
    verify(names,t)
    if len(names)!=5:
        raise ValueError('Нужны ровно пять аргументов.')
    for width in (4,5):
        for z,c,d in permutations(names,3):
            a,b = (x for x in names if x not in (z,c,d))
            table = reorder(names,t,z+a+b+c+d)
            rows = tuple(parts(h,4) for h in parts(table,2))
            fit = _mapping(rows,width)
            if fit is None:
                continue
            z_actions,c_actions,codes = fit
            # At the penultimate step store the two values on d in a
            # two-bit state. Select the right one on reading z again.
            d_actions = [[2*int(u[j])+int(v[j]) for u,v in codes] for j in (0,1)]
            program = (
                _gate(a,[0],[1]), _gate(b,[0,2],[1,3]),
                _gate(z,*z_actions), _gate(c,*c_actions), _gate(d,*d_actions),
                _gate(z,[0,0,1,1],[0,1,0,1]),
            )
            widths = check_program(names,t,program)
            require(max(widths)<=width)
            return program
    raise ArithmeticError('No five-state program')


def check_program(names,t,program):
    """Exhaust inputs, measuring only reachable states, with correlated repeats."""
    verify(names,t)
    levels = [{0}]+[set() for _ in program]
    for i,bits in enumerate(product((0,1),repeat=len(names))):
        state = 0
        for j,f in enumerate(instructions(program,dict(zip(names,bits)))):
            state = int(f[state])
            levels[j+1].add(state)
        require(state==int(t[i]))
    return tuple(map(len,levels))


def short(names,t):
    """For five inputs, shortest number of reads when every input must appear."""
    w,order = optimum(names,t)
    return repeat(names,t) if w>7 and len(names)==5 else once(names,t,order)



RING = '930b51de'


def ring(bits):
    """Five equal sites. The answer depends only on occupancy and adjacency."""
    if type(bits) is not str or len(bits)!=5 or set(bits)-set('01'):
        raise ValueError('Нужно задать пять клеток кольца.')
    n = bits.count('1')
    edges = sum(a==b=='1' for a,b in zip(bits,bits[1:]+bits[:1]))
    return (n+edges+(n>=4))%2


@lru_cache(maxsize=256)
def four(names,t):
    """Shortest program on at most four states, visiting every one of five inputs.

    If two extra reads are necessary, try a,b,z,c,d,c,z. At z and c we
    permute the four states. The two-bit argument (c,z) distinguishes up
    to four residual tables after d. See FIVE_BITS.md for completeness.
    """
    verify(names,t)
    if len(names)!=5:
        raise ValueError('Нужны ровно пять аргументов.')
    if optimum(names,t)[0]<=4:
        return once(names,t)
    p = repeat(names,t)
    if max(check_program(names,t,p))<=4:
        return p
    for z,c,d in permutations(names,3):
        a,b = (x for x in names if x not in (z,c,d))
        binary = reorder(names,t,z+c+a+b+d)
        identity = tuple(range(4))
        for v in permutations(identity):
            # For z=0 a state i represents prefix i. For z=1 the
            # same state represents prefix v[i].
            rows = [[tuple(binary[8*l+2*i+u]+binary[16+8*l+2*v[i]+u]
                           for u in (0,1)) for i in identity] for l in (0,1)]
            for q in permutations(identity):
                want = [[rows[0][i][u]+rows[1][q[i]][u]
                         for i in identity] for u in (0,1)]
                codes = sorted(set(want[0]+want[1]))
                if len(codes)>4:
                    continue
                program = (
                    _gate(a,[0],[1]), _gate(b,[0,2],[1,3]),
                    _gate(z,identity,[v.index(i) for i in identity]),
                    _gate(c,identity,[q.index(i) for i in identity]),
                    _gate(d,*([codes.index(x) for x in side] for side in want)),
                    _gate(c,*([int(x[j:j+2],2) for x in codes] for j in (0,2))),
                    _gate(z,[0,0,1,1],[0,1,0,1]),
                )
                require(max(check_program(names,t,program))<=4)
                return program
    raise ArithmeticError('No four-state program')


def neighbors(mask):
    """Widths after changing just one answer, in truth-table order."""
    from_hex(mask)
    return tuple(optimum('ABCDE',from_hex(f'{int(mask,16)^(1<<i):08x}'))[0]
                 for i in range(32))


def orbit(mask):
    """Signed permutations of the arguments and optional output complement."""
    t = from_hex(mask)
    images = set()
    for order in permutations('ABCDE'):
        s = reorder('ABCDE',t,order)
        for flip in range(32):
            y = sum(int(s[x^flip])<<x for x in range(32))
            images.update((y,y^0xffffffff))
    return frozenset(images)


def extreme(t):
    """A local test for maximum single-read width and a type classifier."""
    from itertools import combinations
    verify('ABCDE',t)
    for pair in combinations('ABCDE',2):
        order = ''.join(v for v in 'ABCDE' if v not in pair)+''.join(pair)
        if len(set(parts(reorder('ABCDE',t,order),8)))!=8:
            return 0
    return {16:1,14:2,18:2,15:3,17:3}[t.count('1')]


def geometry():
    orbits = [orbit(m) for m in HARD]
    require(tuple(map(len,orbits))==(384,3840,3840))
    require(int(RING,16) in orbits[0])
    require([sorted({w.bit_count() for w in events}) for events in orbits]
            ==[[16],[14,18],[15,17]])
    distances = tuple(tuple(min((x^int(m,16)).bit_count() for x in orbit_set)
                            for m in HARD) for orbit_set in orbits)
    require(distances==((0,8,7),(8,0,1),(7,1,0)))
    return distances


def representatives():
    for mask in HARD:
        t = from_hex(mask)
        names = 'ABCDE'
        p = repeat(names,t)
        yield mask,optimum(names,t),''.join(l.name for l in p),check_program(names,t,p)


if __name__ == '__main__':
    for x in representatives():
        print(*x)
