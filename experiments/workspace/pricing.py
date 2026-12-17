"""R642. Price of each additional receiver action in the learned protocol."""
import argparse
import json
from collections import Counter
from itertools import combinations, product

import numpy as np

from experiments.paths import TRIALS
from .neuralese import SEEDS, Pair, compress, fit, freeze, game
from .protocol import outcomes

PRICES = (0, 1, 5, 10, 15, 16, 17, 20, 60)
RESULT = TRIALS / "neuralese_prices.json"


def evaluate(t, net, original, allowed=None):
    _, sender, _, listener = net.forward()
    if allowed is not None:
        listener[:, ~allowed] = -np.inf
    a, b = sender.argmax(1), listener.argmax(1)
    return dict(total=int(t[np.arange(len(t)), a, b].sum()), symbols=len(set(b)),
                changed=int((a != original.a).sum()), a=a.tolist(), b=b.tolist())


def paid(row, price, n=29):
    # Integers in units of 1/(7n) second, including the codebook fee.
    return 60 * row["total"] + 7 * n * price * (row["symbols"] - 1)


def trials(t, start, original, fixed):
    """Retrain after each possible restriction of the original set of reactions."""
    initial = Pair(start.embedding, start.sender if fixed else start.sender * .25,
                   start.receiver * .25, start.bias * .25)
    book = sorted(set(map(int, original.b)))
    rows = [evaluate(t, start, original)]
    for size in range(len(book), 0, -1):
        for subset in combinations(book, size):
            allowed = np.isin(np.arange(8), subset)
            net = fit(t, None, beta=7, initial=initial, steps=200, allowed=allowed,
                      frozen_sender=fixed)
            rows.append(dict(allowed=list(subset), **evaluate(t, net, original, allowed)))
    return rows


def train(t, seed):
    start = fit(t, seed, beta=7)
    original = freeze(start)
    # The log-reward loss is in units of 1/7 minute for a hard plan.
    soft = []
    net = start
    for price in PRICES:
        net = fit(t, None, beta=7, initial=net, steps=100, price=7 * price / 60)
        soft.append(evaluate(t, net, original))
    frozen = t[np.arange(len(t)), original.a]
    return dict(seed=seed, soft=soft, frozen=trials(t, start, original, True),
                joint=trials(t, start, original, False),
                frozen_floor=[compress(frozen, range(8), k)[0] for k in (1, 2, 3)])


def choose(record, mode, price):
    if mode == "soft":
        return record[mode][PRICES.index(price)]
    return min(record[mode], key=lambda row: paid(row, price))


def peak_bound(t, k):
    """Best worst completion time among codes achieving the full-information mean."""
    cells = []
    for i, table in enumerate(t):
        optimum = table.min()
        cells.append([(b, max(outcomes(i+10, a, b))) for a, b in product(range(8), repeat=2)
                      if table[a, b] == optimum])
    def peaks(book):
        return [min((v for b, v in opts if b in book), default=float("inf")) for opts in cells]

    return min((max(peaks(book)), book) for book in combinations(range(8), k))


def summary(records):
    t = game(38)
    frontier = [compress(t.min(axis=1), range(8), k)[0] for k in (1, 2, 3)]
    print("minimum sums for 1, 2, 3 reactions", frontier)
    print("minimum peaks for 2, 3, 8 reactions", [peak_bound(t, k) for k in (2, 3, 8)])
    for mode in ("soft", "frozen", "joint"):
        print(mode, "price / number of reactions / exact paid optima / mean edits / gap seconds")
        for price in PRICES:
            rows = [choose(record, mode, price) for record in records]
            bound = min(60 * total + 7 * len(t) * price * k for k, total in enumerate(frontier))
            gaps = [paid(row, price) - bound for row in rows]
            print(price, dict(Counter(row["symbols"] for row in rows)), gaps.count(0),
                  round(float(np.mean([row["changed"] for row in rows])), 2),
                  round(float(np.mean(gaps) / (7 * len(t))), 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true")
    mode.add_argument("--saved", action="store_true")
    args = parser.parse_args()
    if args.saved:
        records = json.loads(RESULT.read_text(encoding="utf-8"))
    else:
        t = game(38)
        records = [train(t, seed) for seed in SEEDS]
        if args.save:
            RESULT.write_text(json.dumps(records, separators=(",", ":")) + "\n", encoding="utf-8")
    summary(records)
