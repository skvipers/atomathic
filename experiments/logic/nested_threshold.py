"""R768–771. Diagnose a damage threshold with reliable batches of leaf queries."""
import argparse
from itertools import accumulate, combinations, product

from . import nested_damage as damage, nested_decode as decoder
from .nested_batches import _balanced, peak_indices


def weights(depth):
    """j=0 denotes the clean record, j>=1 the single substitution."""
    n = damage.leaves(depth)
    return [0]+[sum(damage.counts(depth,j)[1:]) for j in range(1,2*n)]


def boundaries(w,t):
    """One-based edges. The edge 2n leads back to the clean record."""
    return [j for j in range(1,len(w)+1) if (w[j-1]>=t)!=(w[j%len(w)]>=t)]


def fixed_costs(w):
    """Cost for every positive integer threshold, in one sweep over the leaves."""
    n = len(w)//2
    delta = [0]*(max(w)+2)
    for i in range(n):
        a,b = sorted((w[i-1],w[i]))
        c,d = sorted((w[i+n-1],w[i+n]))
        # One leaf covers two opposite edges. Count their union only once.
        for lo,hi,sign in ((a,b,1),(c,d,1),(max(a,c),min(b,d),-1)):
            if lo<hi:
                delta[lo+1] += sign
                delta[hi+1] -= sign
    return list(accumulate(delta))[:-1]


def plan(cost,rounds):
    """Optimal worst-case batch sizes for a threshold with cost distinct cuts."""
    if type(cost) is not int or cost<0 or type(rounds) is not int or rounds<1:
        raise ValueError("Nonnegative integer cost and positive integer round limit required")
    if not cost:
        return ()
    r = min(rounds,cost.bit_length())
    # Equal power-of-two factors already fit cost+1. Keep the product short
    # even when both the bit length and the round limit are in the thousands.
    lo,hi = r,r<<((cost.bit_length()+r-1)//r)
    while lo<hi:
        mid = (lo+hi)//2
        if _balanced(mid,r)>=cost+1:
            hi = mid
        else:
            lo = mid+1
    a,b = divmod(lo,r)
    return (a,)*b+(a-1,)*(r-b)


def diagnose(w,t,rounds,probe):
    """Probe tuples of ONE-based leaf numbers. Each answer is a discrepancy bit.

    w is the public damage profile with the clean case at index 0.
    Candidate filtering is explicit for reproducibility, not optimized for speed.
    """
    n = len(w)//2
    if n<8 or n&(n-1):
        raise ValueError("Need a depth >= 3 damage profile")
    edges = boundaries(w,t)
    schedule = plan(len({e%n for e in edges}),rounds)
    if not schedule:
        return w[0]>=t
    # The half-circle with uniform label is outside the ordered list of cuts.
    anchor = (2*n+2)//3
    origin = anchor if t>=n-1 else anchor+n
    edges.sort(key=lambda j:(j-origin)%(2*n))
    if (edges[-1]-edges[0])%(2*n)>n:
        raise ValueError("Transitions outside a semicircle")
    candidates = set(range(2*n))
    for k in schedule:
        width = len(edges)+1
        groups = min(width,k+1)
        batch = tuple((edges[i*width//groups-1]-1)%n+1 for i in range(1,groups))
        answers = tuple(probe(batch))
        if len(answers)!=len(batch) or any(b not in (0,1) for b in answers):
            raise ValueError("One binary discrepancy per leaf required")
        for s,b in zip(batch,answers,strict=True):
            candidates = {j for j in candidates if (s<=j<s+n)==b}
        if not candidates:
            raise ValueError("Inconsistent leaf answers")
        verdicts = {w[j]>=t for j in candidates}
        if len(verdicts)==1:
            return verdicts.pop()
        edges = [e for e in edges if e-1 in candidates and e%(2*n) in candidates]
    raise AssertionError("Insufficient batch capacity")


def decoded(depth):
    """R757 on unit errors, without R760, R761 or the boundary formulas."""
    delta = bytearray((2<<depth)-1)
    for j in range(len(delta)+1):
        if j:
            delta[j-1] = 1
        dirs,bits = decoder.mixed(delta)
        yield sum(dirs)+sum(bits),bits
        if j:
            delta[j-1] = 0


def four_leaves():
    """Exhaustively separate yes/no pairs using the actual R757 leaf replies."""
    records = list(decoded(6))
    t = max(v for v,_ in records)
    yes = [bits for v,bits in records if v==t]
    no = [bits for v,bits in records if v<t]
    # One bit per pair of opposite verdicts marks indistinguishability.
    same = [sum(int(a[i]==b[i])<<k for k,(a,b) in enumerate(product(yes,no))) for i in range(64)]
    triples = [(a+1,b+1,c+1) for a,b,c in combinations(range(64),3) if not same[a]&same[b]&same[c]]
    quads = [(a+1,b+1,c+1,d+1) for a,b,c,d in combinations(range(64),4)
             if not same[a]&same[b]&same[c]&same[d]]
    return triples,quads


def verify(depth):
    n = damage.leaves(depth)
    w = weights(depth)
    top = max(w)
    peaks = [j for j,v in enumerate(w) if v==top]
    if peaks!=list(peak_indices(depth)):
        raise AssertionError(("peak",depth))
    a = (2*n+2)//3
    g = 2*(n//3+1)
    if boundaries(w,n-1)!=[a,a+n] or boundaries(w,n)!=[g,g+n-1]:
        raise AssertionError(("half",depth))
    if w[a-1]!=n-2 or w[a+n]!=n-2:
        raise AssertionError(("neighbors",depth))
    costs = fixed_costs(w)
    if costs[top]!=1<<((depth-1)//2) or costs[n+1]!=2*(depth-2):
        raise AssertionError(("cost",depth))
    if depth<=9 and [v for v,_ in decoded(depth)]!=w:
        raise AssertionError(("R757",depth))
    return [costs[(p*(2*n-1)+99)//100] for p in (30,40,50,60)]+[
        costs[n-1],costs[n],costs[n+1],costs[top],max(costs),costs.index(max(costs))]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--threshold",type=int)
    parser.add_argument("--exhaustive",action="store_true")
    args = parser.parse_args()
    if args.depth<3:
        parser.error("depth must be at least three")
    w = weights(args.depth)
    t = max(w) if args.threshold is None else args.threshold
    cuts = boundaries(w,t)
    leaves = sorted({(e-1)%(len(w)//2)+1 for e in cuts})
    print("threshold",t,"edges",cuts,"leaves",leaves)
    for r in range(1,len(leaves).bit_length()+1):
        print("rounds",r,"checks",plan(len(leaves),r))
    if args.exhaustive:
        print("D  30% 40% 50% 60% n-1 n n+1 peak worst first_worst")
        for d in range(3,17):
            print(d,*verify(d))
        print("Nested.step start/error pairs",damage.physical_check(3))
        print("R722, R757 and replay",sum(damage.inverse_check(d) for d in range(1,8)))
        print("triples and quadruples",four_leaves())
