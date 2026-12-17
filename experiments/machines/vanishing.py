"""R594, R595, R610, R667. Binary seeds by their first empty half-step."""
from collections import Counter, defaultdict
from functools import lru_cache

from experiments.matter.m_link import RULE

PAIRS = ("00", "01", "10", "11")

# R667: A is the R610 loop, B is the loop found by draftanddoubt.
ROUTES = {"AA": "10011110111100", "AB": "1001111011111000",
          "BA": "1110101011111100", "BB": "111010101111111000"}


def braided_block(interior):
    """Encode any string of intermediate visits to A and B in one first return."""
    if set(interior) - set("AB"):
        raise ValueError("use only A and B")
    path = "A" + interior + "A"
    return "1001" + "".join(ROUTES[a+b] for a, b in zip(path, path[1:])) + "01"


def advance(state, pair):
    """Sweep one initial pair through the pending right outputs of earlier layers."""
    left, right = RULE[int(pair, 3)]
    pending = []
    for previous in state:
        pending.append(right)
        left, right = RULE[3 * previous + left]
    if left or right:
        return None  # An occupied cell in the final row is irrevocable.
    return tuple(pending)


@lru_cache(maxsize=12)
def graph(h):
    """Keep only transitions on a path from the empty boundary back to itself."""
    if h < 1:
        raise ValueError("The graph needs at least one half-step")
    zero = (0,) * (h - 1)
    edges = {}
    back = defaultdict(set)
    todo = [zero]
    while todo:
        s = todo.pop()
        if s in edges:
            continue
        edges[s] = {}
        for pair in PAIRS:
            t = advance(s, pair)
            if t is not None:
                edges[s][pair] = t
                back[t].add(s)
                todo.append(t)
    live = {zero}
    todo = [zero]
    while todo:
        for s in back[todo.pop()]:
            if s not in live:
                live.add(s)
                todo.append(s)
    return {s: {p: t for p, t in edges[s].items() if t in live} for s in live}


def by_deadline(n, h):
    """Count length-n inputs empty at h, including the initially empty input."""
    if n < 0 or h < 0:
        raise ValueError("Length and deadline must be nonnegative")
    if h == 0:
        return 1
    edges = graph(h)
    zero = (0,) * (h - 1)
    counts = Counter({zero: 1})
    for _ in range(n // 2):
        nxt = Counter()
        for s, count in counts.items():
            for t in edges[s].values():
                nxt[t] += count
        counts = nxt
    return counts[zero]


def first_empty(n, h):
    return by_deadline(n, h) - (by_deadline(n, h - 1) if h else 0)


def blocks(h):
    """First-return words by length in pairs. None means unbounded lengths."""
    edges = graph(h)
    zero = (0,) * (h - 1)
    active = Counter({zero: 1})
    result = {}
    for length in range(1, len(edges) + 1):
        nxt = Counter()
        for s, count in active.items():
            for t in edges[s].values():
                nxt[t] += count
        if zero in nxt:
            result[length] = nxt.pop(zero)
        if not nxt:
            return result
        active = nxt
    # More edges than nonzero vertices without returning. A live cycle can
    # be repeated before taking a finite path to zero.
    return None


if __name__ == "__main__":
    for h in range(1, 9):
        print(h, "states", len(graph(h)), "blocks", blocks(h),
              "first at this step, n=8", first_empty(8, h))
    for route in ("AB", "BA"):
        word = braided_block(route)
        print(route, word, len(word), word.count("1"))
