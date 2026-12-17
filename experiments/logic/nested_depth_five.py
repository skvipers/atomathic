"""R800. A width-five observer cannot recognize all five depths by bit 85.

This finite obstruction uses transitions 62..64 and the effect of flipping
bit 79 on the answer. It allows arbitrary behavior at every other step.
See docs/logic/NESTED_DEPTH_FIVE.md for the quantified conditions.
"""
import argparse
from functools import lru_cache
from itertools import combinations_with_replacement, permutations, product


STATES = range(5)
EDGES = tuple(product(STATES,repeat=2))
PERMUTATIONS = tuple(permutations(STATES))


def templates(b,c=0):
    """Two 16-bit sequences of depth 1 and 2, sharing the tail c,b,U."""
    if b not in (0,1) or c not in (0,1):
        raise ValueError("Binary suffix expected")
    x = 1^b^c
    one = bytes((x,0,c,b))
    two = one+bytes((x,1,c,b))
    return one*4,two*2


def _last_layers():
    """Input states can be reordered, output states can be renamed."""
    names = [tuple(5*p[i]+p[j] for i,j in EDGES) for p in PERMUTATIONS]
    seen = set()
    for graph in combinations_with_replacement(range(len(EDGES)),5):
        if graph in seen:
            continue
        for perm in names:
            seen.add(tuple(sorted(perm[v] for v in graph)))
        yield tuple(EDGES[v] for v in graph)


def _options(graph):
    """Possible output colorings for one bit, using depth labels 1..5."""
    valid = {(b,d):set() for b in (0,1) for d in (1,2,3)}
    for q in product(range(1,6),repeat=5):
        colors = {(q[i],q[j]) for i,j in graph}
        if (4,5) not in colors or (5,4) not in colors:
            continue
        for d in (1,2,3):
            if (d,5) in colors:
                valid[0,d].add(q)
            if (5,d) in colors:
                valid[1,d].add(q)
    result = {}
    for b in (0,1):
        for perm in PERMUTATIONS:
            by_depth = []
            for d in (1,2):
                allowed = []
                for q in valid[b,d]:
                    flipped = tuple(1+perm[x-1] for x in q)
                    if flipped in valid[b,3]:
                        allowed.append((q,flipped))
                if not allowed:
                    break
                by_depth.append(allowed)
            if len(by_depth)==2:
                result[b,perm] = by_depth
        if not any(k==b for k,_ in result):
            return {}
    return result


@lru_cache(maxsize=4096)
def _layers_hitting(clauses):
    """Each layer is a multiset of five edges. Hit every nonempty clause."""
    answers = set()

    def visit(rest,chosen):
        if not rest:
            for fill in combinations_with_replacement(EDGES,5-len(chosen)):
                answers.add(tuple(sorted(chosen+fill)))
        elif len(chosen)<5:
            for edge in rest[0]:
                visit(tuple(c for c in rest if edge not in c),chosen+(edge,))

    visit(clauses,())
    return answers


def _extend(table,options):
    """Prepend one binary transition to the common table of suffixes.

    table[s][w] is the state after bit 64 when starting in state s
    and reading the binary expansion of w, zero-padded to the current length.
    """
    size = 2*len(table[0])
    wrong = tuple(tuple(v for v in range(size) if (v^w).bit_count()%2)
                  for w in range(size))

    @lru_cache(maxsize=2048)
    def allowed(q,d,target):
        clauses = [set() for _ in range(size+1)]
        for i,j in EDGES:
            answers = tuple(q[v] for v in table[i]+table[j])
            for w in range(size):
                if answers[w]==4 and all(answers[v]==5 for v in wrong[w]):
                    clauses[w].add((i,j))
            if answers[target]==d and all(answers[v]==5 for v in wrong[target]):
                clauses[-1].add((i,j))
        if not all(clauses):
            return set()
        distinct = {tuple(sorted(row)) for row in clauses}
        return _layers_hitting(tuple(sorted(distinct,key=lambda x:(len(x),x))))

    # Within each depth take the union over colorings. A single permutation
    # must work for both depths. For a different b a new permutation is allowed.
    candidates = [set(),set()]
    choices = {}
    for (b,perm),by_depth in options.items():
        joint = []
        for d,colors in enumerate(by_depth,1):
            target = (4*(d-1)+b)%size  # last two/three bits of 00b or 10b
            layers = set()
            for q,flipped in colors:
                same = allowed(q,d,target)&allowed(flipped,3,target^2)
                choices[b,perm,d,q] = same
                layers.update(same)
            joint.append(layers)
        candidates[b].update(joint[0]&joint[1])

    for layer in candidates[0]&candidates[1]:
        kept = {}
        for (b,perm),by_depth in options.items():
            colors = [[(q,r) for q,r in variants if layer in choices[b,perm,d,q]]
                      for d,variants in enumerate(by_depth,1)]
            if all(colors):
                kept[b,perm] = colors
        yield tuple(table[i]+table[j] for i,j in layer),kept


def search(full=False):
    """Return counts of representatives and surviving terminal layers."""
    representatives = tested = last = two = three = 0
    try:
        for graph in _last_layers():
            representatives += 1
            if not full and any(len({pair[b] for pair in graph})<4 for b in (0,1)):
                continue
            tested += 1
            colors = _options(graph)
            if not colors:
                continue
            last += 1
            for table,allowed in _extend(graph,colors):
                two += 1
                for _ in _extend(table,allowed):
                    three += 1
    finally:
        _layers_hitting.cache_clear()
    return representatives,tested,last,two,three


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="Disable the rank cut")
    args = parser.parse_args()
    stats = search(args.full)
    print("representatives / tested / one / two / three",*stats)
    if stats[-1]:
        raise AssertionError("A three-layer candidate survived")
