"""R456, R460–461. Two optimal streaming readers for an unmarked A**m.

The receivers only use a send(bit) -> bit callback. The length is never
passed to them. Each call sends one bit and observes the reply to that bit.
The optimality criterion is sup_m (number of calls - 2*m).
"""
from dataclasses import dataclass
from functools import lru_cache

from experiments.matter.inverter import sweep
from experiments.matter.m_counter import A, block
from experiments.signals.read_bound import require

B = '2020'
C = '2202'
START = '00100'
OPEN = '111010'
CLOSED = '100110011111100111'
OPEN_END = (6, 14, 9)
CLOSED_END = (6, 11, 13, 16, 16, 15, 15, 16, 20)


@dataclass(frozen=True)
class Plan:
    start: str
    repeat: str
    cycles: int
    end: str

    @property
    def duration(self):
        return len(self.start)+self.cycles*len(self.repeat)+len(self.end)

    @property
    def pulses(self):
        return self.start.count('1')+self.cycles*self.repeat.count('1')+self.end.count('1')

    def word(self):
        return self.start+self.repeat*self.cycles+self.end


def plan(m, adaptive=True):
    """The input actually used on branch m. Does not expand the repeated part."""
    if type(m) is not int or m < 1:
        raise ValueError('Expected positive M count')
    if not adaptive:
        q, r = divmod(m-1, 3)
        return Plan(START, OPEN, q, (OPEN*2)[:OPEN_END[r]-len(START)])
    q, r = divmod(m-1, 9)
    last = CLOSED[:13]+'11' if 3 <= r <= 5 else CLOSED+'1'
    return Plan('0', CLOSED, q, last[:CLOSED_END[r]-1])


def first(send):
    """Fixed schedule, stop on the first pulse. Works for every m >= 1."""
    k = 0
    while True:
        command = START[k] if k < 5 else OPEN[(k-5) % 6]
        k += 1
        if send(int(command)):
            for residue, base in enumerate(OPEN_END, 1):
                q, r = divmod(k-base, 6)
                if q >= 0 and not r:
                    return 3*q+residue
            raise ValueError('Unexpected first pulse')


def feedback(send):
    """One conditional change to the input rhythm and no predetermined bound."""
    if send(0):
        raise ValueError('Unexpected opening pulse')
    offset = 0
    while True:
        for i, bit in enumerate(CLOSED, 1):
            pulse = send(int(bit))
            if i == 13:
                if not pulse:
                    # Only 4, 5, 6 remain in this group. Replace 00 by 11.
                    if send(1):
                        return offset+6
                    return offset+(5 if send(1) else 4)
            elif pulse:
                if i == 1 and offset:
                    return offset
                answer = {5:1, 10:2, 12:3, 14:7, 15:8}.get(i)
                if answer is None:
                    raise ValueError('Unexpected pulse in a group')
                return offset+answer
        offset += 9


def listen(m, adaptive=True):
    """Independent finite run through the one-step cellular rule."""
    tape = A*m
    inputs, outputs = [], []

    def send(bit):
        nonlocal tape
        tape, out = sweep(tape, bit)
        inputs.append(str(bit))
        outputs.append(str(out))
        return out

    value = (feedback if adaptive else first)(send)
    return value, ''.join(inputs), ''.join(outputs), tape


def feed(tape, word):
    response = ''
    for c in word:
        tape, bit = sweep(tape, int(c))
        response += str(bit)
    return tape.lstrip('0'), response


def certificate():
    """Finite equalities used to prove the two recurrences by induction."""
    require(block(A, START) == ('0000', '00000'))
    require(block(A, '00000') == (B, '00000'))
    require(block(B*3, OPEN) == ('0'*12, '0'*6))
    require(block(B, '0'*6) == (B, '0'*6))
    require([feed(B*i, OPEN) for i in range(3)] ==
            [('', OPEN), ('1', '000000'), ('', '000100')])
    require(feed('1', '111') == ('', '001'))

    require(block(A, '0') == (C, '0'))
    # After ten copies the internal history is stationary in space.
    h = '222222222222102102'
    stream = '0'*12+'100000'
    require(block(C*10, CLOSED) == ('0'*38+'22', h))
    require(block(C, h) == ('0222', h))
    # Do not strip the initial zero of this tail. It joins the preceding 22.
    tail = ''
    out = ''
    for digit in h:
        tail, bit = sweep(tail, int(digit))
        out += str(bit)
    require((tail, out) == ('02', stream))
    require('22'+'0222'+'02' == C*2)
    require(feed(C*9, CLOSED) == ('', stream))
    require(feed('', '1') == ('', '1'))
    require([feed(C*i, CLOSED)[1] for i in range(1,9)] ==
            ['000010011111100111', '000000000111100111', '000000000001100111',
             '000000000000000000', '000000000000000000', '000000000000000111',
             '000000000000111011', '000000000000101011'])
    require([feed(C*i, CLOSED[:13]+'11')[1][-2:] for i in (4,5,6)] == ['00','01','11'])
    for adaptive, ends, extra in ((False, OPEN_END, 10), (True, CLOSED_END, 8)):
        require(max(k-2*r for r,k in enumerate(ends, 1)) == extra)
        for m in range(1, 3*len(ends)+1):
            outcome, w, _, _ = listen(m, adaptive)
            cmd = plan(m, adaptive)
            require((outcome,w) == (m,cmd.word()))
            require(len(w) == 2*(m-1-(m-1)%len(ends))+ends[(m-1)%len(ends)])
    return True


def feasible(n, delay, adaptive):
    """Exact finite decision problem. Failures are lower bounds for all readers.

    A group consists of tapes sharing the entire observed prefix and their
    remaining deadlines. Nonadaptive readers must use the same next bit in
    all unresolved groups. Adaptive readers can branch independently.
    """
    @lru_cache(maxsize=16384)
    def step(tape, b):
        x, y = sweep(tape, b)
        return x.lstrip('0'), y

    @lru_cache(maxsize=65536)
    def search(groups):
        if not groups:
            return True
        if any(group[0][1] <= 0 for group in groups):
            return False
        for b in (0, 1):
            pending = []
            for group in groups:
                buckets = ([], [])
                for tape, left in group:
                    target, output = step(tape, b)
                    buckets[output].append((target,left-1))
                pending.extend(tuple(g) for g in buckets if len(g) > 1)
            if any(len({s for s,_ in g}) < len(g) for g in pending):
                continue
            if (all(search((g,)) for g in pending) if adaptive else search(tuple(pending))):
                return True
        return False

    original = tuple((A*i, 2*i+delay) for i in range(1, n+1))
    ok = n <= 1 or search((original,))
    count = search.cache_info().misses
    search.cache_clear()
    return ok, count


def lower_bounds():
    results = []
    for n, d, adaptive in ((11, 7, True), (22, 9, False)):
        ok, count = feasible(n, d, adaptive)
        require(not ok)
        results.append((n, d, adaptive, count))
    return results


if __name__ == '__main__':
    certificate()
    print(lower_bounds())
    for adaptive in (False, True):
        m = 10**6
        schedule = plan(m, adaptive)
        print(adaptive, m, schedule.duration, schedule.pulses)
