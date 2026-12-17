"""R767. Locate a flipped root reading when one leaf reply may also be wrong.

The candidates j=0,...,2n-1 are the vertices of a circle. The bit returned
by leaf s (one-based) is [s <= j < s+n], with j=0 for a clean record.
Every occurrence of a query costs one. Only the entire batch can be observed.

Internally a query is an edge number modulo n. An edge i cuts before vertex i.
The search returns None for failure, () for a solved node, or the next batch.
"""
from functools import lru_cache
from itertools import accumulate
from math import isqrt

from . import nested_damage as damage
from .nested_batches import _balanced
from .nested_noisy_bounds import adaptive_cost, locate_adaptive


def sphere(depth):
    """Information lower bound for arbitrarily adaptive questions."""
    size = 2*damage.leaves(depth)
    t = depth+1
    while (t+1)*size>1<<t:
        t += 1
    return t


def two_cost(depth):
    n = damage.leaves(depth)
    return n+3 if n<=8 else isqrt(20*n)


def _two_edges(depth):
    """First batch for two rounds. Edges 0 and n name the same leaf n."""
    n = damage.leaves(depth)
    if n<=8:
        return tuple(2*(i//2) for i in range(n))
    total = isqrt(20*n)+1
    h = 5*((total+5)//10)
    k = total-h
    return tuple(i*n//k for i in range(k))


def _two_rounds(depth,probe):
    """Use O(sqrt(n)) storage, even if the full circle does not fit."""
    if depth==1:
        return locate_adaptive(depth,probe)
    n = damage.leaves(depth)

    def oriented(edges):
        readings = tuple(probe(tuple((i-1)%n+1 for i in edges)))
        if len(readings)!=len(edges) or any(b not in (0,1) for b in readings):
            raise ValueError("One binary reply per check required")
        # A normalized one means the candidate is just to the right of this cut.
        return [b==(1<=i<=n) for b,i in zip(readings,edges)]

    cuts = _two_edges(depth)
    bits = oriented(cuts)
    distance = sum(bits)
    candidates = []
    for i,(start,stop) in enumerate(zip(cuts,cuts[1:]+(n,))):
        # One half gives prefix words, the other their complements.
        distance += 1-2*bits[i]
        for offset,errors in ((0,distance),(n,len(bits)-distance)):
            if errors<=1:
                candidates.extend((j+offset,errors) for j in range(start,stop))
    if not candidates:
        raise ValueError("Replies require more than one lie")
    if len(candidates)==1:
        return candidates[0][0] or None
    start = max(range(len(candidates)),key=lambda i:
                (candidates[i][0]-candidates[i-1][0])%(2*n))
    ordered = candidates[start:]+candidates[:start]
    sizes = [3-a-b for (_,a),(_,b) in zip(ordered,ordered[1:])]
    cuts = tuple(j for (j,_),k in zip(ordered[1:],sizes) for _ in range(k))
    bits = oriented(cuts)
    distance = sum(bits)
    pos = 0
    for (j,errors),k in zip(ordered,[0]+sizes):
        distance += k-2*sum(bits[pos:pos+k])
        pos += k
        if distance+errors<=1:
            return j or None
    raise ValueError("Replies require more than one lie")


@lru_cache(None)
def _honest(t,r):
    """Maximum ordered candidates resolved when the lie is already spent."""
    if not r:
        return 1
    return _balanced(t+r,r)


@lru_cache(None)
def _weight(t,r):
    """Upper bound on p+(2r+1)x+q of any solvable ordered state."""
    if not r:
        return 1
    if r==1:
        return t+3
    return max((k+1)*_weight(t-k,r-1)+2*_clean(t-k,r-1) for k in range(t+1))


@lru_cache(None)
def _clean(t,r):
    return min(_honest(t,r),(1<<t)//(t+1),_weight(t,r)//(2*r+1))


def _around(low,high,target):
    """Integers of [low,high] near target first, without allocating a list."""
    if low>high:
        return
    target = min(high,max(low,target))
    yield target
    for d in range(1,max(high-target,target-low)+1):
        if target-d>=low:
            yield target-d
        if target+d<=high:
            yield target+d


def _widths(t,r):
    if r>=t:
        return (1,)
    return _around(1,t,round(t/r))


def _line(t,r,p,x,q):
    """p and q spent candidates flank x candidates still allowed one lie."""
    if p>q:
        result = _ordered(t,min(r,t),q,x,p)
        if result is None:
            return None
        return tuple(p+x+q-i for i in reversed(result))
    return _ordered(t,min(r,t),p,x,q)


@lru_cache(None)
def _ordered(t,r,p,x,q):
    size = p+x+q
    if size<=1:
        return ()
    if (not r or size+t*x>1<<t or size>_honest(t,r)
            or (r<t and size+2*r*x>_weight(t,r))):
        return None
    if not x:
        for k in _widths(t,r):
            if k<size and size<=(k+1)*_honest(t-k,r-1):
                return tuple(i*size//(k+1) for i in range(1,k+1))
        return None

    # In a final batch consecutive codewords need distance 1, 2 or 3.
    direct = size-1+2*x-int(not p)-int(not q)
    if t>=direct:
        return tuple(i for i in range(1,size)
                     for _ in range(1+int(p<i<=p+x)+int(p<=i<p+x)))
    if r==1:
        return None
    if r==t:
        return _one(t-1,r-1,p,x,q)

    for k in _widths(t,r):
        if (x>(k+1)*_clean(t-k,r-1) or size>(k+1)*_honest(t-k,r-1)
                or size+2*r*x>(k+1)*_weight(t-k,r-1)+2*_clean(t-k,r-1)):
            continue
        result = _row(t-k,r-1,k,p,x,q)
        if result is not None:
            return result
    return None


def _possible(t,r,p,x,q):
    if p+x+q<=1:
        return True
    if not r:
        return False
    if not x:
        return p+q<=_honest(t,r)
    if r==1:
        return p+3*x+q-1-int(not p)-int(not q)<=t
    return _ordered(t,min(t,r),min(p,q),x,max(p,q)) is not None


def _one(t,r,p,x,q,pads=None):
    """Monotonicity in the cut. Advancing it only strengthens the left child."""
    low,high = 1,p+x+q-1
    if pads:
        p,q,first_max,last_max,both_max = pads
        if x>both_max:
            return None
        low,high = p+max(0,x-last_max),p+min(x,first_max)
    while low<=high:
        i = (low+high)//2
        kept = min(x,max(0,i-p))
        if not _possible(t,r,min(i,p),kept,x-kept+max(0,i-p-x)):
            high = i-1
        elif not _possible(t,r,max(p-i,0)+kept,x-kept,min(q,p+x+q-i)):
            low = i+1
        else:
            return (i-p if pads else i,)
    return None


def _tail_part(length,groups,cell,h):
    """Minimum spent tail still attached to the nearest clean group."""
    if not groups:
        return length
    return max(0,length-groups*h+cell)


@lru_cache(None)
def _suffix(t,r,prev,cell,k,q,last_limit):
    """Maximum extra clean length in k more groups, or -1 if impossible.

    prev is the spent contribution already fixed on the left. The right
    tail q may spill into all remaining groups. If last_limit is not None,
    the wide state instead attaches q strictly to the final group.
    """
    h = _honest(t,r)
    if prev+cell>h:
        return -1
    best = -1
    if last_limit is None or (not k and cell<=last_limit):
        final = _tail_part(q,k,cell,h)
        if _possible(t,r,prev,cell,final):
            best = 0
    if not k:
        return best
    cap = min(_clean(t,r),h-prev-cell,_weight(t,r)-prev-(2*r+1)*cell)
    for nxt in range(cap,-1,-1):
        if _possible(t,r,prev,cell,nxt):
            rest = _suffix(t,r,cell,nxt,k-1,q,last_limit)
            if rest>=0:
                best = max(best,nxt+rest)
    return best


def _row(t,r,k,p,x,q,pads=None):
    """Find k threshold cuts of an ordered state. Empty groups allow repeats."""
    if k==1:
        return _one(t,r,p,x,q,pads)
    h,cap = _honest(t,r),_clean(t,r)
    if p+x+q>(k+1)*h or x>(k+1)*cap:
        return None
    left,right,first_max,last_max,both_max = pads or (0,0,x,x,2*x)
    for prefix in range(k+1 if p else 1):
        groups = k-prefix
        if x>(groups+1)*cap:
            break
        low = max(0 if pads else 1,x-groups*cap)
        high = min(x,cap,first_max)
        for cell in _around(low,high,x//(groups+1)):
            before = _tail_part(p,prefix,cell,h)
            prev = left+before
            end = min(last_max,both_max-cell,cap) if pads else None
            if _suffix(t,r,prev,cell,groups,q+right,end)<x-cell:
                continue
            # Reconstruct a witnessing partition for this exact length.
            cuts = [min(i*h,p-before) for i in range(1,prefix+1)]
            need = x-cell
            while groups and (need or pads):
                for nxt in _around(max(0,need-(groups-1)*cap),min(cap,need),need//groups):
                    if (_possible(t,r,prev,cell,nxt)
                            and _suffix(t,r,cell,nxt,groups-1,q+right,end)>=need-nxt):
                        break
                else:
                    raise AssertionError("Missing feasible suffix")
                cuts.append(p+x-need)
                prev,cell = cell,nxt
                need -= cell
                groups -= 1
            if pads:
                return tuple(cuts)
            after = _tail_part(q,groups,cell,h)
            cuts.extend(p+x+q-min(i*h,q-after) for i in range(groups,0,-1))
            return tuple(i for i in cuts if 0<i<p+x+q)
    return None


def _hits(n,candidates,h):
    """Fewest paired cuts leaving at most h spent candidates on each arc."""
    if len(candidates)<=1:
        return ()
    # Every short arc containing h+1 candidates requires a cut. Long arcs
    # already contain one of every pair of antipodal cuts.
    turns = candidates+tuple(j+2*n for j in candidates)
    intervals = [(a+1,b) for i,a in enumerate(candidates)
                 if (b:=turns[i+h])-a<n] if h<len(candidates) else []
    return _stab(n,intervals)


def _stab(n,intervals):
    """Smallest nonempty set hitting closed integer intervals modulo n."""
    if not intervals:
        return (0,)
    best = None
    for start in {b%n for _,b in intervals}:
        remaining = []
        for a,b in intervals:
            low = (a-start)%n
            high = low+b-a
            if low and high<n:
                remaining.append((high,low))
        chosen = [0]
        for high,low in sorted(remaining):
            if low>chosen[-1]:
                chosen.append(high)
        if best is None or len(chosen)<len(best):
            best = tuple((start+i)%n for i in chosen)
    return best


@lru_cache(None)
def _spent(t,r,n,candidates):
    """Only one round can precede reduction from a circle to an interval."""
    if len(candidates)<=1:
        return ()
    if not r or t==0 or len(candidates)>1<<t:
        return None
    for k in _widths(t,r):
        h = _honest(t-k,r-1)
        if len(candidates)>2*k*h:
            continue
        cuts = _hits(n,candidates,h)
        if len(cuts)<=k:
            return cuts
    return None


def _triad(t,r,a,b,c):
    """Alternating gaps of the three-query circle, after an inconsistent word."""
    n = a+b+c
    candidates = tuple(range(a))+tuple(range(a+b,n))+tuple(range(n+a,n+a+b))
    return _spent(t,r,n,candidates) is not None


@lru_cache(None)
def _wide(t,r,a,b):
    """After two distinct initial queries, E has size a, each spent side size b.

    Positions relative to E are [0,a), [a,n) and [n+a,2n). A query inside
    [a,n) and its opposite split both spent sides in opposite orientations.
    """
    n = a+b
    if not r or n+b+t*a>1<<t or n>_honest(t,r) or (r<t and a>_clean(t,r)):
        return None
    if t>=n+2*a:
        return (0,0)+tuple(i for i in range(1,a) for _ in range(3))+(a,a)+tuple(range(a+1,n))
    if r==1:
        return None
    if r>=t:
        cut = _one(t-1,r-1,0,a,0,(b,b,a,a,2*a))
        if cut is not None or n+t*a-a>1<<(t-1):
            return cut
    for k in _widths(t,r):
        h,cap = _honest(t-k,r-1),_clean(t-k,r-1)
        for d in range(k+1 if b>=2 else 1):
            c = k-d
            if a>(c+1)*cap:
                continue
            if not d:
                cuts = _row(t-k,r-1,c,0,a,0,(b,b,a,a,2*a))
                if cuts is not None:
                    return cuts
                continue
            # y and z are lengths of the spent tails that agree with the
            # clean arc on all d external queries. Both are positive.
            for y in range(1,min(b,h+1)):
                for z in range(max(1,b-y-(d-1)*h),min(b-y,h)+1):
                    inside = b-y-z
                    if not c and d>1 and y+z>h:
                        continue
                    if d==1:
                        if not c and not _triad(t-k,r-1,a,y,z):
                            continue
                        limits = (h-y,h-z,2*a) if c else (a,a,2*a)
                    elif d==2:
                        limits = h-inside,h-inside,2*a
                    else:
                        limits = a,a,(d-1)*h-inside
                    clean = _row(t-k,r-1,c,0,a,0,(z,y,*limits))
                    if clean is None:
                        continue
                    # Orient the cuts in [a,n). Internal gaps may have to
                    # accommodate clean candidates spending a lie at either end.
                    start,end = (clean[0],a-clean[-1]) if clean else (a,a)
                    cuts = list(clean)+[a+y]
                    for i in range(1,d):
                        limit = h-max(end if i==1 else 0,start if i==d-1 else 0)
                        used = min(inside,limit)
                        cuts.append(cuts[-1]+used)
                        inside -= used
                    if inside:
                        raise AssertionError("Internal gaps not fully assigned")
                    return tuple(cuts)
    return None


def _cycle(t,r,n,k):
    """Circular composition of n as k gaps. The other k gaps repeat them."""
    if n>k*_clean(t,r) or (2*r+3)*n>k*_weight(t,r):
        return None
    for a in range((n+k-1)//k,min(n,_clean(t,r))+1):
        for b in _around(max(0,n-(k-1)*a),min(n-a,a),n//k):
            if _line(t,r,0,a,b) is None:
                continue

            @lru_cache(None)
            def extend(prev,current,rest,count):
                if not count:
                    if rest or current<b or _line(t,r,prev,current,a) is None:
                        return None
                    if _line(t,r,current,a,b) is None:
                        return None
                    if k==3 and not _triad(t,r,a,b,current):
                        return None
                    return ()
                low = max(0,rest-(count-1)*a)
                high = min(a,rest-b if count>1 else rest)
                for nxt in _around(low,high,rest//count):
                    if _line(t,r,prev,current,nxt) is None:
                        continue
                    suffix = extend(current,nxt,rest-nxt,count-1)
                    if suffix is not None:
                        return (nxt,)+suffix
                return None

            gaps = extend(a,b,n-a-b,k-2)
            if gaps is not None:
                return tuple(accumulate((0,a,b)+gaps[:-1]))
    return None


@lru_cache(None)
def first(depth,rounds,budget):
    """Return a feasible initial batch (edges modulo n), or None."""
    n = damage.leaves(depth)
    t,r = budget,min(rounds,budget)
    if r<1 or 2*n*(t+1)>1<<t or (r<t and n>_clean(t,r)):
        return None
    if t>=3*n:
        return tuple(i for i in range(n) for _ in range(3))
    if r==1:
        return None
    # A single initial question has two complementary subgames, so its
    # successor batch can always be asked at the same time.
    choices = (2,) if r==t else _around(2,t,round(t/r))
    for k in choices:
        u,v = t-k,min(t-k,r-1)
        if k==2:
            for a in range(n//2,0,-1):
                b = n-a
                if _wide(u,v,b,a) is not None and _wide(u,v,a,b) is not None:
                    return (0,a)
            if _line(u,v,0,n,0) is not None and _spent(u,v,n,tuple(range(2*n))) is not None:
                return (0,0)
        else:
            result = _cycle(u,v,n,k)
            if result is not None:
                return result
    return None


@lru_cache(None,typed=True)
def cost(depth,rounds=None):
    """Exact minimax number of leaf checks. None means unrestricted rounds."""
    n = damage.leaves(depth)
    if rounds is not None and (type(rounds) is not int or rounds<1):
        raise ValueError("Positive round limit required")
    if rounds==1:
        return 3*n
    if rounds==2:
        return two_cost(depth)
    best = adaptive_cost(depth)
    if rounds is None or rounds>=best-1:
        return best
    for t in range(best,3*n+1):
        if first(depth,rounds,t) is not None:
            return t
    raise AssertionError("Triple repetition must work")


def _next(t,r,n,alive,spent):
    """Reconstruct a next batch from the actual feedback, including lies."""
    candidates = sorted(alive|spent)
    start = max(range(len(candidates)),key=lambda i:(candidates[i]-candidates[i-1])%(2*n))
    candidates = candidates[start:]+candidates[:start]
    if (candidates[-1]-candidates[0])%(2*n)<n:
        p = next((i for i,j in enumerate(candidates) if j in alive),len(candidates))
        cuts = _line(t,r,p,len(alive),len(spent)-p)
        if cuts is not None:
            return tuple(candidates[i]%n for i in cuts)
    elif not alive:
        return _spent(t,r,n,tuple(sorted(spent)))
    else:
        origin = next(j for j in alive if (j-1)%(2*n) not in alive)
        cuts = _wide(t,r,len(alive),n-len(alive))
        if cuts is not None:
            return tuple((origin+c)%n for c in cuts)
    raise AssertionError(("Impossible continuation",t,r,n,alive,spent))


def locate(depth,rounds,probe):
    """Ask probe(tuple_of_one_based_leaves), return j, or None for a clean trace."""
    n = damage.leaves(depth)
    t = cost(depth,rounds)
    if rounds==1:
        leaves = tuple(s for s in range(1,n+1) for _ in range(3))
        bits = tuple(probe(leaves))
        if len(bits)!=3*n or any(b not in (0,1) for b in bits):
            raise ValueError("One binary reply per check required")
        flags = [sum(bits[i:i+3])>=2 for i in range(0,3*n,3)]
        boundary = next((i for i,b in enumerate(flags) if b!=flags[0]),n)
        j = boundary if flags[0] else (n+boundary)%(2*n)
        if sum((s<=j<s+n)!=b for s,b in zip(leaves,bits))>1:
            raise ValueError("Replies require more than one lie")
        return j or None
    if rounds==2:
        return _two_rounds(depth,probe)
    if rounds is None or rounds>=t-1:
        return locate_adaptive(depth,probe)
    r = min(t,rounds or t)
    alive,spent = set(range(2*n)),set()
    cuts = first(depth,r,t)
    while len(alive)+len(spent)>1:
        if not cuts or not r or len(cuts)>t:
            raise AssertionError("Insufficient budget")
        leaves = tuple((i-1)%n+1 for i in cuts)
        replies = tuple(probe(leaves))
        if len(replies)!=len(leaves) or any(b not in (0,1) for b in replies):
            raise ValueError("One binary reply per check required")
        for s,b in zip(leaves,replies,strict=True):
            old = alive
            alive = {j for j in alive if (s<=j<s+n)==b}
            spent = {j for j in spent if (s<=j<s+n)==b}|(old-alive)
        t -= len(cuts)
        r = min(t,r-1)
        if not alive and not spent:
            raise ValueError("Replies require more than one lie")
        if len(alive)+len(spent)>1:
            cuts = _next(t,r,n,alive,spent)
    return (alive|spent).pop() or None
