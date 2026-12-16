"""Reversible scattering with a fixed queue. No random choices."""
import json

from experiments.paths import TRIALS
from experiments.observers import causal
from experiments.observers.common import address


def initial(ports, start):
    if start == "abc":
        return [(ports[5][i-1], 5) for i in range(3)]
    # One or two occupied sites per elementary triangle, or all three.
    return [(row[0], v) for v, row in enumerate(ports) if v % 3 < int(start)]


def simulate(ports, pulses, rounds, scatter, trace=0, checkpoint=None, *, after=None,
             state_out=None):
    """One round is one pass over the labelled queue, never visible locally."""
    state = pulses.copy()
    turns = {(u, v): ((v, row[(i+1) % len(row)]), (v, row[i-1]))
             for v, row in enumerate(ports) for i, u in enumerate(row)}
    count = [0] * len(ports)
    for _, v in state:
        count[v] += 1
    logs = [bytearray() for _ in ports]
    path = []
    period = None
    cycle = None
    split = None
    for r in range(1, rounds+1):
        for i, edge in enumerate(state):
            u, v = edge
            count[v] -= 1
            hit = count[v] > 0
            logs[v].append(hit)
            state[i] = turns[edge][scatter and hit]
            w = state[i][1]
            count[w] += 1
            if len(path) < trace:
                path.append((u, v, w, hit))
        if after is None and period is None and state == pulses:
            period = r
            cycle = [len(log) for log in logs]
        if r == checkpoint:
            split = [len(log) for log in logs]
            if after is not None:
                # Only change the rule. Keep every position, input and queue slot.
                scatter = after
    if state_out is not None:
        state_out[:] = state
    return logs, period, path, cycle, split


def local_period(bits, length):
    if not length:
        return None
    word = bits[:length]
    return (word+word).find(word, 1)


def score(bits, cut=None):
    """Frozen predictors. Past bits, including past test outcomes, are visible."""
    n = len(bits)
    if cut is None:
        cut = n // 2
    if min(cut, n-cut) < 16:
        return None
    train, test = bits[:cut], bits[cut:]
    majority = int(sum(train)*2 > cut)
    wins = [test.count(majority)]
    for width in (1, 4, 8):
        mask = (1 << width)-1
        table = [0] * (mask+1)
        key = 0
        for i, bit in enumerate(train):
            if i >= width:
                table[key] += 2*bit-1
            key = ((key << 1) | bit) & mask
        guesses = [int(x > 0) if x else majority for x in table]
        if width == 4:
            rule = guesses
        correct = 0
        for bit in test:
            correct += guesses[key] == bit
            key = ((key << 1) | bit) & mask
        wins.append(correct)
    # Compare lags on the same suffix, breaking ties in favour of short lags.
    bound = min(128, cut//2)
    # Each byte is 0 or 1. XOR and popcount count mismatches exactly.
    word = int.from_bytes(train, 'little')
    suffix = word >> (8*bound)
    def errors(lag):
        return (suffix ^ (word >> (8*(bound-lag)) & mask_bytes)).bit_count()
    mask_bytes = (1 << (8*(cut-bound)))-1
    lag = min(range(1, bound+1), key=errors)
    wins.append(sum(a == b for a, b in zip(test, bits[cut-lag:n-lag])))
    return dict(train=cut, test=len(test), ones=sum(test), majority=majority,
                lag=lag, rule=rule, wins=wins)


def expected(ports, pulses, v):
    """Ensemble probability conditional on departure at v."""
    return 1 - (1-len(ports[v])/sum(map(len, ports)))**(len(pulses)-1)


def experiment(size=27, start="2", rounds=65536, node=6):
    if type(size) is not int or size not in (27, 81) or start not in ("abc", "1", "2", "3"):
        raise ValueError("Проверьте размер сети и стартовую расстановку.")
    if type(rounds) is not int or rounds not in (4096, 16384, 65536, 131072):
        raise ValueError("Выберите длину опыта из списка.")
    if type(node) is not int or not 1 <= node <= size:
        raise ValueError("Такого узла в сети нет.")
    ports = causal.run(size, 0, "queue")["portOrder"]
    pulses = initial(ports, start)
    cells = [[2*k,t] for k,t in (address(v, 3 if size == 27 else 4) for v in range(size))]
    result = dict(size=size, start=start, node=node, rounds=rounds, cells=cells,
                  ports=ports, pulses=pulses, expected=expected(ports, pulses, node-1))
    for mode in ("free", "scatter"):
        checkpoint = 65536 if rounds == 131072 else None
        logs, period, path, cycle, split = simulate(
            ports, pulses, rounds, mode == "scatter", 512, checkpoint)
        bits = logs[node-1]
        result[mode] = dict(bits=bits.translate(bytes.maketrans(b"\0\1", b"01")).decode(),
                            score=score(bits, split and split[node-1]), period=period, path=path,
                            localPeriod=local_period(bits, cycle and cycle[node-1]))
    return result


def trials():
    results = []
    rounds = 65536
    for size in (27, 81):
        ports = causal.run(size, 0, "queue")["portOrder"]
        for start in ("abc", "1", "2", "3"):
            pulses = initial(ports, start)
            for scatter in (False, True):
                logs, period, _, cycle, _ = simulate(ports, pulses, rounds, scatter)
                row = dict(size=size, start=start, pulses=len(pulses), scatter=scatter,
                           period=period, node6=score(logs[5]),
                           localPeriod6=local_period(logs[5], cycle and cycle[5]),
                           departures=list(map(len, logs)), hits=list(map(sum, logs)),
                           degree=list(map(len, ports)),
                           expectedByDegree={len(p): expected(ports, pulses, v)
                                             for v,p in enumerate(ports)})
                if size == 27 and start == "2" and scatter:
                    full = simulate(ports, pulses, rounds*2, True)[0][5]
                    assert full[:len(logs[5])] == logs[5]
                    row["extension"] = score(full, len(logs[5]))
                results.append(row)
    return dict(rounds=rounds, wins=["constant", "memory1", "memory4", "memory8", "lag"],
                results=results)


if __name__ == "__main__":
    (TRIALS / 'chaos_trials.json').write_text(
        json.dumps(trials(), indent=2) + "\n", encoding="utf-8")
