"""R653, R656. Decentralized learning with a sampled completion time."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

from experiments.paths import TRIALS
from .neuralese import Pair, fit, freeze, initialize, softmax
from .protocol import outcomes
from .succession import invert, measure, recruit, stream, summarize

RESULT = TRIALS / "feedback.json"
MODES = {"slow": .1, "equal": 1.}
SIGMA = .45
REPEATS = 6
SEEDS = {"original": range(200, 216), "sampled": range(300, 316)}


@lru_cache(maxsize=1)
def environment():
    return np.array([[[outcomes(d, a, b) for b in range(8)] for a in range(8)]
                     for d in range(10, 52)])


def draw(p, u):
    return np.minimum(7, (u[..., None] > p.cumsum(axis=-1)).sum(axis=-1))


def sender_gradient(net, hidden, prob, actions, noise, minutes):
    # Baseline within each known delay. A sees only its own choices and times.
    cost = minutes - minutes.mean(axis=1, keepdims=True)
    policy = (np.eye(8)[actions] - prob[:, None, :])
    da = (policy * cost[..., None]).sum(axis=1)
    dm = (noise * cost[..., None]).sum(axis=1) / SIGMA
    grad = np.concatenate((da, dm), axis=1) / minutes.size
    return (grad @ net.T) * (1 - hidden**2), hidden.T @ grad


def listener_gradient(messages, prob, actions, minutes):
    # A single baseline over all episodes. No conditioning on delay.
    cost = minutes - minutes.mean()
    grad = (np.eye(8)[actions] - prob) * cost[:, None] / minutes.size
    return messages.T @ grad, grad.sum(axis=0)


def learn(initial, play, seed, steps, sender_rate=1., receiver_rate=1.):
    rng = np.random.default_rng(seed)
    net = Pair(*(w.copy() for w in initial))
    moments = [(np.zeros_like(w), np.zeros_like(w)) for w in net]
    n = len(net.embedding)
    shape = n, REPEATS
    for tick in range(1, steps + 1):
        h = np.tanh(net.embedding)
        z = h @ net.sender
        pa = softmax(z[:, :8])
        a = draw(pa[:, None, :], rng.random(shape))
        noise = rng.normal(size=(*shape, 2))
        msg = np.tanh(z[:, None, 8:] + SIGMA * noise).reshape(-1, 2)
        pb = softmax(net.read(msg))
        b = draw(pb, rng.random(len(msg)))
        minutes = play(a, b.reshape(shape), rng.integers(7, size=shape))
        ga = sender_gradient(net.sender, h, pa, a, noise, minutes)
        gb = listener_gradient(msg, pb, b, minutes.ravel())
        for j, (w, g, (m, v)) in enumerate(zip(net, ga + gb, moments)):
            m *= .9
            m += .1 * g
            v *= .999
            v += .001 * g**2
            step = .04 * (sender_rate if j < 2 else receiver_rate)
            w -= step * (m / (1 - .9**tick)) / (np.sqrt(v / (1 - .999**tick)) + 1e-8)
    return net


def signals(pair):
    return dict(msg=pair.msg.tolist(), a=pair.a.tolist(), b=pair.b.tolist())


def lineage(seed, sampled, generations=24, steps=250):
    env = environment()
    table = env.sum(axis=-1)
    delays = np.arange(len(table))[:, None]

    def play(a, b, event):
        return env[delays, a, b, event]

    if sampled:
        root = learn(initialize(len(table), seed), play, [seed, 0], steps * 2)
    else:
        root = fit(table, seed, beta=7)
    founders = [root, invert(root)]
    home = list(map(freeze, founders))
    runs = []
    final = {}
    for mode, mentor in MODES.items():
        current = founders.copy()
        for g in range(1, generations + 1):
            fresh = stream(len(table), seed, g)
            for i, old in enumerate(current):
                p = learn(recruit(old, fresh, "V"), play, [seed, g, 0], steps, mentor, 1.)
                current[i] = learn(recruit(p, fresh, "A"), play, [seed, g, 1], steps, 1., mentor)
            pair = list(map(freeze, current))
            normal, mirror = [measure(table, r, p) for r, p in zip(home, pair)]
            diff = (pair[0].decode(home[0].msg) != pair[1].decode(home[0].msg))
            runs.append(dict(mode=mode, generation=g, normal=normal, mirror=mirror,
                             different=int(diff.sum())))
        final[mode] = dict(**signals(pair[0]), direct=pair[0].decode(home[0].msg).tolist(),
                           receiver=pair[0].receiver.tolist(), bias=pair[0].bias.tolist())
    return dict(seed=seed, founder=signals(home[0]), runs=runs, final=final)


def simulate(workers):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return {key: list(pool.map(lineage, seeds, [key == 'sampled'] * len(seeds)))
                for key, seeds in SEEDS.items()}


def report(data):
    for key, rows in data.items():
        print(key, "read, advantage, gap (s), swap (s), symbols")
        for (mode, g), score in summarize(rows, 51).items():
            if g in (1, 8, 24):
                symbols = [r["normal"]["symbols"] for row in rows for r in row["runs"]
                           if r["mode"] == mode and r["generation"] == g]
                print(mode, g, *(round(score[k], 4) for k in ("read", "advantage", "gap", "old")),
                      np.mean(symbols))
        for name in ("read", "advantage", "gap"):
            diffs = [s["slow", 24][name] - s["equal", 24][name]
                     for s in (summarize([row], 51) for row in rows)]
            print(name, "slow greater / equal / lower", sum(x > 1e-10 for x in diffs),
                  sum(abs(x) <= 1e-10 for x in diffs), sum(x < -1e-10 for x in diffs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--save", action="store_true")
    source.add_argument("--saved", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    data = json.loads(RESULT.read_text(encoding="utf-8")) if args.saved else simulate(args.workers)
    if args.save:
        RESULT.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    report(data)
