"""Two records of one Fibonacci source. Comparisons at completed additions."""
from functools import lru_cache
import json

from experiments.paths import TRIALS
from experiments.logic import fib_errors

DATA = TRIALS / 'witness_trials.json'


def length(n, key='clean'):
    return fib_errors.records()[n-1][key]['length']


def stream(n, a, b, count, minus=False):
    mask = (1 << n)-1
    for _ in range(count):
        yield b
        a, b = b, ((b-a) if minus else (a+b)) & mask


def signals(n, a, b, count, minus=False):
    values = tuple(stream(n, a, b, count, minus))
    return tuple(''.join(str(v >> k & 1) for v in values) for k in (n-1, n-2))


def packed(n, a, b, count, minus=False):
    word = 0
    for v in stream(n, a, b, count, minus):
        word = word << 1 | (v >> (n-1))
    return word


def changes(n, a, b):
    for track in 'AB':
        for k in range(n):
            yield track+str(k), (a ^ (1 << k) if track == 'A' else a,
                                 b ^ (1 << k) if track == 'B' else b)


def traces(n, a, b, count):
    # Reference pair immediately before the possible change, already learned
    # from a clean prefix. The rule affects the NEXT pair, not the current B.
    yield 'normal', signals(n, a, b, count)
    for name, pair in changes(n, a, b):
        yield name, signals(n, *pair, count)
    yield 'law', signals(n, a, b, count, True)


def study(n):
    clean = length(n)
    # Two distinct normal states must disagree at least once per clean block.
    count = max(2*clean, clean+6)
    size = 1 << n
    words = [packed(n, a, b, count) for a in range(size) for b in range(size)]
    first = second = locate = law_delay = 0
    normal_hidden, hidden = [], []
    examples = {}
    for i, original in enumerate(words):
        a, b = divmod(i, size)
        law = packed(n, a, b, count, True)
        neighborhood = [original]
        for j in range(2*n):
            other = words[i ^ (1 << j)]
            neighborhood.append(other)
            delta = original ^ other
            one = count+1-delta.bit_length()
            delta &= ~(1 << (count-one))
            if not delta:
                raise ValueError('Missing second discrepancy')
            two = count+1-delta.bit_length()
            if one > first:
                first = one
                examples['first'] = [a, b, 'AB'[int(j<n)]+str(j % n)]
            if two > second:
                second = two
                examples['second'] = [a, b, 'AB'[int(j<n)]+str(j % n)]
            if law == other:
                x, y = divmod(i ^ (1 << j), size)
                if (4*x) % size or (4*y) % size:
                    raise ValueError('Expected period dividing six')
                lower = signals(n, x, y, 6)[1]
                changed = signals(n, a, b, 6, True)[1]
                delay = next(k+1 for k in range(6) if lower[k] != changed[k])
                hidden.append([a, b, x, y, delay])
            else:
                law_delay = max(law_delay, count+1-(law ^ other).bit_length())
        if original == law:
            normal_hidden.append([a, b])
        neighborhood.sort()
        for u, v in zip(neighborhood, neighborhood[1:]):
            locate = max(locate, count+1-(u ^ v).bit_length())
    if (len(hidden), len(normal_hidden)) != (8, 4):
        raise ValueError(('law', n))
    return dict(bits=n, clean=clean, dual=length(n,'detect'), single=length(n,'correct'),
                first=first, second=second, locate=locate, examples=examples,
                law_delay=law_delay, law_vs_state=hidden, law_vs_normal=normal_hidden)


@lru_cache(maxsize=1)
def records():
    return json.loads(DATA.read_text(encoding='utf-8'))


if __name__ == '__main__':
    data = [study(n) for n in range(2, 9)]
    DATA.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    for row in data:
        print({k:v for k,v in row.items() if isinstance(v,int)},row['examples'])
