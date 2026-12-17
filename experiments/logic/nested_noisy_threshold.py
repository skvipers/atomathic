"""R779. One false reply while deciding a damage threshold.

The reduced circle has 2*c positions. Positions 1,3,...,c-1 are positive.
Column i (one-based) answers one exactly at i <= position < i+c.
A live position can still spend a single lie. Masks 'a' and 'b' encode live
and already spent positions. A returned batch is a tuple of ONE-based ranks.
"""
import argparse
from functools import lru_cache
from itertools import combinations_with_replacement

from . import nested_noisy as search, nested_noisy_bounds as bounds
from .nested_frontier import Frontier
from .nested_damage import peak
from .nested_threshold import decoded, plan


def _residual(raw):
    """Least remaining spent tail when one odd skipped gap can save a run."""
    return max(0,raw-int(raw%2==0))


@lru_cache(None)
def frontier(t,x,q):
    """Maximum p allowing t adaptive checks of p spent, x live, q spent.

    Labels strictly alternate. The recurrence differs from localization
    only when spent candidates on two separate intervals can be merged.
    """
    if not t or not x:
        return max(-1,(1<<t)-x-q)
    h = (1<<(t-1))-x
    if h<0:
        return -1
    if q<=frontier(t-1,x,0):
        m = frontier(t-1,x,q)
        return h+m+(m&1)
    if q>=h:
        return frontier(t-1,x,_residual(q-h))
    lo,hi = 0,x
    while hi-lo>1:
        k = (lo+hi)//2
        if frontier(t-1,k,x-k)>=q:
            lo = k
        else:
            hi = k
    return frontier(t-1,x-lo,lo)


def _small(t,x):
    """Necessary condition on the number of live, alternating positions."""
    available = (1<<t)+2*t+200
    return (t+2)*x<=2<<t and 4000*available>=(4000*(t+3)+1)*x


def _adaptive(c):
    m = c+1
    t = c.bit_length()
    while True:
        if _small(t,m):
            if 12*(1<<t)>(12*t+47)*m+12*t or frontier(t,m,0)>=0:
                return t
        t += 1


@lru_cache(None)
def _weight(t,r):
    """Upper bound on p+(2r+1)x+q for r remaining batches."""
    if not r:
        return 1
    if r==1:
        return t+3
    return max((k+1)*_weight(t-k,r-1)+2*_cap(t-k,r-1)+2
               for k in range(t+1))


@lru_cache(None)
def _cap(t,r):
    return min(search._honest(t,r),_weight(t,r)//(2*r+1),(2<<t)//(t+2))


def _partition(t,r,p,x,q,k):
    """Split an alternating interval by k simultaneous checks."""
    size = p+x+q
    h = search._honest(t-k,r-1)
    if size>(k+1)*h or x>(k+1)*_cap(t-k,r-1):
        return None

    def inside(i,j):
        return max(0,min(j,p+x)-max(i,p))

    def feasible(prev,a,b,nxt):
        # The answer word for [a,b) also accepts the still-live positions
        # from the two neighboring groups, at the price of their lie.
        left,cell,right = inside(prev,a),inside(a,b),inside(b,nxt)
        if cell:
            return _line(t-k,r-1,left+max(0,p-a),cell,right+max(0,b-p-x)) is not None
        total = left+right+b-a
        if a<b and right:
            total -= (p-b)&1
        if a<b and left:
            total -= (a-p-x)&1
        return total<=h

    @lru_cache(None)
    def extend(prev,a,b,left):
        if not left:
            return () if b==size and feasible(prev,a,b,b) else None
        lo = max(b,size-(left-1)*h)
        hi = min(size if left==1 else size-1,b+h)
        for nxt in search._around(lo,hi,b+(size-b)//left):
            if feasible(prev,a,b,nxt):
                rest = extend(a,b,nxt,left-1)
                if rest is not None:
                    return (b,)+rest
        return None

    for b in search._around(max(1,size-k*h),min(h,size-1),size//(k+1)):
        result = extend(0,0,b,k)
        if result is not None:
            return result
    return None


def _line(t,r,p,x,q):
    return _ordered(t,min(r,t),p,x,q)


@lru_cache(None)
def _ordered(t,r,p,x,q):
    """Thresholds are returned as numbers of positions to their left."""
    size = p+x+q
    if size<=1:
        return ()
    if (not r or size>search._honest(t,r) or not _small(t,x)
            or (r<t and size+2*r*x>_weight(t,r))):
        return None
    if not x:
        return search._line(t,r,0,0,size)
    direct = size-1+2*x-int(not p)-int(not q)
    if t>=direct:
        return search._line(t,1,p,x,q)
    if r==1 or (r==t and frontier(t,x,q)<p):
        return None
    for k in search._widths(t,r):
        cuts = _partition(t,r,p,x,q,k)
        if cuts is not None:
            return cuts
    return None


def _positions(mask):
    while mask:
        bit = mask&-mask
        yield bit.bit_length()-1
        mask ^= bit


def _color(j,c):
    return j<c and j&1


def _mixed(c,s):
    odd = ((1<<c)-1)//3*2
    return bool(s&odd and s&~odd)


def _column(c,i):
    return ((1<<c)-1)<<i


def _move(c,a,b,i,answer):
    keep = _column(c,i)
    if not answer:
        keep = ~keep
    return a&keep,(b&keep)|(a&~keep)


def _spent(c,t,r,order):
    """A truthful continuation. Bound the runs of colors on each arc."""
    transitions = [(order[i-1],j) for i,j in enumerate(order)
                   if _color(j,c)!=_color(order[i-1],c)]
    for k in search._widths(t,r):
        h = search._honest(t-k,r-1)
        intervals = []
        if h<=len(transitions):
            for i,(before,_) in enumerate(transitions):
                after = transitions[(i+h-1)%len(transitions)][1]
                width = (after-before)%(2*c) or 2*c
                if width<c:
                    intervals.append((before+1,before+width))
        cuts = search._stab(c,intervals)
        if len(cuts)<=k:
            return tuple(i or c for i in cuts)
    return None


def _last(c,t,a,b):
    """Each opposite-verdict pair needs 1 + their remaining lie budgets."""
    s = a|b
    rows = {j:sum((i<=j<i+c)<<(i-1) for i in range(1,c+1))
            for j in _positions(s)}
    needs = {}
    for j,u in rows.items():
        if _color(j,c):
            for h,v in rows.items():
                if not _color(h,c):
                    needs[u^v] = max(needs.get(u^v,0),1+(a>>j&1)+(a>>h&1))

    def cover(rest,t):
        if not rest:
            return ()
        if not t:
            return None
        pair = min(rest,key=int.bit_count)
        for i in _positions(pair):
            reduced = {k:v-(k>>i&1) for k,v in rest.items() if v>(k>>i&1)}
            suffix = cover(reduced,t-1)
            if suffix is not None:
                return (i+1,)+suffix
        return None

    return cover(needs,t)


def _lift(c,order,a):
    """Collapse constant runs on a short arc, preserving the larger budget."""
    starts = []
    live = []
    for j in order:
        if not starts or _color(j,c)!=_color(starts[-1],c):
            starts.append(j)
            live.append(0)
        live[-1] |= (a>>j)&1
    p = live.index(1)
    x = sum(live)
    return p,x,len(live)-p-x,starts


def _works(c,a,b,t,r,batch):
    children = {(a,b)}
    for i in batch:
        children = {_move(c,x,y,i,bit) for x,y in children for bit in (0,1)}
        children = {(x,y) for x,y in children if _mixed(c,x|y)}
        if not children:
            return True
    left = t-len(batch)
    return all(_state(c,x,y,left,min(left,r-1)) is not None for x,y in children)


@lru_cache(None)
def _state(c,a,b,t,r):
    """Exact minimax on the reduced circle. Most states reduce to a line."""
    s = a|b
    if not _mixed(c,s):
        return ()
    if not r or not t:
        return None
    order = tuple(_positions(s))
    if not a:
        return _spent(c,t,r,order)
    i = max(range(len(order)),key=lambda i:(order[i]-order[i-1])%(2*c))
    if (order[i]-order[i-1])%(2*c)>=c:
        p,x,q,starts = _lift(c,order[i:]+order[:i],a)
        cuts = _line(t,r,p,x,q)
        if cuts is None:
            return None
        return tuple(starts[j]%c or c for j in cuts)
    if r==1:
        return _last(c,t,a,b)

    # After three checks a state having a live candidate is on a short arc.
    # Before then try the lower-bound ordered strategy first, keeping the
    # exterior candidates in every verification. Fall back to all multisets.
    inside = (1<<(c+1))-1
    hint = None
    if a&inside:
        start = (s&inside&-s).bit_length()-1
        p = (a&inside&-a).bit_length()-1-start
        x = (a&inside).bit_count()
        q = (s&inside).bit_count()-p-x
        cuts = _line(t,r,p,x,q)
        if cuts is None:
            return None
        hint = tuple(start+i for i in cuts)
        if hint and _works(c,a,b,t,r,hint):
            return hint
    for k in search._widths(t,r):
        for batch in combinations_with_replacement(range(1,c+1),k):
            if batch==hint or any(i==j for i,j in zip(batch,batch[3:])):
                continue
            if _works(c,a,b,t,r,batch):
                return batch
    return None


@lru_cache(None,typed=True)
def cost(c,rounds=None):
    """Optimal checks for c distinct boundary leaves, with at most one lie."""
    if type(c) is not int or c<0 or (c>1 and c%2):
        raise ValueError("Expected 0, 1 or a positive even boundary count")
    if rounds is not None and (type(rounds) is not int or rounds<1):
        raise ValueError("Expected positive integer round limit")
    if c<=1 or rounds==1:
        return 3*c
    best = _adaptive(c)
    if rounds is None or rounds>=best:
        return best
    for t in range(max(best,sum(plan(c,rounds))),3*c+1):
        if _state(c,(1<<(2*c))-1,0,t,rounds) is not None:
            return t
    raise AssertionError("Triple repetition must work")

def _prefix(t,p,x,q,levels=3):
    """Three internal comparisons. Each resulting interval is checked
    against the proven R767 sufficient condition before using this route.
    """
    if not levels:
        return () if 12*(1<<t)>(12*t+47)*x+12*(t+p+q) else None
    least = 1<<(levels-1)
    if x<2*least:
        return None
    weight = 12*(t-1)+35
    i = max(least,min(x-least,(weight*x+12*(q-p)+weight)//(2*weight)))
    left = _prefix(t-1,p,i,x-i,levels-1)
    right = _prefix(t-1,i,x-i,q,levels-1)
    if left is not None and right is not None:
        return i,left,right
    return None


def _exact_prefix(t,p,x,q,levels=3):
    """Keep live candidates on both answers until the third comparison."""
    if not levels:
        return () if frontier(t,x,q)>=p else None
    each = 1<<(levels-1)
    for i in search._around(each,x-each,x//2):
        if frontier(t-1,i,x-i)<p or frontier(t-1,x-i,q)<i:
            continue
        left = _exact_prefix(t-1,p,i,x-i,levels-1)
        if left is not None:
            right = _exact_prefix(t-1,i,x-i,q,levels-1)
            if right is not None:
                return i,left,right
    return None


def _one(t,p,x,q):
    """Find a feasible sequential cut, merging like-colored spent endpoints."""
    def left(i,p):
        if i<=p:
            return i+x-((p-i)&1)<=1<<(t-1)
        if i>=p+x:
            return frontier(t-1,x,i-p-x)>=p
        return frontier(t-1,i-p,p+x-i)>=p

    size = p+x+q
    lo,hi = 1,size-1
    while lo<=hi:
        mid = (lo+hi)//2
        if not left(mid,p):
            hi = mid-1
        elif not left(size-mid,q):
            lo = mid+1
        else:
            return mid
    raise AssertionError(("Missing comparison",t,p,x,q))


def _implicit(t,c,ask,tree,cut_rule):
    """Large adaptive case. Keep endpoints and counts, never a 2*c bit mask."""
    start,p,x,q = 0,0,c+1,0

    def right(i):
        return ask((i,))[0]

    def finish(first,count,other,rest):
        if count and rest and (other-first-count)&1:
            # The first candidate on the right has the same verdict as the
            # final one on the left. All subsequent cuts keep them together.
            other += 1
            rest -= 1

        def place(i):
            return first+i if i<count else other+i-count
        low,high = 0,count+rest
        while high-low>1:
            mid = (low+high)//2
            if right(place(mid)):
                low = mid
            else:
                high = mid
        return bool(place(low)&1)

    while p+x+q>1:
        cut = p+tree[0] if tree else cut_rule(t,p,x,q)
        if cut==0 or cut==p+x+q:
            # With extra time the R767 bound may allow a constant comparison.
            # Skip it. Its truthful branch has exactly the same line state.
            t -= 1
            continue
        t -= 1
        if right(start+cut):
            if cut>=p+x:
                return finish(start+p,x,start+cut,p+x+q-cut)
            start += min(p,cut)
            x -= max(0,cut-p)
            p = abs(p-cut)
            tree = tree[2] if tree else ()
        else:
            if cut<=p:
                return finish(start,cut,start+p,x)
            q = abs(p+x-cut)
            x = min(x,cut-p)
            tree = tree[1] if tree else ()
    return bool(start&1)


def _answers(probe,leaves):
    bits = tuple(probe(leaves))
    if len(bits)!=len(leaves) or any(b not in (0,1) for b in bits):
        raise ValueError("One binary discrepancy per leaf required")
    return bits


def example(probe):
    """D=6, W>=84. Explicit optimal plan in three rounds. Actual discrepancy bits."""
    u,v = _answers(probe,(15,18))
    w, = _answers(probe,(18 if not (u or v) else 15,))
    last = (
        ((23,23,23),lambda z:sum(z)>=2),
        ((18,23),lambda z:z==(0,1)),
        ((18,18,23),lambda z:z==(0,0,1)),
        ((10,15),lambda z:z==(0,1)),
        ((23,),lambda z:z==(1,)),
        ((10,10),lambda z:z==(0,0)),
        ((10,15),lambda z:z==(0,1)),
        ((10,10,10),lambda z:sum(z)<2),
    )
    leaves,yes = last[4*u+2*v+w]
    return yes(_answers(probe,leaves))


def diagnose(index,rounds,probe):
    """Decide the predicate in a nested_frontier.Frontier with one possible lie."""
    n,c = index.n,index.cost
    t = cost(c,rounds)
    if not c:
        return index.threshold<=0
    if c==1:
        return sum(_answers(probe,(index.edge(0),)*3))>=2
    if n==64 and index.threshold==84 and rounds==3:
        return example(probe)
    rotation = index._rotation()

    def ask(batch):
        edges = tuple(index.edge((rotation+i-1)%c) for i in batch)
        leaves = tuple((e-1)%n+1 for e in edges)
        bits = _answers(probe,leaves)
        return tuple(v^(e>n) for v,e in zip(bits,edges))

    base = index.threshold<n
    r = min(rounds or t,t)
    if r==1:
        # A true prefix word has positive label exactly at an odd number of ones.
        bits = ask(tuple(i for i in range(1,c+1) for _ in range(3)))
        flags = [sum(bits[i:i+3])>=2 for i in range(0,len(bits),3)]
        return base^bool(flags[0] and not flags[-1] and sum(flags)&1)
    if r==t and c>=8:
        tree = _prefix(t,0,c+1,0)
        if tree is not None:
            return base^_implicit(t,c,ask,tree,bounds._cut)
        tree = _exact_prefix(t,0,c+1,0)
        if tree is None:
            raise AssertionError(("Missing ordered prefix",c,t))
        return base^_implicit(t,c,ask,tree,_one)
    a,b = (1<<(2*c))-1,0
    while _mixed(c,a|b):
        batch = _state(c,a,b,t,r)
        if not batch or len(batch)>t:
            raise AssertionError(("Missing strategy",c,a,b,t,r))
        for i,v in zip(batch,ask(batch)):
            a,b = _move(c,a,b,i,v)
        t -= len(batch)
        r = min(r-1,t)
        if not a|b:
            raise ValueError("Replies require more than one lie")
    return base^bool(_color(next(_positions(a|b)),c))


def finite_lemmas():
    """Boundary capacities, base for the lower bound and short internal prefixes."""
    capacities = []
    worst = None
    for t in range(1,14):
        m = 1
        while frontier(t,m+1,0)>=0:
            m += 1
        capacities.append(m)
        for x in range(2,m+1):
            for i in range(1,x//2+1):
                p,q = frontier(t-1,i,x-i),frontier(t-1,x-i,i)
                if min(p,q)<0:
                    continue
                margin = 1000*((1<<t)-(t+3)*x-p-q+2*t+200)-12*x
                if margin<0:
                    raise AssertionError((t,x,i,margin))
                if worst is None or margin<worst[0]:
                    worst = margin,t,x,i

    for c in range(8,21,2):
        if _exact_prefix(cost(c),0,c+1,0) is None:
            raise AssertionError(("internal",c))
    for m in range(2,20):
        c = 1<<m
        t = cost(c)
        if (1<<(t-1))>=c*(t+3) or (1<<t)<c*(t+4):
            raise AssertionError(("peak",c,t))
    return capacities,worst


def verify(depth,t,r):
    """Replay all honest histories and place the lie at every possible occurrence."""
    index = Frontier(depth,t)
    target = cost(index.cost,r)
    count = worst = 0
    for j,(weight,mask) in enumerate(decoded(depth)):
        def run(lie):
            nonlocal count,worst
            asked = batches = 0

            def probe(batch):
                nonlocal asked,batches
                batches += 1
                bits = [mask[s-1]^int(i==lie) for i,s in enumerate(batch,asked+1)]
                asked += len(bits)
                return bits

            verdict = diagnose(index,r,probe)
            if verdict!=(weight>=t) or asked>target or (r and batches>r):
                raise AssertionError((depth,t,r,j,lie,asked,verdict))
            worst = max(worst,asked)
            count += 1
            return asked

        for lie in range(1,run(None)+1):
            run(lie)
    if worst!=target:
        raise AssertionError(("Price not attained",depth,t,r,worst,target))
    return count


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--threshold",type=int)
    parser.add_argument("--exhaustive",action="store_true")
    parser.add_argument("--lemmas",action="store_true")
    args = parser.parse_args()
    threshold = args.threshold if args.threshold is not None else peak(args.depth)
    index = Frontier(args.depth,threshold)
    print("C",index.cost,"adaptive",cost(index.cost))
    if index.cost<=32:
        for r in range(1,max(1,cost(index.cost))+1):
            print("rounds",r,"checks",cost(index.cost,r))
    if args.lemmas:
        print("capacities / minimum margin",finite_lemmas())
    if args.exhaustive:
        total = 0
        for d in range(3,args.depth+1):
            for t in range(peak(d)+2):
                size = Frontier(d,t).cost
                for r in range(1,max(1,cost(size))+1):
                    total += verify(d,t,r)
            print("through depth",d,"transcripts",total,flush=True)
