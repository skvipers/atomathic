"""Decode two n-bit registers from the most significant bits of B alone."""
from itertools import product


def bound(bits):
    # F_1 = F_2 = 1. Enough samples for every pair, including the zero pair.
    h = 1 << (bits-1)
    m, prev, cur = 1, 0, 1
    while cur < h:
        m, prev, cur = m+1, cur, prev+cur
    return 2*m


def observe(bits, a, b, count):
    """Reference observation, first sample is B before the first transition."""
    mask = (1 << bits)-1
    out = []
    for _ in range(count):
        out.append(str(b >> (bits-1)))
        a, b = b, (a+b) & mask
    return ''.join(out)


def decode(bits, signal):
    """Return the unique pair, or reject inconsistent / too short observations."""
    size = bound(bits)
    if len(signal) < size or set(signal)-{'0', '1'}:
        raise ValueError('Need a binary window of at least the guaranteed length')
    h = 1 << (bits-1)
    digits = list(map(int, signal[:size]))
    carry = [h*(a ^ b ^ c) for a, b, c in zip(digits, digits[1:], digits[2:])]
    mid = size//2-1

    def endpoints(x, y):
        # x and y are the two unknown lower parts in the middle.
        a, b = x, y
        for i in range(mid-1, -1, -1):
            a, b = b-a+carry[i], a
        for i in range(mid, size-2):
            x, y = y, x+y-carry[i]
        return a, y

    p, q = endpoints(0, 0)
    a, c = endpoints(1, 0)
    b, d = endpoints(0, 1)
    a, b, c, d = a-p, b-p, c-q, d-q
    det = a*d-b*c
    # Invert at the center of the square of possible endpoints. The true
    # integer coordinates are each less than one away, so try floor and ceil.
    u, v = h-1-2*p, h-1-2*q
    x0, y0 = (d*u-b*v)//(2*det), (a*v-c*u)//(2*det)
    for x, y in product((x0, x0+1), (y0, y0+1)):
        for i in range(mid-1, -1, -1):
            x, y = y-x+carry[i], x
        if not (0 <= x < h and 0 <= y < h):
            continue
        first, second = h*digits[0]+x, h*digits[1]+y
        initial = ((second-first) % (2*h), first)
        if observe(bits, *initial, len(signal)) == signal:
            return initial
    raise ValueError('Inconsistent observation')


def shortest(bits):
    """A collision at length L-1 and none at L certify the minimum."""
    length = bound(bits)
    words = {}
    for pair in product(range(1 << bits), repeat=2):
        word = observe(bits, *pair, length)
        if decode(bits, word) != pair:
            raise ValueError(('decode', bits, pair))
        words[pair] = word
    # A longest common prefix always occurs between adjacent sorted words.
    pairs = sorted(words, key=words.get)
    longest, witness = -1, None
    for first, second in zip(pairs, pairs[1:]):
        prefix = next(i for i, (x, y) in enumerate(zip(words[first], words[second])) if x != y)
        if prefix > longest:
            longest, witness = prefix, [first, second]
    size = longest+1
    return dict(bits=bits, checked=len(words), bound=length, minimum=size,
                pairs=witness, signals=[words[p][:size] for p in witness])
