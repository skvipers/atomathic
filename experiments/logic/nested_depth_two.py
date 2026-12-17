"""R818. Fool any clocked b-bit decoder of two permuted blocks, H=2b>=8.

Only the demonstration expands words. The lower bound is independent of
the transition functions and needs no permutation invariance at the cut.
"""
from argparse import ArgumentParser
from dataclasses import dataclass

from .nested_depth_symmetric import _word, groups, label, price, run


@dataclass
class Segment:
    """A fixed prefix and disjoint, independently usable replacements."""
    data: bytes
    patches: tuple
    state: int

    def apply(self, mask):
        result = bytearray(self.data)
        for i, (start, delta) in enumerate(self.patches):
            if (mask >> i) & 1:
                result[start:start+delta] = bytes([1]) * delta
        return bytes(result)

    def odd(self):
        return next((1 << i for i, (_, d) in enumerate(self.patches) if d % 2), 0)

    def halves(self):
        return [d // 2 for _, d in self.patches]


def segment(a, step, offset=0, state=0):
    """Build a simultaneous collision in each of a consecutive subblocks."""
    w = 2 * a
    data = bytearray()
    patches = []
    for _ in range(a):
        seen = {}
        for ones in range(w + 1):
            last = run(step, _word(w, ones), offset + len(data), state)
            if last in seen:
                break
            seen[last] = ones
        else:
            raise ValueError("More states than the claimed width")
        start = seen[last]
        patches.append((len(data) + w - ones, ones - start))
        data.extend(_word(w, start))
        state = last
    return Segment(bytes(data), tuple(patches), state)


def representatives(a, gaps):
    """Collect a distinct subset sums mod a^2/2, or certify every gap is a."""
    if (a < 8 or a & (a - 1) or len(gaps) != a or
            any(not 1 <= x <= a for x in gaps)):
        raise ValueError("Invalid parameters for the residue lemma")
    seen = {0: 0}
    modulus = a*a // 2
    for i, x in enumerate(gaps):
        for residue, mask in tuple(seen.items()):
            seen.setdefault((residue + x) % modulus, mask | (1 << i))
            if len(seen) == a:
                return tuple(seen.values())
    if any(x != a for x in gaps):
        raise AssertionError("Residue lemma failed")
    return ()


def profiles(s, weights):
    """2a+1 common continuations to time 6s. The last has no own anchor.

    Entry (z,shift) appends weight z to the first block and starts
    the second with weight z+shift. Index i//2 is the chosen anchor.
    """
    if (len(set(x % s for x in weights)) != len(weights)
            or any(not 0 <= x <= 2*s for x in weights)):
        raise ValueError("Expected distinct residues from a half-block")
    shift = -1 if 0 in weights else 1
    used = set()
    for x in weights:
        z = s - x if x < s or (x == s and shift == 1) else 3*s - x
        used.add(z % s)
        yield z, 0
        yield z, shift
    # Some residue class is absent because s = a^2 > a.
    extra = next(z for z in range(s) if z not in used)
    yield extra, 0


def _diagonal(s, step, first, masks):
    words = [first.apply(mask) for mask in masks]
    weights = [sum(word) for word in words]
    ends = {}
    for i, (z, shift) in enumerate(profiles(s, weights)):
        continuation = _word(2*s, z) + _word(2*s, z + shift)
        last = run(step, continuation, 2*s, first.state)
        if last in ends:
            j, old_shift, previous = ends[last]
            common = words[j // 2]
            suffix = _word(2*s, weights[j // 2] - old_shift)
            return common + previous + suffix, common + continuation + suffix
        ends[last] = (i, shift, continuation)
    raise ValueError("More states than the claimed width")


def _maximal(a, step, first):
    """All first gaps are maximal. The common first state sees s..3s."""
    s = a*a
    tail = _word(2*s, s)
    state = run(step, tail, 2*s, first.state)
    second = segment(a, step, 4*s, state)
    odd = second.odd()
    if odd:
        left, right, delta = 0, odd, 0
    else:
        (u, left), (v, right) = groups(a, a, second.halves())
        delta = v - u
    low = second.apply(left)
    p = sum(low)
    weight = s if p <= s else 3*s - 2*delta
    suffix = _word(2*s, weight - p)

    def complete(x, prefix):
        count = (x - s) // (2*a)
        return first.apply((1 << count) - 1) + tail + prefix + suffix

    return complete(weight, low), complete(weight + 2*delta, second.apply(right))


def witness(h, step):
    """Return proof branch and two actual inputs, verified bit by bit."""
    price(h)
    if not 8 <= h <= 16:
        raise ValueError("Use the analytic proof outside 8 <= H <= 16")
    a = 1 << (h // 2 - 1)
    s = a*a
    first = segment(a, step)
    odd = first.odd()
    if odd:
        x = sum(first.data)
        extra = 2 if x + 1 == 2*s else 1
        tail = _word(2*s, extra) + _word(4*s, x + extra)
        kind, pair = "odd", (first.data + tail, first.apply(odd) + tail)
    else:
        masks = representatives(a, first.halves())
        if masks:
            kind, pair = "diagonal", _diagonal(s, step, first, masks)
        else:
            kind, pair = "maximal", _maximal(a, step, first)
    l, r = pair
    if label(h, l) == label(h, r) or run(step, l) != run(step, r):
        raise AssertionError("Invalid witness")
    return kind, pair


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--maximum", type=int, default=40)
    args = parser.parse_args()
    print("H, exact bits", args.maximum, price(args.maximum))
    h, w = 8, 16

    def changing(state, t, bit):
        # Distinguish the order inside the first block by changing modulus.
        return (state + bit) % (14 if t <= 160 else 16)

    for step in (lambda q,t,x: (q+x) % 15, changing, lambda q,t,x: (q+x) % w):
        method, records = witness(h, step)
        print(method, "block weights", [(sum(x[:256]), sum(x[256:])) for x in records],
              "depths", [label(h, x) for x in records],
              "states", [run(step, x) for x in records])
