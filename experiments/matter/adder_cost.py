"""R306 and R308. Block relays and a serial phase accumulator."""
from functools import lru_cache
from itertools import product
from experiments.matter.inverter import CYCLE, sweep

SLOT = 12
A = ('131', '323')
B = ('35350', '34430')
END = '4302'
# A block emits once, one step after its fourth input.
FORWARD = ('210410', '221520', '232002', '243140', '254250', '205300')


def pulses(word):
    return [SLOT*j+int(c) for j, c in enumerate(word) if c != '-']


@lru_cache(maxsize=512)
def window(s, offset):
    """Execute every local update in one slot. -1 denotes a silent slot."""
    out = []
    peak = len(s)
    for t in range(SLOT):
        s, bit = sweep(s, int(t == offset))
        if bit:
            out.append(t)
        peak = max(peak, len(s))
    shape = s.lstrip('0')
    return shape, len(s)-len(shape), tuple(out), peak


# Row = previous symbol, column = next symbol. Each emits once in slot 3.
BRIDGE = (
    '1104 1215 1320 1431 1542 1053',
    '2104 2215 2320 2431 2542 2053',
    '3104 0115 0520 3431 3542 0253',
    '1304 4215 1220 1031 4542 4053',
    '5104 2415 5320 2331 2142 5053',
    '0104 0215 0320 0431 0542 0053',
)
BRIDGE = tuple(tuple(row.split()) for row in BRIDGE)
STATES = (*CYCLE, '1', *('1'+s for s in CYCLE))


def pack(word):
    if not word:
        return ''
    head = FORWARD[int(word[0])][:4]
    body = ''.join(BRIDGE[int(x)][int(y)] for x, y in zip(word, word[1:]))
    return head + body + FORWARD[int(word[-1])][4:]


def packed_groups(n):
    return (40*((4**n-1)//3)-4*n)//3


def command_slots(i):
    # A and B have separate streams. B's first symbol is always 3.
    stride = 4**i
    start = 1+packed_groups(i)
    second = start+(14*stride-2)//3
    return [s+(j+1)*stride-1 for s, length in ((start, 4), (second, 8))
            for j in range(length)]


def packed_word(a, b, cin, width):
    words = ['0' if cin else '-']
    for i in range(width):
        digit = A[(a >> i) & 1]+B[(b >> i) & 1]+END
        for part in (digit[:4], digit[4:]):
            for _ in range(i):
                part = pack(part)
            words.append(part)
    return ''.join(words)


def audit_relay():
    # Bound for universal, fixed-slot relays over the 13-state alphabet.
    def require(test):
        if not test:
            raise ArithmeticError('Relay certificate failed')

    def check(s, word, phase, shift, outputs):
        pos, out = 0, []
        for j, c in enumerate(word):
            s, d, y, peak = window(s, (int(c)+4*phase) % 6)
            require(s in STATES and pos+peak <= shift+10)
            pos += d
            out.extend(SLOT*j+t for t in y)
            require(window(s, -1)[:3] == (s, 0, ()))
        require(pos == shift and out == outputs)
        return s

    for s in STATES:
        require(window(s, -1)[:3] == (s, 0, ()))
    for phase in range(3):
        start = CYCLE[(5+2*phase) % 6]
        def output(r):
            return [3*SLOT+1+(r+4*(phase+1)) % 6]
        after = [check(start, w[:4], phase, 2, output(i)) for i, w in enumerate(FORWARD)]
        require(set(after) == set(CYCLE))
        for i, s in enumerate(after):
            require(check(s, FORWARD[i][4:], phase, 1, []) == start)
            for j in range(6):
                require(check(s, BRIDGE[i][j], phase, 2, output(j)) == after[j])
        # Every symbol fixes the state after emission, irrespective of prefix.
        silent = {s: set() for s in STATES}
        for s, k in product(STATES, range(6)):
            t, d, y, _ = window(s, k)
            if t not in STATES:
                continue
            if not y:
                silent[s].add(t)
            else:
                r = (k-4*(phase+1)) % 6
                require(y == (k+1,) and t == after[r] and s not in CYCLE)
        for s in [start, *after]:
            # Can every symbol follow in <=3 slots, even allowing silence?
            available = {s}
            symbols = set()
            for _ in range(3):
                more = set(available)
                for x in available:
                    more.update(silent[x])
                    for k in range(6):
                        t, _, y, _ = window(x, k)
                        if t in STATES and y:
                            symbols.add(k)
                available = more
            require(len(symbols) < 6)
        require(any(s != start and start not in silent[s] for s in after))
    return dict(heads=18, bridges=108, tails=18)


# A, B, A, B. Each portion is selected by one bit only.
SERIAL = (('43','13'), ('35120','53520'), ('1035','1515'), ('32053','35320'))
FLUSH = '202122051'
PHASE = ('2', '202')


def digit(x, y):
    return ''.join(block[bit] for block, bit in zip(SERIAL, (x, y, x, y)))


def execute(s, word):
    shift, out = 0, []
    for j, c in enumerate(word):
        s, d, y, _ = window(s, int(c))
        shift += d
        out.extend(SLOT*j+t for t in y)
    return s, shift, out


def serial(a, b, cin, width):
    s = PHASE[cin]
    shift = 0
    rows, inputs, emitted = [], [], []
    for i in range(width+1):
        x, y = (a >> i) & 1, (b >> i) & 1
        word = digit(x, y) if i < width else FLUSH
        start = i*16*SLOT
        incoming = PHASE.index(s)
        s, d, out = execute(s, word)
        shift += d
        if s not in PHASE or out not in ([], [73]):
            raise ArithmeticError('Unrecognized accumulator state')
        inputs.extend(start+t for t in pulses(word))
        emitted.extend(start+t for t in out)
        rows.append(dict(index=i, a=x, b=y, incoming=incoming, carry=PHASE.index(s),
                         moment=start+73, bit=int(bool(out)), shift=shift, word=word))
    binary = ''.join(str(r['bit']) for r in reversed(rows))
    return dict(binary=binary, value=int(binary, 2), rows=rows,
                duration=SLOT*len(inputs), count=len(inputs)), inputs, emitted


def audit_serial():
    for a, b, c in product(range(2), repeat=3):
        expected = PHASE[(a+b+c)//2], 13, [73] if (a+b+c)%2 else []
        if execute(PHASE[c], digit(a, b)) != expected:
            raise ArithmeticError('Bad serial digit')
    for c in (0, 1):
        if execute(PHASE[c], FLUSH) != ('2', 7, [73]*c):
            raise ArithmeticError('Bad final carry')
    return dict(digits=8, flush=2)


if __name__ == '__main__':
    print(audit_relay(), audit_serial())
