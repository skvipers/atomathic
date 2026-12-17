"""R767. Integer lemmas for the exact unrestricted one-lie bound.

A line state consists of p spent, x unspent, q spent candidates in this order.
M_t(x,q) gives the largest possible p, or -1. Only a finite triangle with
x+q<=1600 is used in the proof. No nested-noisy solver is imported here.
"""
from array import array
from fractions import Fraction
from functools import lru_cache

from .nested_damage import leaves


def adaptive_cost(depth):
    n = leaves(depth)
    if depth<=2:
        return depth+4
    t = depth+1
    while (1<<t)<2*n*(t+4):
        t += 1
    return t


@lru_cache(None)
def frontier(t,x,q):
    """Single frontier entry by comparison recurrence and binary search."""
    if not x or not t:
        return max(-1,(1<<t)-x-q)
    if (t+1)*x+q>1<<t:
        return -1
    h = (1<<(t-1))-x
    if q<=frontier(t-1,x,0):
        return h+frontier(t-1,x,q)
    if q>=h:
        return frontier(t-1,x,q-h)
    lo,hi = 0,x
    while hi-lo>1:
        k = (lo+hi)//2
        if frontier(t-1,k,x-k)>=q:
            lo = k
        else:
            hi = k
    return frontier(t-1,x-lo,lo)


def _anchor(t,x):
    """Earliest horizon with guaranteed room, capped at t."""
    lo,hi = 13,t
    while lo<hi:
        s = (lo+hi)//2
        if (s+4)*x+s+1<=1<<s:
            hi = s
        else:
            lo = s+1
    return lo


def _beta(s):
    tail = Fraction(4*s*s+24*s+40,1<<(s-1))
    return Fraction(277,100)+Fraction(100,99)*(Fraction(1160,8192)-tail)


def _cut(t,p,x,q):
    """A safe cut from the constructive upper proof, without enumerating x."""
    h = (1<<(t-1))-x
    if p>=h:
        return h
    if q>=h:
        return p+x+q-h
    s = _anchor(t-1,x) if t>14 else t-1
    beta = _beta(s) if s>13 else None

    def allowance(k):
        if k==0:
            return h
        if beta is None:
            base = frontier(s,k,x-k)
        else:
            base = (1<<s)-s*k-x-s-int(beta*k)-1
        return base+(1<<(t-1))-(1<<s)-(t-1-s)*k

    if beta is None:
        low,high = 0,x
        while low<high:
            k = (low+high+1)//2
            if p<=allowance(k):
                low = k
            else:
                high = k-1
    else:
        # Largest k with ((t-1)+beta)*k < h-s-p. Zero is always valid.
        slope = (t-1)*beta.denominator+beta.numerator
        low = min(x,max(0,((h-s-p)*beta.denominator-1)//slope))
    if q>allowance(x-low):
        raise AssertionError(("Cannot balance the two branches",t,p,x,q))
    return p+low


def locate_adaptive(depth,probe):
    """One initial pair and then single leaf checks. No array of size 2^D."""
    n = leaves(depth)
    budget = adaptive_cost(depth)

    def ask(*leaves):
        nonlocal budget
        result = tuple(probe(leaves))
        if len(result)!=len(leaves) or any(b not in (0,1) for b in result):
            raise ValueError("One binary reply per check required")
        budget -= len(leaves)
        if budget<0:
            raise AssertionError("Check budget exceeded")
        return result

    def right(boundary):
        edge = boundary%(2*n)
        bit, = ask((edge-1)%n+1)
        return bit==(1<=edge<=n)

    def finish(origin,count,other,rest):
        # A lie is now known to have occurred. Search at most two ordered
        # pieces. The gap between them has already been excluded.
        def place(i):
            return origin+i if i<count else other+i-count

        lo,hi = 0,count+rest
        if not hi:
            raise ValueError("Replies require more than one lie")
        while hi-lo>1:
            mid = (lo+hi)//2
            if right(place(mid)):
                lo = mid
            else:
                hi = mid
        return place(lo)%(2*n) or None

    if depth==1:
        u,v = ask(1,1)
        if u!=v:
            u,w = ask(1,2)
        else:
            w = int(sum(ask(2,2,2))>=2)
        return 2*w+(u^w) or None

    # Split the circle into quadrants, then bisect the unspent quadrant.
    b,a = ask(n,n//2)
    start = (2*b+(a^b))*(n//2)
    x = n//4
    if right(start+x):
        p,q = x,2*x
    else:
        start -= 2*x
        p,q = 2*x,x
    while p+x+q>1:
        if not budget:
            raise ValueError("Replies require more than one lie")
        c = _cut(budget,p,x,q)
        if right(start+c):
            if c>=p+x:
                return finish(start+p,x,start+c,p+x+q-c)
            start += min(p,c)
            x -= max(0,c-p)
            p = abs(p-c)
        else:
            if c<=p:
                return finish(start,c,start+p,x)
            q = abs(p+x-c)
            x = min(x,c-p)
    return start%(2*n) or None


def triangles(limit=1600,steps=15):
    """Successive M_t triangles. Linear scan in q instead of recursive bisection."""
    for t in range(steps+1):
        size = 1<<t
        table = [array("i",[-1])*(limit+1-x) for x in range(limit+1)]
        for q in range(min(limit,size)+1):
            table[0][q] = size-q
        if not t:
            table[1][0] = 0
        else:
            for x in range(1,min(limit,size//(t+1))+1):
                h = size//2-x
                old = prev[x]
                row = table[x]
                cut = x
                for q in range(min(limit-x,size-(t+1)*x)+1):
                    if q<=old[0]:
                        row[q] = h+old[q]
                    elif q>=h:
                        row[q] = old[q-h]
                    else:
                        while prev[cut][x-cut]<q:
                            cut -= 1
                        row[q] = prev[x-cut][cut]
        yield t,table
        prev = table


def finite_lemmas():
    """Check all base inequalities and the exceptions at small depth."""
    # Upper estimate. V is the largest possible slack at a pair of failed
    # adjacent cuts. The desired bound is V<=t+(277/100)*x.
    least_margin = None
    small = []
    for t,table in triangles():
        if 1<=t<=14:
            for x in range(1,(1<<t)//(t+1)+1):
                for i in range(1,x+1):
                    v = ((1<<t)-(t+1)*x-prev[i][x-i]-prev[x+1-i][i-1]-2)
                    value = 277*x+100*(t-v)
                    if value<0:
                        raise AssertionError(("upper",t,x,i,v))
                    if least_margin is None or value<least_margin[0]:
                        least_margin = value,t,x,i
        for d in range(2,11):
            n = 1<<d
            target = adaptive_cost(d)
            if t==target-3:
                # The balanced first three cuts give tails 2x and x.
                x = n//4
                if table[x][x]<2*x:
                    raise AssertionError(("small upper",d,x))
                small.append(target)
            if t==target-4:
                # With one fewer check every second cut has a bad branch.
                for a in range(n//2,n+1):
                    b = n-a
                    if table[(a+1)//2][a//2]>=b:
                        raise AssertionError(("small inside",d,a))
                    for q in range(b+1):
                        if table[a][q]>=b-q:
                            raise AssertionError(("small outside",d,a,q))
        prev = table

    # Lower estimate. Each proper split of x<=1600 clean candidates has
    # two feasible side frontiers at time 15. Their excesses then stabilize.
    worst = (0,)
    large = (1<<16,)
    for x in range(2,1601):
        for i in range(1,x//2+1):
            p,q = table[i][x-i],table[x-i][i]
            if min(p,q)<0:
                raise AssertionError(("stability",x,i,p,q))
            lower = (1<<16)-19*x-p-q
            if lower<(-21 if x<320 else 42):
                raise AssertionError(("lower",x,i,lower))
            worst = min(worst,(lower,x,i))
            if x>=320:
                large = min(large,(lower,x,i))
    return least_margin,worst,large,small


if __name__=="__main__":
    margin,worst,large,small = finite_lemmas()
    print("minimum upper margin, t,x,i",margin)
    print("minimum excess, x,i",worst)
    print("minimum excess for x>=320, x,i",large)
    print("depths 2..10",small)
