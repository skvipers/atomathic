"""R802–803. Two rounds for up to two reading errors, with a nondyadic outer grid."""
import argparse
from dataclasses import dataclass

from . import nested_pairs as pairs


@dataclass(frozen=True)
class Plan:
    depth: int

    def __post_init__(self):
        if pairs.leaves(self.depth)<16:
            raise ValueError("This construction starts at depth four")

    @property
    def n(self):
        return 1<<self.depth

    @property
    def block(self):
        return 1<<(self.depth//2)

    @property
    def gap(self):
        return 3*(self.n//self.block)//2

    def cuts(self):
        """Positions 1..n/2. Repeat this same grid in the next quarter."""
        return sorted({3,*[1<<i for i in range(self.depth)],
                       *range(self.gap,self.n//2,self.gap)})

    def extra(self):
        # The end of each direction level supplies a code bit. An inside
        # point detects the exceptional first (silent) 2S-block.
        anchors = {2,*[(2<<i)-1 for i in range(1,self.depth)],
                   *[3*(1<<i)-1 for i in range(self.depth-1)]}
        return {t for t in anchors if t<self.n//2 and not self.block<=t<2*self.block}

    def budget(self):
        """Formula valid even when materializing either packet is infeasible."""
        count = self.depth+(self.block+2)//3
        return 3*count+self.block+len(self.extra()),self.gap-1

    def first(self):
        n,B = self.n,self.block
        packet = [*range(B,2*B),*self.extra()]
        for s in self.cuts():
            packet.extend([n//2+s-1,n+s-1,n+n//2+s-1])
        return tuple(sorted(packet))


def label_plan(n,block,cut,labels):
    """One leaf per residue except the last. Last directions also separate copies."""
    count = n//block
    groups = {}
    for q in labels:
        groups.setdefault(q%count,[]).append(q)
    last = next(reversed(groups))
    marks = {r:n-1+r*block+cut for r in groups if r!=last}
    arrows = {r:n//2+(r*block+cut-1)%(n//2) for r,g in groups.items() if len(g)==2}

    def decode(bits):
        residue = next((r for r,t in marks.items() if bits[t]),last)
        return groups[residue][bits[arrows[residue]] if residue in arrows else 0]

    return [*marks.values(),*arrows.values()],decode


def _separate(plan,bits):
    """Intervals of the two indices, or None if they have a common interval."""
    n = plan.n
    cuts = plan.cuts()
    edge = [0,*cuts,*[n//2+i for i in cuts]]
    leaf = [bits[n+s-1] for s in edge[1:]]
    late = [bits[n//2+s-1] for s in cuts]
    if leaf[-1]:
        k = sum(late)
        j = k if not k or late[0] else len(leaf)-k
        i = sum(b^(index>j) for index,b in enumerate(leaf,1))
        return (edge[i],edge[i+1]),(n+edge[j],n+edge[j+1])
    if not any(leaf):
        return None
    i,j = leaf.index(1),len(leaf)-leaf[::-1].index(1)
    shift = n if any(late) else 0
    return (shift+edge[i],shift+edge[i+1]),(shift+edge[j],shift+edge[j+1])


def _missing(j):
    """What the code of R782 throws away. Constant on each outer interval."""
    return j if j<4 else 1<<(j.bit_length()-1)


def _offsets(s,gap,low):
    """Possible positions of the smaller index, relative to a block of width 2s."""
    return [u for u in range(max(0,s-gap+1),s) if s+(u^low)-u<gap]


def solve(plan,ask):
    """ask accepts a collection of T and returns all answers acquired so far."""
    n,B,h = plan.n,plan.block,plan.gap
    bits = ask(plan.first())
    outer = _separate(plan,bits)
    delta = (bits[2]^bits[3])+sum(bits[(2<<i)-1]<<i for i in range(1,plan.depth))
    if outer:
        (x,_),(y,end) = outer
        # The leading bit is known from each interval. Find the larger
        # index with the last directions in mixed halves, or leaves otherwise.
        delta ^= _missing(x)^_missing(y)
        if x<n<=y:
            queries = [n//2+(cut-1)%(n//2) for cut in range(y+1,end)]
        else:
            queries = [n-1+cut%n for cut in range(y+1,end)]
        bits = ask(queries)
        exact = y+sum(bits[t]^pairs.response(n,t,(x,y)) for t in queries)
        return tuple(j for j in (exact^delta,exact) if j)
    if not delta:
        return ()
    s = 1<<(delta.bit_length()-1)
    length = 2*s
    if s<B:
        # Both endpoints lie in the same B-block. Its direction layer
        # returns the exact interval unless this block is 0 or 1.
        marked = [i for i in range(B) if bits[B+i]]
        if marked:
            u,v = marked[0],marked[-1]+1
            query,decode = label_plan(n,B,u+1,range(2,2*n//B))
            q = decode(ask(query))
            return q*B+u,q*B+v
    # The pair straddles the middle of its 2s-block. Determine its
    # label and one relative offset in parallel. The threshold is
    # always inactive in block 1, hence the separate leaf fallback.
    first_block = not bits[3*s-1]
    offsets = _offsets(s,h,delta-s)
    base = n+length-1 if first_block else length-1
    probes = [base+u for u in offsets[1:]]
    label = []
    if not first_block:
        if s<B:
            candidates = range(2,B//s)
        elif s==B and n==B*B:
            per_quarter = n//(4*B)
            candidates = (q for q in range(2,2*n//length) if (q%per_quarter)%3!=1)
        else:
            candidates = range(2,2*n//length)
        label,decode = label_plan(n,length,s,candidates)
    bits = ask([*label,*probes])
    q = 1 if first_block else decode(bits)
    u = offsets[sum(1-bits[t] for t in probes)]
    return q*length+u,q*length+(u^delta)


def locate(depth,probe):
    """The input is a batch oracle. No access to the actual error tuple."""
    plan = Plan(depth)
    answers = {}
    batches = []

    def ask(registers):
        packet = tuple(sorted(set(registers)-answers.keys()))
        if packet:
            if len(batches)>=2 or len(packet)>plan.budget()[len(batches)]:
                raise AssertionError(("Invalid packet",batches,len(packet)))
            batches.append(len(packet))
            answers.update(zip(packet,pairs._answers(probe,packet),strict=True))
        return answers

    return solve(plan,ask)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=10)
    parser.add_argument("--errors",nargs="*",type=int)
    args = parser.parse_args()
    plan = Plan(args.depth)
    print("first / second / total",*plan.budget(),sum(plan.budget()))
    if args.errors is not None:
        errors = tuple(sorted(args.errors))
        if len(errors)>2 or len(set(errors))<len(errors) or any(not 0<x<2*plan.n for x in errors):
            parser.error("Use up to two different reading numbers")
        if plan.depth>40:
            parser.error("Omit --errors to compute just the budget for large depths")
        sizes = []

        def replies(packet):
            sizes.append(len(packet))
            return [pairs.response(plan.n,t,errors) for t in packet]

        found = locate(plan.depth,replies)
        print("recovered",found,"packets",sizes)
        if found!=errors:
            raise AssertionError((found,errors))
