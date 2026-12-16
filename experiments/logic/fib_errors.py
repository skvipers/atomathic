"""One damaged observation of the most significant B bit, R179, R182–185."""
from functools import lru_cache
from itertools import product
import json

from experiments.paths import TRIALS
from experiments.logic import fib_sensor

DATA = TRIALS / 'fib_error_trials.json'


def flip(word, pos):
    return word[:pos]+str(1-int(word[pos]))+word[pos+1:]


def decode(bits, received, mode='flip', position=None, half=None):
    """List all possible starts and damage positions. Never consult the actual start."""
    n = len(received)+(mode == 'delete')
    if mode not in ('flip', 'delete') or n < fib_sensor.bound(bits) or set(received)-{'0','1'}:
        raise ValueError('Invalid or insufficient observations')
    if position is not None and not 0 <= position < n:
        raise ValueError('Position outside record')
    if half is not None and (half not in (0, 1) or mode != 'delete'):
        raise ValueError('Invalid time hint')
    found = {}

    def add(word, i):
        try:
            pair = fib_sensor.decode(bits, word)
        except ValueError:
            return
        found.setdefault(pair, []).append(i)

    if mode == 'flip':
        add(received, None)  # allow a clean record
    for i in range(n):
        if position is not None and i != position:
            continue
        if half is not None and (i >= n//2) != half:
            continue
        if mode == 'flip':
            add(flip(received, i), i)
        else:
            for digit in '01':
                add(received[:i]+digit+received[i:], i)
    return found


def collision(words, full, length, distance):
    """Find two distinct starts with this prefix distance below the threshold."""
    seen = {}
    for pair, word in words.items():
        w = word >> (full-length)
        if w in seen:
            return seen[w], pair
        seen[w] = pair
    if distance == 1:
        return None
    for w, pair in seen.items():
        for j in range(length):
            other = w ^ (1 << j)
            if other in seen:
                return pair, seen[other]
    if distance == 2:
        return None
    # Distance two splits into two single-bit changes. Bucket the midpoint
    # by its low four bits so peak memory is small even at eight bits.
    for bucket in range(16):
        mid = {}
        for w, pair in seen.items():
            low = (w & 15) ^ bucket
            if low and low & (low-1):
                continue
            positions = (low.bit_length()-1,) if low else range(4, length)
            for j in positions:
                if j >= length:
                    continue
                other = w ^ (1 << j)
                if other in mid:
                    return mid[other], pair
                mid[other] = pair
    return None


def limits(bits):
    clean = fib_sensor.bound(bits)
    full = 3*clean
    words = {p: int(fib_sensor.observe(bits, *p, full), 2)
             for p in product(range(1 << bits), repeat=2)}
    result = dict(bits=bits, starts=len(words))
    for distance, name in enumerate(('clean', 'detect', 'correct'), 1):
        lo, hi = 0, distance*clean
        while hi-lo > 1:
            m = (lo+hi)//2
            if collision(words, full, m, distance):
                lo = m
            else:
                hi = m
        if collision(words, full, hi, distance):
            raise ValueError('Failed block bound')
        pairs = collision(words, full, hi-1, distance)
        signals = [fib_sensor.observe(bits, *p, hi-1) for p in pairs]
        if sum(x != y for x, y in zip(*signals)) != distance-1:
            raise ValueError('Witness distance')
        result[name] = dict(length=hi, pairs=pairs, signals=signals)
    return result


@lru_cache(maxsize=1)
def records():
    return json.loads(DATA.read_text(encoding='utf-8'))


if __name__ == '__main__':
    data = [limits(n) for n in range(1, 9)]
    DATA.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    for row in data:
        print(row['bits'], *(row[k]['length'] for k in ('clean', 'detect', 'correct')))
