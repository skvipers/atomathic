"""R451–453. Readout by a complete stream, at the shortest input duration.

    python -m experiments.signals.probe_catalog               # check the graph and every example
    python -m experiments.signals.probe_catalog --verify      # rebuild the exact census (C++17)
    python -m experiments.signals.probe_catalog --write filename.json

The separate unrestricted test with probe_scan.cpp is needed for completeness.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from experiments.paths import DATA_DIR, NATIVE
from experiments.matter.formation import settle
from experiments.signals.length_search import ROOT, advance, eventual
from experiments.signals.probe_design import targets
from experiments.signals.read_bound import require
from experiments.signals.read_family import derive

SOURCE = NATIVE / 'probe_catalog.cpp'
RESULTS = DATA_DIR / 'catalog_53.json'
WIDTH = 53
TOTAL = 16846512
COLUMNS = ('full', 'online', 'last', 'ends', 'cardinality')

# Least number of pulses among the 53-step readers that really need the
# interior of a response, even if its first, last and count are known.
INTERIOR = '01101110000010100010000101000010000010001010111011111'
QUICK = '01101111011010001111001111110000000111111101111100111'


def layers():
    """Only edges leading to one of the two viable terminal shapes."""
    goals = targets(WIDTH)
    shapes = {ROOT}
    data = []
    for layer in goals[1:]:
        edges = {(x, b): advance(x, b) for x in shapes for b in '01'}
        edges = {k:v for k,v in edges.items() if v[0][1:] in layer}
        data.append(edges)
        shapes = {v[0] for v in edges.values()}
    keep = {x for x in shapes if eventual(x, WIDTH % 6)[1]}
    require(len(keep) == 2)
    for i in reversed(range(WIDTH)):
        data[i] = {k:v for k,v in data[i].items() if v[0] in keep}
        keep = {x for x,b in data[i]}
    return data


def graph():
    """Finite control for small lengths plus the exact onset of a periodic tail.

    At each prefix, m >= minimum has cells p+s**(m-debt)+r up to exterior
    zeros and has seen no output so far. Newly excluded lengths are
    materialized *before* the next bit. Different input paths stay distinct.
    """
    edges = layers()
    initial = ROOT, 0, 1, 0
    queue = [initial]
    ids = {initial: 0}
    ways = {0: Counter({0:1})}
    lines = []
    histogram = Counter()
    for i, (x, debt, minimum, t) in enumerate(queue):
        row = [str(t), str(minimum)]
        require(1 <= minimum <= 25 and minimum >= debt)
        p, s, r = x
        if t < WIDTH:
            for bit in '01':
                if (x,bit) not in edges[t]:
                    row.extend(['-1', '0'])
                    continue
                y, diff, used, out = edges[t][x, bit]
                require(not out and used <= 2)
                m = max(minimum, debt+used)
                target = y, debt+diff, m, t+1
                if target not in ids:
                    ids[target] = len(queue)
                    ways[len(queue)] = Counter()
                    queue.append(target)
                j = ids[target]
                row.extend([str(j), str(m-minimum)])
                for n in range(minimum, m):
                    row.append((p+s*(n-debt)+r).strip('0') or '-')
                for k, count in ways[i].items():
                    ways[j][k+int(bit)] += count
        else:
            require(debt == minimum and minimum >= 5)
            # Inserting one more complete 2020 anywhere in the alternating
            # region extends the identity from exponents 0 and 1 to all k.
            require(s in ('2020','0202') and
                    all(p+s*k+r == '200'+'2020'*(k+1)+'2100021' for k in (0,1)))
            histogram.update(ways[i])
        lines.append(' '.join(row))
    require(sum(histogram.values()) == TOTAL)
    require([settle('200'+'2020'*i+'2100021')[-1] for i in range(3)] ==
            [[5], [5,6,7], [5,6]])
    return str(len(lines))+'\n'+'\n'.join(lines)+'\n', dict(sorted(histogram.items()))


def search():
    data, histogram = graph()
    with TemporaryDirectory() as root:
        exe = Path(root)/'probe_catalog.exe'
        subprocess.run(['g++', '-O3', '-std=c++17', str(SOURCE), '-o', str(exe)], check=True)
        result = subprocess.run([str(exe)], input=data, capture_output=True, text=True, check=True)
    records = iter(result.stdout.splitlines())
    leaves, tapes = map(int, next(records).split())
    table = {p: dict(pulses=p, total=n, **dict.fromkeys(COLUMNS, 0), best=None, delay={})
             for p,n in histogram.items()}
    for line in records:
        p, *fields = line.split()
        record = table[int(p)]
        record.update(zip(COLUMNS, map(int, fields[:5])))
        record['best'] = fields[5] if fields[5] != '-' else None
        record['delay'] = dict(zip(fields[6::2], map(int, fields[7::2])))
    return dict(leaves=leaves, tapes=tapes, table=list(table.values()))


def records():
    return json.loads(RESULTS.read_text('ascii'))


def delay(family):
    """Exact sup of K(m) - 2m. K is the earliest time in number of bits."""
    require(family.verdict()[0] == 'unique' and family.period == 3)
    # Pairs containing a small length attain their larger adjusted delay
    # on that smaller member. For two ray members, shifting both indices
    # down by 3 preserves the adjusted separation time.
    return max(family.known_after(m)-2*m for m in range(1, family.start+3))


def check(result):
    _, histogram = graph()
    require(result['leaves'] == 6368887 and result['tapes'] == 620)
    require([r['pulses'] for r in result['table']] == list(histogram))
    totals = Counter()
    for row in result['table']:
        p = row['pulses']
        require(histogram[p] == row['total'])
        require(row['total'] >= row['full'] >= row['online'] >= row['cardinality']
                >= row['ends'] >= row['last'] >= 0)
        require(sum(row['delay'].values()) == row['online'])
        totals.update({k:row[k] for k in COLUMNS})
        word = row['best']
        if not word:
            require(not row['online'])
        else:
            require(len(word) == WIDTH and word.count('1') == p)
            require(delay(derive(word)) == min(map(int, row['delay'])))
    require(tuple(totals[k] for k in COLUMNS) == (3210725,1053622,210,871136,906365))
    require(sum(r['delay'].get('24',0) for r in result['table']) == 56)
    require(min(int(d) for r in result['table'] for d in r['delay']) == delay(derive(QUICK)) == 24)
    f = derive(INTERIOR)
    require(f.verdict()[0] == 'unique')
    require(f.result(2).response == (46,48,49,50,51,52))
    require(f.result(3).response == (46,47,49,50,51,52))
    return dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--verify', action='store_true')
    group.add_argument('--write', type=Path)
    args = parser.parse_args()
    result = search() if args.verify or args.write else records()
    print(check(result))
    if args.verify:
        require(result == records(), 'Catalog mismatch')
    if args.write:
        with args.write.open('x', encoding='ascii', newline='\n') as dst:
            json.dump(result, dst, indent=2)
            dst.write('\n')


if __name__ == '__main__':
    main()
