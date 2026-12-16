"""R327–330, R332. Free products of a finite seed in 31128803-31128803."""
from collections import Counter
from functools import lru_cache
from itertools import product

from experiments.matter.inverter import CYCLE, frames, sweep
from experiments.matter.run_bound import ZERO, build_potential, column, verify, weights
from experiments.matter.adder_order import GATE, RELAY
from experiments.matter.mixed_chain import READ, decode

SEEDS = ('100001000000100101', '100000000100100101')
WAIT = 36
BLOCKS = tuple(s.ljust(4, '0') for s in CYCLE)


def starter(v, phase):
    """Two separated units forming CYCLE[phase] at u=12, in column v."""
    k = (v-1-phase) % 6 or 6
    return -2*v, -2*v+2*k+1


def slow_seed(k):
    """R332. A horizontal binary seed with wait 9(k+1), no adjacent ones."""
    if type(k) is not int or k < 0:
        raise ValueError('Expected a nonnegative block count')
    return '10000000'*k+'10001001'


def split(word):
    """Recognize a whole free train, allowing implicit trailing zeros."""
    m, units = [], []
    i = 0
    while i < len(word):
        if word[i] == '2':
            block = word[i:i+4].ljust(4, '0')
            if block not in BLOCKS:
                return None
            m.append((i, BLOCKS.index(block)))
            i += 4
        else:
            if word[i] == '1':
                units.append(i)
            i += 1
    return m, units


def prepare(seed):
    """Introduce successive initial pairs at v = -u. Right padding is empty."""
    state, escaped = '', []
    for u in range(len(seed)//2):
        state, y = sweep(seed[2*u]+state, int(seed[2*u+1]))
        if y:
            escaped.append(u)
    return state, escaped


def settle(state):
    """Return the first free diagonal and every emitted pulse before it."""
    escaped = []
    for t in range(9*len(state.rstrip('0'))+1):
        products = split(state)
        if products is not None:
            return t, state, products, escaped
        state, y = sweep(state, 0)
        if y:
            escaped.append(t)
    raise ArithmeticError('Relaxation bound violated')


@lru_cache(maxsize=1)
def potential():
    return build_potential(weights())[0]


def energy(word):
    """Integer B = -Phi from R278 on six empty input steps."""
    history, value = ZERO, 0
    h = potential()
    for c in word+'0000000':
        state, out = column(int(c), history)
        value -= h[history, out, state]
        history = out
    return value


def audit():
    def require(ok):
        if not ok:
            raise ArithmeticError('Relaxation certificate failed')

    verify()
    h = potential()
    # Longest paths with costs H and -H-[occupied]. Neither can become positive.
    # A finite closed set of upper bounds proves this for all column counts.
    bounds = {ZERO: (0, 0)}
    for _ in range(3**6):
        new = dict(bounds)
        for w, (a, b) in bounds.items():
            for c in range(3):
                state, y = column(c, w)
                z = h[w, y, state]
                old = new.get(y)
                vals = (a+z, b-z-int(c != 0))
                new[y] = vals if old is None else tuple(map(max, old, vals))
        if bounds == new:
            break
        bounds = new
    else:
        raise ArithmeticError('No closure')
    require(all(max(v) <= 0 for v in bounds.values()))
    for i, block in enumerate(BLOCKS):
        w = ZERO
        for c in block:
            _, w = column(int(c), w)
        require(w == ZERO)
        require(sweep(block, 0) == (CYCLE[(i+1) % 6], 0) and energy(block) == 1)
    require(energy('1') == 1 and sweep('1', 0) == ('1', 0))
    times = []
    for chars in product('012', repeat=3):
        prefix = '2'+''.join(chars)
        for t in range(10):
            if prefix in BLOCKS:
                times.append(t)
                break
            prefix = sweep(prefix, 0)[0][:4].ljust(4, '0')
    require(len(times) == 27 and max(times) == 9)
    # A family with linear relaxation time. No exit into the untouched suffix.
    w = '0'*9
    for c in '20100010':
        _, w = column(int(c), w)
    require(w == '0'*9)
    for seed, target in [('20100010', '2000201'), ('2010', '20002')]:
        s = seed
        for _ in range(9):
            require(s[:4].ljust(4, '0') not in BLOCKS)
            s = sweep(s, 0)[0]
        require(s == target)
    return dict(histories=len(bounds), prefixes=len(times), steps=max(times))


def classify(seed):
    n = len(seed)//2
    state, early = prepare(seed)
    t, free, (m, units), late = settle(state)
    return dict(state=state, free=free, wait=t, units=[v+1-n for v in units],
                escaped=early+[n+i for i in late],
                molecules=[(v+1-n, (p-t) % 6) for v, p in m])


def census(n=9):
    groups = [Counter() for _ in range(2)]
    for i in range(4**n):
        seed = format(i, '0%db' % (2*n))
        row = classify(seed)
        m = row['molecules']
        for c in groups[:1 if '11' in seed else 2]:
            c['total'] += 1
            c['none' if not m else 'one' if len(m)==1 else 'many'] += 1
            c['maxWait'] = max(c['maxWait'], row['wait'])
            c['maxM'] = max(c['maxM'], len(m))
            if len(m) == 1 and not row['units'] and not row['escaped']:
                c['clean'] += 1
                c['phase'+str(m[0][1])] += 1
    return [dict(c) for c in groups]


def command(value, width):
    """Same single-receiver probe for every seed, low bit first."""
    words = [GATE[3]]
    for i in range(width+1):
        words.append(RELAY[3]+READ.replace('?', '1' if (value >> i) & 1 else '-'))
    return words


def probe(seed, value, width):
    n = len(seed)//2
    s, early = prepare(seed)
    for i in range(WAIT):
        s, y = sweep(s, 0)
        if y:
            early.append(n+i)
    if early or s.lstrip('0') not in ('2', '2121'):
        raise ValueError('Ожидается одна чистая M в форме 2 или 2121.')
    initial = s
    u = n+WAIT
    inputs, outputs, bits = [], [], []
    for word in command(value, width):
        events = []
        for k in word:
            for j in range(12):
                pulse = int(k != '-' and j == int(k))
                if pulse:
                    inputs.append(u)
                s, y = sweep(s, pulse)
                if y:
                    events.append(u-n-WAIT)
                    outputs.append(u)
                u += 1
        bit = decode(events)
        if bit is not None:
            bits.append(str(bit))
    binary = ''.join(reversed(bits))
    if s.lstrip('0') != '2':
        raise ArithmeticError('Receiver did not recover')
    return dict(value=int(binary, 2), binary=binary, inputs=inputs, outputs=outputs,
                epoch=u, initial=initial, final=s)


def experiment(seed=SEEDS[0], value=5):
    if not isinstance(seed, str) or len(seed) != 18 or set(seed)-set('01'):
        raise ValueError('Нужны ровно 18 двоичных клеток.')
    if type(value) is not int or not 0 <= value <= 7:
        raise ValueError('Введите целое число от 0 до 7.')
    d = classify(seed)
    d['budget'] = energy(d['state'])
    d['molecules'] = [(v, CYCLE[p]) for v, p in d['molecules']]
    d['probe'] = None
    if (len(d['molecules']) == 1 and not d['units'] and not d['escaped']
            and d['wait'] <= WAIT and d['molecules'][0][1] in ('2', '2121')):
        out = probe(seed, value, 3)
        d['probe'] = {key: out[key] for key in ('value', 'binary')}
    rows = list(frames(seed, 32))
    left = min([0]+[min(row) for row in rows if row])
    right = max([17]+[max(row) for row in rows if row])
    d['left'] = left
    d['rows'] = [''.join(str(row.get(x, 0)) for x in range(left, right+1))
                 for row in rows]
    return d
