"""R710–711. A cell contains a tape. The exposed bit is its leaf parity."""
import argparse
from dataclasses import dataclass, field
from itertools import product

from . import branch, tape, tape_rules


@dataclass(slots=True, eq=False)
class Node:
    pos: int = 0
    direction: int = 0
    marked: set = field(default_factory=set)
    children: dict = field(default_factory=dict)


class Nested:
    """Lazy all-zero subtrees. Each visit follows one path, without Python recursion."""
    def __init__(self, width, depth, *, feedback=False):
        if type(depth) is not int or depth < 1 or type(width) is not int or width < 2:
            raise ValueError("Positive depth and width >= 2 required")
        self.width, self.depth = width, depth
        self.feedback = feedback
        self.root = Node()

    def step(self, reverse=False):
        cur, path = self.root, []
        for level in range(self.depth):
            if reverse:
                cur.pos = (cur.pos-tape.DELTA[cur.direction]) % self.width
            i = cur.pos
            old = (i in cur.marked) ^ reverse
            child = None
            if level+1 < self.depth:
                if i not in cur.children:
                    cur.children[i] = Node()
                child = cur.children[i]
            if self.feedback and not reverse and child is not None:
                cur.direction ^= child.direction
            cur.direction ^= int(old)
            if not reverse:
                cur.pos = (i+tape.DELTA[cur.direction]) % self.width
            cur.marked.symmetric_difference_update((i,))
            path.append((cur, i))
            cur = child
        if self.feedback and reverse:
            # Recover the child's old direction before undoing the parent's XOR.
            for parent, i in reversed(path[:-1]):
                parent.direction ^= parent.children[i].direction
        # A subtree that has returned to the default state needs no storage.
        for parent, i in reversed(path[:-1]):
            child = parent.children[i]
            if child.pos or child.direction or child.marked or child.children:
                break
            del parent.children[i]
        return tuple(i for _, i in path)

    def state(self):
        return ("".join(str(int(i in self.root.marked)) for i in range(self.width)),
                self.root.pos, self.root.direction)

    def blank(self):
        r = self.root
        return not (r.pos or r.direction or r.marked or r.children)

    def size(self):
        stack, total = [self.root], 0
        while stack:
            total += 1
            stack.extend(stack.pop().children.values())
        return total


def period(depth):
    return 1 << (depth+1)


def layout(n, depth, *, feedback=False):
    """Breadth-first node numbering. Head lanes = (active, position, direction)."""
    if n < 2 or depth < 1:
        raise ValueError("Invalid tree")
    leaves = n**depth
    heads = (leaves-1)//(n-1)
    lanes = 2*n+(heads-1)*4*n+2*leaves
    stride = 8*((4+int(feedback))*n*(depth-1)+depth*leaves+2)+2
    return heads, leaves, lanes, stride


def network(n, depth, *, feedback=False):
    heads, leaves, lanes, stride = layout(n, depth, feedback=feedback)
    extra = n*(depth-1) if feedback else 0

    def h(k, i, d, active=1):
        if k == 0:
            return 2*i+d
        return 2*n+(k-1)*4*n+active*2*n+2*i+d

    def bit(i, b):
        return lanes-2*leaves+2*i+b

    def node(lane, time):
        shift, t = divmod(time, stride)
        if shift and lane < 2*n:
            i, d = divmod(lane, 2)
            lane = h(0, (i+shift*tape.DELTA[d]) % n, d)
        return f"{lane}.{t}"

    graph = {}
    for lane in range(lanes):
        for t in range(stride):
            graph[node(lane, t)] = [node(lane, t-1), node(lane, t+1)]

    def gate(stage, control, pair, write):
        key = f"g{stage}:{control}:{pair[0]}."
        tape_rules.splice(graph, node, key, 8*stage+2, control, pair, write=write)

    # Parents precede children in the queue. Fan out only to the addressed child.
    for level in range(depth-1):
        parents = range((n**level-1)//(n-1), (n**(level+1)-1)//(n-1))
        for parent, slot, d in product(parents, range(n), range(2)):
            child = n*parent+1+slot
            control = h(parent, slot, d)
            enter = 2*n*level+2*slot+d
            leave = 2*n*(2*depth-3-level)+depth*leaves+2+2*slot+d+extra
            for i, s in product(range(n), range(2)):
                active = h(child, i, s)
                gate(enter, control, (h(child, i, s, 0), active), True)
                dest = (i+tape.DELTA[s]) % n
                gate(leave, control, (active, h(child, dest, s, 0)), True)

    # A one leaf toggles the direction of each active ancestor looking into its subtree.
    start = 2*n*(depth-1)
    if feedback:
        # Top down: read the old direction before the child reads its own child.
        for level in range(depth-1):
            parents = range((n**level-1)//(n-1), (n**(level+1)-1)//(n-1))
            for parent, slot, i in product(parents, range(n), range(n)):
                child = n*parent+1+slot
                gate(start+level*n+i, h(child,i,1), (h(parent,slot,0),h(parent,slot,1)), False)
        start += extra
    for i in range(leaves):
        k = heads+i
        # Two ancestors may both be present. Give each a separate crossing.
        for offset in range(depth):
            parent, slot = divmod(k-1, n)
            gate(start+i*depth+offset, bit(i, 1), (h(parent, slot, 0), h(parent, slot, 1)), False)
            k = parent
    for i, d in product(range(leaves), range(2)):
        parent, slot = divmod(heads+i-1, n)
        gate(start+depth*leaves+d, h(parent, slot, d), (bit(i, 0), bit(i, 1)), True)

    def edge(lane):
        return node(lane, -1), node(lane, 0)

    def encode(tree):
        if (tree.width, tree.depth) != (n, depth):
            raise ValueError("Tree shape mismatch")
        items, q = [tree.root], []
        for k in range(heads):
            cur = items[k]
            q.append(edge(h(k, cur.pos, cur.direction, int(k == 0))))
            if k*n+1 < heads:
                items.extend(cur.children.get(i, Node()) for i in range(n))
        for i in range(leaves):
            parent, slot = divmod(heads+i-1, n)
            q.append(edge(bit(i, int(slot in items[parent].marked))))
        return q

    return graph, stride, encode


def two_level(bits, registers, *, feedback=False):
    tree = Nested(2, 2, feedback=feedback)
    root = tree.root
    root.pos, root.direction = divmod(registers[0], 2)
    for i in range(2):
        child = Node(*divmod(registers[i+1], 2))
        child.marked = {j for j in range(2) if bits >> (2*i+j) & 1}
        if len(child.marked) % 2:
            root.marked.add(i)
        root.children[i] = child
    return tree


def verify(n, depth, starts, *, feedback=False):
    graph, stride, encode = network(n, depth, feedback=feedback)
    forward = branch.turn_table(graph)
    backward = branch.turn_table(graph, reverse=True)
    total = 0
    for tree in starts:
        if tree.feedback != feedback:
            raise ValueError("Feedback mismatch")
        q = encode(tree)
        word, i, d = tree.state()
        if feedback and depth > 1:
            d ^= tree.root.children.get(i, Node()).direction
        expected = tape.prediction(word, i, d)[:3]
        end = branch.run(forward, q, stride)[0]
        path = tree.step()
        if encode(tree) != end or tree.state() != expected:
            raise AssertionError(("forward", total, path))
        if tree.step(True) != path or q != encode(tree) or branch.run(backward, end, stride, reverse=True)[0] != q:
            raise AssertionError(("inverse", total))
        total += 1
    return total, len(graph), stride


def orbit(n, depth, count, *, feedback=False):
    tree = Nested(n, depth, feedback=feedback)
    for _ in range(count):
        yield tree
        tree.step()


def study():
    starts = (two_level(bits, regs) for bits in range(16) for regs in product(range(4), repeat=3))
    print("exhaustive", verify(2, 2, starts))
    for n, depth, count in [(2, 3, 16), (3, 2, 48)]:
        print(n, depth, verify(n, depth, orbit(n, depth, count)))
    for depth in range(1, 13):
        tree = Nested(2, depth)
        for t in range(1, period(depth)+1):
            tree.step()
            if tree.blank() != (t == period(depth)):
                raise AssertionError(("period", depth, t))
    print("periods", [period(d) for d in range(1,13)])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--depth", type=int, default=10000)
    p.add_argument("--width", type=int, default=2)
    args = p.parse_args()
    study()
    tree = Nested(args.width, args.depth)
    address = tree.step()
    print("depth, nodes", len(address), tree.size())
    if tree.step(True) != address or not tree.blank():
        raise AssertionError("deep round trip")
