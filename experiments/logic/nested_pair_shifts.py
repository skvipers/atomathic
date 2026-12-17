"""R799, R801, R803. Shifted pairs impose simultaneous constraints on two packets."""
import argparse
from functools import lru_cache
from heapq import heappush,heappop

from . import nested_pair_lower as earlier
from .nested_pairs import leaves


def crossing(depth,shift):
    """Half-open range of transitions i with n/2 <= i < n <= i+shift < 2n.

    Return the start, stop and the maximum number of consecutive disjoint
    differences. The last transition may end at dummy index 0.
    """
    n = leaves(depth)
    if depth<2 or type(shift) is not int or not 1<=shift<3*n//2:
        raise ValueError("Nonempty crossing with D >= 2 required")
    start,stop = max(n//2,n-shift),min(n,2*n-shift)
    return start,stop,min(stop-start,n//2,shift&-shift)


def changes(depth,shift,i):
    """Exact support of the difference from i to i+1 on a crossing."""
    start,stop,_ = crossing(depth,shift)
    if not start<=i<stop:
        raise ValueError("Not a crossing transition")
    n,m = 1<<depth,1<<(depth-1)
    result = {m+(i+shift)%m}
    if shift!=n:
        result.update([n+i,n+(i+shift)%n])
    width = 2*(shift&-shift)
    while width<m:
        result.update([width+i%width,width+(i+shift)%width])
        width *= 2
    return tuple(sorted(result))


def reserve(depth,h):
    """Necessary number of wide registers and an upper bound on weight consumed.

    h = second-packet budget + 1. In addition to f last directions, select
    the z widest leaves or upper directions from any feasible first packet.
    """
    n = leaves(depth)
    if depth<2 or type(h) is not int or h<2:
        raise ValueError("Use D >= 2 and a positive second budget")
    m = n//2
    f = m//h
    # m is the formal width of a leaf. It can remove weight at most two.
    # Going from wider to narrower supports gives the worst allowable loss.
    count,loss = f,2*f
    width = m//2
    while width>=h:
        quota = (n-2*width)//h
        loss += (quota-count)*(3*n//(2*width)-2)
        count = quota
        width //= 2
    return f+count,f+loss


def first_floor(depth,b):
    """Necessary first-packet size at fixed b, including R789."""
    n = leaves(depth)
    if depth<2 or type(b) is not int or b<1:
        raise ValueError("Use D >= 2 and a positive second budget")
    h = b+1
    count,loss = reserve(depth,h)
    remaining = max(0,(3*n//2-loss)//h)
    # A family of equal residues with more than h/2 surviving weight
    # needs a different answer from each of the other such families.
    width = 2
    while width<=n//4:
        gap = 3*n//width-4-h
        if gap<=0:
            break
        remaining = max(remaining,width-1-2*loss//gap)
        width *= 2
    return max(earlier.first_floor(depth,b),count+remaining)


def leading(depth):
    n = leaves(depth)
    block = 1<<(depth//2)
    return 2*block+3*n//(2*block)


def analytic(depth):
    """R803. Uniform bound with a logarithmic additive error."""
    return leading(depth)-48*(depth+1)


def interval_lower(depth,limit=4096):
    """Stop when a singleton realizes the best bound, or at a work limit.

    Every retained interval [lo,hi] certifies at least lo+first_floor(hi).
    The right endpoint permits all second packets admissible in the interval.
    """
    n = leaves(depth)
    if depth<2 or type(limit) is not int or limit<1:
        raise ValueError("Use D >= 2 and a positive subdivision limit")
    heap = []
    calls = 0

    def add(lo,hi):
        nonlocal calls
        calls += 1
        heappush(heap,(lo+first_floor(depth,hi),lo,hi))

    add(1,3*n//2)
    while calls+2<=limit:
        val,lo,hi = heap[0]
        if lo==hi:
            break
        heappop(heap)
        mid = (lo+hi)//2
        add(lo,mid)
        add(mid+1,hi)
    return min(heap[0][0],3*n//2),calls,heap[0][1:]


@lru_cache(maxsize=256)
def lower(depth):
    n = leaves(depth)
    if depth==1:
        return 3
    if depth==6:
        return 26
    base = max(earlier.weighted_lower(depth),analytic(depth),2*depth+1+int(5<=depth<=7))
    return max(base,interval_lower(depth)[0]) if depth<=96 else base


if __name__=="__main__":
    from . import nested_pair_grid as grid
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,nargs="+",default=[6,12,16,20,40,41,80])
    parser.add_argument("--shift",type=int)
    args = parser.parse_args()
    for d in args.depth:
        if args.shift is not None:
            print("D / shift / crossing range / disjoint",d,args.shift,*crossing(d,args.shift))
        if d>=4:
            print("D / old / lower / leading / grid",d,earlier.weighted_lower(d),lower(d),
                  leading(d),sum(grid.Plan(d).budget()))
