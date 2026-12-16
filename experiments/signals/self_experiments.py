"""Web data for phase readout, division, measurement cost and exact formation counts."""
from functools import lru_cache

from experiments.matter.dilute import probabilities, edge_probabilities
from experiments.matter import formation_counts as fc
from experiments.matter.formation import prepare, split
from experiments.matter import four_particles
from experiments.matter.inverter import sweep
from experiments.signals import length_probe as probe
from experiments.matter.m_counter import A, divide
from experiments.matter.mass_bound import read_phases, shortest
from experiments.matter import phase_memory as memory
from experiments.matter.phase_search import QUERIES, codebook
from experiments.signals import pair_return
from experiments.signals import pulse_budget
from experiments.signals import read_bound
from experiments.signals import read_strip
from experiments.signals import renewal
from experiments.signals import sample_code


RANGES = {
    '3': (pair_return.MIXED, pair_return.THREE, pair_return.THREE),
    '4': (pair_return.QUAD_MIXED, pair_return.QUAD, pair_return.QUAD),
    '5': (pair_return.FIVE_MIXED, pair_return.FIVE_DRIFT, pair_return.QUINT),
    'any': (pair_return.LIMIT_MIXED, pair_return.LIMIT, pair_return.LIMIT),
}


def series(kind='5', tier=4, repeat=False, outside=False, m=12):
    """Output histories and a common clock, including optional control runs."""
    if (type(kind) is not str or kind not in RANGES or type(tier) is not int
            or tier not in (2, 3, 4) or type(repeat) is not bool or type(outside) is not bool
            or type(m) is not int or not 3 <= m <= 48):
        raise ValueError('Выберите диапазон, условие возврата и длину от 3 до 48 M.')
    choices = RANGES[kind]
    base = choices[tier-2]
    count = 3 if kind == 'any' else int(kind)
    if kind == 'any' and outside:
        raise ValueError('У проверки всех длин нет внешнего значения.')
    sizes = [1, 2, m] if kind == 'any' else list(range(1, count+1+int(outside)))
    word = base*(1+int(repeat))
    raw = [probe.measure(n, word, capture=True) for n in sizes]
    end = max(d['end'] for d in raw)
    tapes, differences = [], []
    for n, data in zip(sizes, raw):
        rows, reply = data['rows'], data['response']
        while len(rows) <= end:
            rows.append(sweep(rows[-1], 0)[0])
        nodes, units = split(rows[-1])
        dense = pulse_budget.level(n, nodes, units) == 2
        offset, phase = nodes[0] if dense else (None, None)
        for previous in tapes:
            differences.append([previous['n'], n,
                                min(set(reply) ^ set(previous['response']), default=None)])
        tapes.append(dict(n=n, rows=rows, response=reply, amount=len(nodes),
                          units=len(units), phase=phase, offset=offset))
    first = [u for a, b, u in differences if not outside or b <= count]
    records = [[t for t in d['response'] if t < len(base)] for d in tapes[:count]]
    samples = sample_code.fewest(records)
    common = set.intersection(*(set(d['response']) for d in tapes[:count]))
    recovered = all(d['phase'] is not None for d in tapes)
    same_phase = recovered and len({d['phase'] for d in tapes}) == 1
    aligned = same_phase and len({d['offset'] for d in tapes}) == 1
    return dict(word=word, period=len(base), end=end, tier=tier, kind=kind, repeat=repeat,
                outside=outside, costs=[w.count('1') for w in choices], samples=samples,
                tapes=tapes, common=sorted(common), distinct=max(first) if None not in first else None,
                matches=[[a, b] for a, b, u in differences if u is None],
                recovered=recovered, same_phase=same_phase, aligned=aligned)


def price(m=4, goal='sync', word=None, partner=None, pace=3, protocol='mark',
          kind='5', tier=4, repeat=False, outside=False, max_ratio=None):
    """Compare actual tapes, or use the proved bounds on very long ones."""
    if goal == 'readcode':
        if type(tier) is not int or tier not in (1, 2, 3):
            raise ValueError('Выберите расстояние 1, 2 или 3.')
        if tier == 3 and kind in ('protected', 'fused'):
            compact = kind == 'fused'
            base = sample_code.FUSED if compact else sample_code.PROTECTED
            return dict(distance=tier, words=sample_code.compact() if compact else sample_code.one_pass(),
                        times=sample_code.SHORTEST if compact else sample_code.EIGHT,
                        period=len(base), cost=base.count('1'), kind=kind, repeats=1)
        if kind != '5':
            raise ValueError('Выберите способ чтения пяти длин.')
        return dict(distance=tier, words=sample_code.code(tier), times=sample_code.plan(tier),
                    period=sample_code.PERIOD, cost=pair_return.QUINT.count('1')*((tier+1)//2),
                    kind=kind, repeats=(tier+1)//2)
    if goal == 'series':
        return series(kind, tier, repeat, outside, m)
    if type(m) is not int or goal not in ('mass', 'sync', 'scale', 'return', 'both', 'common', 'trio'):
        raise ValueError('Выберите режим и целое число молекул.')
    if goal == 'return':
        if not 1 <= m <= 48 or protocol not in renewal.MODES:
            raise ValueError('Выберите от 1 до 48 M и известный протокол.')
        options = {k: renewal.forecast(m, k) for k in renewal.MODES}
        trace_data = renewal.experiment(m, protocol, capture=True)
        return dict(m=m, options=options, protocol=protocol, **trace_data)
    if goal == 'scale':
        if not 48 <= m <= 10**6 or type(pace) is not int or not 1 <= pace <= 18:
            raise ValueError('Выберите от 48 до 1 000 000 M и от 1 до 18 шагов на M.')
        q, r = divmod(m-4, 3)
        if max_ratio is not None and (type(max_ratio) is not int or not 1 <= max_ratio <= 8):
            raise ValueError('Выберите от 1 до 8 шагов на импульс.')
        cap = min(read_bound.bound(m, probe.PROBE)['max_products'],
                  read_strip.bound(m, probe.PROBE)['max_molecules'])
        # R385 excludes all lengths >=7 with nine pulses or fewer.
        limits = read_strip.recovery(m)
        floor = max(10, limits['minimum_pulses'])
        if max_ratio is None:
            # Earlier clients specified a deadline in steps per M.
            costs = [max(floor, read_strip.recovery(m, k*m)['minimum_pulses'])
                     for k in range(1, 19)]
        else:
            costs = [max(floor, read_strip.recovery(m, max_ratio=k)['minimum_pulses'])
                     for k in range(1, 9)]
        return dict(m=m, pace=pace, max_ratio=max_ratio, cap=cap, lost=max(0, m-cap),
                    retained=q+2, units=int(r == 2), reply=probe.last(m), floor=floor,
                    duration=limits['minimum_steps'], costs=costs, minimum=costs[(max_ratio or pace)-1],
                    example=renewal.forecast(m, 'wave'))
    if not 1 <= m <= 6 or (partner is not None and
                           (type(partner) is not int or not m < partner <= m+6)):
        raise ValueError('Для опыта нужны две цепочки разных длин.')
    group = goal in ('both', 'common', 'trio')
    if group:
        if partner not in (None, m+1):
            raise ValueError('Для общего возврата берём соседние длины.')
        partner = m+1
        preset = pair_return.query(m, 3 if goal == 'trio' else 2, mass=goal == 'both')
        minimum = None if goal == 'trio' and m not in pair_return.TRIPLES else preset.count('1')
    else:
        example = pulse_budget.examples()[m][goal]
        preset = example['word']
        minimum = example['pulses']
        if partner is None:
            partner = example['partner']
    if word is None:
        word = preset
    if not isinstance(word, str) or set(word)-set('01') or len(word) > 160:
        raise ValueError('Введите не более 160 нулей и единиц.')
    sizes = [m, partner]+([m+2] if goal == 'trio' else [])
    tapes = [probe.measure(n, word, capture=True) for n in sizes]
    end = max(d['end'] for d in tapes)
    changes, origins = [], set()
    for i, d in enumerate(tapes):
        d['level'] = pulse_budget.level(sizes[i], d['molecules'], d['units'])
        rows = d['rows']
        while len(rows) <= end:
            rows.append(sweep(rows[-1], 0)[0])
        nodes, _ = split(rows[-1])
        d['phases'] = [p for _, p in nodes]
        if nodes:
            origins.add(nodes[0])
        for prev in tapes[:i]:
            changes.append(min(set(d['response']) ^ set(prev['response']), default=None))
    # For three lengths the decisive step is when the last pair separates.
    diff = None if None in changes else max(changes)
    returned = min(d['level'] for d in (tapes if group else tapes[:1]))
    ok = returned >= (1 if goal in ('mass', 'both') else 2)
    if goal in ('trio', 'common'):
        ok = ok and len(origins) == 1
    return dict(m=m, partner=partner, target=tapes[0], other=tapes[1],
                third=tapes[2] if goal == 'trio' else None, diff=diff, end=end,
                word=word, minimum=minimum, success=diff is not None and ok)


def trace(state, command):
    rows, outputs = [state], []
    for i, c in enumerate(command):
        state, y = sweep(state, int(c))
        rows.append(state)
        if y:
            outputs.append(i)
    return dict(rows=rows, inputs=[i for i, b in enumerate(command) if b == '1'],
                outputs=outputs)


def phases(bits='101101', view='assembly', sample=0):
    if (type(bits) is not str or set(bits)-set('01') or not 1 <= len(bits) <= 16
            or type(sample) is not int or not 0 <= sample <= 17
            or view not in ('assembly', 'copies', 'single')):
        raise ValueError('Ожидается от 1 до 16 битов и допустимый режим чтения.')
    seed, epoch, state = memory.prepare(bits)
    nodes, _ = split(state)
    phi = [p for _, p in nodes]
    result = dict(seed=seed, epoch=epoch, phases=phi,
                  available=len(bits)+1 in QUERIES, limit=max(QUERIES)-1)
    if view == 'assembly':
        s, _ = prepare(seed)
        steps = [0]
        for b in bits:
            steps.append(steps[-1]+(9 if b == '1' else 6))
        # Display the next common phase boundary after the last front step.
        t = steps[-1]+(-steps[-1]) % 6
        data = trace(s.lstrip('0'), '0'*t)
        if data['rows'][-1] != state:
            raise ArithmeticError('Assembly did not reach the predicted state')
        return dict(**result, **data, steps=steps, decoded=read_phases(phi, 0),
                    relative=read_phases(phi), initial=seed)
    if view == 'copies':
        decoded, queries = memory.read(state)
        sample = min(sample, len(queries)-1)
        q = queries[sample]
        command = ''.join(str(int(t in q['pulses'])) for t in range(q['response']+1))
        result.update(queries=queries, sample=sample, decoded=decoded)
    else:
        if not result['available']:
            raise ValueError('Для этой длины ещё нет запроса с одной копией.')
        command = QUERIES[len(phi)]
        table = codebook(len(phi))
        out = memory.response(state, command)
        word = table[out]
        candidates = [sum(w.startswith(out[:i]) for w in table)
                      for i in range(len(out)+1)]
        result.update(decoded=read_phases([3*int(c) for c in word], 0),
                      distinct=len(table), signal=out, candidates=candidates)
    data = trace(state, command)
    initial = memory.horizontal(seed, epoch, data['inputs'])
    return dict(**result, **data, initial=initial)


def division(number=10, mode='divide'):
    if type(number) is not int or not 0 <= number <= 48:
        raise ValueError('Выберите число от 0 до 48.')
    m = number+1
    if mode != 'divide':
        if type(mode) is not str or mode not in probe.READERS:
            raise ValueError('Выберите способ чтения длины.')
        word, mark, first, *_ = probe.READERS[mode]
        # All numbers have the same query epoch in each readout mode.
        seed, epoch = probe.horizontal(m, bool(mark), 49, first=bool(mark) and first,
                                       word=None if mark else word)
        state = (A*m+mark).rstrip('0')
        rows = [state]

        def observe_stream():
            nonlocal state
            for i in range(len(word)+9*(len(state)+len(word))+3):
                state, out = sweep(state, int(word[i]) if i < len(word) else 0)
                rows.append(state)
                yield out

        result = probe.observe(mode, observe_stream())
        # Continue only for the plot, after the reader has already stopped.
        check = probe.measure(m, word, mark, capture=True)
        if result['decoded'] != m or check['rows'][:len(rows)] != rows[:len(check['rows'])]:
            raise ArithmeticError('Length reader disagrees with the tape')
        if len(check['rows']) > len(rows):
            rows = check['rows']
        start = min(47, max(1, m-(m-result['start']) % 3)) if m >= result['start'] else 1
        nearby = [(i-1, probe.timestamp(mode, i)) for i in range(start, start+3)]
        return dict(**result, rows=rows, outputs=check['response'], inputs=check['inputs'],
                    nearby=nearby,
                    seed=seed, epoch=epoch, command=word, marker=mark,
                    columns=[v for v, _ in check['molecules']], units=check['units'])
    seed = shortest(m)
    epoch = len(seed)//2+12*m
    t, nodes, output = divide(m)
    d = trace(A*m, '00011'+'0'*(t-5))
    if tuple(d['outputs']) != output:
        raise ArithmeticError('Division outputs differ')
    rem = {0: 0, 3: 1, 2: 2}[len(output)]
    return dict(**d, seed=memory.horizontal(seed, epoch, d['inputs']), epoch=epoch,
                columns=[v for v, _ in nodes], quotient=len(nodes)-1, remainder=rem)


@lru_cache(maxsize=2)
def _limits(edges):
    return list((edge_probabilities if edges else probabilities)(10))


@lru_cache(maxsize=1)
def _table():
    return fc.read()


def frequency(weight=None, edges=False, delay=0, compare=False):
    if (type(edges) is not bool or type(compare) is not bool
            or type(delay) is not int or not 0 <= delay < 6
            or weight is not None and (type(weight) is not int or not 0 <= weight <= 10)):
        raise ValueError('Допустим вес от 0 до 10 или все веса вместе.')
    curves = {mode: [fc.totals(_table(), mode, n, weight, True if edges else None, delay)
                     for n in range(1, depth+1)] for mode, depth in fc.DEPTH.items()}
    limit = None
    if weight is not None:
        row = _limits(edges)[weight]
        if row:
            limit = [[x.numerator, x.denominator]
                     for x in (row[0], row[1], row[2+delay if edges else 2])]
    if compare and weight == 4 and edges:
        # The analytic extension only counts counters. There is no estimate
        # of the other products outside the original exhaustive tables.
        exact = {mode: [four_particles.counts(n, mode == 'sparse') for n in range(1, 61)]
                 for mode in fc.DEPTH}
        for mode, line in exact.items():
            curves[mode] = [(fc.population(mode, n, 4, True), None, None, v[delay])
                            for n, v in enumerate(line, 1)]
        return dict(curves=curves, limit=limit, exact=exact)
    return dict(curves=curves, limit=limit)
