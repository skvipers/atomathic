"""Online choice of binary context depth from one node's own departures."""
import json

from experiments.paths import TRIALS
from experiments.observers import causal
from experiments.observers import chaos


DEPTH = 12
BLOCK = 256
WARMUP = 131072
CHECK = 65536
MARGIN = 16


def leader(wins):
    """First maximum, i.e. the shortest depth in a tie."""
    return wins.index(max(wins))


def exact_depth(word):
    """Shortest deterministic suffix rule on all phases of a known cycle."""
    if not word:
        return None
    ring = word + word
    conflict = None
    for d in range(len(word)+1):
        rule = {}
        for i in range(len(word)):
            context, bit = ring[i:i+d], int(ring[i+d])
            if context in rule and rule[context] != bit:
                conflict = context
                break
            rule[context] = bit
        else:
            return dict(word=word, depth=d, conflict=conflict, rule=rule)


class Observer:
    """No clock, topology, pulse names, or access to future bits."""
    def __init__(self):
        self.n = self.history = self.depth = 0
        self.votes = [[0] * (1 << d) for d in range(DEPTH + 1)]
        self.wins = [0] * len(self.votes)

    def predict(self):
        if self.n % BLOCK == 0:
            self.depth = leader(self.wins)
        default = int(self.votes[0][0] > 0)
        guesses = []
        for table in self.votes:
            vote = table[self.history & (len(table)-1)]
            guesses.append(int(vote > 0) if vote else default)
        return guesses

    def observe(self, bit, guesses):
        for d, table in enumerate(self.votes):
            self.wins[d] += guesses[d] == bit
            if self.n >= d:
                table[self.history & (len(table)-1)] += 2*bit-1
        self.history = ((self.history << 1) | bit) & ((1 << DEPTH)-1)
        self.n += 1


def evaluate(bits, cut, detail=False):
    """The cut affects reporting only, never the observer's decisions."""
    if not 0 <= cut <= len(bits):
        raise ValueError("Граница проверки вне записи.")
    agent = Observer()
    trace, forecasts = [], bytearray()
    correct = switches = 0
    cautious = cautious_hits = cautious_switches = 0
    used = [0] * (DEPTH + 1)
    for i, bit in enumerate(bits):
        if i == cut:
            before = agent.wins.copy()
        old = agent.depth
        guesses = agent.predict()
        d = agent.depth
        previous = cautious
        if i % BLOCK == 0 and agent.wins[d]-agent.wins[cautious] >= MARGIN:
            cautious = d
        hit = guesses[d] == bit
        if i >= cut:
            used[d] += 1
            switches += d != old
            correct += hit
            cautious_hits += guesses[cautious] == bit
            cautious_switches += previous != cautious
        if detail:
            if i % BLOCK == 0:
                trace.append(dict(start=i, depth=d, hits=0, wins=agent.wins.copy(),
                                  cautious=cautious))
            trace[-1]["hits"] += hit
            forecasts.append(48 + guesses[d])
        agent.observe(bit, guesses)
    result = dict(train=cut, test=len(bits)-cut, summary=None)
    if cut and cut < len(bits):
        wins = [a-b for a,b in zip(agent.wins, before)]
        best = leader(wins)
        result["summary"] = dict(wins=wins, correct=correct, locked=leader(before),
                                 best=best, used=used, switches=switches,
                                 cautiousHits=cautious_hits, cautiousSwitches=cautious_switches,
                                 gap=wins[best]-correct, gain=correct-wins[0])
    if detail:
        result.update(block=BLOCK, trace=trace, predictions=forecasts.decode(),
                      bits=bytes(bits).translate(bytes.maketrans(b"\0\1", b"01")).decode())
    return result


def stream(size, start, reverse, scatter, warmup, check):
    ports = causal.run(size, 0, "queue")["portOrder"]
    pulses = chaos.initial(ports, start)
    if reverse:
        pulses.reverse()
    logs, _, _, cycle, split = chaos.simulate(
        ports, pulses, warmup+check, scatter, checkpoint=warmup)
    return logs, split, cycle


def control_certificate(bits, length):
    p = chaos.local_period(bits, length)
    if p:
        return exact_depth("".join(map(str, bits[:p])))


def experiment(size=27, node=6, start="2", reverse=False, scatter=True, check=CHECK, extension=False):
    if type(size) is not int or size not in (27, 81) or type(node) is not int or not 1 <= node <= size:
        raise ValueError("Проверьте размер сети и номер узла.")
    if type(reverse) is not bool or type(scatter) is not bool or start not in ("abc", "1", "2", "3"):
        raise ValueError("Проверьте начальное состояние и правило.")
    if type(check) is not int or check not in (4096, 16384, CHECK):
        raise ValueError("Выберите длину проверки из списка.")
    if type(extension) is not bool or (extension and check != CHECK):
        raise ValueError("Проверьте длину продолжения.")
    warmup = (3 if extension else 2)*check
    logs, split, cycle = stream(size, start, reverse, scatter, warmup, check)
    return dict(size=size, node=node, start=start, reverse=reverse, scatter=scatter,
                certificate=control_certificate(logs[node-1], cycle[node-1]) if cycle and not scatter else None,
                warmup=warmup, check=check, margin=MARGIN,
                **evaluate(logs[node-1], split[node-1], True))


def series(warmup, control=False):
    rows = []
    settings = [(n, rev, True) for n in (27, 81) for rev in (False, True)]
    certificate = None
    if control:
        settings.append((27, False, False))
    for size, reverse, scatter in settings:
        logs, split, cycle = stream(size, "2", reverse, scatter, warmup, CHECK)
        if not scatter:
            certificate = control_certificate(logs[5], cycle[5])
        for node in ((1, 6, 7) if scatter else (6,)):
            rows.append(dict(size=size, node=node, reverse=reverse, scatter=scatter,
                             **evaluate(logs[node-1], split[node-1])))
    return dict(depth=DEPTH, block=BLOCK, warmup=warmup, check=CHECK, start="2", margin=MARGIN,
                certificate=certificate, results=rows)


if __name__ == "__main__":
    (TRIALS / 'memory_trials.json').write_text(
        json.dumps(dict(main=series(WARMUP, True), extension=series(WARMUP+CHECK)),
                   indent=2) + "\n", encoding="utf-8")
