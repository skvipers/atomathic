"""Spatial cuts, the growth of a diagram and the volume of an interaction graph."""
from itertools import product
from math import log2

from experiments.models.evolution import simulate, validate
from experiments.models.proofs import local_rule

FACE = "48486524-43470801"
SHEAR = "00440000-10400000"
RIGHT = "61787116-34161476"


def right_row(t, seed="1"):
    """Nonempty span of the right-hand pyramid at x=1-2t for t>=1."""
    if seed not in ("1", "121") or type(t) is not int or t < 0:
        raise ValueError("Ожидается старт 1 или 121 и неотрицательный такт.")
    if not t:
        return seed
    k = t//2
    middle = "112001"*k if t%2 else "112001"*(k-1)+"11"
    return "11" + middle + "01"*(k+1+(seed == "121"))


def verify_right():
    """Check transitions A C^p [A] B^q, including both repeatable loops."""
    for seed in ("1", "121"):
        if list(simulate(RIGHT, seed, 1))[-1].strip(b"\0") != bytes(map(int, right_row(1, seed))):
            return False
    # The next output pair depends on the previous two input pairs and the
    # current pair. A further C or B after two repeats has the same context.
    for p, q, extra in product(range(3), (1, 2, 3), (0, 1)):
        word = "11" + "112001"*p + "11"*extra + "01"*q
        expected = "11" + "112001"*(p+extra) + "11"*(1-extra) + "01"*(q+1-extra)
        # Odd origin. The next frame starts two cells further left.
        actual = list(simulate(RIGHT, "0"+word, 1))[-1]
        if actual != bytes(3) + bytes(map(int, expected)) + bytes(3):
            return False
    return True


def verify_face():
    """Finite induction check for the prefix at t=4k in the frame x=1-2t."""
    step = local_rule(FACE)
    frames = [list(simulate(FACE, s, 4))[-1] for s in ("121", "221")]
    edges = ("2100010", "1010010")
    headers = ("1121", "1100")
    bodies = ("2121", "1010")
    for frame, head, edge in zip(frames, headers, edges):
        if any(frame[:3]) or frame[3:14] != bytes(map(int, head+edge)):
            return False
    if frames[0][14:] != frames[1][14:]:
        return False
    # The same interior block can follow either the header or another copy.
    for head, body, next_head, next_body in (("1121", "2121", "1100", "1010"),
                                            ("1100", "1010", "1121", "2121")):
        if step("0000", head) != next_head:
            return False
        for left in (head, body):
            if step(left, body) != next_body:
                return False
    # Three blocks suffice. Their last block stays identical for both seeds,
    # so by locality nothing further right can distinguish the two runs.
    for extra in product("012", repeat=5):
        words = [edge+"".join(extra) for edge in edges]
        for t in range(4):
            mask = [x != y for x, y in zip(*words)]
            if mask != [i < (3 if t < 2 else 5) for i in range(12)]:
                return False
            for j, word in enumerate(words):
                phase = (t+j)%2
                blocks = [word[i:i+4] for i in range(0, 12, 4)]
                if step(headers[phase], blocks[0]) != step(bodies[phase], blocks[0]):
                    return False
                words[j] = "".join(step(l, r) for l, r in zip([bodies[phase]]+blocks, blocks))
        if any(not w.startswith(body+edge) for w, body, edge in zip(words, bodies, edges)):
            return False
        if words[0][11:] != words[1][11:]:
            return False
    return True


def measurement(code, seed, ticks, index):
    validate(code, seed)
    if type(index) is not int or not 0 <= index < len(seed):
        raise ValueError("Выберите клетку начального состояния.")
    if type(ticks) is not int or not 1 <= ticks <= 256:
        raise ValueError("Допустимо от 1 до 256 тактов.")
    # Intervene on one cell, keeping every other coordinate fixed.
    other = seed[:index] + ("2" if seed[index] == "1" else "1") + seed[index+1:]
    initial = list(simulate(code, seed, ticks))
    altered = list(simulate(code, other, ticks))
    margin = 2*ticks + 2
    left = min(len(r)-len(r.lstrip(b"\0")) for r in initial+altered)
    right = max(len(r.rstrip(b"\0")) for r in initial+altered)
    rows, differences, mass, changes = [], [], [], []
    for a, b in zip(initial, altered):
        rows.append("".join(map(str, a[left:right])))
        diff = "".join("1" if x != y else "0" for x, y in zip(a[left:right], b[left:right]))
        differences.append(diff)
        mass.append(len(a)-a.count(0))
        changes.append(diff.count("1"))
    scales = []
    n = 1
    while n <= len(rows):
        total = sum(mass[:n])
        scales.append(dict(n=n, total=total, changed=sum(changes[:n]),
                           exponent=log2(total/scales[-1]["total"]) if scales else None))
        n *= 2
    return dict(rows=rows, altered=["".join(map(str, r[left:right])) for r in altered],
                differences=differences, mass=mass, changes=changes,
                origin=left-margin, alternate=other, scales=scales)


def volumes(channels, stride, radius=64):
    """Breadth-first volume on Z with edges of lengths 1, L, ..., L^(d-1)."""
    if any(type(x) is not int for x in (channels, stride, radius)) or not (
            1 <= channels <= 3 and 2 <= stride <= 64 and 1 <= radius <= 64):
        raise ValueError("Проверьте число связей, длину шага и радиус.")
    jumps = [sign*stride**p for p in range(channels) for sign in (-1, 1)]
    seen = frontier = {0}
    result = [1]
    for _ in range(radius):
        frontier = {x+d for x in frontier for d in jumps} - seen
        seen.update(frontier)
        result.append(len(seen))
    return result
