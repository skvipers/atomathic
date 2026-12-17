"""R795–798, R800, R811. Streaming width for depth observations."""
from dataclasses import dataclass

from .nested_depth_noise import Counter


@dataclass(frozen=True)
class Shuffled:
    """Worst-case R793 window in any order. The clock stops at a known length."""
    channel: Counter

    @property
    def states(self):
        return self.channel.copies<<(self.channel.maximum-1)

    def decode(self,residue):
        c = self.channel
        w = ((residue+c.losses+c.flips)//c.copies)%(self.states//c.copies)
        return c.maximum-((w&-w).bit_length()-1) if w else 1

    def read(self,stream):
        residue = 0
        states = self.states
        for i,b in enumerate(stream,1):
            if b not in (0,1):
                raise ValueError("Binary observations required")
            residue = (residue+b)%states
            if i==self.channel.received:
                return self.decode(residue)
        raise ValueError("Incomplete R793 window")

    def distinguish(self,x,y):
        """One count shared by both suffixes at the cut states-1."""
        if not 0<=x<y<self.states:
            raise ValueError("Prefix weights must be increasing in 0..states-1")
        c = self.channel
        base = self.states-c.losses-c.flips if y-x>=c.copies else self.states+c.insertions+c.flips
        return base-x


@dataclass(frozen=True)
class Ordered:
    """Noiseless minimal chronological window, one externally clocked pass."""
    maximum: int

    def __post_init__(self):
        if type(self.maximum) is not int or self.maximum<2:
            raise ValueError("At least two depths are required")

    @property
    def states(self):
        return 2*(self.maximum-1)

    @property
    def length(self):
        return 2<<self.maximum

    def step(self,state,t,bit):
        """One-based clock t. State labels are zero-based, including at the output."""
        if bit not in (0,1) or not 1<=t<=self.length or not 0<=state<self.states:
            raise ValueError("Invalid transition")
        best,parity = divmod(state,2)
        parity ^= bit
        if t==self.length:
            return self.maximum-1 if parity else best
        if t>=4 and t&(t-1)==0 and parity:
            best = t.bit_length()-3
        return best*2+parity

    def read(self,stream):
        state = 0
        for t,b in enumerate(stream,1):
            state = self.step(state,t,b)
            if t==self.length:
                return state+1
        raise ValueError("Incomplete chronological window")

    def witnesses(self):
        """All 2(H-1) smaller histories used for the last-bit lower bound."""
        for depth in range(1,self.maximum):
            p = 2<<depth
            for last in (0,1):
                word = bytes([1-last])+bytes(p-2)+bytes([last])
                yield depth,word*(self.length//p)


@dataclass(frozen=True)
class Checkpoints:
    """R811. Keep only the weight modulo 2q and the last odd-scale label."""
    channel: Counter

    @property
    def states(self):
        return 2*self.channel.copies*(self.channel.maximum-1)

    def cut(self,j):
        c = self.channel
        if type(j) is not int or not 1<=j<=c.maximum:
            raise ValueError("Invalid scale")
        return (c.copies<<(j+1))-c.losses+c.insertions

    def step(self,state,t,bit):
        """One-based received time. The final state is the answer minus one."""
        c = self.channel
        q = c.copies
        if bit not in (0,1) or not 1<=t<=c.received or not 0<=state<self.states:
            raise ValueError("Invalid transition")
        best,residue = divmod(state,2*q)
        residue = (residue+bit)%(2*q)
        scale,rem = divmod(t+c.losses-c.insertions,q)
        if not rem and scale>=4 and not scale&(scale-1):
            if (residue+c.losses+c.flips)//q%2:
                best = scale.bit_length()-3
            if t==c.received:
                return best
        return best*2*q+residue

    def read(self,stream):
        state = 0
        for t,b in enumerate(stream,1):
            state = self.step(state,t,b)
            if t==self.channel.received:
                return state+1
        raise ValueError("Incomplete checkpoint window")


def stages(maximum,width):
    """Successive (largest unresolved depth, size of deferred group)."""
    Ordered(maximum)
    if type(width) is not int or width<maximum:
        raise ValueError("The output layer itself has maximum distinct labels")
    high = maximum
    while high>1:
        small = max(1,high-(width-maximum+high)//2)
        yield high,small
        high = small


def times(maximum,width):
    """Lower and upper bounds on the clock horizon at a fixed width."""
    plan = tuple(stages(maximum,width))
    length = 2<<maximum
    if len(plan)==1:
        return length,length
    if maximum==width==5:
        # R800 excludes 85 by enumerating the last three transitions.
        return 86,86
    g = plan[0][1]
    low = length+(2<<g)-1-int(width%2 and width>=11)
    high = 1+sum((2<<h)-1-extra_overlap(h,a,width-maximum+h) for h,a in plan)
    return low,high


def extra_overlap(h,g,width):
    """The two-symbol overlap solves all remaining depths, in one suffix."""
    needed = 5 if g==2 else max(9,2*g-2)
    return int(g>1 and width%2 and h-g>=needed)


def two_symbol(h,g,fixed):
    """R798. Save y*=bit P_(g-1), in order to reuse two data symbols.

    Below, state numbers are local to the unsolved group. Before L,
    positive-depth tags > g get a parity each, then the small group
    uses at most four states. After L the first r slots are labels for
    h down to g+1. The other slots serve the tests of g and below.
    """
    r = h-g
    length = 2<<h
    half = 1<<g
    # Tag d>g uses 2*(d-g-1)+parity. The unassigned group moves two
    # slots to the right as soon as the last possible high tag is used.
    early = 2*(r-2)
    late = early+2

    def update(state,b,t):
        if t<=length:
            first = t<=length//2
            start = early if first else late
            if t==1:
                state = early
            if state<start:
                d = g+1+state//2
                p = (state&1)^b
                if t==length:
                    return 0 if p else h-d
                if t<=length//2 and t&(t-1)==0 and p:
                    d = t.bit_length()-2
                return 2*(d-g-1)+p
            low = state-start
            if first:
                saved,p = divmod(low,2)
                p ^= b
                if t==half:
                    saved = b
                if t>2*half and t&(t-1)==0 and p:
                    return 2*(t.bit_length()-2-g-1)+p
                if t==length//2:
                    return late+saved
                return early+2*saved+p
            if t<length-1:
                return late+(low^b)
            if t==length-1:
                # X if the tentative final bit disagrees with saved.
                # Otherwise M_x retains the current symbol x.
                return late+(2 if low^b else b)
            # At L, X remembers y only. M_x records y and running parity
            # of the new window beginning in x,y, with initial depth tag 1.
            if low==2:
                return r+b
            return r+2+2*b+(low^b)

        if state<r:
            return state
        k = t-length
        if k<=half:
            if state<r+2:
                # X is verified by y != y*. Its only legal small answer is g.
                if k<half:
                    return state
                return r if b!=state-r else 0
            index,p = divmod(state-r-2,2)
            high,y = divmod(index,2)
            # At J-2 suffix symbols we have seen the whole J-window
            # starting at x. Its parity tells g-1 from all smaller depths.
            if k==half-1 and g>2:
                high = p
            p ^= b
            if k<half:
                return r+2+4*high+2*y+p
            if b!=y:
                return 0
            best = g-1 if high else 1
            return r+1+2*(best-1)+p
        if state==r:
            return state
        index,p = divmod(state-r-1,2)
        p ^= b
        if k==2*half-2:
            return r if p else h-index-1
        span = k-half+2
        if index<g-2 and span&(span-1)==0 and p:
            index = span.bit_length()-3
        return r+1+2*index+p

    for t in range(1,length+2*half-1):
        def advance(state,b,t=t):
            if b not in (0,1):
                raise ValueError("Invalid input")
            return state if state<fixed else fixed+update(state-fixed,b,t)
        yield advance


def transitions(maximum,width):
    """Supply the externally clocked maps, one per *new* received bit.

    States 0..maximum-h-1 are absorbing depth labels in decreasing order.
    Other states hold a depth tag and a parity bit. The last symbol of one
    phase can also initialize the next parity within the same transition.
    """
    for h,g in stages(maximum,width):
        fixed = maximum-h
        if extra_overlap(h,g,width-fixed):
            machine = two_symbol(h,g,fixed)
            if fixed:
                # The last symbol of the previous phase has already
                # initialized this phase. Its parity is in the index.
                next(machine)
            yield from machine
            return
        length = 2<<h
        for t in range(1+int(h!=maximum),length+1):
            def advance(state,b,fixed=fixed,h=h,g=g,t=t,length=length):
                if b not in (0,1) or not 0<=state<width:
                    raise ValueError("Invalid input or state")
                if state<fixed:
                    return state
                index,parity = divmod(state-fixed,2)
                best = g+index
                parity ^= b
                if t==length:
                    if parity:
                        return maximum-h
                    if best>g or g==1:
                        return maximum-best
                    remaining = width-maximum+g
                    small = max(1,g-remaining//2)
                    initial = 2*(g-small-2) if extra_overlap(g,small,remaining) else 0
                    return maximum-g+initial+b
                if t>=4 and t&(t-1)==0 and parity:
                    best = max(g,t.bit_length()-2)
                return fixed+2*(best-g)+parity

            yield advance


def extended(maximum,width,stream):
    data = iter(stream)
    state = 0
    for step in transitions(maximum,width):
        state = step(state,next(data,None))
    return maximum-state


if __name__=="__main__":
    for depth in (2,3,4,7,10,40,100,1000):
        ordinary = Ordered(depth)
        shuffled = Shuffled(Counter(depth))
        print("H / clocked bits in order / shuffled bits",depth,
              (ordinary.states-1).bit_length(),(shuffled.states-1).bit_length())
