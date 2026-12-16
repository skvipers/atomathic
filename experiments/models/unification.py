"""A common six-state rule, all cellwise quotients and an exact block bridge."""
from functools import lru_cache
from itertools import product

from experiments.models import evolution
from experiments.models import worlds


def rule(a, b):
    return (a+b) % 6


def projections(size):
    """Enumerate all surjections fixing zero with deterministic projected dynamics."""
    if size not in (2, 3):
        raise ValueError("Ожидается 2 или 3 состояния.")
    for rest in product(range(size), repeat=5):
        view = (0,) + rest
        if len(set(view)) != size:
            continue
        table = [[None]*size for _ in range(size)]
        for a, b in product(range(6), repeat=2):
            x, y = view[a], view[b]
            output = view[rule(a, b)]
            if table[x][y] not in (None, output):
                break
            table[x][y] = output
        else:
            layer = "".join(str(v*(size+1)) for row in table for v in row)[1:]
            yield dict(view="".join(map(str, view)), table=table, code=layer+"-"+layer)


def coupled_rule(a, b):
    contact = (a == 3 and b in (2, 4)) or (b == 3 and a in (2, 4))
    return (a+b+int(contact)) % 6


def rows(seed, ticks, coupled=False):
    if not isinstance(seed, str) or not 1 <= len(seed) <= 48 or set(seed) - set("012345"):
        raise ValueError("Нужно от 1 до 48 цифр 0–5.")
    if type(ticks) is not int or not 1 <= ticks <= 256:
        raise ValueError("Допустимо от 1 до 256 тактов.")
    pad = "0"*(2*ticks+2)
    transition = coupled_rule if coupled else rule
    row = list(map(int, pad + seed + "0"*(len(seed)%2) + pad))
    yield bytes(row)
    for _ in range(ticks):
        for start in (0, 1):
            for i in range(start, len(row)-1, 2):
                row[i] = row[i+1] = transition(row[i], row[i+1])
        yield bytes(row)


@lru_cache(maxsize=1)
def bridge():
    """Check all radius-four contexts for the 033-130 two-tick encoding."""
    even = worlds.layer("033", 12, 0)
    odd = worlds.layer("130", 12, 1)
    source = worlds.layer("330", 12, 1)
    target = worlds.layer("330", 12, 0)
    cases = []
    for left, center, right in product((0, 1), repeat=3):
        ctx = (left, center, right)
        x = worlds.encode("".join(("0000", "1111")[i] for i in ctx))
        y = worlds.encode("".join(("0000", "1110")[i] for i in ctx))
        # Source block starts at odd physical position. Its frame shifts left by 2.
        a = worlds.decode(target(source(x)), 12)[2:6]
        b = worlds.decode(odd(even(odd(even(y)))), 12)[4:8]
        bit = left ^ center
        if a != ("0000", "1111")[bit] or b != ("0000", "1110")[bit]:
            raise ArithmeticError("Не совпали переходы блоков")
        cases.append(dict(context="".join(map(str, ctx)), source=a, target=b))
    return cases


@lru_cache(maxsize=1)
def quotient_proof():
    binary, ternary = list(projections(2)), list(projections(3))
    if binary[0]["code"] != "330-330" or ternary[0]["code"] != evolution.DEFAULT:
        raise ArithmeticError("Проекции не совпали с таблицами")
    return dict(binary=binary, ternary=ternary, bridge=bridge())


def experiment(seed="1", ticks=64, coupled=False):
    if type(coupled) is not bool:
        raise ValueError("Ожидается переключатель связи слоёв.")
    frames = list(rows(seed, ticks, coupled))
    margin = 2*ticks+2
    left = min([margin] + [len(r)-len(r.lstrip(b"\0")) for r in frames])
    right = max([margin+len(seed)] + [len(r.rstrip(b"\0")) for r in frames])
    result = dict(origin=left-margin, rows=["".join(map(str, r[left:right])) for r in frames])
    if not coupled:
        return dict(result, proof=quotient_proof())
    # Keep one projection unchanged on input while erasing the other.
    result["controls"] = []
    for d, lift in ((2, 3), (3, 4)):
        control = "".join(str(int(x)*lift % 6) for x in seed)
        first = None
        for t, other in enumerate(rows(control, ticks, True)):
            mismatch = next((i for i,(a,b) in enumerate(zip(frames[t],other)) if a%d != b%d), None)
            if mismatch is not None:
                first = dict(t=t, x=mismatch-margin)
                break
        result["controls"].append(dict(mod=d, seed=control, first=first))
    return result


if __name__ == "__main__":
    print(quotient_proof())
