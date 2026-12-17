"""Direct simulations for R756–758. No impulse formulas in the trace generator."""
import argparse
from itertools import product
from random import Random

from . import nested_decode as decoder, nested_tape as nt


def start(depth,positions,directions,leaves):
    """Build by physical addresses, breadth first, left to right."""
    tree = nt.Nested(2,depth,feedback=True)
    nodes = [nt.Node(pos=p,direction=d) for p,d in zip(positions,directions,strict=True)]
    tree.root = nodes[0]
    for i in reversed(range(len(nodes))):
        for slot in (0,1):
            j = 2*i+1+slot
            if j<len(nodes):
                nodes[i].children[slot] = nodes[j]
                bit = len(nodes[j].marked)%2
            else:
                bit = leaves[j-len(nodes)]
            if bit:
                nodes[i].marked.add(slot)
    return tree


def original(tree):
    """Read registers directly in order visited within each layer."""
    layer = [tree.root]
    directions = bytearray([0])
    for h in range(tree.depth):
        directions.extend(node.direction for node in layer)
        if h+1<tree.depth:
            layer = [node.children[node.pos^i] for i in (0,1) for node in layer]
    leaves = bytearray((node.pos^i) in node.marked for i in (0,1) for node in layer)
    return directions,leaves


def observe(tree,count):
    bits = bytearray()
    for _ in range(count):
        bits.append(tree.root.direction)
        tree.step()
    return bits


def xor(a,b):
    return bytearray(i^j for i,j in zip(a,b,strict=True))


def direct(depth,positions,directions,leaves):
    tree = start(depth,positions,directions,leaves)
    d,l = original(tree)
    trace = observe(tree,(2<<depth)-1)
    if decoder.state(trace)!=(d,l):
        raise AssertionError("Absolute state mismatch")
    return d,l,trace


def exhaustive():
    pairs = fixed = 0
    for pos in product(range(2),repeat=3):
        records = [direct(2,pos,d,l) for d in product(range(2),repeat=3)
                   for l in product(range(2),repeat=4)]
        for (d,l,a),(e,m,b) in product(records,repeat=2):
            delta = xor(a,b)
            target = xor(d,e),xor(l,m)
            if decoder.mixed(delta)!=target:
                raise AssertionError((pos,d,l,e,m))
            pairs += 1
            if l==m:
                if decoder.arrows(delta[:3])!=target[0]:
                    raise AssertionError((pos,d,e))
                fixed += 1
    return fixed,pairs


def masks(depth=4):
    """All direction changes on one nonempty background with nonzero positions."""
    rng = Random(756)
    n = 1<<depth
    pos = rng.choices((0,1),k=n-1)
    dirs = rng.choices((0,1),k=n-1)
    leaves = rng.choices((0,1),k=n)
    base = start(depth,pos,dirs,leaves)
    old,_ = original(base)
    ref = observe(base,n-1)
    count = 0
    for mask in product(range(2),repeat=n-1):
        tree = start(depth,pos,xor(dirs,mask),leaves)
        new,_ = original(tree)
        delta = xor(ref,observe(tree,n-1))
        if decoder.arrows(delta)!=xor(old,new):
            raise AssertionError(mask)
        count += 1
    return count


def graph_check():
    """Measure only the root lane of the R715 edge queue, without Nested.step."""
    graph,stride,encode = nt.network(2,3,feedback=True)
    turns = nt.branch.turn_table(graph)
    pos = (1,0,1,1,0,0,1)
    leaves = (1,0,0,1,1,1,0,1)

    def record(directions,bits):
        tree = start(3,pos,directions,bits)
        q = encode(tree)
        trace = bytearray()
        for _ in range(15):
            # At the sampling boundary the first pulse is on lane 2*pos + direction.
            trace.append(int(q[0][1].split(".")[0])%2)
            q = nt.branch.run(turns,q,stride)[0]
        if decoder.state(trace)!=original(tree):
            raise AssertionError((directions,bits))
        return trace

    ref = record([0]*7,leaves)
    count = 0
    for directions in product(range(2),repeat=7):
        delta = xor(ref,record(directions,leaves))
        expected,_ = original(start(3,pos,directions,leaves))
        if decoder.arrows(delta[:7])!=expected:
            raise AssertionError(directions)
        count += 1
    return count


def large(depth=15,count=12000):
    """Keep the other changes identical while toggling physical path 10110."""
    rng = Random(756)
    n = 1<<depth
    pos = [0]*(n-1)
    dirs = rng.choices((0,1),k=n-1)
    leaves = rng.choices((0,1),k=n)
    index = int("110110",2)-1  # heap index of physical path 10110
    other = rng.sample([i for i in range(n-1) if i!=index],count)
    changed = dirs.copy()
    for i in other:
        changed[i] ^= 1
    old,old_leaves,ref = direct(depth,pos,dirs,leaves)
    results = []
    for bit,neighbor in ((0,0),(1,0),(1,1)):
        changed[index] = dirs[index]^bit
        if neighbor:
            changed[int("100110",2)-1] ^= 1  # T=44, physical path 00110
        new,_,reading = direct(depth,pos,changed,leaves)
        delta = xor(ref[:n-1],reading[:n-1])
        sums = decoder.prefix_xor(delta)
        recovered = decoder.arrows(delta)
        if recovered!=xor(old,new) or recovered[45]!=bit:
            raise AssertionError("Large mask mismatch")
        results.append((sum(recovered),delta[44],sums[45],sums[13],decoder.changed(sums,45)))
    mixed_dirs = rng.choices((0,1),k=n-1)
    mixed_leaves = rng.choices((0,1),k=n)
    d,l,trace = direct(depth,pos,mixed_dirs,mixed_leaves)
    if decoder.mixed(xor(ref,trace))!=(xor(old,d),xor(old_leaves,l)):
        raise AssertionError("Mixed changes mismatch")
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exhaustive",action="store_true")
    args = p.parse_args()
    print("changed, delta45, Z45, Z13, x45",large())
    if args.exhaustive:
        print("depth 2, same leaves / all pairs",exhaustive())
        print("depth 4, all masks",masks())
        print("depth 3, graph masks",graph_check())
