"""R461, R465–470. Exact decision graph on a branch containing arbitrarily long inputs.

At time t the budget of length m is 2*m+D-t. Histories that already
identified their lengths have disappeared. One and only one history is
shared by every sufficiently large m. Its family starts with some explicit
exceptions and continues with p+s**k+r, budget left+2*k (k>=0).
Every edge uses the physical one-step rule, including the open right end.

Python recalculates small graphs quickly. --full also checks the large
price lower bounds and can take several minutes. No nontermination of graph
construction is interpreted as a negative result.
"""
import argparse
from collections import deque
from fractions import Fraction
from functools import lru_cache

from experiments.matter.inverter import sweep
from experiments.signals.length_probe import bulk
from experiments.matter.m_counter import A, block
from experiments.signals.read_bound import require


def initial(delay):
    return ((), '', A, A, delay+2), ()


def normalize(short, p, s, r, left):
    """Choose a boundary for the repeated tile. Keep all deadlines exact."""
    p = p.lstrip('0')
    while p and p[-1] == s[-1]:
        p, r = p[:-1], s[-1]+r
        s = s[-1]+s[:-1]
    r = r.rstrip('0')
    if not p:
        # A zero can be added on the left of the whole family for free.
        while s[-1] == '0':
            r = ('0'+r).rstrip('0')
            s = '0'+s[:-1]
    # Include the preceding length only if both its budget and tape agree.
    while (short and r and (r+'000').startswith(s)
           and short[-1] == ((p+r[4:]).strip('0'), left-2)):
        short, r, left = short[:-1], r[4:], left-2
    return short, p, s, r, left


@lru_cache(maxsize=60000)
def advance(p, s, r, bit):
    x, signal = block(p, bit)
    prefix, tile, entering = bulk()[s,signal]
    tail, out = sweep(r, int(entering))
    explicit = tuple((p+s*i+r).strip('0') for i in range(len(prefix)//4))
    return x+prefix, tile, tail, out, explicit


def branches(group, bit):
    forks = ([], [])
    for w, time in group:
        cell, out = sweep(w, int(bit))
        forks[out].append((cell.lstrip('0'), time-1))
    return tuple(forks[0]), tuple(forks[1])


def invalid(group):
    # Groups are sorted by strictly increasing deadline.
    return len(group) > 1 and (group[0][1] <= 0 or len({w for w,_ in group}) < len(group))


@lru_cache(maxsize=30000)
def possible(group, keep=False):
    """A finite group that has left the common branch may choose its own future."""
    if keep and any(not w for w,_ in group):
        return False
    if len(group) < 2:
        return True
    if invalid(group):
        return False
    return any(all(possible(g, keep) for g in branches(group, b)) for b in '01')


def collides(short, p, s, r):
    """An explicit tape equals a remaining family member up to exterior zeros."""
    if not short:
        return False
    seen = {w for w,_ in short}
    width = max(map(len,seen))
    # s**i contains nonzero letters at distance >= 4*(i-1), so only
    # finitely many i can possibly equal an explicit tape.
    return any((p+s*i+r).strip('0') in seen for i in range(width//4+2))


def step(state, bit, adaptive, keep=False):
    """None means one of the obligations cannot be met on this edge."""
    (short,p,s,r,left), other = state
    x, tile, tail, out, extra = advance(p,s,r,bit)
    words = short+tuple((w,left+2*i) for i,w in enumerate(extra))
    left += 2*len(extra)-1
    forks = branches(words,bit)
    stay, leave = forks[out], forks[1-out]
    if left <= 0 or (stay and stay[0][1] <= 0) or invalid(stay):
        return None
    if keep and (not (x+tail).strip('0') or any(not w for w,_ in stay+leave)):
        return None
    if collides(stay, x, tile, tail):
        return None
    current = normalize(stay,x,tile,tail,left)
    if adaptive:
        require(not other)
        return (current,()) if possible(leave,keep) else None

    # A fixed input has to resolve all the other histories in parallel.
    pending = [leave] if len(leave) > 1 else []
    for group in other:
        for v in branches(group,bit):
            if keep and any(not w for w,_ in v):
                return None
            if len(v) > 1:
                pending.append(v)
    if any(map(invalid,pending)):
        return None
    return current, tuple(pending)


def build(delay, adaptive, keep=False):
    """Exhaust the reachable graph. Nodes are identified by complete tuples."""
    start = initial(delay)
    queue = [start]
    index = {start:0}
    graph = []
    for state in queue:
        row = []
        for b in '01':
            target = step(state,b,adaptive,keep)
            if target is not None:
                if target not in index:
                    index[target] = len(queue)
                    queue.append(target)
                row.append((index[target],int(b)))
        graph.append(row)
    return graph


def prune(graph):
    """Peel sinks. Every remaining vertex has an infinite continuation."""
    parents = [[] for _ in graph]
    degree = list(map(len, graph))
    for i,row in enumerate(graph):
        for j,_ in row:
            parents[j].append(i)
    remove = [i for i,n in enumerate(degree) if not n]
    for j in remove:
        for i in parents[j]:
            degree[i] -= 1
            if not degree[i]:
                remove.append(i)
    return {i:[(j,b) for j,b in graph[i] if degree[j]]
            for i,n in enumerate(degree) if n}


def readings(graph):
    """Paths stopped at the first return to an earlier vertex."""
    def walk(i, history, word):
        if i in history:
            k = history.index(i)
            yield word[:k],word[k:]
        else:
            for j,b in graph[i]:
                yield from walk(j,history+(i,),word+str(b))

    if graph:
        yield from walk(0,(),'')


def prove_rate(g, rate, entry, cycle):
    """Verify a sharp cost per M using integer edge inequalities plus a witness.

    rate is twice the mean number of ones per step on a recurrent path.
    """
    def follow(i, w):
        for c in w:
            i, = (j for j,b in g[i] if b == int(c))
        return i

    start = follow(0,entry)
    require(follow(start,cycle) == start)
    require(Fraction(2*cycle.count('1'),len(cycle)) == rate)
    # Distances from a virtual source with zero edges to all vertices.
    # An edge of weight 2*b-rate has nonnegative reduced weight.
    num, den = rate.numerator, rate.denominator
    cost = {i:0 for i in g}
    todo = deque(g)
    queued = set(g)
    while todo:
        i = todo.popleft()
        queued.remove(i)
        for j,b in g[i]:
            test = cost[i]+2*den*b-num
            if test < cost[j]:
                require(test >= -len(g)*num, 'Rate too large for this graph')
                cost[j] = test
                if j not in queued:
                    queued.add(j)
                    todo.append(j)
    require(all(cost[j]-cost[i] <= 2*den*b-num
                for i,row in g.items() for j,b in row))
    return min(cost.values())

# The prefix and cycle name complete states, including the remaining deadlines.
FAST_LOOP = Fraction(4,3), '01', '001100111111001111'
DIRECT = Fraction(4,3), '00100111', '010111'
SAVE_ONE = Fraction(5,4), '01001', '100111111001100101111001'
ONE_EACH = Fraction(1), '1101100101000011011', '001101'
THIRD = Fraction(1,3), '001110000001', '000001'

# (delay, feedback) -> reachable, viable, rate witness.
# Monotonicity fills in intervening delays when the two optima agree.
PRICES = {
    (8,True): (2201,23,FAST_LOOP),
    (10,True): (9609,162,DIRECT),
    (11,True): (19551,173,SAVE_ONE),
    (12,True): (37995,967,ONE_EACH),
    (13,True): (72796,1260,ONE_EACH),
    (14,True): (156867,4147,THIRD),
    (15,True): (335366,5778,THIRD),
    (16,True): (647920,16157,THIRD),
    (10,False): (8876,80,DIRECT),
    (12,False): (37192,533,DIRECT),
    (13,False): (70983,621,ONE_EACH),
    (14,False): (136166,2416,THIRD),
    (15,False): (299705,3177,THIRD),
    (16,False): (626851,11363,THIRD),
}


def verify(delay, adaptive):
    nodes, live, witness = PRICES[delay,adaptive]
    g = build(delay,adaptive)
    viable = prune(g)
    require((len(g),len(viable)) == (nodes,live), str((len(g),len(viable))))
    result = prove_rate(viable,*witness)
    return nodes,live,witness[0],result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    for adaptive, delay in ((True,8),(False,10)):
        g = prune(build(delay,adaptive))
        print(delay, 'feedback' if adaptive else 'fixed', list(readings(g)))
    for d,adaptive in PRICES:
        if args.full or d <= 12:
            print(d,adaptive,verify(d,adaptive), flush=True)


if __name__ == '__main__':
    main()
