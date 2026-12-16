"""R365. Search for a common pulse train giving distinct outgoing words."""
from random import Random

from experiments.matter.inverter import sweep
from experiments.matter.phase_memory import cells, phase_words, response

QUERIES = {
    2: '1110',
    3: '00110101111',
    4: '1011010111110111011',
    5: '10101001110111110111100111111',
    6: '001010110101110110001011110010011110001111111',
    7: '101101100101000100011101110000001100100100100100100010100100001111000100000010110110111',
}


def extend(groups, bit):
    """Groups contain all samples that still have identical output prefixes."""
    rows = []
    for group in groups:
        parts = [set(), set()]
        for s in group:
            t, y = sweep(s, bit)
            # All future binary inputs pass through a leading zero unchanged.
            t = t.lstrip('0')
            if t in parts[y]:
                return None  # coalescence is irreversible
            parts[y].add(t)
        rows.extend(tuple(sorted(p)) for p in parts if len(p) > 1)
    return tuple(sorted(set(rows)))


def cost(groups):
    sizes = [len(g) for g in groups]
    return (sum(s-1 for s in sizes), sum(s*s for s in sizes), max(sizes, default=0))


def search(m, width=500, limit=120, seed=5501):
    """Bounded beam search. Failure gives no lower bound."""
    rng = Random(seed)
    q = {(tuple(sorted(cells(w) for w in phase_words(m))),): ''}
    seen = set(q)
    for _ in range(limit):
        new = {}
        for groups, prefix in q.items():
            for bit in (0, 1):
                y = extend(groups, bit)
                if y is None:
                    continue
                if not y:
                    return prefix+str(bit)
                if y not in seen:
                    new[y] = prefix+str(bit)
                    seen.add(y)
        if not new:
            return None
        rank = sorted((cost(y), rng.random(), y) for y in new)
        q = {y: new[y] for _, _, y in rank[:width]}
        if len(seen) > width*6:
            seen = set(q)
    return None


def codebook(m):
    """Verify all 2**(m-1) outputs without compressed groups or heuristics."""
    packets = {}
    for w in phase_words(m):
        y = response(cells(w), QUERIES[m])
        if y in packets:
            raise ArithmeticError('The pulse train does not separate these words')
        packets[y] = w
    return packets


if __name__ == '__main__':
    for m in QUERIES:
        print(m, len(QUERIES[m]), len(codebook(m)))
