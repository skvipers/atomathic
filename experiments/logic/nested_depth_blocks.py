"""R812–814, R817–818. Ordered blocks, independently permuted before reading.

The external clock supplies all block/step indices. The only variable state
is (tag, register, parity). The 40-level certificate enumerates its reachable
values at every layer, so labels need not be encoded as three Python ints.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import gcd,isqrt,prod


def order(x):
    if x<=0:
        raise ValueError("Positive integer required")
    return (x&-x).bit_length()-1


def bits(states):
    return (states-1).bit_length()


def bounds(h,g):
    """Bit bounds from equal weight increments and the direct first-block counter."""
    if type(g) is not int or type(h) is not int or h<2 or not 1<=g<=h:
        raise ValueError("Expected 1 <= g <= H and H >= 2")
    r = 1<<(h-g)
    base = bits(2*(h-1))
    needed = 1+(g+r-2)//r if r>1 else g-1
    if r == 2 and h >= 4 and h % 2 == 0:
        # R818 improves the lower bound even for order-dependent states.
        needed = h//2 + 1
    return max(base,needed),max(base,g-1)


def equal_increments(rows,widths):
    """R817. Find nonempty contiguous sums of the same size in all rows.

    Row i has increments 1..widths[i]. Its first prod(widths)/widths[i]
    increments suffice. Only a strictly positive common sum is returned.
    """
    r = len(widths)
    if not r or len(rows)!=r or any(type(w) is not int or w<1 for w in widths):
        raise ValueError("Invalid row bounds")
    current = [0]*r
    positions = [0]*r
    seen = {}
    while True:
        i = min(range(r),key=current.__getitem__)
        key = tuple(x-current[i] for x in current)
        if key in seen:
            return tuple(zip(seen[key],positions))
        seen[key] = positions.copy()
        if positions[i]>=len(rows[i]):
            raise ValueError("Not enough increments to find a common sum")
        step = rows[i][positions[i]]
        if type(step) is not int or not 1<=step<=widths[i]:
            raise ValueError("Increment outside the promised range")
        current[i] += step
        positions[i] += 1


def counterexample(h,g,capacity,step):
    """Construct two indistinguishable records under R817 on a small instance.

    The user-supplied transition step(state,time,bit) is deterministic and
    initially in state 0. This demonstration materializes the two records.
    """
    bounds(h,g)
    if type(capacity) is not int or capacity<2 or g==h:
        raise ValueError("This construction needs at least four states and two blocks")
    if h>17:
        raise ValueError("Use the analytic bound for larger records")
    r,s,w = 1<<(h-g),1<<(g-1),1<<capacity
    if capacity*r-r+1>g-1:
        raise ValueError("The collision condition does not hold")
    m = (w//2)**(r-1)
    word = bytearray()
    gaps = []
    positions = []
    state = 0

    def run(st,data):
        for t,b in enumerate(data,len(word)+1):
            st = step(st,t,b)
        return st

    for i in range(r):
        row = []
        starts = []
        ones = 0
        for _ in range(m):
            ends = {}
            for x in range(w+1):
                last = run(state,bytes(w-x)+bytes([1])*x)
                if last in ends:
                    break
                ends[last] = x
            else:
                raise ValueError("Transition uses more states than promised")
            lo = ends[last]
            row.append(x-lo)
            starts.append(len(word)+w-x)
            ones += lo
            state = last
            word.extend(bytes(w-lo)+bytes([1])*lo)
        gaps.append(row)
        positions.append(starts)
        tail = bytes([1])*(s-ones)+bytes(3*s+ones-w*m)
        state = run(state,tail)
        word.extend(tail)
    other = word.copy()
    for starts,row in zip(positions,gaps):
        for start,d in zip(starts,row):
            if d%2:
                other[start:start+d] = bytes([1])*d
                return bytes(word),bytes(other)
    selected = equal_increments([[d//2 for d in row] for row in gaps],[w//2]*r)
    if sum(gaps[0][slice(*selected[0])])==s:
        selected = [(0,1)]*r
    for (a,b),starts,row in zip(selected,positions,gaps):
        for j in range(a,b):
            other[starts[j]:starts[j]+row[j]] = bytes([1])*row[j]
    return bytes(word),bytes(other)


@lru_cache(maxsize=32)
def _drift(seq):
    return sum(Fraction(a-1,a*b) for a,b in zip(seq,seq[1:]))


@dataclass(frozen=True)
class Digits:
    """Read b new low bits up to their common power of two, after j zeros."""
    g: int
    j: int
    b: int
    moduli: tuple

    def __post_init__(self):
        if not 0<=self.j<self.j+self.b<self.g or not self.moduli:
            raise ValueError("Invalid digit group")
        total = 2
        for a in self.moduli:
            if type(a) is not int or a<3 or gcd(total,a)>1:
                raise ValueError("Expected odd pairwise coprime moduli")
            total *= a
        if self.error()>=1:
            raise ValueError("Rounding could lose a digit")

    def error(self):
        """Twice the worst absolute error after centering, as an exact rational."""
        seq = self.moduli
        return Fraction((2<<(self.g-self.j))-2,prod(seq))+(1<<self.b)*_drift(seq)

    def rate(self,i):
        a = self.moduli[i]
        return pow((1<<(self.j+self.b))*(prod(self.moduli)//a),-1,a)

    def transfer(self,i,z):
        """Change the denominator by nearest rounding, or return the digit."""
        a = self.moduli[i]
        if i+1<len(self.moduli):
            b = self.moduli[i+1]
            return ((z*b+a//2)//a)%b
        m = prod(self.moduli)
        center = 1<<(self.g-self.j)
        return ((2*(z<<self.b)*m-2*center*a+a*m)//(2*a*m))%(1<<self.b)

    def read(self,w):
        """Compressed repeated blocks, useful for checking the divisibility lemma."""
        z = 0
        for i,a in enumerate(self.moduli):
            z = self.transfer(i,(z+self.rate(i)*w)%a)
        return z


def _odd_powers(count,target):
    """Powers of distinct small primes, each at least target."""
    n = 3
    for _ in range(count):
        while any(n%k==0 for k in range(3,isqrt(n)+1,2)):
            n += 2
        a = n
        while a<target:
            a *= n
        yield a
        n += 2


def balanced(h,g):
    """General upper bound in bits and a concrete list of digit groups.

    Use the direct first-block counter instead if the list is empty.
    """
    _,direct = bounds(h,g)
    if g<=2:
        return direct,()
    s = min(g-1,isqrt(1<<(h-g)))
    b = (g+s-2)//s
    # The first term in the error bound is <= 1/4, the second < 1/2.
    size = max(1<<((g+2+s)//s),s<<(b+1))
    seq = tuple(_odd_powers(s,size))
    groups = tuple(Digits(g,j,min(b,g-j-1),seq) for j in range(0,g-1,b))
    cost = bits(2*(h-1+max(seq)))
    return (cost,groups) if cost<direct else (direct,())


def two_blocks(h,g):
    """Direct low bits first, then an odd counter on the second block."""
    _,direct = bounds(h,g)
    if g==h:
        return direct,g-1
    def cost(j):
        return bits(max(2*(h-1),1<<j,2*(j+(2<<(g-j))-1)))
    k = min(range(1,g),key=cost,default=1)
    return (cost(k),k) if cost(k)<direct else (direct,g-1)


def general_recover(h,g,weights,method="balanced"):
    """One weight per block for testing. All within-block operations are additions.

    The clock determines i,j,group. No accumulated past weight is used.
    """
    bounds(h,g)
    if method not in ("balanced","direct","two"):
        raise ValueError("Invalid scheme")
    groups = balanced(h,g)[1] if method=="balanced" else ()
    k = two_blocks(h,g)[1] if method=="two" else g-1
    stage = i = label = parity = z = 0
    for step,w in enumerate(weights,1):
        if type(w) is not int or not 0<=w<=2<<g:
            raise ValueError("Invalid block weight")
        parity ^= w&1
        if step>1 and not step&(step-1) and parity:
            label = g+order(step)
        if not label and groups:
            group = groups[stage]
            z = group.transfer(i,(z+w*group.rate(i))%group.moduli[i])
            i += 1
            if i==len(group.moduli):
                stage += 1
                i = 0
                if z:
                    label = g-group.j-order(z)
                elif stage==len(groups):
                    label = 1
                z = 0
        elif not label and step==1:
            z = w%(1<<k)
            label = g-order(z) if z else int(k==g-1)
            z = 0
        elif not label:
            a = (2<<(g-k))-1
            x = w*pow(1<<k,-1,a)%a or a
            label = g-k-order(x) if order(x)<g-k else 1
        if step==1<<(h-g):
            return label
    raise ValueError("Incomplete observation")


# Compact 32-block witness. The first block measures W mod 128.
# Stages read blocks 2 to 30. The final two blocks use a short lookup.
GROUPS = (
    Digits(35,7,3,(49,53,61,55,57,59)),
    Digits(35,10,3,(47,49,51,53,55)),
    Digits(35,13,3,(43,47,49,53,51)),
    Digits(35,16,3,(43,45,47,49)),
    Digits(35,19,3,(37,41,43,45)),
    Digits(35,22,4,(39,41,43)),
    Digits(35,26,3,(37,39)),
)
SCHEDULE = tuple((group,i) for group in GROUPS for i in range(len(group.moduli)))
TAIL = tuple(5 if x==24 else order(x) for x in range(1,32))
SEEDS = (7,20,10,0,21,11,1,22,12,25,23,21,3,12,14,12,25)
START = (0,0,0)


def accumulate(block,state,ones):
    """Consume any part of one block. Use ones = 0 or 1 for individual bits."""
    tag,z,p = state
    p ^= ones&1
    if tag>0:
        return tag,0,p
    if tag<0:
        return tag,(z+ones)%32 if block==31 else 0,p
    if block==1:
        return tag,(z+ones)%128,p
    if block<=30:
        group,i = SCHEDULE[block-2]
        return tag,(z+ones*group.rate(i))%group.moduli[i],p
    if block==31:
        return tag,(z+ones*pow(1<<29,-1,17))%17,p
    return tag,(z+ones*pow(17<<29,-1,31))%31,p


def close(block,state):
    """The clock supplies this operation at a block's last transition."""
    tag,z,p = state
    if block>1 and not block&(block-1) and p:
        return 35+order(block),0,p
    if tag>0:
        return tag,0,p
    if tag<0:
        if block==30 and p:
            # Even count of whole blocks. No small depth remains possible.
            return 29,0,p
        if block==31:
            return 35-(order(z) if z else 5),0,p
        return tag,0,p
    if block==1:
        return (-1 if z%64 else 29 if z else 0),0,p
    if block<=30:
        group,i = SCHEDULE[block-2]
        z = group.transfer(i,z)
        if i+1==len(group.moduli) and z:
            return 35-group.j-order(z),0,p
        return 0,z,p
    if block==31:
        return 0,SEEDS[z],p
    return 6-TAIL[z],0,p


def recover(weights):
    """H=40, g=35. One compressed simulation of 32 independently permuted blocks."""
    state = START
    for block,w in enumerate(weights,1):
        if type(w) is not int or not 0<=w<=1<<36:
            raise ValueError("Invalid block weight")
        state = close(block,accumulate(block,state,w))
        if block==32:
            return state[0]
    raise ValueError("Expected 32 blocks")


def layers():
    """Overapproximate within-block states by closure under reading another 1.

    A zero keeps the state. Closing a block at any point in this closure
    also includes all transitions that occur after the actual 2**36 bits.
    """
    states = {START}
    for block in range(1,33):
        todo = list(states)
        while todo:
            s = accumulate(block,todo.pop(),1)
            if s not in states:
                states.add(s)
                todo.append(s)
        inside = tuple(sorted(states))
        states = {close(block,s) for s in states}
        yield inside,tuple(sorted(states))
    if any(not 1<=d<=40 for d,_,_ in states):
        raise AssertionError("Invalid terminal state")


def widths():
    for inside,labels in layers():
        yield len(inside)
    yield len(labels)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--maximum",type=int,default=40)
    parser.add_argument("--group",type=int,default=35)
    args = parser.parse_args()
    h,g = args.maximum,args.group
    lower,direct = bounds(h,g)
    general,groups = balanced(h,g)
    print("blocks / block size",1<<(h-g),2<<g)
    print("bits lower / direct / two / balanced",lower,direct,two_blocks(h,g)[0],general)
    if (h,g)==(40,35):
        print("twice the rounding errors",*[str(group.error()) for group in GROUPS])
        print("layer capacities including output",*widths())
        print("bits in the 32-block strategy",bits(max(widths())))
