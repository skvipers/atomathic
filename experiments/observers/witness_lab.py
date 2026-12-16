"""Reproducible two-observer trials. Only the simulator is told the injected event."""
from functools import lru_cache
from itertools import product

from experiments.logic import fib_errors
from experiments.logic import fib_sensor
from experiments.observers import witness
from experiments.observers import witness_graph


def reference(n, a, b):
    # Generate a clean prefix ending one addition before the intervention.
    mask = (1 << n)-1
    count = fib_sensor.bound(n)
    for _ in range(count):
        a, b = (b-a) & mask, a
    return fib_sensor.observe(n, a, b, count)


def predict(n, history):
    a, b = fib_sensor.decode(n, history)
    for _ in history:
        a, b = b, (a+b) % (1 << n)
    return a, b


def observations(n, a, b, count, mode, event, pos):
    if event not in ('normal', 'left', 'right', 'common', 'law'):
        a, b = dict(witness.changes(n, a, b))[event]
    high, lower = witness.signals(n, a, b, count, event == 'law')
    right = lower if mode == 'mixed' else high
    left = fib_errors.flip(high, pos) if event in ('left', 'common') else high
    if event in ('right', 'common'):
        right = fib_errors.flip(right, pos)
    return left, '' if mode == 'solo' else right


def diagnose(n, history, mode, left, right):
    """Match only the clean prehistory and the two received prefixes."""
    a, b = predict(n, history)
    size = len(left)
    source = list(witness.traces(n, a, b, size))
    ref, lower = source[0][1]
    expected = lower if mode == 'mixed' else ref
    rows = []
    for t in range(1, size+1):
        hits = [key for key, (x, y) in source
                if x[:t] == left[:t] and (mode == 'solo' or
                                         (y if mode == 'mixed' else x)[:t] == right[:t])]
        i = [j for j in range(t) if left[j] != ref[j]]
        k = [j for j in range(t) if mode != 'solo' and right[j] != expected[j]]
        if len(i) == 1 and not k:
            hits.append('left')
        if len(k) == 1 and not i:
            hits.append('right')
        if len(i) == 1 and i == k:
            hits.append('common')
        rows.append(hits)
    return rows, ref, expected


@lru_cache(maxsize=2)
def recorders(minus, mixed, prior):
    return witness_graph.Witnesses(2, 6, minus=minus, mixed=mixed, prior=prior)


def joint_candidates(left, right):
    # External display of the remaining hypotheses. The final decision
    # itself is read from the additional pulses on the graph.
    size = len(left)
    words = [fib_sensor.observe(2, a, b, size) for a, b in product(range(4), repeat=2)]
    rows = []
    for t in range(1, size+1):
        names = set()
        for word in words:
            x = sum(u != v for u, v in zip(left[:t], word))
            y = sum(u != v for u, v in zip(right[:t], word))
            if x+y <= 1:
                names.add('left' if x else 'right' if y else 'normal')
        rows.append(sorted(names))
    return rows


def experiment(bits, a, b, mode, event, pos=0):
    if type(bits) is not int or not 2 <= bits <= 8 or mode not in ('joint','solo','same','mixed'):
        raise ValueError('Недопустимый режим или ширина.')
    if any(type(x) is not int or not 0 <= x < (1 << bits) for x in (a, b)):
        raise ValueError('Числа не помещаются на ленте.')
    names = ['normal','left','right']
    if mode != 'joint':
        names += ['law','common', *dict(witness.changes(bits, a, b))]
    if (event not in names or (mode == 'solo' and event in ('right','common')) or
            (mode == 'joint' and bits != 2) or type(pos) is not int or not 0 <= pos < 6):
        raise ValueError('Недопустимый источник или позиция сбоя.')
    stats = witness.records()[bits-2]
    graph = None
    if mode == 'joint':
        model = witness_graph.joint()
        result = model.run(a, b, event, pos)
        left, right = result['left'], result['right']
        rows = joint_candidates(left, right)
        return dict(bits=bits, mode=mode, left=left, right=right, candidates=rows,
                    verdict=result['verdict'], nodes=len(model.graph), stats=stats)
    history = reference(bits, a, b)
    size = 2*(stats['clean']+6)
    left, right = observations(bits, a, b, size, mode, event, pos)
    rows, ref, expected = diagnose(bits, history, mode, left, right)
    diagnostic = None
    if bits == 2 and mode != 'solo':
        model = recorders(event == 'law', mode == 'mixed', predict(bits, history))
        result = model.run(a, b, 'normal' if event == 'law' else event, pos)
        if result['left'] != left[:6] or result['right'] != right[:6]:
            raise ValueError('Показания графа и расчёта расходятся.')
        graph = len(model.graph)
        diagnostic = result['verdict']
        if set(diagnostic) != set(rows[5]):
            raise ValueError('Версии графа и внешнего наблюдателя расходятся.')
    return dict(bits=bits, mode=mode, left=left, right=right, candidates=rows,
                history=history, before=predict(bits, history), ref=ref, expected=expected, diagnostic=diagnostic,
                nodes=graph, stats=stats)
