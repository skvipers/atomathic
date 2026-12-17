"""R815. Necessary tests in the all-zero branch and a gap in the R801 relaxation."""
import argparse
from typing import NamedTuple

from .nested_pairs import column


def edge(left,right):
    """Adjacent versions in one group must be separated in the zero branch.

    All silent steps are in that branch themselves. For a changing step,
    retain the unordered pair of first responses at the two endpoints.
    """
    if left==right:
        return ()
    return (left,right) if left<right else (right,left)


def _parameters(k):
    if type(k) is not int or k<12:
        raise ValueError("This family uses depth 2k with k >= 12")
    B = 1<<k
    return B*B,B,B//2,3*B//2,(k-9)//3


def first(k):
    """Yield the first packet of the counterexample, not a feasible two-round plan."""
    n,B,d,h,t = _parameters(k)
    yield 2
    yield from range(d,d+t)
    for r in range(t,d):
        yield B+r
        yield B+d+r
    yield from range(n//2,n,h)

    # One contact per grid position. In [2W,3W) the upper direction with
    # that first occurrence can replace the leaf. The phase only decreases.
    j = 0
    for start in range(0,n,h):
        if j+1<t and start>=64*B*8**(j+1):
            j += 1
        i = start+t-1-j
        width = 32*B*8**j
        for w in (width,2*width,4*width):
            if 2*w<=i<3*w:
                yield i-w
                break
        else:
            yield n+i


def extra(k):
    """Eleven extra first tests make the entire zero branch easy."""
    n,B,_,_,_ = _parameters(k)
    L = B//4
    return (3,n-1,2*n-1,*(n+a*L-1 for a in range(1,9)))


def zero_tests(k):
    """Tests sufficient after first(k) + extra(k) returned all zeros.

    The list includes any already known answers, which can be reused.
    """
    n,B,_,_,_ = _parameters(k)
    L = B//4
    yield from range(n,n+2*L)
    yield from range(L,2*L)
    yield from range(n+2*L,n+2*B,4)


def decode_zero(k,positive):
    """Recover the errors from the registers answering one in zero_tests(k)."""
    n,B,_,_,_ = _parameters(k)
    L = B//4
    positive = set(positive)
    if not positive:
        return ()
    early = [q-n for q in positive if n<=q<n+2*L]
    if early:
        x,y = min(early),max(early)+1
    else:
        mark = next(q-n for q in positive if q>=n+2*L)
        base = (mark//L)*L
        offsets = [q-L for q in positive if L<=q<2*L]
        x,y = base+min(offsets),base+max(offsets)+1
    return (x,y) if x else (y,)


class Audit(NamedTuple):
    depth: int
    triples: int
    first_size: int
    second_budget: int
    leading: int
    merged_weights: tuple
    zero_floor: int


def _contacts(n,B,h,packet):
    """Verify all early windows through first occurrences, plus the K and P cuts."""
    final = sorted(q-n//2 for q in packet if n//2<=q<n)
    if final!=list(range(0,n//2,h)):
        raise AssertionError("Missing K cut")
    grid = []
    for q in packet:
        if q>=n:
            grid.append(q-n)
        elif 32*B<=q<n//2:
            w = 1<<(q.bit_length()-1)
            grid.append(q+w)
    grid.sort()
    if len(grid)!=(n+h-1)//h or grid[0]>=h or grid[-1]>=n or n-grid[-1]>h:
        raise AssertionError("Bad grid endpoints")
    if any(not 1<=b-a<=h for a,b in zip(grid,grid[1:])):
        raise AssertionError("Bad grid spacing")
    # Every second half [3W,4W) of a P interval, including the late
    # one folded modulo n, keeps its contacts as leaves.
    for i in grid:
        if n+i in packet:
            continue
        w = 1<<(i.bit_length()-2)
        if i>=n//2 or not 2*w<=i<3*w or i-w not in packet:
            raise AssertionError("A P cut could have been removed")


def _weights(n,B,d,h,t,packet):
    """Scan only the merged residue classes. Ignore all savings from final tests."""
    widths = [B<<u for u in range(5,5+3*t)]
    weights = []
    for r in range(t):
        weight = 0
        for i in range(r,n,d):
            if n+i not in packet and not any(i>=2*w and w+i%w in packet for w in widths):
                weight += 1+int(i>=n//2)
        if weight>h:
            raise AssertionError(("Merged group too large",r,weight))
        weights.append(weight)
    return tuple(weights)


def _zero_floor(n,B,d,t,packet):
    """Check the three families of edges on the actual prefix of 2B differences."""
    active = [q for q in packet if q<B or n<=q<n+2*B]

    def label(j):
        return sum(column(n,q,j)<<r for r,q in enumerate(active))

    left = label(0)
    odd = 0
    counts = [0,0]
    labels = [set(),set()]
    for i in range(2*B):
        right = label(i+1)
        key = edge(left,right)
        left = right
        if i%2:
            odd += int(i>=5 and not key)
        elif t+4<=i<B or B+t<=i<B+d:
            group = int(i>=B)
            labels[group].add(key)
            counts[group] += 1
    if odd<B-2*t-4 or any(len(s)!=1 or () in s for s in labels):
        raise AssertionError("The zero-branch families changed")
    return odd+counts[0]-1+counts[1]-B//8


def audit(k=15):
    """Finite control at D=2k. Uses O(B) storage without expanding all early steps."""
    n,B,d,h,t = _parameters(k)
    packet = set(first(k))
    if len(packet)!=2*B+2-t or min(packet)<1 or max(packet)>=2*n:
        raise AssertionError("Wrong packet size or register")
    low = {2,*range(d,d+t),*range(B+t,B+d),*range(B+d+t,2*B)}
    if {q for q in packet if q<32*B}!=low:
        raise AssertionError("Unexpected low register")
    _contacts(n,B,h,packet)
    weights = _weights(n,B,d,h,t,packet)
    floor = _zero_floor(n,B,d,t,packet)
    if not floor>=13*B//8-3*t-9>h-1:
        raise AssertionError("No obstruction in the zero branch")
    if len(set(extra(k))-packet)!=11:
        raise AssertionError("Expected eleven new tests")
    return Audit(2*k,t,len(packet),h-1,2*B+h,weights,floor)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,choices=(24,26,28,30,32,34,36),default=30)
    result = audit(parser.parse_args().depth//2)
    print("depth / triples",result.depth,result.triples)
    print("first / proposed second / total / leading",result.first_size,result.second_budget,
          result.first_size+result.second_budget,result.leading)
    print("merged weights at most",result.merged_weights)
    print("required in zero branch at least",result.zero_floor)
    print("with eleven extra first tests / sufficient in zero branch",
          result.first_size+11,9*(1<<(result.depth//2))//8)
