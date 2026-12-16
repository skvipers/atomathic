"""R515, R518–520. A six-state transducer with an output bit at each step.

Every instruction uses six tiles from phase_blocks.txt. It accepts a
single pulse, emits a single pulse and leaves a bit at the same physical
address. The value is occupancy, independently of the color of the cell.
"""
from functools import lru_cache


from experiments.machines.balanced_program import continue_with
from experiments.matter.inverter import frames
from experiments.matter.m_counter import block
from experiments.machines.phase_machine import (DELAY, ID, WAIT, WIDTH, compile_program, compose,
                           horizontal, launch, library, phase, pulse, routes, valid)
from experiments.machines.program_trace import footprint
from experiments.signals.read_bound import require

PERMUTATIONS = tuple(f for f in library() if len(set(f))==6)
SLOTS = 6
SENSE = 40
CONTACTS = (12,72,74)
TAP = 2
PITCH = SLOTS*WIDTH
DURATION = SLOTS*DELAY


def after(f,g):
    """Fast composition for maps already known to be well-formed."""
    return ''.join(g[int(i)] for i in f)


@lru_cache(maxsize=1)
def probes():
    """All marks left in a permutation tile by all possible input phases."""
    for_check = {}
    for name in PERMUTATIONS:
        states = []
        for i in range(6):
            w,h = block(library()[name].cells,pulse(i,DELAY+6))
            require(h==pulse(DELAY+int(name[i]),DELAY+6))
            states.append(w)
        for r in range(6):
            for j in range(WIDTH):
                mask = ''.join('0' if w[j]=='0' else '1' for w in states)
                for_check.setdefault((r,j),{})[name] = mask
            states = [block(w,'0')[0] for w in states]
    return for_check


@lru_cache(maxsize=1)
def photographs():
    """For each contact and tile, pack 6 input states x 6 frame offsets."""
    masks = [[] for _ in range(2*WIDTH)]
    for f in PERMUTATIONS:
        images = [footprint(block(library()[f].cells,pulse(i,DELAY+6))[0])
                  for i in range(6)]
        for j in range(2*WIDTH):
            masks[j].append(int(''.join(s[j] for img in images for s in img),2))
    return tuple(map(tuple,masks))


SAME = int('011111'*6,2)


def steady(v):
    """No change inside any of the six groups of six consecutive frames."""
    return ((v^(v>>1)) & SAME)==0


@lru_cache(maxsize=1)
def robust_masks():
    a,b,c = (photographs()[j] for j in CONTACTS)
    result = {}
    for f,x,y,z in zip(PERMUTATIONS,a,b,c):
        v = x|y|z
        require(steady(v))
        result[f] = format(v,'036b')[::6]
    require({s.count('1') for s in result.values()}==set(range(7)))
    return result


@lru_cache(maxsize=1)
def contact_limit():
    """Rule out any phase-blind Boolean function of two occupancy bits.

    Up to negating the result or swapping inputs, the nonconstant functions
    are projection, OR, AND, XOR and x AND NOT y. Projection is OR(x,x).
    A permutation prefix only changes the order of the six values.
    """
    sensors = list(dict.fromkeys(photographs()))
    best = []
    for op in (int.__or__,int.__and__,int.__xor__,lambda x,y:x&~y):
        best.append(max(len({v.bit_count()//6 for v in map(op,p,q) if steady(v)})
                        for p in sensors for q in sensors))
    require(max(best)<7)
    return tuple(best)


def literal_limit():
    """No constant one for a single literal cell, even at a chosen phase."""
    best = 0
    for f in PERMUTATIONS:
        ws = [block(library()[f].cells,pulse(i,DELAY+6))[0] for i in range(6)]
        for _ in range(6):
            for signals in zip(*ws):
                if '2' not in signals:
                    best = max(best,signals.count('1'))
            ws = [block(w,'0')[0] for w in ws]
    require(best<6)
    return best


@lru_cache(maxsize=2)
def options(robust=False):
    """Index the possibilities for the first three tiles by the recorded bit.

    Each entry gives the state mapping at the tap, how to make it, and its
    inverse for the permutation case. A general prefix is allowed to merge
    states provided there is still a way to realize the requested output.
    """
    menus = ({},{})
    masks = robust_masks() if robust else probes()[0,SENSE]
    for tap,mask in masks.items():
        for p,path in routes().items():
            if len(path)>TAP:
                continue
            g = after(p,mask)
            w = after(p,tap)
            permutation = len(set(w))==6
            inv = ''.join(str(w.index(i)) for i in ID) if permutation else None
            menus[int(not permutation)].setdefault(g,{}).setdefault(w,(p,tap,inv))
    return menus


def suffixes(f,w,inv):
    if inv is not None:
        yield after(inv,f)
    else:
        yield from continue_with(f,w)


@lru_cache(maxsize=4096)
def instruction(f,g,robust=False):
    """Compile the state map f and a six-bit output column g, without input i."""
    if not valid(f) or not valid(g) or set(g)-set('01'):
        raise ValueError('Нужны шесть цифр 0–5 и шесть выходных битов.')
    masks = robust_masks() if robust else probes()[0,SENSE]
    for menu in options(robust):
        for w,(p,tap,inv) in menu[g].items():
            for z in suffixes(f,w,inv):
                if len(routes()[z])<=3:
                    require(compose(w,z)==f and after(p,masks[tap])==g)
                    return compile_program([p],2)+(tap,)+compile_program([z],3)
    raise ArithmeticError('No valid transducer')


def compile_steps(steps,robust=False):
    return tuple(c for f,g in steps for c in instruction(f,g,robust))


def evaluate(program, initial=0, robust=False):
    """Pass the actual output histories and read the chosen cells."""
    phase(initial)
    if len(program)%SLOTS:
        raise ValueError('Нужны полные команды из шести блоков.')
    output = []
    state = initial
    for j,(state,tape) in enumerate(launch(program,initial)):
        if j%SLOTS == TAP:
            if robust:
                image = footprint(tape)[0]
                output.append('1' if any(image[i]=='1' for i in CONTACTS) else '0')
            else:
                output.append('0' if tape[SENSE]=='0' else '1')
    return ''.join(output),state


def positions(n):
    """Frame, all bit coordinates in program order and position of phase zero."""
    h = n*(PITCH+DURATION)+29
    v = 1-PITCH*n+TAP*WIDTH+SENSE
    bits = tuple(h-2*(v+j*PITCH) for j in range(n))
    edge = 2*((PITCH+DURATION)*n+WAIT)+1-h
    return h,bits,edge


def original(program, initial=0, robust=False, late=0):
    """Only direct alternating horizontal pair updates. Quadratic on long rows."""
    if len(program)%SLOTS:
        raise ValueError('Incomplete instruction')
    seed,_ = horizontal(program,initial)
    h,positions_out,x = positions(len(program)//SLOTS)
    if type(late) is not int or late<0 or (late%6 and not robust):
        raise ValueError('Произвольный сдвиг требует трёх контактов.')
    for row in frames(seed,h+late):
        pass
    x -= late
    if robust:
        # Even j looks at the moving cell. Odd j reads its left-moving partner.
        offsets = [late+2*SENSE-2*(j//2)+j%2 for j in CONTACTS]
        value = ''.join('1' if any(p+d in row for d in offsets) else '0'
                        for p in positions_out)
    else:
        value = ''.join('1' if p+late in row else '0' for p in positions_out)
    candidates = [i for i in range(6) if row.get(x+2*i)==1]
    require(len(candidates)==1)
    return value,candidates[0]


def arithmetic(word, factor, divide):
    """Return one pair of maps per input bit, independent of all carries.

    Multiplication reads least significant bit first. Division reads most
    significant bit first. The emitted bits follow the same order as input.
    Unused states >=factor are set to zero.
    """
    if type(word) is not str or not word or set(word)-set('01'):
        raise ValueError('Ожидается непустая двоичная строка.')
    if type(factor) is not int or not 1<=factor<=6 or type(divide) is not bool:
        raise ValueError('Выберите постоянный множитель или делитель от 1 до 6.')
    tables = []
    for bit in (0,1):
        next_state, mark = [], []
        for i in range(factor):
            if divide:
                g,f = divmod(2*i+bit,factor)
            else:
                f,g = divmod(factor*bit+i,2)
            next_state.append(str(f))
            mark.append(str(g))
        tables.append((''.join(next_state).ljust(6,'0'),''.join(mark).ljust(6,'0')))
    return [tables[int(c)] for c in (word if divide else word[::-1])]


def calculate(word, factor=5, divide=False, direct=False, robust=False):
    """For multiplication the high bits come from the final pulse."""
    program = compile_steps(arithmetic(word,factor,divide),robust)
    value,p = (original if direct else evaluate)(program,robust=robust)
    if divide:
        return int(value,2),p
    return (p<<len(word)) | int(value[::-1],2)


def upper(robust=False):
    """Cover 64 * 46656 pairs with an exact complement test.

    For a permutation w before the suffix, the only missing f have the form
    bad following w, where bad requires four tiles. Intersect these small
    complements. Resolve the remaining pairs with a nonpermutation prefix.
    """
    perm,_ = options(robust)
    require(len(perm)==64)
    bad = [f for f,path in routes().items() if len(path)>3]
    left = 0
    for g,choices in perm.items():
        missing = None
        for w,(_,_,inv) in choices.items():
            if missing is None:
                missing = {after(w,h) for h in bad}
            else:
                missing = {f for f in missing if len(routes()[after(inv,f)])>3}
            if not missing:
                break
        left += len(missing)
        for f in missing:
            program = instruction(f,g,robust)
            require(len(program)==SLOTS)
    return len(perm)*len(routes()),left


@lru_cache(maxsize=1)
def lower():
    """Check all five-tile designs for a fixed tap and a fixed sampling phase.

    If f is bijective, all factors must be bijective. Each output mask
    is paired with a bitset of achievable permutations. There are 720 bits.
    """
    perms = [f for f in routes() if len(set(f))==6]
    index = {f:i for i,f in enumerate(perms)}
    levels = [[f for f in perms if len(routes()[f])<=k] for k in range(5)]
    # At any fixed coordinate, a tap must offer all seven Hamming weights.
    # An incoming permutation preserves the weight of an output mask.
    cells = [opts for opts in probes().values()
             if len({s.count('1') for s in opts.values()})==7]
    require(cells)
    row = []
    for k in range(5):
        suffixes_by_prefix = {}
        for u in perms:
            code = 0
            for z in levels[4-k]:
                code |= 1<<index[after(u,z)]
            suffixes_by_prefix[u] = code
        best = 0
        for opts in cells:
            found = [0]*64
            for tap,g in opts.items():
                for p in levels[k]:
                    found[int(after(p,g),2)] |= suffixes_by_prefix[after(p,tap)]
            best = max(best,sum(x.bit_count() for x in found))
        require(best<64*720)
        row.append(best)
    return tuple(row)


if __name__ == '__main__':
    print('All maps and masks, exceptions handled by a noninvertible prefix', upper())
    print('Five tiles, surviving coordinates only', lower())
    print('Three contacts, any late frame', upper(True))
    print('One literal or two occupancy bits', literal_limit(),contact_limit())
    for op in (False,True):
        print('divide' if op else 'multiply', 45, 5, calculate('101101',5,op))
