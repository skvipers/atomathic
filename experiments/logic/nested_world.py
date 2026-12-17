"""R751–753. A driven binary ring inside the direction dynamics."""
import argparse
from copy import deepcopy
from itertools import product

from . import nested_arrows as arrows
from . import nested_tape as nt


def encode(word):
    """All leaves, positions and free odd-time prefix readings are initially zero."""
    word = tuple(word)
    m = len(word)
    if m<2 or m&(m-1) or any(b not in (0,1) for b in word):
        raise ValueError("Binary word with power-of-two length >= 2 required")
    prefix = [0]*(2*m-1)
    prefix[::2] = word
    return arrows.from_prefix(prefix)


def advance(tree,signal):
    """Single port on the current path. Neither the target state nor the future is used."""
    if tree.width!=2 or tree.depth<2 or not tree.feedback or signal not in (0,1):
        raise ValueError("Width-two feedback tree of depth >= 2 and a binary signal required")
    if signal:
        node = tree.root
        for _ in range(tree.depth-1):
            if node.pos not in node.children:
                node.children[node.pos] = nt.Node()
            node = node.children[node.pos]
        node.direction ^= 1
    tree.step()
    tree.step()


def read(tree):
    return tree.root.direction


def decode(tree):
    """Diagnostic readback via an unforced clone. Never used by advance."""
    copy = deepcopy(tree)
    out = []
    for _ in range(1 << (tree.depth-1)):
        out.append(read(copy))
        advance(copy,0)
    return tuple(out)


def ring_step(word,signal):
    """Independent target rule: toggle the opposite cell, rotate left."""
    updated = list(word)
    updated[len(word)//2] ^= signal
    return tuple(updated[1:]+updated[:1])


def verify(word,inputs):
    tree = encode(word)
    expected = tuple(word)
    actual = [read(tree)]
    for bit in inputs:
        advance(tree,bit)
        expected = ring_step(expected,bit)
        actual.append(read(tree))
        if actual[-1]!=expected[0]:
            raise AssertionError((word,inputs,actual,expected))
    if decode(tree)!=expected:
        raise AssertionError("State mismatch")
    return tuple(actual)


def closed_period(word):
    tree = encode(word)
    length = 3*len(word)//2
    data = []
    for _ in range(2*length):
        bit = read(tree)
        data.append(bit)
        advance(tree,bit)
    if data[:length]!=data[length:]:
        raise AssertionError("No return")
    return next(p for p in range(1,length+1) if length%p==0 and data[:-p]==data[p:])


def exhaustive(m,steps):
    count = 0
    for word in product(range(2),repeat=m):
        for inputs in product(range(2),repeat=steps):
            verify(word,inputs)
            count += 1
    return count


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--word",default="1000")
    p.add_argument("--inputs",default="01001100")
    p.add_argument("--exhaustive",action="store_true")
    args = p.parse_args()
    word = tuple(map(int,args.word))
    inputs = tuple(map(int,args.inputs))
    print("readings","".join(map(str,verify(word,inputs))))
    print("closed period",closed_period(word))
    if args.exhaustive:
        from collections import Counter
        for m in (2,4):
            print("all starts and 8 inputs",m,exhaustive(m,8))
        for m in (2,4,8):
            print("closed periods",m,Counter(closed_period(w) for w in product(range(2),repeat=m)))
