"""R445–R450. Exact infinite families of replies and final particles.

The normal form of one command is a finite certificate. Lack of a certificate
within a budget is reported as None and is never treated as a failed reader.
Only one-step simulation is used on the finitely many short exceptions.
"""
from dataclasses import dataclass
from functools import cached_property, lru_cache

from experiments.matter.formation import settle, split
from experiments.matter.inverter import sweep
from experiments.signals.length_probe import A, block, measure
from experiments.signals.length_search import factorization
from experiments.signals.read_bound import require

# Exactly one silent short length. The 17-pulse word distinguishes the
# infinite streams, but no finite waiting time certifies m=2 in this case.
SILENT = '01101110000010000010000101000010000010001011000100011'


@dataclass(frozen=True)
class Products:
    molecules: tuple
    units: tuple

    @classmethod
    def from_row(cls, row, end, offset=0):
        """Positions and phases extrapolated back to u=0, independent of the cut."""
        nodes, units = split(row)
        return cls(tuple((v+offset, (phase-end) % 6) for v, phase in nodes),
                   tuple(v+offset for v in units))


@dataclass(frozen=True)
class Result:
    response: tuple
    molecules: int
    units: int


@dataclass(frozen=True)
class Ray:
    """One remainder class. q adds one tile in space and at most six steps."""
    start: int
    common: tuple
    late: tuple
    left: Products
    middle: tuple   # first position, phase at u=0, spacing
    right: Products

    def result(self, q):
        return Result(self.common+tuple(t+6*q for t in self.late),
                      len(self.left.molecules)+q+len(self.right.molecules),
                      len(self.left.units)+len(self.right.units))

    def products(self, q):
        v, phase, spacing = self.middle
        extra = tuple((v+i*spacing, phase) for i in range(q))
        right = tuple((x+q*spacing, p) for x, p in self.right.molecules)
        units = self.left.units+tuple(x+q*spacing for x in self.right.units)
        return Products(self.left.molecules+extra+right, units)


def tighten(form, word, marker):
    """Move redundant whole tiles into the power, checking short cases directly."""
    while form['tail'].ljust(4, '0').startswith('2020'):
        form['tail'] = form['tail'][4:]
        form['debt'] -= 1
    while form['threshold'] > max(1, form['debt']):
        m = form['threshold']-1
        state = (A*m+marker).rstrip('0')
        early = []
        for i, b in enumerate(word.ljust(form['steps'], '0')):
            state, out = sweep(state, int(b))
            if out:
                early.append(i)
        expected = ('0'*form['origin']+form['lead']+form['body']+
                    '2020'*(m-form['debt'])+form['tail'])
        if tuple(early) != form['early'] or state != expected.rstrip('0'):
            break
        form['threshold'] = m


def ray(form, n):
    t = form['steps']
    lead = '0'*form['origin']+form['lead']
    tail = form['tail']
    prefix = form['early']
    count = n-form['debt']
    if form['kind'] == 'stationary':
        lead += '2020'*count
        end, late = t, ()
        middle = len(lead), (3-t) % 6, 4
    else:
        q, r = divmod(count, 3)
        lead += ('2'+'0'*11)*q
        wait, tail, _, events = settle('200'+'2020'*r+tail)
        end = t+6*q+wait
        late = tuple(t+6*q+v for v in events)
        middle = len(lead), -t % 6, 12
    return Ray(n, prefix, late, Products.from_row(lead, t), middle,
               Products.from_row(tail, end, len(lead)))


def projected(trace, mode):
    if not trace or mode in ('full', 'online'):
        return trace
    return trace[:1] if mode == 'first' else trace[-1:]


def shift(source, target):
    """q >= 0 such that source + 6q == target coordinatewise, if any."""
    if len(source) != len(target):
        return None
    if not source:
        return 0
    q, d = divmod(target[0]-source[0], 6)
    if q < 0 or d or any(x+6*q != y for x, y in zip(source, target)):
        return None
    return q


def difference(a, b):
    """First differing bit of two finite-support streams. Silence follows."""
    return min(set(a) ^ set(b), default=None)


class Family:
    def __init__(self, word, marker, form):
        self.word = word
        self.marker = marker
        self.form = form
        self.start = form['threshold']
        self.period = 3 if form['kind'] == 'wave' else 1
        self.rays = tuple(ray(form, self.start+i) for i in range(self.period))

    @cached_property
    def small(self):
        rows = {}
        for m in range(1, self.start):
            d = measure(m, self.word, self.marker)
            p = Products.from_row(d['final'], d['end'])
            rows[m] = Result(tuple(d['response']), len(p.molecules), len(p.units)), p
        return rows

    def at(self, m):
        if type(m) is not int or m < 1:
            raise ValueError('Expected positive M count')
        q, i = divmod(m-self.start, self.period)
        return q, self.rays[i]

    def result(self, m):
        """Constant number of operations in m, even for a very long chain."""
        q, r = self.at(m)
        return self.small[m][0] if q < 0 else r.result(q)

    def products(self, m):
        """Expand every position and phase. Space is linear in m."""
        q, r = self.at(m)
        return self.small[m][1] if q < 0 else r.products(q)

    def verdict(self, mode='online'):
        """Decide the specified observation model, with finite witnesses."""
        if mode not in ('first', 'last', 'full', 'online'):
            raise ValueError('Unknown observation model')
        seen = {}
        for m, (item, _) in self.small.items():
            value = projected(item.response, mode)
            if not value and mode in ('first', 'last'):
                return 'missing', (m,)
            if value in seen:
                return 'same', (seen[value], m)
            seen[value] = m
        # A nonconstant ray must have a pulse in its shifted suffix.
        tested = []
        for r in self.rays:
            if not r.late or (mode == 'first' and r.common):
                if not r.common and mode in ('first', 'last'):
                    return 'missing', (r.start,)
                return 'same', (r.start, r.start+self.period)
            fixed = r.common if mode in ('full', 'online') else ()
            moving = projected(r.late, mode)
            for value, n in seen.items():
                if value[:len(fixed)] == fixed:
                    q = shift(moving, value[len(fixed):])
                    if q is not None:
                        return 'same', (n, r.start+q*self.period)
            for other, n in tested:
                for x, y, i, j in ((moving, other, r.start, n), (other, moving, n, r.start)):
                    q = shift(x, y)
                    if q is not None:
                        return 'same', tuple(sorted((i+q*self.period, j)))
            tested.append((moving, r.start))
        if mode == 'online' and self.form['early'] in seen:
            return 'limit', (seen[self.form['early']],)
        return 'unique', ()

    def known_after(self, m):
        """Exact earliest number of observed bits identifying m, or None.

        An arbitrarily delayed ray looks just like the common response up
        to any given time. To match past the first difference from that
        response there is at most one possible q on each ray.
        """
        target = self.result(m).response
        last = difference(target, self.form['early'])
        if last is None:
            return None
        for n, (item, _) in self.small.items():
            if n == m:
                continue
            t = difference(item.response, target)
            if t is None:
                return None
            last = max(last, t)
        for r in self.rays:
            if not r.late or len(target) <= len(r.common) or target[:len(r.common)] != r.common:
                continue
            q = shift(r.late[:1], target[len(r.common):len(r.common)+1])
            if q is None or r.start+q*self.period == m:
                continue
            t = difference(r.result(q).response, target)
            if t is None:
                return None
            last = max(last, t)
        return last+1

    def indistinguishable_from(self, steps):
        """Least n with identical first steps bits on all m >= n."""
        if type(steps) is not int or steps < 0:
            raise ValueError('Expected a nonnegative observation duration')
        early = self.form['early']
        last = 0
        for n, (d, _) in self.small.items():
            t = difference(d.response, early)
            if t is not None and t < steps:
                last = n
        for r in self.rays:
            if r.late and r.late[0] < steps:
                q = (steps-1-r.late[0])//6
                last = max(last, r.start+q*self.period)
        return last+1

    def candidates(self, steps, pulses):
        """All m consistent with a finite prefix. Return isolated m and rays.

        Each (start, period) denotes start, start+period, ... with no upper bound.
        """
        heard = tuple(pulses)
        if (type(steps) is not int or steps < 0 or
                any(type(x) is not int or not 0 <= x < steps for x in heard)
                or heard != tuple(sorted(set(heard)))):
            raise ValueError('Expected strictly increasing timestamps in [0, steps)')
        def before(trace):
            return tuple(x for x in trace if x < steps)
        short = [n for n, (d, _) in self.small.items() if before(d.response) == heard]
        rays = []
        for r in self.rays:
            early = before(r.common)
            if heard == early:
                q = max(0, (steps-r.late[0]+5)//6) if r.late else 0
                rays.append((r.start+q*self.period, self.period))
            elif r.late and len(heard) > len(early) and heard[:len(early)] == early:
                q = shift(r.late[:1], heard[len(early):len(early)+1])
                if q is not None and before(r.result(q).response) == heard:
                    short.append(r.start+q*self.period)
        return sorted(short), sorted(rays)


@lru_cache(maxsize=1)
def repeat_check():
    zero = '000000'
    require(block('200'+'2020'*3, zero) == ('2'+'0'*11+'200', zero))
    require(block('2020', zero) == ('2020', zero))
    require(block('2'+'0'*11, zero) == ('2'+'0'*11, zero))
    return True


def derive(word, budget=64, marker=''):
    repeat_check()
    form = factorization(word, budget, marker)
    if form is None:
        return None
    tighten(form, word, marker)
    return Family(word, marker, form)


if __name__ == '__main__':
    from experiments.signals.length_probe import PROBE, FAST
    for cmd in ('1', '00011', SILENT, PROBE, FAST):
        family = derive(cmd)
        print(cmd, family.form)
        print({m: family.verdict(m) for m in ('first', 'last', 'full', 'online')})
        print('m=2', family.result(2), 'known after', family.known_after(2))
        print('m=10**30', family.result(10**30), 'known after', family.known_after(10**30))
