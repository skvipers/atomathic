"""R50. One round of real collision logs implements a test cover instance."""
from functools import lru_cache
from itertools import combinations
import json

from experiments.paths import TRIALS
from experiments.observers import chaos


@lru_cache(maxsize=12)
def network(blocks):
    """Same recursive port splitting as causal.run, without a UI size limit."""
    rows = [[None]*3]
    while len(rows) < max(27,3*blocks):
        children = []
        for v, row in enumerate(rows):
            for i, neighbor in enumerate(row):
                child = [3*v+j for j in range(3)]
                child[i] = None if neighbor is None else 3*neighbor+rows[neighbor].index(v)
                children.append(child)
        rows = children
    return tuple(tuple(u for u in row if u is not None) for row in rows)


def place(ports, blocks, ones):
    """Two pulses per used triangle. Only the first pulse's input varies."""
    state = []
    for i in range(blocks):
        x,y,z = 3*i,3*i+1,3*i+2
        target = y if i in ones else z
        row = ports[x]
        state.append((row[row.index(target)-1],x))
        # Keep the second pulse inside the triangle even if its turn reverses.
        incoming = next((v for v in ports[y] if v not in (x,z)),x)
        state.append((incoming,y))
    return state


def measure(ports, starts, rounds=1):
    """Concatenate each node's local bits without inserting sweep markers."""
    if type(rounds) is not int or rounds < 1:
        raise ValueError("Expected a positive number of sweeps")
    return [tuple(map(bytes,chaos.simulate(ports,state,rounds,True)[0])) for state in starts]


def verifies(records, nodes, budget):
    if len(nodes) > budget or len(set(nodes)) != len(nodes):
        return False
    if any(type(v) is not int or not 0 <= v < len(records[0]) for v in nodes):
        return False
    return len({tuple(row[v] for v in nodes) for row in records}) == len(records)


def minimum(records):
    """Small exact solver. Covers all pairs, without access to the source graph."""
    differences = {frozenset(i for i,(x,y) in enumerate(zip(a,b)) if x!=y)
                   for a,b in combinations(records,2)}
    if frozenset() in differences:
        return None

    def solve(pairs):
        if not pairs:
            return ()
        edge = min(pairs,key=lambda p:(len(p),sorted(p)))
        return min(((v,)+solve([p for p in pairs if v not in p]) for v in sorted(edge)),
                   key=len)
    return sorted(solve(differences))


def construct(n, edges):
    """A graph on 0..n-1 gives one reference and two starts per edge."""
    blocks = n+len(edges)
    ports = network(blocks)
    starts = [place(ports,blocks,set())]
    for i,(u,v) in enumerate(edges):
        starts.append(place(ports,blocks,{n+i}))
        starts.append(place(ports,blocks,{n+i,u,v}))
    return ports,starts


def vertex_cover_number(n,edges):
    for k in range(n+1):
        for chosen in combinations(range(n),k):
            if all(u in chosen or v in chosen for u,v in edges):
                return k


def check_graph(n, edges):
    ports, starts = construct(n, edges)
    records = measure(ports, starts)
    nodes = minimum(records)
    expected = len(edges)+vertex_cover_number(n,edges)
    if nodes is None or len(nodes)!=expected or not verifies(records,nodes,expected):
        raise AssertionError((n,edges,nodes,expected))
    return len(nodes)


def exhaustive(limit=5):
    rows = []
    for n in range(1,limit+1):
        possible = list(combinations(range(n),2))
        histogram = {}
        for m in range(len(possible)+1):
            for edges in combinations(possible,m):
                k = check_graph(n,edges)
                histogram[str(k)] = histogram.get(str(k),0)+1
        rows.append(dict(vertices=n,graphs=sum(histogram.values()),minima=histogram))
    return rows


def example():
    n,edges = 3,[(0,1),(1,2),(0,2)]
    ports, starts = construct(n,edges)
    records = measure(ports,starts)
    nodes = [3*i+1 for i in range(n+len(edges))]
    return dict(graph=edges, size=len(ports), starts=starts, nodes=nodes,
                observations=[[row[v][0] for v in nodes] for row in records],
                solution=minimum(records))


if __name__ == "__main__":
    (TRIALS / 'cover_trials.json').write_text(
        json.dumps(dict(trials=exhaustive(),example=example()),indent=2)+"\n",encoding="utf-8")
