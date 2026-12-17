"""R748–750. First arrival, impulse response and extending an operating tree."""
import argparse
from copy import deepcopy
from itertools import product

from . import nested_tape as nt, nested_arrows as arrows


def first(path):
    """One-based reading. Path digits are relative to each parent's current position."""
    number = 1
    for bit in reversed(tuple(path)):
        if bit not in (0,1):
            raise ValueError("Binary path required")
        number = 2*number+bit
    return number


def address(number):
    if type(number) is not int or number < 1:
        raise ValueError("Readings start at one")
    return tuple((number >> i)&1 for i in range(number.bit_length()-1))


def impulse(number, reading):
    """Impact at a one-based reading, relative to the instant of the intervention."""
    if type(number) is not int or number < 1 or type(reading) is not int or reading < 1:
        raise ValueError("Readings start at one")
    return int((reading-number) % (1 << number.bit_length()) < 2)


def _check(tree,path):
    if tree.width!=2 or not tree.feedback or len(path)>=tree.depth or any(i not in (0,1) for i in path):
        raise ValueError("Need a binary path to an arrow in a width-two feedback tree")


def relative(tree,path):
    _check(tree,path)
    node = tree.root
    digits = []
    for i in path:
        digits.append(i^node.pos)
        node = node.children.get(i,nt.Node())
    return tuple(digits)


def physical(tree,number):
    digits = address(number)
    _check(tree,digits)
    node = tree.root
    path = []
    for bit in digits:
        i = bit^node.pos
        path.append(i)
        node = node.children.get(i,nt.Node())
    return tuple(path)


def flip(tree,path):
    _check(tree,path)
    node = tree.root
    for i in path:
        if i not in node.children:
            node.children[i] = nt.Node()
        node = node.children[i]
    node.direction ^= 1


def compare(tree,paths,length):
    """Run both raw trees independently, with the same positions and leaf bits."""
    changed = deepcopy(tree)
    reference = deepcopy(tree)
    arrivals = []
    for path in paths:
        t = first(relative(tree,path))
        if physical(tree,t)!=tuple(path):
            raise AssertionError("inverse path")
        arrivals.append(t)
        flip(changed,path)
    for k in range(1,length+1):
        actual = reference.root.direction ^ changed.root.direction
        if actual != sum(impulse(t,k) for t in arrivals)%2:
            raise AssertionError((paths,arrivals,k,actual))
        reference.step()
        changed.step()


def graft(tree,block):
    """Keep the live tree. Replace each old leaf b with a new tape (b,0)."""
    _check(tree,())
    block = tuple(block)
    n = 1 << tree.depth
    if len(block)!=n or any(b not in (0,1) for b in block):
        raise ValueError("One new direction per former leaf required")
    # Compute only the new directions on a canonical copy, in first-visit order.
    prefix = tuple(arrows.obs.observe(deepcopy(tree),n-1))
    leaves = []

    def collect(node,level):
        for i in (node.pos,1-node.pos):
            if level==1:
                leaves.extend((int(i in node.marked),0))
            else:
                collect(node.children.get(i,nt.Node()),level-1)

    def attach(node,plan,level):
        if node.direction!=plan.direction:
            raise AssertionError("Existing direction would change")
        for j,i in enumerate((node.pos,1-node.pos)):
            if level==1:
                node.children[i] = plan.children[j]
            else:
                attach(node.children.setdefault(i,nt.Node()),plan.children[j],level-1)

    collect(tree.root,tree.depth)
    plan = arrows.from_prefix(prefix+block,tree.depth+1,leaves)
    attach(tree.root,plan.root,tree.depth)
    tree.depth += 1
    return prefix


def check_grafts():
    count = 0
    for bits in range(16):
        for regs in product(range(4),repeat=3):
            original = nt.two_level(bits,regs,feedback=True)
            expected = tuple(arrows.obs.observe(deepcopy(original),3))
            for block in product(range(2),repeat=4):
                tree = deepcopy(original)
                graft(tree,block)
                for a,b in zip((original.root,*original.root.children.values()),
                               (tree.root,*tree.root.children.values())):
                    if (a.pos,a.direction,a.marked)!=(b.pos,b.direction,b.marked):
                        raise AssertionError("Changed original register")
                if tuple(arrows.obs.observe(tree,7))!=expected+block:
                    raise AssertionError((bits,regs,block))
                count += 1
    return count


def exhaustive():
    count = 0
    for bits in range(16):
        for regs in product(range(4),repeat=3):
            tree = nt.two_level(bits,regs,feedback=True)
            for mask in range(1,8):
                paths = [p for i,p in enumerate(((),(0,),(1,))) if mask>>i&1]
                compare(tree,paths,8)
                count += 1
    return count


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",nargs="?",default="100")
    p.add_argument("--exhaustive",action="store_true")
    args = p.parse_args()
    if set(args.path)-set("01"):
        p.error("Expected a binary path")
    path = tuple(map(int,args.path))
    number = first(path)
    period = 1 << number.bit_length()
    print("first",number,"next",number+1,"repeat after",period,"inverse",address(number))
    if args.exhaustive:
        print("all depth-two starts and nonempty flip sets",exhaustive())
        print("all depth-two starts and grafted blocks",check_grafts())
