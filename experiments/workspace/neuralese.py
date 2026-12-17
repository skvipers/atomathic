"""R638–640. Tiny neural policies communicating through continuous values."""
import argparse
import json
from collections import Counter
from itertools import combinations, permutations, product
from typing import NamedTuple

import numpy as np

from experiments.paths import TRIALS
from .protocol import alphabet, costs

LIMITS = (38, 39, 50, 51)
SEEDS = range(100, 116)
RESULT = TRIALS / "neuralese.json"


def game(limit):
    """Integer sums over the seven outcomes, indexed by delay and the two masks."""
    return np.array([costs(d) for d in range(10, limit + 1)])


def softmax(x):
    w = np.exp(x - x.max(axis=-1, keepdims=True))
    return w / w.sum(axis=-1, keepdims=True)


class Pair(NamedTuple):
    embedding: np.ndarray
    sender: np.ndarray
    receiver: np.ndarray
    bias: np.ndarray

    def read(self, messages):
        return messages @ self.receiver + self.bias

    def forward(self):
        # A's input is a one-hot delay. Multiplication by the first weight
        # matrix is exactly a row lookup. B has no access to the delay.
        hidden = np.tanh(self.embedding)
        output = hidden @ self.sender
        messages = np.tanh(output[:, 8:])
        return hidden, output[:, :8], messages, self.read(messages)


def initialize(size, seed, width=2):
    rng = np.random.default_rng(seed)
    return Pair(rng.normal(0, .2, (size, 16)), rng.normal(0, .25, (16, 8 + width)),
                rng.normal(0, .5, (width, 8)), np.zeros(8))


def loss_grad(net, table, log_reward=False, *, allowed=None, price=0):
    """Exact expectations under independent stochastic actions, no action labels."""
    h, logits, m, received = net.forward()
    if allowed is not None:
        received[:, ~allowed] = -np.inf
    p, q = softmax(logits), softmax(received)
    pa = np.einsum("ijk,ik->ij", table, q)
    qb = np.einsum("ijk,ij->ik", table, p)
    value = (p * pa).sum(axis=1, keepdims=True)
    if log_reward:
        loss = -np.log(value).mean()
        da = p * (1 - pa / value)
        db = q * (1 - qb / value)
    else:
        loss = value.mean()
        da = p * (pa - value)
        db = q * (qb - value)
    if price:
        # Expected number of different receiver actions across one draw per
        # delay. Products excluding each row avoid division by a zero factor.
        missing = 1 - q
        left = np.cumprod(missing, axis=0)
        right = np.cumprod(missing[::-1], axis=0)[::-1]
        partial = np.ones_like(q)
        partial[1:] *= left[:-1]
        partial[:-1] *= right[1:]
        loss += price * ((1 - left[-1]).sum() - 1)
        db += len(h) * price * q * (partial - (q * partial).sum(axis=1, keepdims=True))
    dm = (db @ net.receiver.T) * (1 - m*m)
    dz = np.concatenate((da, dm), axis=1) / len(h)
    grad = Pair((dz @ net.sender.T) * (1 - h*h), h.T @ dz,
                m.T @ db / len(h), db.mean(axis=0))
    return loss, grad


def fit(times, seed, *, beta=0, steps=500, rate=.04, width=2, initial=None,
        allowed=None, price=0, frozen_sender=False, frozen_receiver=False,
        sender_rate=1., receiver_rate=1.):
    net = initialize(len(times), seed, width) if initial is None else Pair(*(x.copy() for x in initial))
    table = times / 7
    if beta:
        # A per-delay constant shifts the log loss, leaving its gradient unchanged.
        table = np.exp(-beta * (table - table.mean(axis=(1, 2), keepdims=True)))
    avg = [np.zeros_like(w) for w in net]
    sq = [np.zeros_like(w) for w in net]
    for i in range(1, steps + 1):
        _, grad = loss_grad(net, table, beta != 0, allowed=allowed, price=price)
        for j, (w, g, a, s) in enumerate(zip(net, grad, avg, sq)):
            if (frozen_sender and j < 2) or (frozen_receiver and j >= 2):
                continue
            a *= .9
            a += .1 * g
            s *= .999
            s += .001 * g*g
            step = rate * (sender_rate if j < 2 else receiver_rate)
            w -= step * (a / (1 - .9**i)) / (np.sqrt(s / (1 - .999**i)) + 1e-8)
    return net


class Frozen(NamedTuple):
    msg: np.ndarray
    a: np.ndarray
    b: np.ndarray
    receiver: np.ndarray
    bias: np.ndarray

    def decode(self, messages):
        return (messages @ self.receiver + self.bias).argmax(axis=-1)


def freeze(net):
    _, a, messages, b = net.forward()
    return Frozen(messages, a.argmax(1), b.argmax(1), net.receiver, net.bias)


def compress(rows, choices, k):
    """Optimal offline recoding. Each retained action has a real message witness."""
    allowed = sorted(set(map(int, choices)))
    return min((int(rows[:, subset].min(axis=1).sum()), subset)
               for subset in combinations(allowed, min(k, len(allowed))))


def diagnose(t, pair):
    i = np.arange(len(t))
    rows = t[i, pair.a]
    original = rows[i, pair.b]
    # (d, d') keeps A's actual plan for d and feeds B the message for d'.
    delta = rows[:, pair.b] - original[:, None]
    other = pair.b[:, None] != pair.b[None, :]
    same = ~other & ~np.eye(len(i), dtype=bool)
    return dict(total=int(original.sum()), reactions=len(set(pair.b)),
                muted=int(rows[i, pair.decode(np.zeros_like(pair.msg))].sum()),
                compressed=[compress(rows, pair.b, k)[0] for k in range(1, 5)],
                same=int(same.sum()), changed_same=int(np.count_nonzero(delta[same])),
                across=int(other.sum()), changed=int(np.count_nonzero(delta[other])),
                worse=int((delta[other] > 0).sum()), swap_sum=int(delta[other].sum()))


def dictionary(source, target, *, by_count=False):
    """Translate by reaction, optionally falling back to the same number of jobs."""
    book = {int(b): m for b, m in zip(target.b, target.msg)}
    decoded = source.decode(source.msg)
    if by_count:
        observed = sorted(book)
        for b in range(8):
            if b not in book:
                options = [c for c in observed if c.bit_count() == b.bit_count()]
                if options:
                    book[b] = book[options[0]]
    messages = np.array([book.get(int(b), m) for b, m in zip(decoded, source.msg)])
    return target.decode(messages), np.isin(decoded, list(book))


def align(source, target, calibration):
    """Pick a signed permutation using only paired vectors on calibration inputs."""
    x, y = source.msg[calibration], target.msg[calibration]
    width = x.shape[1]
    transforms = product(permutations(range(width)), product((-1, 1), repeat=width))
    order, signs = min(transforms, key=lambda tr: np.square(x[:, tr[0]] * tr[1] - y).sum())
    return target.decode(source.msg[:, order] * signs)


def cross(t, pairs):
    """Every ordered pair with distinct seeds. Even d for alignment, odd d for test."""
    i = np.arange(len(t))
    odd = i % 2 == 1
    rows = []
    for s, r in permutations(range(len(pairs)), 2):
        source, target = pairs[s], pairs[r]
        direct = target.decode(source.msg)
        translated, covered = dictionary(source, target)
        counted, matched = dictionary(source, target, by_count=True)
        aligned = align(source, target, ~odd)
        scores = t[i, source.a]
        delta = scores - scores[i, source.b][:, None]
        replaced = matched & ~covered

        def extra(b):
            return int(delta[i, b].sum())

        rows.append(dict(sender=s, receiver=r, direct=extra(direct),
                         translated=extra(translated), covered=int(covered.sum()),
                         counted=extra(counted), replaced=int(replaced.sum()),
                         hurt=int((delta[i, counted][replaced] > 0).sum()),
                         same=int((direct == source.b).sum()),
                         odd_direct=int(delta[i, direct][odd].sum()),
                         odd_aligned=int(delta[i, aligned][odd].sum())))
    return rows


def series(limit, beta, width):
    t = game(limit)
    pairs = [freeze(fit(t, seed, beta=beta, width=width)) for seed in SEEDS]
    runs = [dict(seed=seed, **diagnose(t, p)) for seed, p in zip(SEEDS, pairs)]
    optimal = int(t.min(axis=(1, 2)).sum())
    frontier = [compress(t.min(axis=1), range(8), k)[0] for k in range(1, 5)]
    result = dict(limit=limit, beta=beta, width=width, optimum=optimal, frontier=frontier,
                  symbols=len(alphabet(limit)), runs=runs)
    if beta and width == 2:
        result["cross"] = cross(t, pairs)
        result["pairs"] = [{k: v.tolist() for k, v in p._asdict().items()} for p in pairs]
    return result


def summary(row):
    limit, optimum, k = row["limit"], row["optimum"], row["symbols"]
    runs = row["runs"]
    sec = 60 / (7 * (limit - 9))
    print("D / beta / width", limit, row["beta"], row["width"], "reactions",
          dict(Counter(x["reactions"] for x in runs)),
          "wins", sum(x["total"] == optimum for x in runs),
          "compressed", sum(x["compressed"][k-1] == optimum for x in runs),
          "gap sec", round(np.mean([x["total"] - optimum for x in runs]) * sec, 4))
    if "cross" in row:
        swaps = row["cross"]
        t = game(limit)
        floor = [compress(t[np.arange(len(t)), p["a"]], range(8), k)[0] - optimum
                 for p in row["pairs"]]
        print("frozen A, any receiver, gap range", min(floor), max(floor),
              "muted extra seconds", round(float(np.mean([x["muted"] - x["total"] for x in runs])) * sec, 3),
              "worse / across", sum(x["worse"] for x in runs), sum(x["across"] for x in runs))
        print("extra seconds", {key: round(float(np.mean([s[key] for s in swaps])) * sec, 3)
                                for key in ("direct", "translated", "counted")},
              "odd", {key: round(float(np.mean([s[key] for s in swaps])) * 60 / (7 * ((limit-9)//2)), 3)
                      for key in ("odd_direct", "odd_aligned")})


def demo(records):
    """Small inference snapshot for the browser. No training or data fetch on load."""
    row = next(r for r in records if (r["limit"], r["width"], r["beta"]) == (51, 2, 7))
    return [{k: np.round(p[k], 7).tolist() for k in ("a", "msg", "receiver", "bias")}
            for p in row["pairs"][:4]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", action="store_true", help="write the trial record")
    mode.add_argument("--saved", action="store_true", help="summarize the existing trial record")
    args = parser.parse_args()
    if args.saved:
        for entry in json.loads(RESULT.read_text(encoding="utf-8")):
            summary(entry)
    else:
        records = []
        for limit in LIMITS:
            for beta, width in ((0, 2), (7, 2), (7, 1), (7, 4)):
                entry = series(limit, beta, width)
                records.append(entry)
                summary(entry)
        if args.save:
            RESULT.write_text(json.dumps(records, separators=(",", ":")) + "\n", encoding="utf-8")
