"""Exact local observation classes for all ordered triples of directed edges."""
import json
from itertools import combinations

from experiments.paths import DATA_DIR
from experiments.observers import causal
from experiments.observers.chaos import local_period

NAMES = ("control", "law", "queue", "move", "input")


class Words:
    """Intern the primitive period and its phase, including across world cycles."""
    def __init__(self):
        self.by_length = {}
        self.count = 1  # 0 denotes silence

    def phases(self, word):
        if not word:
            return [0]
        length = local_period(word, len(word))
        period = bytes(word[:length])
        group = self.by_length.setdefault(length, [])
        for doubled, base in group:
            offset = doubled.find(period)
            if offset >= 0:
                return [base+(i+offset)%length for i in range(length)]
        group.append((period+period, self.count))
        self.count += length
        return list(range(self.count-length, self.count))

    def decode(self, code):
        for length, groups in self.by_length.items():
            for doubled, base in groups:
                if base <= code < base+length:
                    offset = code-base
                    return "".join(map(str,doubled[offset:offset+length]))
        raise ValueError("Unknown observation class")


def catalogue(edges, turns, scatter, words, node):
    m = len(edges)
    codes = [-1]*(m**3)
    for start in range(len(codes)):
        if codes[start] != -1:
            continue
        a, rem = divmod(start, m*m)
        b, c = divmod(rem, m)
        at = [a,b,c]
        cycle = []
        bits = bytearray()
        while True:
            index = (at[0]*m+at[1])*m+at[2]
            if codes[index] != -1:
                if index != start:
                    raise AssertionError("Unexpected transient")
                break
            codes[index] = -2
            cycle.append((index, len(bits)))
            for i, edge in enumerate(at):
                v = edges[edge][1]
                hit = v in (edges[at[(i+1)%3]][1], edges[at[(i+2)%3]][1])
                if v == node:
                    bits.append(hit)
                at[i] = turns[edge][scatter and hit]
        ids = words.phases(bits)
        for index, phase in cycle:
            codes[index] = ids[phase % len(ids)]
    return codes


def census(node=6):
    ports = causal.run(27,0,"queue")["portOrder"]
    edges = [(u,v) for v,row in enumerate(ports) for u in row]
    ids = {e:i for i,e in enumerate(edges)}
    turns = []
    inputs = []
    for u,v in edges:
        row = ports[v]
        i = row.index(u)
        turns.append((ids[v,row[(i+1)%len(row)]],ids[v,row[i-1]]))
        inputs.append(ids[row[(i+1)%len(row)],v])
    words = Words()
    zero, one = words.phases(b"\0")[0], words.phases(b"\1")[0]
    tables = [catalogue(edges, turns, rule, words, node-1) for rule in (False,True)]
    m = len(edges)
    result = []
    for rule in (False, True):
        table = tables[rule]
        triple = 0
        pairs = {(i,j):dict(pair=[NAMES[i],NAMES[j]], same=0, active=0, mixed=0,
                            distinct=0, example=None) for i,j in combinations(range(len(NAMES)),2)}
        for index,control in enumerate(table):
            a,rem = divmod(index,m*m)
            b,c = divmod(rem,m)
            obs = (control, tables[not rule][index], table[(c*m+b)*m+a],
                   table[turns[a][0]*m*m+rem], table[inputs[a]*m*m+rem])
            if obs[1] == obs[2] == obs[3] and obs[1] not in (0,zero,one,control):
                triple += 1
            for (i,j),row in pairs.items():
                if obs[i] != obs[j]:
                    continue
                row["same"] += 1
                if obs[i] == 0:
                    continue
                row["active"] += 1
                if obs[i] == zero or obs[i] == one:
                    continue
                row["mixed"] += 1
                if obs[i] == control:
                    continue
                row["distinct"] += 1
                if row["example"] is None:
                    row["example"] = [list(edges[k]) for k in (a,b,c)]
        result.append(dict(before=rule,triple=triple,pairs=list(pairs.values())))
    mixed = [set(table)-{0,zero,one} for table in tables]
    common = sorted(words.decode(code) for code in mixed[0] & mixed[1])
    return dict(node=node, states=m**3, results=result,
                mixedCounts=list(map(len,mixed)), commonWords=common)


if __name__ == "__main__":
    (DATA_DIR / 'cause_cycles.json').write_text(
        json.dumps([census(1), census(6)], indent=2)+"\n", encoding="utf-8")
