"""Blind detection and adaptation on local binary streams (R38, R40)."""
from collections import deque
import json

from experiments.paths import TRIALS
from experiments.observers import causal
from experiments.observers import chaos
from experiments.observers.memory import BLOCK, DEPTH, Observer


WINDOW = 1024
HORIZON = 2048
TAIL = 2048
ROUNDS = 16384
MODES = ("full", "window")


class WindowObserver(Observer):
    """Expire labelled examples and their original online scores together."""
    def __init__(self):
        super().__init__()
        self.records = deque()

    def observe(self, bit, guesses):
        self.records.append((self.history, bit, guesses))
        super().observe(bit, guesses)
        if len(self.records) > WINDOW:
            key, old, predictions = self.records.popleft()
            position = self.n - WINDOW - 1
            for d, table in enumerate(self.votes):
                self.wins[d] -= predictions[d] == old
                if position >= d:
                    table[key & (len(table)-1)] -= 2*old-1


def predict(bits, window=False):
    """The learner gets neither a boundary nor the comparison stream."""
    agent = WindowObserver() if window else Observer()
    forecasts = bytearray()
    for bit in bits:
        guesses = agent.predict()
        forecasts.append(guesses[agent.depth])
        agent.observe(bit, guesses)
    return forecasts


def comparisons(errors):
    for end in range(1024, len(errors)+1, 16):
        recent = errors[end-128:end].count(1)
        past = errors[end-640:end-128].count(1)
        yield end, past, recent


def detect(errors):
    """Local event numbers are one-based. A decision includes that event."""
    alerts = []
    armed = True
    for end, past, recent in comparisons(errors):
        change = 4*recent - past  # difference in units of 1/512
        if armed and abs(change)*5 >= 512:
            alerts.append(dict(event=end, past=past, recent=recent))
            armed = False
        elif abs(change)*10 < 512:
            armed = True
    return alerts


def recovery(errors, target_hits):
    """First confirmed run of three good blocks, excluding the reference tail."""
    streak = 0
    if target_hits is None:
        return None
    for end in range(BLOCK, len(errors)-TAIL+1, BLOCK):
        hits = errors[end-BLOCK:end].count(0)
        if 20*hits*TAIL >= (20*target_hits-TAIL)*BLOCK:
            streak += 1
            if streak == 3:
                return end
        else:
            streak = 0
    return None


def as_text(bits):
    return bits.translate(bytes.maketrans(b"\0\1", b"01")).decode()


def paired_logs(size, reverse, before, rounds):
    ports = causal.run(size, 0, "queue")["portOrder"]
    pulses = chaos.initial(ports, "2")
    if reverse:
        pulses.reverse()
    changed, _, _, _, cuts = chaos.simulate(
        ports, pulses, rounds+ROUNDS, before, checkpoint=rounds, after=not before)
    control = chaos.simulate(ports, pulses, rounds+ROUNDS, before)[0]
    return changed, control, cuts


def compare(bits, control, cut, detail=False):
    # All predictions are made without the experimenter's annotations.
    if bits[:cut] != control[:cut]:
        raise ValueError("Разные предыстории у парных миров.")
    post = bits[cut:]
    mismatch = next((i for i,(a,b) in enumerate(zip(post, control[cut:]), 1) if a != b), None)
    target = None
    if len(post) >= TAIL+3*BLOCK:
        reference = predict(post)
        target = sum(a == b for a,b in zip(reference[-TAIL:], post[-TAIL:]))
    result = dict(cut=cut, post=len(post), controlPost=len(control)-cut,
                  firstDifference=mismatch, target=target)
    if detail:
        result.update(bits=as_text(bits), control=as_text(control))
    for mode in MODES:
        forecasts = predict(bits, mode == "window")
        baseline = predict(control, mode == "window")
        errors = bytearray(a ^ b for a,b in zip(bits, forecasts))
        null_errors = bytearray(a ^ b for a,b in zip(control, baseline))
        alerts = detect(errors)
        null_alerts = detect(null_errors)
        delay = next((a["event"]-cut for a in alerts if mismatch is not None
                      and mismatch <= a["event"]-cut <= HORIZON), None)
        # Diagnostics available only to the reviewer after the run.
        peak = max((abs(4*recent-past) for end, past, recent in comparisons(errors)
                    if cut < end <= cut+HORIZON), default=None)
        last = errors.rfind(b"\x01", cut)
        row = dict(delay=delay, recovery=recovery(errors[cut:], target),
                   peak512=peak, lastError=last+1-cut if last >= cut else None,
                   hits=errors[cut:].count(0), alerts=alerts, controlAlerts=null_alerts)
        if detail:
            row.update(predictions=as_text(forecasts), controlPredictions=as_text(baseline))
        result[mode] = row
    return result


def experiment(size=27, node=6, reverse=False, before=False, rounds=ROUNDS):
    if type(size) is not int or size not in (27, 81) or type(node) is not int or not 1 <= node <= size:
        raise ValueError("Проверьте размер сети и номер узла.")
    if type(before) is not bool or type(reverse) is not bool:
        raise ValueError("Проверьте закон и очередь.")
    if type(rounds) is not int or rounds not in (8192, ROUNDS, 32768):
        raise ValueError("Выберите момент смены из списка.")
    changed, control, cuts = paired_logs(size, reverse, before, rounds)
    i = node-1
    return dict(size=size, node=node, reverse=reverse, before=before, rounds=rounds,
                afterRounds=ROUNDS, horizon=HORIZON, tail=TAIL,
                **compare(changed[i], control[i], cuts[i], True))


def series():
    results = []
    for before in (False, True):
        for size in (27, 81):
            for reverse in (False, True):
                changed, control, cuts = paired_logs(size, reverse, before, ROUNDS)
                for i in (0, 5, 6):
                    results.append(dict(size=size, node=i+1, reverse=reverse, before=before,
                                        **compare(changed[i], control[i], cuts[i])))
    return dict(rounds=ROUNDS, afterRounds=ROUNDS, window=WINDOW, horizon=HORIZON,
                tail=TAIL, depth=DEPTH, block=BLOCK, results=results)


if __name__ == "__main__":
    (TRIALS / 'change_trials.json').write_text(
        json.dumps(series(), indent=2) + "\n", encoding="utf-8")
