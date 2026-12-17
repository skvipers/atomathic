"""R721–723, R725. Which histories can one arrow encode?"""
import argparse
from itertools import product

from . import nested_tape as nt


def period(depth):
    if type(depth) is not int or depth < 1:
        raise ValueError("Positive integer depth required")
    return nt.period(depth)


def zero_direction(depth, t):
    """Empty start. Each extra level contributes at the all-ones residues."""
    if type(t) is not int or t < 0:
        raise ValueError("Expected a nonnegative time")
    period(depth)
    trailing = ((t+1) & -(t+1)).bit_length()-1
    return min(depth, max(0, trailing-1)) % 2


def compatible(depth, samples):
    """Check arbitrary (time, arrow) observations without allocating a period."""
    p = period(depth)
    known = {}
    for t,b in samples:
        if type(t) is not int or t < 0 or b not in (0,1):
            raise ValueError("Invalid sample")
        if known.setdefault(t%p,b) != b:
            return False
    return len(known) < p or sum(known.values())%2 == 1


def from_word(word):
    """Construct a tree with all initial positions zero and the prescribed arrows."""
    word = tuple(word)
    n = len(word)
    if n < 4 or n & (n-1) or any(b not in (0,1) for b in word) or sum(word)%2 != 1:
        raise ValueError("Need a binary word of odd weight and power-of-two length >= 4")
    tree = nt.Nested(2,n.bit_length()-2,feedback=True)

    def build(w):
        root = nt.Node(direction=w[0])
        if len(w) == 4:
            root.marked = {i for i in (0,1) if w[i] != w[i+1]}
            return root
        # Unweave alternating turns; undo the alternating part of the leaf parity.
        for i in (0,1):
            child = build([w[j]^w[(j+1)%len(w)]^(j//2%2) for j in range(i,len(w),2)])
            # Complementing the whole arrow history only changes this initial direction.
            if len(child.marked)%2:
                child.direction ^= 1
                root.marked.add(i)
            root.children[i] = child
        return root

    tree.root = build(word)
    return tree


def observe(tree, length):
    for _ in range(length):
        yield tree.root.direction
        tree.step()


def error_exponent(depth, readings, sparse=False):
    """Uniform states, equal priors. Optimal error is 2**(-exponent), None means zero."""
    p = period(depth)
    if type(readings) is not int or readings < 0:
        raise ValueError("Expected a nonnegative number of readings")
    if readings >= 2*p:
        return None
    phases = (readings+1)//2 if sparse else readings
    return 1+readings-min(p-1, phases)


def best_schedule(depth, readings):
    """One optimum for fixed sample count. Yield times in chronological order."""
    p = period(depth)
    error_exponent(depth, readings)
    count = min(readings,2*p)
    yield from range((count+1)//2)
    yield from range(p, p+count//2)


def exhaustive(depth):
    p = period(depth)
    count = 0
    for start in product(range(2),repeat=p-1):
        word = start+(1-sum(start)%2,)
        tree = from_word(word)
        if tuple(observe(tree,p)) != word:
            raise AssertionError(word)
        count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth",type=int,default=99)
    parser.add_argument("--exhaustive",action="store_true")
    args = parser.parse_args()
    d = args.depth
    p = period(d)
    print("depths",d,d+1,"max shared prefix",2*p-1,"guaranteed readings",2*p)
    for t in (2*p-2,2*p-1):
        print("empty start at",t,zero_direction(d,t),zero_direction(d+1,t))
    for k in sorted({min(18,2*p), p, min(p+8,2*p), 2*p}):
        print("readings",k,"error exponents (consecutive / arbitrary)",
              error_exponent(d,k),error_exponent(d,k,True))
    if args.exhaustive:
        for i in (1,2,3):
            print("constructed and replayed",i,exhaustive(i))
