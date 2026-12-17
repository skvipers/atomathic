"""R715, R718–719. A selected child's old direction also steers its parent."""
from itertools import product
from math import gcd, lcm

from . import nested_tape as nt


def turn_word(width, depth, feedback=True):
    """Output at each visit for an initially empty child. Includes leaf parity."""
    child = nt.Nested(width, depth, feedback=feedback)
    word = bytearray()
    while True:
        word.append(len(word)%2 ^ (child.root.direction if feedback else 0))
        child.step()
        if child.blank():
            return word


def phases(n, word, check=0, tree=None):
    """Smallest visible period, full period and visits to each child per visible period."""
    total = len(word)
    p = lcm(2, (word+word).index(word, 1))
    count = [0]*n
    i = d = 0
    for t in range(1, 2*n*p**n+1):
        if t <= check:
            if tree.state() != ("".join(str(v%2) for v in count),i,d):
                raise AssertionError(t)
            tree.step()
        d ^= word[count[i]%p]
        count[i] += 1
        i = (i+1-2*d)%n
        if not (i or d or count[0]%p) and all(v%p == 0 for v in count):
            full = t*lcm(*(total//gcd(total,v) for v in count))
            return t, full, count
    raise AssertionError("no return within the finite state bound")


def measured(n, depth, feedback=True):
    tree = nt.Nested(n, depth, feedback=feedback)
    word = turn_word(n, depth-1, feedback)
    return phases(n, word, 10000, tree)


def verify():
    starts = (nt.two_level(bits, regs, feedback=True)
              for bits in range(16) for regs in product(range(4), repeat=3))
    print("exhaustive", nt.verify(2,2,starts,feedback=True))
    for n, depth, count in ((2,3,16), (3,2,816)):
        print("orbit", n, depth, nt.verify(n,depth,nt.orbit(n,depth,count,feedback=True),feedback=True))


if __name__ == "__main__":
    verify()
    for n, depth in ((2,2),(2,3),(3,2),(3,3),(4,2),(5,2)):
        for mode in (False, True):
            print(n,depth,mode,*measured(n,depth,mode))
