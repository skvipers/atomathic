"""R744–745. Program a finite prefix using only initial directions."""
import argparse
from itertools import product

from . import nested_observer as obs, nested_tape as nt


def from_prefix(bits, depth=None, leaves=None):
    """Fixed zero addresses. Leaves in path order 00..0, 00..1, ... ."""
    bits = tuple(bits)
    if depth is None:
        depth = max(1,len(bits).bit_length())
    tree = nt.Nested(2,depth,feedback=True)
    n = 1 << depth
    if len(bits)>=n or any(b not in (0,1) for b in bits):
        raise ValueError("Provide at most 2**depth - 1 bits")
    leaves = (0,)*n if leaves is None else tuple(leaves)
    if len(leaves)!=n or any(b not in (0,1) for b in leaves):
        raise ValueError("Provide one bit per leaf")

    def build(x,start):
        node = nt.Node(direction=x[0])
        if len(x)==1:
            node.marked = {i for i in range(2) if leaves[start+i]}
            return node
        for i in range(2):
            # Child contributes its direction XOR its initial leaf parity XOR visit parity.
            y = tuple(x[j]^x[j+1]^(j//2%2) for j in range(i,len(x)-1,2))
            child = build(y,start+i*(len(y)+1))
            if len(child.marked)%2:
                node.marked.add(i)
                child.direction ^= 1
            node.children[i] = child
        return node

    tree.root = build(bits+(0,)*(n-1-len(bits)),0)
    return tree


def compatible(word,leaves=None):
    """Exactly the two invariants of the fixed-leaf class, relative to a reference."""
    word = tuple(word)
    size = len(word)
    if size<4 or size&(size-1) or any(b not in (0,1) for b in word):
        raise ValueError("Expected a complete binary period")
    n = size//2
    tree = from_prefix((),size.bit_length()-2,leaves)
    mask = tuple(a^b for a,b in zip(word,obs.observe(tree,size)))
    return mask[:n]==mask[n:] and sum(mask[:n])%2==0


def directions(tree,depth):
    nodes = [tree.root]
    for _ in range(depth-1):
        nodes = [node.children[i] for node in nodes for i in range(2)]
    return tuple(node.direction for node in nodes)


def exhaustive(depth):
    n = 1 << depth
    count = 0
    for leaves in product(range(2),repeat=n):
        for prefix in product(range(2),repeat=n-1):
            tree = from_prefix(prefix,depth,leaves)
            word = tuple(obs.observe(tree,2*n))
            if word[:n-1]!=prefix or not compatible(word,leaves):
                raise AssertionError((leaves,prefix,word))
            count += 1
    return count


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bits",nargs="?",default="1011010")
    p.add_argument("--exhaustive",action="store_true")
    args = p.parse_args()
    if not args.bits or set(args.bits)-set("01"):
        p.error("Expected a nonempty binary prefix")
    tree = from_prefix(map(int,args.bits))
    print("depth",tree.depth,"zero leaves",1<<tree.depth)
    for i in range(1,tree.depth+1):
        print("level",i,"".join(map(str,directions(tree,i))))
    print("period","".join(map(str,obs.observe(tree,nt.period(tree.depth)))))
    if args.exhaustive:
        for i in (1,2,3):
            print("depth",i,"tested",exhaustive(i))
