"""R807. Independent matrix-tree check of the number of minimum repair packets."""
import argparse
from collections import defaultdict
from functools import cache
from typing import NamedTuple

from .nested_pairs_check import traces


class Audit(NamedTuple):
    trees: int
    terms: int
    block_minors: int
    packets: int


def _graph(depth):
    """Build the Laplacian and the forbidden leaf pairs from R757 impulses."""
    n = 1<<depth
    m = n//2
    columns = traces(depth)+[0]
    steps = [x^y for x,y in zip(columns,columns[1:])]
    upper = range(1,m)
    rows = {t:{i for i in range(n) if steps[i]>>t&1}
            for t in (*upper,*range(n,2*n))}
    # Each edge ends at the smallest strict superset, or at the terminal.
    parents = {t:min((v for v in upper if support<rows[v]),
                     key=lambda v:len(rows[v]),default=0)
               for t,support in rows.items()}
    lap = [[0]*m for _ in range(m)]
    for t,parent in parents.items():
        child = t if t<m else 0
        if child!=parent:
            lap[child][child] += 1
            lap[parent][parent] += 1
            lap[child][parent] -= 1
            lap[parent][child] -= 1

    # Group late adjacent versions by their entire direction signature.
    groups = defaultdict(list)
    for t in range(n,2*n):
        if steps[t]>>n != 1<<(t-n):
            raise AssertionError("Unexpected leaf response")
        groups[steps[t]%(1<<n)].append(t)
    pairs = []
    for t,u in groups.values():
        if u!=t+m:
            raise AssertionError("Unexpected leaf pair")
        ends = frozenset((parents[t],parents[u]))
        if 0 not in ends and len(ends)==2:
            pairs.append(ends)
    return lap,pairs


def _determinant(matrix):
    """Bareiss elimination on a positive definite principal submatrix."""
    if not matrix:
        return 1
    previous = 1
    for k,pivot_row in enumerate(matrix[:-1]):
        pivot = pivot_row[k]
        if pivot<=0:
            raise AssertionError("Expected a positive pivot")
        for row in matrix[k+1:]:
            for j in range(k+1,len(matrix)):
                row[j],remainder = divmod(pivot*row[j]-row[k]*pivot_row[j],previous)
                if remainder:
                    raise AssertionError("Nonintegral elimination")
        previous = pivot
    return matrix[-1][-1]


def audit(depth=6):
    """Count spanning trees before and after the leaf exclusions, for D=1..6."""
    if type(depth) is not int or not 1<=depth<=6:
        raise ValueError("The finite determinant check supports depths 1..6")
    if depth==1:
        # Seven possible histories force all three tests. There are no blocks.
        return Audit(trees=1,terms=1,block_minors=0,packets=1)
    lap,pairs = _graph(depth)
    even = frozenset(range(2,len(lap),2))
    odd = frozenset(range(3,len(lap),2))
    if (any(lap[1][v] for v in even|odd) or any(lap[v][w] for v in even for w in odd)
            or any(1 not in p and not (p<=even or p<=odd) for p in pairs)):
        raise AssertionError("The parity blocks must be independent")

    @cache
    def minor(kept):
        indices = sorted(kept)
        return _determinant([[lap[v][w] for w in indices] for v in indices])

    def block(vertices,forced):
        local = [p for p in pairs if p<=vertices]

        def include_exclude(first,kept):
            # Forced edges all join vertex 0. A repeated endpoint means a cycle.
            value = minor(kept)
            terms = 1
            for i in range(first,len(local)):
                if local[i]<=kept:
                    part,count = include_exclude(i+1,kept-local[i])
                    value -= part
                    terms += count
            return value,terms

        return include_exclude(0,vertices-forced)

    trees = lap[1][1]*minor(even)*minor(odd)
    packets = terms = 0
    # At most one forced pair can touch vertex 1.
    for forced in [frozenset()]+[p for p in pairs if 1 in p]:
        left,a = block(even,forced)
        right,b = block(odd,forced)
        packets += (-1 if forced else lap[1][1])*left*right
        terms += a*b
    return Audit(trees,terms,minor.cache_info().misses,packets)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,choices=range(1,7),default=6)
    result = audit(parser.parse_args().depth)
    print("spanning trees before leaf exclusions",result.trees)
    print("nonzero inclusion-exclusion terms",result.terms)
    print("distinct block minors",result.block_minors)
    print("minimum packets",result.packets)
