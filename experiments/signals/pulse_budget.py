"""R385. Cost of distinguishing one chain and returning it, with free waiting.

    python -m experiments.signals.pulse_budget                      # replay every positive result
    python -m experiments.signals.pulse_budget --verify              # repeat the unbounded search
    python -m experiments.signals.pulse_budget --write results.json  # independent new run

C++17 is needed only for a full search. The reference graph below works in
ordinary Python and stores each partner separately. See PULSE_BUDGET.md.
"""
import argparse
from collections import defaultdict, deque
from functools import lru_cache
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from experiments.paths import DATA_DIR, NATIVE
from experiments.matter.formation import split
from experiments.matter.inverter import sweep
from experiments.signals.length_probe import measure
from experiments.matter.m_counter import A, block
from experiments.signals.read_bound import ZERO, audit, local_rule

SOURCE = NATIVE / 'pulse_scan.cpp'
RESULTS = DATA_DIR / 'pulse_results.json'
PLAN = ((9, 15, 15, -1), (9, 5, 14, 5), (6, 4, 4, 5),
        (5, 3, 3, 5), (4, 2, 2, 5), (2, 1, 1, 5))
LEVELS = ('mass', 'sync')
FLAGS = ('found', 'uncertain')


def require(ok, message='Inconsistent pulse certificate'):
    if not ok:
        raise ArithmeticError(message)


def level(m, nodes, units):
    """0 = fail, 1 = at least m M, 2 = exactly m aligned M and nothing else."""
    if len(nodes) < m:
        return 0
    if len(nodes) == m and not units and all(
            (v, p) == (nodes[0][0]+4*i, nodes[0][1]) for i, (v, p) in enumerate(nodes)):
        return 2
    return 1


def compare(m, n, word, capture=False):
    """Concrete readout, with silence at both outputs after settlement."""
    a, b = [measure(x, word, capture=capture) for x in (m, n)]
    diff = set(a['response']) ^ set(b['response'])
    return a, b, min(diff, default=None)


def table():
    data = local_rule()
    rows = (f'{c} {int(h, 3)} {v} {int(y, 3)} {loss}'
            for (c, h), (v, y, loss) in sorted(data.items()))
    return str(len(data))+'\n'+'\n'.join(rows)+'\n'


def parse_line(line, limit, more):
    tag, num, *fields = line.split()
    require(len(fields) % 2 == 0)
    row = dict(zip(fields[::2], fields[1::2]))
    if more < 0:
        require(tag == 'prefix' and set(row) == {'excluded'})
        return dict(m=int(num), limit=limit, more=more, states=int(row['excluded']))
    require(tag == 'chain')
    states = int(row.pop('states'))
    require(set(row) == {s+'_'+k for s in FLAGS for k in LEVELS})
    return dict(m=int(num), limit=limit, more=more, states=states,
                **{k: None if w == '-' else w for k, w in row.items()})


def run(exe, limit, low, high, more):
    command = [str(exe), str(limit), str(low), str(high), str(more)]
    result = subprocess.run(command, input=table(), capture_output=True, text=True, check=True)
    rows = [parse_line(line, limit, more) for line in result.stdout.splitlines()]
    require([r['m'] for r in rows] == list(range(high, low-1, -1)))
    return rows


def search():
    audit()
    rows = []
    with TemporaryDirectory() as root:
        exe = Path(root)/'pulse_scan.exe'
        subprocess.run(['g++', '-O3', '-std=c++17', str(SOURCE), '-o', str(exe)], check=True)
        for args in PLAN:
            batch = run(exe, *args)
            print('Checked', args, 'states', sum(r['states'] for r in batch), flush=True)
            rows.extend(batch)
    return rows


def check(rows):
    """Verify coverage, positive witnesses and the absence of unresolved cheaper cases.

    Negative assertions use the search record. --verify rebuilds that record.
    """
    required = [(m, limit, more) for limit, low, high, more in PLAN for m in range(high, low-1, -1)]
    require([(r['m'], r['limit'], r['more']) for r in rows] == required)
    answers = {}
    for row in rows:
        m, limit, more = row['m'], row['limit'], row['more']
        require(row['states'] > 0)
        if more < 0:
            continue
        answer = {}
        for i, k in enumerate(LEVELS, 1):
            w = row['found_'+k]
            maybe = row['uncertain_'+k]
            for word in (w, maybe):
                if word is None:
                    continue
                require(word.endswith('1') and set(word) <= set('01') and word.count('1') <= limit)
                d = measure(m, word)
                require(level(m, d['molecules'], d['units']) >= i)
            require(maybe is None or (w is not None and maybe.count('1') >= w.count('1')),
                    'The last cut could hide a cheaper answer')
            if w is not None:
                partner = next((n for n in range(m+1, m+more+1)
                                if compare(m, n, w)[2] is not None), None)
                require(partner is not None, 'No concrete partner')
                answer[k] = dict(pulses=w.count('1'), word=w, partner=partner)
        if answer:
            require(set(answer) == set(LEVELS))
            require(answer['mass']['pulses'] <= answer['sync']['pulses'])
            answers[m] = answer
        else:
            require(limit == PLAN[0][0])
    return dict(sorted(answers.items()))


def records():
    return json.loads(RESULTS.read_text('ascii'))


@lru_cache(maxsize=1)
def examples():
    return check(records())


def maxima(answers):
    return {p: tuple(max((m for m, opts in answers.items() if opts[k]['pulses'] <= p), default=0)
                     for k in LEVELS) for p in range(PLAN[0][0]+1)}


def reference(m, limit, more=5):
    """Small Python cross-check. Keep the actual tapes, one for each length.

    No tile coding, no shared prefixes. The state is six input steps behind.
    A negative result must account for the extra 'uncertain' flag as well.
    """
    require(m > 0 and limit >= 0 and more >= 0)
    costs = local_rule()
    start = (tuple(A*n for n in range(m, m+more+2)), ZERO, None)
    work = deque([(start, 0, 0)])
    seen = defaultdict(list)
    seen[start].append((0, 0))
    best = {(flag, k): limit+1 for flag in FLAGS for k in LEVELS}
    while work:
        (tapes, h, flag), ones, paid = work.popleft()
        if flag and h == ZERO:
            packing = split(tapes[0])
            if packing:
                for k in LEVELS[:level(m, *packing)]:
                    best[flag, k] = min(best[flag, k], ones)
        rows, outputs = zip(*(sweep(s, int(h[0])) for s in tapes))
        if not flag:
            if any(y != outputs[0] for y in outputs[1:-1]):
                flag = 'found'
            else:
                size = 4*(m+more)
                prefix = tapes[-1].ljust(size+4, '0')
                before = block(prefix[:size], h[0])[1]
                if before != block(prefix[size:size+4], before)[1]:
                    flag = 'uncertain'
            if flag:
                rows = rows[:1]
        for c in ('01' if ones < limit else '0'):
            p = ones+int(c)
            l = paid+(h[-1] == c == '1')
            y = h+c
            for cell in tapes[0]+'0000000':
                _, y, loss = costs[cell, y]
                l += loss
            l += y.startswith('10')
            if l > limit:
                continue
            key = rows, h[1:]+c, flag
            prev = seen[key]
            if any(i <= p and j <= l for i, j in prev):
                continue
            seen[key] = [(i, j) for i, j in prev if i < p or j < l]+[(p, l)]
            work.append((key, p, l))
    return {flag+'_'+k: p if p <= limit else None for (flag, k), p in best.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--verify', action='store_true')
    mode.add_argument('--write', type=Path)
    args = parser.parse_args()
    data = search() if args.verify or args.write else records()
    verified = check(data)
    if args.verify:
        require(data == records(), 'Search record differs from pulse_results.json')
    if args.write:
        with args.write.open('x', encoding='ascii', newline='\n') as f:
            f.write(json.dumps(data, indent=2)+'\n')
    print('m, mass, synchronized')
    for m, opts in verified.items():
        print(m, *(opts[k]['pulses'] for k in LEVELS))
    print('Maxima', maxima(verified))


if __name__ == '__main__':
    main()
