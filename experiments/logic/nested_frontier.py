"""R772–778. Exact threshold costs and random access to the optimal leaf checks.

No trace, full weight profile or list of leaves is allocated. Positions, edges
and queried leaves follow the one-based convention of nested_threshold.
"""
import argparse
from dataclasses import dataclass

from .nested_damage import leaves, peak
from .nested_threshold import plan


@dataclass(frozen=True)
class Hardest:
    """All maximizing integer thresholds, compressed to inclusive intervals."""
    cost: int
    intervals: tuple[tuple[int, int], ...]


def hardest(depth):
    """The maximum is over thresholds 1..2n-1, with the clean trace admitted."""
    n = leaves(depth)
    if depth==1:
        return Hardest(2,((1,1),))
    if depth<=3:
        return Hardest(2,((1,n-2),(n,peak(depth))))
    if depth<=8:
        return Hardest(2*(depth-2),((n+1,n+2),))
    odd = depth if depth%2 else depth-1
    right = n+2*((1<<(odd-1))//3)
    cost = (1<<((odd-1)//2)) + (2 if depth%2==0 else 0)
    return Hardest(cost,((right-9,right-8),(right-1,right)))


@dataclass(frozen=True)
class Jumps:
    """Positive magnitudes and all starting t for the steps from t to t+1."""
    rise: int
    up_at: tuple[int,...]
    fall: int
    down_at: tuple[int,...]


def jumps(depth):
    """Include the two constant decisions at t=0 and t=max(W)+1."""
    n = leaves(depth)
    if depth<3:
        raise ValueError("Need D >= 3")
    top = peak(depth)
    units = 1<<((depth-1)//2)
    middle = n+2*(n//12)
    down_at = (top,) if depth%2 else (middle,top)
    if depth<=10:
        rise = max(2,2*(depth-3))
        up_at = {3:(0,),4:(0,n),9:(n,top-10)}.get(depth,(n,))
    else:
        rise = 3*units//4
        up_at = (top-10,) if depth%2 else (middle-10,top-20)
    return Jumps(rise,up_at,units,down_at)


def _children(p,b,q):
    """F(p,b)=b*x+f_p(x), f_p is the sum of tent functions.

    The second half at slope zero is a reflection of the first.
    Orientation is irrelevant to the number of crossing edges.
    """
    left = (p-1,b+1,q)
    return left, (p-1,b-1,q-((b+1)<<(p-1))) if b else left


def _count(root,counts):
    """Memoized postorder with an explicit stack even at very large depths."""
    stack = [root]
    while stack:
        key = stack[-1]
        if key in counts:
            stack.pop()
            continue
        p,b,q = key
        if q<=0 or q>=((b+1)<<p):
            counts[key] = 0
        elif p==0:
            counts[key] = 1  # 0 < q <= b
        else:
            left,right = _children(p,b,q)
            if left not in counts:
                stack.append(left)
            elif right not in counts:
                stack.append(right)
            else:
                counts[key] = counts[left]+counts[right]
    return counts[root]


class Frontier:
    """Index the changes of the truth value W(j)>=threshold around the cycle."""

    def __init__(self,depth,threshold):
        self.n = leaves(depth)
        if depth<3 or type(threshold) is not int:
            raise ValueError("Need D >= 3 and an integer threshold")
        self.threshold = threshold
        self._counts = {}
        self._pieces = []
        self.edges = 0
        if 0<threshold<=peak(depth):
            q = (threshold+1)//2
            # At the even readings 2x, divide both axes by two. The initial
            # segment and all ascending pieces start at altitude x.
            self._add(0,(0,1,q),False)
            for p in range(depth-1):
                self._add(1<<p,(p,1,q-(1<<p)),False)
            self._add(self.n//2,(depth-1,1,q),True)
        # R770: exactly one threshold has an antipodal pair.
        self.cost = self.edges-int(threshold==self.n-1)

    def _add(self,x,key,reverse):
        size = _count(key,self._counts)
        if size:
            self._pieces.append((x,key,reverse,size))
            self.edges += size

    @property
    def states(self):
        return len(self._counts)

    def edge(self,index):
        """Zero-based rank in increasing edge order. Edge 2n leads back to 0."""
        if type(index) is not int or not 0<=index<self.edges:
            raise IndexError("Edge rank out of range")
        for x,key,reverse,size in self._pieces:
            if index<size:
                break
            index -= size
        p,b,q = key
        while p:
            left,right = _children(p,b,q)
            # Locate in global coordinate order, accounting for reflections.
            first,second = (right,left) if reverse else (left,right)
            take_second = index>=self._counts[first]
            if take_second:
                x += 1<<(p-1)
                index -= self._counts[first]
            if b==0:
                # F(p,0) is symmetric. Its second half is always reversed.
                reverse = take_second
            p,b,q = second if take_second else first
        # The odd reading is the midpoint, except W(1)=W(2)=2.
        above = x==0 or b>=2*q-(self.threshold&1)
        return 2*x+(1 if above!=reverse else 2)

    def _rotation(self):
        """Start the short arc on the far side of the n-1 threshold if needed."""
        if self.threshold>=self.n:
            return 0
        anchor = (2*self.n+2)//3+self.n
        lo,hi = 0,self.edges
        while lo<hi:
            mid = (lo+hi)//2
            if self.edge(mid)<anchor:
                lo = mid+1
            else:
                hi = mid
        return lo%self.edges

    def diagnose(self,rounds,probe):
        """Decide the predicate in optimal batches. probe gets one-based leaves."""
        schedule = plan(self.cost,rounds)
        if not schedule:
            return self.threshold<=0
        if self.cost==1:
            return bool(_query(probe,(self.edge(0),))[0])
        base = self.threshold<self.n
        rotation = self._rotation()
        lo,hi = 0,self.cost
        for k in schedule:
            width = hi-lo+1
            groups = min(k+1,width)
            cuts = [lo+i*width//groups for i in range(1,groups)]
            edges = [self.edge((rotation+c-1)%self.edges) for c in cuts]
            answers = _query(probe,tuple(1+(e-1)%self.n for e in edges))
            passed = [bit^(e>self.n) for bit,e in zip(answers,edges)]
            if any(not a and b for a,b in zip(passed,passed[1:])):
                # The candidate is in the complementary arc, with fixed label.
                return base
            i = sum(passed)
            if i:
                lo = cuts[i-1]
            if i<len(cuts):
                hi = cuts[i]-1
            if lo==hi:
                return base ^ bool(lo&1)
        raise AssertionError("Insufficient batch capacity")


def _query(probe,leaves):
    answers = tuple(probe(leaves))
    if len(answers)!=len(leaves) or any(b not in (0,1) for b in answers):
        raise ValueError("One binary discrepancy per leaf required")
    return answers


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=16)
    parser.add_argument("--threshold",type=int)
    parser.add_argument("--error",type=int,help="0 for a clean record")
    args = parser.parse_args()
    if args.depth<3:
        parser.error("depth must be at least three")
    limit = hardest(args.depth)
    print("worst",limit.cost,"thresholds",limit.intervals)
    t = args.threshold if args.threshold is not None else limit.intervals[0][0]
    f = Frontier(args.depth,t)
    print("threshold",t,"fixed",f.cost,"adaptive",f.cost.bit_length(),"index states",f.states)
    if f.edges:
        print("first and last edges",f.edge(0),f.edge(f.edges-1))
    if args.error is not None:
        if not 0<=args.error<2*f.n:
            parser.error("error outside the prefix")
        calls = []

        def replies(batch):
            calls.append(batch)
            return [s<=args.error<s+f.n for s in batch]

        print("verdict",f.diagnose(args.depth,replies),"checks",sum(map(len,calls)))
        if args.depth<=32:
            print("leaves",calls)
