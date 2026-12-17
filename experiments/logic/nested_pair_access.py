"""R805, R807–810. Missing trusted bits in two-error diagnosis."""
import argparse
from collections import defaultdict
from decimal import Decimal,localcontext
from itertools import combinations,product

from .nested_pairs import leaves


def edge(n,t):
    """Missing register T as an edge. Vertex 0 joins all terminals."""
    if t>=n:
        i = t-n
        if i<2:
            return 0,1
        if i<4:
            return 0,0
        width = 1<<(i.bit_length()-2)
        return 0,width+i%width
    if t<4:
        return 0,t
    half = 1<<(t.bit_length()-2)
    return t,half+t%half


class Forest:
    def __init__(self):
        self.parent = {}
        self.size = defaultdict(lambda:1)
        self.links = defaultdict(list)

    def root(self,t):
        while t in self.parent:
            p = self.parent[t]
            self.parent[t] = self.parent.get(p,p)
            t = p
        return t

    def add(self,x,y,t):
        u,v = self.root(x),self.root(y)
        if u==v:
            return False
        if self.size[u]<self.size[v]:
            u,v = v,u
        self.parent[v] = u
        self.size[u] += self.size[v]
        self.links[x].append((y,t))
        self.links[y].append((x,t))
        return True

    def path(self,x,y):
        back = {x:None}
        todo = [x]
        while y not in back:
            p = todo.pop()
            for v,t in self.links[p]:
                if v not in back:
                    back[v] = p,t
                    todo.append(v)
        while x!=y:
            y,t = back[y]
            yield t


def _adjacent(n,i):
    return tuple(sorted(j for j in (i,(i+1)%(2*n)) if j))


def _test(depth,unavailable):
    n = leaves(depth)
    m = n//2
    lost = set()
    for t in unavailable:
        if type(t) is not int or not 1<=t<2*n:
            raise ValueError("Invalid register number")
        lost.add(t)
    graph = Forest()
    if depth==1:
        for t,versions in ((1,((1,),(2,3))),(2,((),(2,3))),(3,((),(3,)))):
            if t in lost:
                return lost,graph,versions
        return lost,graph,None
    for t in sorted(lost):
        if m<=t<n:
            versions = tuple(tuple(a for a in (v,(n+v)%(2*n)) if a) for v in (t,t+1))
            return lost,graph,versions
        if n<=t<n+m and t+m in lost:
            return lost,graph,(_adjacent(n,t),_adjacent(n,t+m))
        u,v = edge(n,t)
        if not graph.add(u,v,t):
            cycle = [t,*graph.path(u,v)]
            # Every cycle goes through the terminal. The edge to
            # the unmarked root denotes the zero answer.
            tags = [_adjacent(n,e-n) for e in cycle if e>=n]
            if len(tags)==1:
                tags.append(())
            return lost,graph,tuple(tags)
    return lost,graph,None


def collision(depth,unavailable):
    """Return two indistinguishable histories, or None if always repairable."""
    return _test(depth,unavailable)[2]


def packet(depth,unavailable=()):
    """Complete any permissible omissions to a minimum fixed repair packet."""
    lost,graph,conflict = _test(depth,unavailable)
    if conflict:
        raise ValueError("Ambiguous even with all other registers")
    n = 1<<depth
    for t in range(1,n//2):
        if t not in lost and graph.add(*edge(n,t),t):
            lost.add(t)
    return tuple(t for t in range(1,2*n) if t not in lost)


def critical_pairs(depth):
    """Pairs of individually optional registers whose joint loss prevents repair."""
    n = leaves(depth)
    m = n//2
    if depth==1:
        return
    for t in range(1,m):
        width = 1<<(t.bit_length()-1)
        base = n if t==1 else n+width+t
        incident = (base,base+width)
        if t<4:
            incident = (t,*incident)
        yield from combinations(incident,2)
    for i in range(m if m>2 else 0):
        if i not in (2,3):
            yield n+i,n+m+i


def mandatory_count(depth):
    return 3 if leaves(depth)==2 else (1<<(depth-1))+2


def _distribution(depth,available,missing,connected):
    """Sum over legal omissions of all optional registers.

    Each entry gives the weights of the open component with zero and
    one terminal, under two incoming flags for the leaf twins.
    """
    leaves(depth)
    if depth==1:
        return 1
    # An upper vertex contributes two private leaf edges and the
    # edge to its parent, which is handled when joining to the parent.
    choices = (None,0,1)
    weights = (available*available,available*missing)
    bottom = {}
    for height in range(depth-2):
        current = {}
        for flags in product((False,True),repeat=2):
            total = [0,0]
            for chosen in choices:
                if not height and chosen is not None and flags[chosen]:
                    continue
                x = int(chosen is not None)
                acc = [0,0]
                acc[x] = weights[x]
                if height:
                    for side in range(2):
                        free,bound = bottom[(flags[side],chosen==side)]
                        off = available*(bound if connected else free+bound)
                        zero = off+missing*free
                        one = missing*bound
                        acc = [acc[0]*zero,acc[1]*zero+acc[0]*one]
                total = [total[i]+acc[i] for i in (0,1)]
            current[flags] = total
        bottom = current

    # Register 1 and its leaves 0,1 meet the terminal independently.
    total = 0
    for chosen in choices:
        x = int(chosen is not None)
        term = weights[x]*(available if x else missing if connected else available+missing)
        if bottom:
            for side in range(2):
                free,bound = bottom[(chosen==side,False)]
                term *= available*(bound if connected else free+bound)+missing*free
        total += term
    return total


def plans(depth):
    """Number of distinct minimum single batches (all registers have unit cost)."""
    return _distribution(depth,1,1,True)


def reliable_sets(depth):
    """Number of sufficient subsets of all registers, with no price restriction."""
    return _distribution(depth,1,1,False)


def reliability(depth,available,protect=False):
    """Independent register availability, optionally keeping all mandatory bits."""
    if isinstance(available,Decimal) and not available.is_finite() or not 0<=available<=1:
        raise ValueError("Availability must be between zero and one")
    count = mandatory_count(depth)
    def evaluate(p):
        factor = 1 if protect else p**count
        return factor*_distribution(depth,p,1-p,False)

    if not isinstance(available,(float,Decimal)):
        return evaluate(available)
    # Repeated squaring amplifies early absolute errors by up to order 2**D.
    # Preserve the input exactly, then round only the final probability.
    with localcontext() as ctx:
        ctx.prec += (depth*31)//100+12
        result = evaluate(Decimal(available))
    return float(result) if isinstance(available,float) else +result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=6)
    parser.add_argument("--miss",type=int,nargs="*",default=[])
    parser.add_argument("--p",type=Decimal,default=Decimal("0.99"))
    args = parser.parse_args()
    d = args.depth
    print("mandatory",mandatory_count(d),"critical pairs",0 if d==1 else 3 if d==2 else (1<<d)+3)
    print("collision",collision(d,args.miss))
    if d<=12:
        print("minimum packets",plans(d),"sufficient sets",reliable_sets(d))
    print("availability / success / protected",args.p,reliability(d,args.p),reliability(d,args.p,True))
