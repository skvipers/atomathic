"""R819. Two permuted blocks with a weight-dependent state at the first cut.

All step numbers are one-based. The witness generator materializes small
words for testing. The proof and price need no simulation of long streams.
"""
from argparse import ArgumentParser

from .nested_depth_blocks import order, two_blocks


def price(h):
    """Exact bit budget under the cut symmetry for even H."""
    if type(h) is not int or h < 2 or h % 2:
        raise ValueError("Expected even H >= 2")
    return 1 if h == 2 else h // 2 + 1


def groups(a, c, gaps):
    """Two subset sums differing by a multiple of c.

    Return (sum, mask) pairs in increasing order. For a power of two c
    the difference must also be nonzero modulo a squared over two.
    """
    if (a < 8 or a & (a - 1) or not 1 <= c <= a or
            len(gaps) != c or any(not 1 <= x <= a for x in gaps)):
        raise ValueError("Invalid collision sizes")
    # For a general c, a repeated remainder among prefix sums suffices.
    if c & (c - 1):
        seen = {0: (0, 0)}
        total = 0
        for i, x in enumerate(gaps, 1):
            total += x
            if total % c in seen:
                return seen[total % c], (total, (1 << i) - 1)
            seen[total % c] = total, (1 << i) - 1
    else:
        # Keep one representative per remainder mod c. Until a solution
        # appears, this also covers every reachable residue mod a^2/2.
        modulus = a * a // 2
        seen = {0: (0, 0)}
        for i, x in enumerate(gaps):
            for value, mask in tuple(seen.values()):
                new = value + x, mask | (1 << i)
                prev = seen.setdefault(new[0] % c, new)
                if (new[0] - prev[0]) % modulus:
                    return tuple(sorted((prev, new)))
    raise AssertionError("The residue growth lemma failed")


def target(a, c, base, u=0, delta=0):
    """Choose physical weight 2X. base counts bits, u and delta count pairs."""
    s = a * a
    low = max(2 * a, base + 2 * u)
    high = min(4 * s - 2 * a - 2 * delta, base + 2 * u + 4 * s - 2 * a * c)
    stride = 2 * c << (order(delta // c) if delta else 0)
    weight = ((low + stride - 1) // stride) * stride
    while weight in (2 * s, 2 * s - 2 * delta):
        weight += stride
    if weight > high:
        raise AssertionError("No admissible common suffix")
    return weight


def _word(size, ones):
    if not 0 <= ones <= size:
        raise ValueError("Weight outside the block")
    return bytes(size - ones) + bytes([1]) * ones


def run(step, data, offset=0, state=0):
    for t, bit in enumerate(data, offset + 1):
        state = step(state, t, bit)
    return state


def label(h, record):
    """Check realizability from R722, including both excluded endpoints."""
    k = 1 << h
    if len(record) != 2 * k or any(bit not in (0, 1) for bit in record):
        raise ValueError("Expected two binary blocks")
    x, y = sum(record[:k]), sum(record[k:])
    if (x + y) % 2:
        return h
    if x == y and x not in (0, k // 2, k):
        return h - 1 - order(x)
    raise ValueError("Not a possible observation")


def witness(h, step):
    """Two valid inputs with distinct depths and identical final states.

    step(state,t,bit) may depend on the clock and the entire current state.
    Its width must not exceed 2**(h/2). At t=2**h the state is assumed
    invariant under permutations. Only the produced witnesses are checked.
    """
    price(h)
    if not 8 <= h <= 16:
        raise ValueError("Use the analytic proof outside 8 <= H <= 16")
    k, w = 1 << h, 1 << (h // 2)
    a = w // 2

    def collision(offset, state):
        seen = {}
        for ones in range(w + 1):
            last = run(step, _word(w, ones), offset, state)
            if last in seen:
                return seen[last], ones, last
            seen[last] = ones
        raise ValueError("Transition uses more states than promised")

    def verify(left, right):
        if label(h, left) == label(h, right) or run(step, left) != run(step, right):
            raise ValueError("Check the assumed first-cut symmetry and width")
        return left, right

    x, y, _ = collision(0, 0)
    if (y - x) % 2:
        first = _word(k, w)
        return verify(first + first, _word(k, w + y - x) + first)
    c = (y - x) // 2
    start_weight = 2 * c * ((a + c - 1) // c)
    state = run(step, _word(k, start_weight))
    prefix = bytearray()
    patches = []
    for _ in range(c):
        x, y, state = collision(k + len(prefix), state)
        patches.append((len(prefix) + w - y, y - x))
        prefix.extend(_word(w, x))
    base = sum(prefix)
    odd = next((i for i, (_, d) in enumerate(patches) if d % 2), None)
    if odd is not None:
        u, delta, left, right = 0, 0, 0, 1 << odd
    else:
        (u, left), (v, right) = groups(a, c, [d // 2 for _, d in patches])
        delta = v - u
    weight = target(a, c, base, u, delta)
    suffix = _word(k - len(prefix), weight - base - 2 * u)

    def complete(first_weight, mask):
        second = prefix.copy()
        for i, (start, size) in enumerate(patches):
            if (mask >> i) & 1:
                second[start:start + size] = bytes([1]) * size
        return _word(k, first_weight) + second + suffix

    return verify(complete(weight, left), complete(weight + 2 * delta, right))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--maximum", type=int, default=40)
    args = parser.parse_args()
    h = args.maximum
    print("H, exact bits, constructive upper bound", h, price(h), two_blocks(h, h - 1)[0])
    for h in (8, 10, 12):
        w = 1 << (h // 2)
        def counter(state, t, bit):
            return (state + bit) % (w if t <= w*w else w - 2)
        pair = witness(h, counter)
        print("H", h, "first weights", [sum(word[:1 << h]) for word in pair],
              "depths", [label(h, word) for word in pair],
              "final states", [run(counter, word) for word in pair])
