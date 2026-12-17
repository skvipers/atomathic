"""R765–766. Parallel leaf checks and all peak addresses for a single bad reading."""
import argparse
from functools import lru_cache
from itertools import product

from . import nested_damage as damage, nested_decode as decoder


def _balanced(size,parts):
    """Product of parts positive integers with a fixed sum, as equal as possible."""
    a,b = divmod(size,parts)
    return a**(parts-b)*(a+1)**b


def plan(depth,rounds):
    """Worst-case batch sizes. Stop at D rounds, when D+1 checks already suffice."""
    n = damage.leaves(depth)
    if type(rounds) is not int or rounds<1:
        raise ValueError("Positive round limit required")
    r = min(depth,rounds)
    # Equal factors 2**ceil(depth/r) already cover n. This keeps intermediate
    # products within 2*depth bits even for thousands of adaptive rounds.
    low,high = 2*r,r<<((depth+r-1)//r)
    while low<high:
        mid = (low+high)//2
        if _balanced(mid,r)>=n:
            high = mid
        else:
            low = mid+1
    a,b = divmod(low,r)
    factors = [a+1]*b+[a]*(r-b)
    return (factors[0],*(k-1 for k in factors[1:]))


def locate(depth,rounds,probe):
    """Call probe(tuple_of_zero_based_offsets) once per batch.

    Each returned bit tells whether a leaf disagrees with its trusted initial bit.
    Return the one-based error position, or None for a clean record.
    """
    n = damage.leaves(depth)
    lo,hi = 1,n
    first = None
    for step,k in enumerate(plan(depth,rounds)):
        width = hi-lo+1
        groups = min(width,k+int(step>0))
        cuts = tuple(lo-1+i*width//groups for i in range(1,groups))
        queries = cuts if step else (0,)+cuts
        replies = tuple(probe(queries))
        if len(replies)!=len(queries) or any(b not in (0,1) for b in replies):
            raise ValueError("One binary discrepancy per requested leaf required")
        if not step:
            first = replies[0]
            replies = replies[1:]
        for cut,bit in zip(cuts,replies,strict=True):
            if bit==first:
                if cut>=hi:
                    raise ValueError("Inconsistent leaf answers")
                lo = cut+1
            else:
                hi = min(hi,cut)
        if lo==hi:
            return lo if first else (None if lo==n else n+lo)
    raise AssertionError("Batch capacity insufficient")


def peak_indices(depth):
    """All maximizing j in increasing order, with no scan of nonmaximizers."""
    damage.leaves(depth)
    if depth<3:
        yield from ((1,2) if depth==1 else (4,5,6))
        return
    tails = ("10",) if depth%2 else ("010","011","100","101","110")
    for pairs in product(("01","10"),repeat=(depth-3)//2):
        for tail in tails:
            yield int("10"+"".join(pairs)+tail,2)


def brute(depth,rounds,clean=True):
    """Independent minimax on all leaf subsets using actual R757 responses."""
    if depth>3 or rounds<1:
        raise ValueError("Use D=1..3 and at least one round")
    n = damage.leaves(depth)
    masks = []
    for j in range(0 if clean else 1,2*n):
        trace = bytearray(2*n-1)
        if j:
            trace[j-1] = 1
        bits = decoder.mixed(trace)[1]
        masks.append(sum(b<<i for i,b in enumerate(bits)))

    @lru_cache(None)
    def cost(candidates,remaining):
        if len(candidates)==1:
            return 0
        best = n
        for batch in range(1,1<<n):
            size = batch.bit_count()
            if size>=best:
                continue
            groups = {}
            for mask in candidates:
                groups.setdefault(mask&batch,[]).append(mask)
            if len(groups)==1:
                continue
            if len(groups)==len(candidates):
                best = size
            elif remaining>1:
                worst = max(cost(tuple(group),remaining-1) for group in groups.values())
                best = min(best,size+worst)
        return best

    if len(set(masks))!=len(masks):
        raise AssertionError("Indistinguishable leaf masks")
    return cost(tuple(masks),rounds)


def verify(depth):
    """All prefixes up to translation by a noiseless trace, including no error."""
    n = damage.leaves(depth)
    worst = [0]*(depth+1)
    for j in range(2*n):
        trace = bytearray(2*n-1)
        if j:
            trace[j-1] = 1
        bits = decoder.mixed(trace)[1]
        for r in range(1,depth+2):
            batches = []

            def probe(offsets):
                batches.append(offsets)
                return [bits[i] for i in offsets]

            answer = locate(depth,r,probe)
            if answer!=(j or None) or len(batches)>r:
                raise AssertionError((depth,j,r,answer))
            worst[r-1] = max(worst[r-1],sum(map(len,batches)))
    if worst!=[sum(plan(depth,r)) for r in range(1,depth+2)]:
        raise AssertionError((depth,worst))
    return worst


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--exhaustive",action="store_true")
    args = parser.parse_args()
    d = args.depth
    for r in range(1,d+2):
        sizes = plan(d,r)
        print("round limit",r,"checks",sum(sizes),"batches",sizes)
    if d<=10:
        print("peak indices",list(peak_indices(d)))
    if args.exhaustive:
        for i in range(1,4):
            for r in range(1,i+2):
                for clean in (False,True):
                    if brute(i,r,clean)!=sum(plan(i,r)):
                        raise AssertionError((i,r,clean))
        print("minimax D=1..3, with and without clean case OK")
        for i in range(1,9):
            print("all locations and round limits",i,verify(i))
        for i in range(1,15):
            actual = [j for j in range(1,2<<i) if sum(damage.counts(i,j)[1:])==damage.peak(i)]
            if actual!=list(peak_indices(i)):
                raise AssertionError((i,actual))
        print("all peak indices D=1..14 OK")
