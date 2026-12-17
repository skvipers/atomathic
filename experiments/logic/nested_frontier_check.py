"""Independent finite checks for R772–775 using R760 or direct tilted triangles."""
from itertools import accumulate

from . import nested_damage as damage, nested_threshold as threshold
from .nested_frontier import Frontier, hardest, jumps


def triangle(p,b=0):
    """Values at all integer abscissae, calculated without splitting into halves."""
    n = 1<<p
    return [b*x+sum(min(x%h,(-x)%h) for h in (1<<i for i in range(1,p+1)))
            for x in range(n+1)]


def components(p):
    """h_p(q) for all q. There is one upward crossing per component."""
    f = triangle(p)
    delta = [0]*(max(f)+2)
    for a,b in zip(f,f[1:]):
        if a<b:
            delta[a+1] += 1
            delta[b+1] -= 1
    return list(accumulate(delta))[:-1]


def parity_sums(p):
    """g_p(q), over positive indices of the same parity."""
    g = components(p)
    for k in range(p-2,0,-2):
        for i,v in enumerate(components(k)):
            g[i] += v
    return g


def ranges(values):
    out = []
    for value in values:
        if out and value==out[-1][1]+1:
            out[-1] = (out[-1][0],value)
        else:
            out.append((value,value))
    return tuple(out)


def compare(depth,all_edges=False):
    """Compare the formula, including *all* maximizers, with a complete sweep."""
    n = 1<<depth
    w = threshold.weights(depth)
    costs = threshold.fixed_costs(w)
    result = hardest(depth)
    maximum = max(costs)
    best = ranges(t for t,c in enumerate(costs) if c==maximum)
    if (maximum,best)!=(result.cost,result.intervals):
        raise AssertionError((depth,maximum,best,result))
    if depth>=3:
        changes = [b-a for a,b in zip(costs,costs[1:]+[0])]
        high,low = max(changes),min(changes)
        rise = tuple(i for i,v in enumerate(changes) if v==high)
        fall = tuple(i for i,v in enumerate(changes) if v==low)
        result = jumps(depth)
        if (high,rise,-low,fall)!=(result.rise,result.up_at,result.fall,result.down_at):
            raise AssertionError((depth,high,rise,low,fall,result))
    if all_edges:
        for t,price in enumerate(costs+[0]):
            index = Frontier(depth,t)
            actual = [index.edge(i) for i in range(index.edges)]
            if index.cost!=price or actual!=threshold.boundaries(w,t):
                raise AssertionError((depth,t,actual,price))
    return max(costs[:n+1]),max(costs[n+1:],default=0),best


def large(depth):
    """Use R760 only on the chosen j, without constructing its leaf vector."""
    n = 1<<depth
    worst = hardest(depth)
    f = Frontier(depth,worst.intervals[0][0])
    if f.cost!=worst.cost:
        raise AssertionError((depth,f.cost,worst))
    for j in (0,1,n-1,n,n+n//4,2*n-1):
        asked = []

        def observe(batch):
            asked.extend(batch)
            return [s<=j<s+n for s in batch]

        answer = f.diagnose(depth,observe)
        actual = sum(damage.counts(depth,j)[1:]) if j else 0
        if answer!=(actual>=f.threshold) or len(asked)>f.cost.bit_length():
            raise AssertionError((depth,j,actual,answer,len(asked)))
    return f.states,f.cost.bit_length()


if __name__=="__main__":
    for p in range(1,7):
        g = parity_sums(p)
        print("g",p,max(g),[q for q,v in enumerate(g) if v==max(g)])
    for d in range(1,18):
        print("depth / low / high / maximizing intervals",d,*compare(d,3<=d<=10))
    for d in (16,40,64,1000):
        print("depth / index states / adaptive budget",d,*large(d))
