"""R630, R632–634. One informed author, two possible signals, six commitments."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, product
from random import Random
from typing import NamedTuple

from .agents import HOLDOUT, STRESS, TRAIN
from .routing import SEPARATE, run

DELAYS = range(10, 25)
MASKS = range(8)
CODES = tuple(product(MASKS, repeat=2))
RETURNS = (None, *range(6))


@lru_cache(maxsize=None)
def outcomes(delay, first, second):
    """Bit j sends draft j to the other author. The reviewer's identity sticks."""
    mask = first | (second << 3)

    def send(job, wait):
        return (mask >> job) & 1

    return tuple(run(SEPARATE, "fixed", 0, r, 1, delay=delay, choose=send)[0]
                 for r in RETURNS)


@lru_cache(maxsize=None)
def costs(delay, priority="A", risk=Fraction(6, 7)):
    """Rows are the informed author's choices. Columns belong to the listener.

    Entries are expected minutes times seven. Reversing the FIFO tie order
    permutes the six equally likely returns, preserving their sum.
    """
    if priority not in ("A", "V", "coin") or not 0 <= risk <= 1:
        raise ValueError("invalid priority or risk")

    def total(a, b):
        times = outcomes(delay, a, b)
        if risk == Fraction(6, 7):
            return sum(times)
        return 7 * ((1 - risk) * times[0] + Fraction(risk, 6) * sum(times[1:]))

    def cell(a, b):
        if priority == "coin":
            return Fraction(total(a, b) + total(b, a), 2)
        return total(a, b) if priority == "A" else total(b, a)

    return tuple(tuple(cell(a, b) for b in MASKS) for a in MASKS)


def dominates(delay, priority):
    """Check all return probabilities by dominance at both endpoints."""
    clean = costs(delay, priority, 0)
    repair = costs(delay, priority, 1)
    pairs = [(clean[a][b], repair[a][b]) for a in MASKS for b in (0, 4)]
    return all(any(x <= clean[a][b] and y <= repair[a][b] for x, y in pairs)
               for a, b in CODES)


class Decision(NamedTuple):
    cost: Fraction
    signal: int
    action: int


class Channel:
    def __init__(self, delays=DELAYS, priority="A", price=0, risk=Fraction(6, 7),
                 *, histories=None):
        if price < 0:
            raise ValueError("negative signal price")
        self.price = price
        self.delays = tuple(delays)
        if histories is None:
            self.tables = [costs(d, priority, risk) for d in self.delays]
        else:
            if priority != "A" or price or risk != Fraction(6, 7):
                raise ValueError("sampled training uses the default model")
            self.tables = [sample_table(d, histories[d]) for d in self.delays]
        # For a fixed listener action, try every action of the sender.
        self.best = [tuple(min((row[b], a) for a, row in enumerate(t)) for b in MASKS)
                     for t in self.tables]

    def director(self):
        return sum(min(row)[0] for row in self.best)

    def silent(self):
        return min((sum(row[b][0] for row in self.best), b) for b in MASKS)

    def respond(self, code):
        # The sender commits once per delay, before the return is revealed.
        return tuple(min(Decision(row[b][0] + 7 * self.price * bit, bit, row[b][1])
                         for bit, b in enumerate(code)) for row in self.best)

    def totals(self):
        return {code: sum(d.cost for d in self.respond(code)) for code in CODES}

    def threshold(self):
        """Largest per-signal price at which any code can still tie silence."""
        base = self.silent()[0]
        limit = 0
        for b, c in CODES:
            gains = sorted((row[b][0] - row[c][0] for row in self.best), reverse=True)
            saved = base - sum(row[b][0] for row in self.best)
            for k, gain in enumerate(gains, 1):
                saved += gain
                limit = max(limit, Fraction(saved, 7 * k))
        return limit

    def transfer(self, code, target):
        """Freeze both agents, using nearest trained delay, lower in a tie."""
        policy = self.respond(code)
        total = 0
        for d, t in zip(target.delays, target.tables):
            i = min(range(len(policy)), key=lambda j: (abs(self.delays[j] - d), self.delays[j]))
            _, bit, a = policy[i]
            total += t[a][code[bit]] + 7 * target.price * bit
        return total

    def alternate(self, code):
        """Listener changes its replies with the current sender frozen."""
        steps = 0
        while True:
            policy = self.respond(code)
            revised = list(code)
            for bit, old in enumerate(code):
                def loss(b):
                    return sum(t[d.action][b] for d, t in zip(policy, self.tables)
                               if d.signal == bit)
                revised[bit] = min(MASKS, key=lambda b: (loss(b), b != old, b))
            if tuple(revised) == code:
                return code, steps
            code = tuple(revised)
            steps += 1


def adapt(scores, code, single_job=False):
    """One listener response changes at a time. Sender retrains on each trial."""
    steps = 0
    while True:
        candidates = []
        for bit in (0, 1):
            for change in ((1, 2, 4) if single_job else range(1, 8)):
                trial = list(code)
                trial[bit] ^= change
                candidates.append(tuple(trial))
        best = min(candidates, key=scores.get)
        if scores[best] >= scores[code]:
            return code, steps
        code = best
        steps += 1


def alphabet(limit):
    """Hit every delay's set of optimal replies with the fewest symbols."""
    rows = Channel(range(10, limit + 1)).best
    sets = [{b for b, (val, _) in enumerate(row) if val == min(row)[0]} for row in rows]
    return next(code for size in range(1, 9) for code in combinations(MASKS, size)
                if all(not replies.isdisjoint(code) for replies in sets))


def sample_table(delay, counts):
    """Replay the same observed returns for all plans, in units of 1/7 minute."""
    scale = Fraction(7, sum(counts))

    def observed(a, b):
        return scale * sum(n * t for n, t in zip(counts, outcomes(delay, a, b), strict=True))

    return tuple(tuple(observed(a, b) for b in MASKS) for a in MASKS)


def sampled(seed, size, target):
    # Prefixes of each delay's log are shared between sample sizes.
    logs = {}
    for d in DELAYS:
        rng = Random(100 * seed + d)
        counts = Counter(rng.randrange(7) for _ in range(size))
        logs[d] = tuple(counts[i] for i in range(7))
    train = Channel(histories=logs)
    scores = train.totals()
    frozen = {code: train.transfer(code, target) for code in CODES}
    silent = train.silent()[1]
    learned = [frozen[adapt(scores, start)[0]] for start in CODES]
    return Fraction(sum(learned), len(learned)), frozen[silent, silent]


def sample_report():
    target = Channel()
    baseline = target.silent()[0]
    for size in (7, 28, 112, 448, 1792):
        rows = [sampled(seed, size, target) for seed in range(64)]
        factor = Fraction(60, len(DELAYS) * 7 * len(rows))
        print("examples per delay / seconds vs trained silence / wins / seconds vs best silence / wins",
              size, float(factor * sum(y - x for x, y in rows)), sum(x < y for x, y in rows),
              float(factor * sum(baseline - x for x, y in rows)), sum(x < baseline for x, y in rows))


def report():
    for priority in ("A", "V", "coin"):
        ch = Channel(priority=priority)
        print(priority, "silent / director / price limit", ch.silent(), ch.director(), ch.threshold())
        print("all risks covered", all(dominates(d, priority) for d in DELAYS))
        for price in (0, 1, Fraction(6, 5), 2):
            env = Channel(priority=priority, price=price)
            score, code = min((v, k) for k, v in env.totals().items())
            sent = [d for d, x in zip(DELAYS, env.respond(code)) if x.signal]
            print(price, score, code, sent)
    for risk in (Fraction(1, 2), Fraction(6, 7)):
        ch = Channel(priority="coin", risk=risk)
        print("coin", risk, "saving per batch", (ch.silent()[0] - ch.director()) / 105)
    for grid in (DELAYS, TRAIN):
        ch = Channel(grid)
        scores = ch.totals()
        for method in (ch.alternate, lambda c: adapt(scores, c, True), lambda c: adapt(scores, c)):
            runs = [method(c) for c in CODES]
            print(grid, Counter(scores[c] for c, n in runs), "steps", Counter(n for c, n in runs))
        for test in (HOLDOUT, STRESS):
            target = Channel(test)
            print("transfer", grid, test, ch.transfer((0, 4), target), target.director(), target.silent())
    for limit in (11, 12, 24, 38, 39, 50, 51, 70):
        print("through", limit, alphabet(limit))
    for delay in (10, 12, 39, 51):
        row = Channel([delay]).best[0]
        print("witness", delay, [b for b, (v, _) in enumerate(row) if v == min(row)[0]])
    sample_report()


if __name__ == "__main__":
    report()
