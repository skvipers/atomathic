"""R506. Hold the number of M and of isolated units fixed as well."""
from functools import lru_cache
from itertools import product

from experiments.matter.formation import split
from experiments.machines.phase_machine import ID, compose, library, valid
from experiments.signals.read_bound import require

SLOTS = 5
TARGET = 212
# No carry between the dimensions in the packed index. At most 5*29
# isolated units in excess of the cheapest step, over five steps.
STRIDE = 150


def costs():
    return {f:tuple(map(len,split(t.cells))) for f,t in library().items()}


def support(actions, steps):
    """Bit k set at f iff the composition f is attainable for cost k."""
    table = [(bytes.maketrans(ID.encode(),f.encode()),w) for f,w in actions.items()]
    layer = {ID.encode():1}
    yield layer
    for _ in range(steps):
        new = {}
        for src,mask in layer.items():
            for tr,w in table:
                dst = src.translate(tr)
                new[dst] = new.get(dst,0) | (mask<<w)
        layer = new
        yield layer


def common(table,count):
    if len(table)!=count:
        return []
    it = iter(table.values())
    mask = next(it)
    for v in it:
        mask &= v
    return [i for i in range(mask.bit_length()) if (mask>>i)&1]


def lower():
    """Only permutation factors can yield a permutation on all six inputs."""
    ops = {}
    for f,(m,u) in costs().items():
        if len(set(f))==6:
            require(0 <= (u-21)*SLOTS < STRIDE)
            ops[f] = m*STRIDE+u-21
    sizes = []
    for k,D in enumerate(support(ops,SLOTS)):
        sizes.append(len(D))
        pairs = [(r//STRIDE,r%STRIDE+21*k) for r in common(D,720)]
        if k<SLOTS:
            require(not pairs)
        else:
            require(pairs == [(10,u) for u in (212,213,215,216)])
    return sizes


@lru_cache(maxsize=1)
def tables():
    ops = {f:u for f,(m,u) in costs().items() if m==2}
    layers = tuple(support(ops,SLOTS))
    require(common(layers[-1],6**6) == [212,213,215,216])
    return ops,layers


def continue_with(f,g):
    """All possible h with h following g equal to f."""
    digits = [None]*6
    for j,c in zip(map(int,g),f):
        if digits[j] not in (None,c):
            return
        digits[j] = c
    gaps = [i for i,x in enumerate(digits) if x is None]
    for choice in product(ID,repeat=len(gaps)):
        for i,c in zip(gaps,choice):
            digits[i] = c
        yield ''.join(digits)


@lru_cache(maxsize=4096)
def instruction(f, budget=TARGET):
    if not valid(f) or type(budget) is not int or budget not in (212,213,215,216):
        raise ValueError('Нужны шесть цифр 0–5 и допустимое число одиночных единиц.')
    ops,layers = tables()
    answer = []
    need = f
    for k in reversed(range(SLOTS)):
        for g,w in ops.items():
            if w > budget:
                continue
            h = next((t for t in continue_with(need,g)
                      if layers[k].get(t.encode(),0) & (1<<(budget-w))), None)
            if h is not None:
                answer.append(g)
                budget -= w
                need = h
                break
        else:
            raise ArithmeticError('No matching suffix')
    require(need==ID and not budget)
    full = ID
    for g in answer:
        full = compose(full,g)
    require(f==full)
    return tuple(answer)


if __name__ == '__main__':
    print(lower())
    print([len(t) for t in tables()[1]])
    for f in ('123450','001122','111111','222131',ID):
        print(f, instruction(f))
