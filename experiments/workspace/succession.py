"""R648–652. Iterated replacement of both neural agents and a paired sign control."""
import argparse
import json
from collections import defaultdict

import numpy as np

from experiments.paths import TRIALS
from .neuralese import SEEDS, Pair, fit, freeze, game, initialize

RESULT = TRIALS / "succession.json"
FOLLOWUP = TRIALS / "succession_long.json"
FOLLOWUP_SEEDS = range(200, 216)
FOLLOWUP_MODES = ("V-A-10", "V-A-joint")
GENERATIONS = 8
STEPS = 250
MODES = ("V-A", "A-V", "V-A-joint", "A-V-joint", "reset")
RATES = {"V-A-01": .01, "V-A-10": .10, "V-A-25": .25}


def modes(limit):
    return MODES + tuple(RATES) if limit == 51 else MODES


def invert(pair):
    """Negate both message axes without changing either actor's decisions."""
    sender = pair.sender.copy()
    sender[:, 8:] *= -1
    return Pair(pair.embedding.copy(), sender, -pair.receiver, pair.bias.copy())


def recruit(old, fresh, role):
    if role == "A":
        return Pair(fresh.embedding, fresh.sender, old.receiver, old.bias)
    if role == "V":
        return Pair(old.embedding, old.sender, fresh.receiver, fresh.bias)
    raise ValueError(role)


def replace(t, previous, fresh, mode, steps=STEPS):
    """All network weights of the previous generation leave. Adam starts afresh."""
    if mode not in MODES and mode not in RATES:
        raise ValueError(mode)
    if mode == "reset":
        return fit(t, None, initial=fresh, beta=7, steps=2 * steps)
    mentor = RATES.get(mode, 1. if mode.endswith("-joint") else 0.)
    pair = previous
    for role in mode.split("-")[:2]:
        pair = fit(t, None, initial=recruit(pair, fresh, role), beta=7, steps=steps,
                   sender_rate=mentor if role == "V" else 1.,
                   receiver_rate=mentor if role == "A" else 1.)
    return pair


def measure(t, root, pair):
    n = len(t)
    i = np.arange(n)
    own = t[i, pair.a, pair.b]
    old = t[i, root.a, root.b]
    # No retraining during the swap tests. Compare to the sender's own partner.
    read = pair.decode(root.msg)
    write = root.decode(pair.msg)
    return dict(gap=int(own.sum() - t.min(axis=(1, 2)).sum()),
                symbols=len(set(pair.b)), actions=int((pair.b == root.b).sum()),
                read=int((read == root.b).sum()), write=int((write == pair.b).sum()),
                opposite=int((pair.decode(-root.msg) == root.b).sum()),
                old_cost=int((t[i, root.a, read] - old).sum()),
                new_cost=int((t[i, pair.a, write] - own).sum()),
                distance=float(np.linalg.norm(root.msg - pair.msg, axis=1).mean()),
                last=int(pair.b[-1]), last_read=int(read[-1]),
                seven=int((pair.b == 7).sum()))


def stream(size, seed, generation):
    return initialize(size, 100000 + seed * 100 + generation)


def lineage(t, seed, *, generations=GENERATIONS, steps=STEPS, protocols=None):
    founder = fit(t, seed, beta=7)
    roots = [founder, invert(founder)]
    home = [freeze(p) for p in roots]
    runs = []
    for mode in (modes(len(t) + 9) if protocols is None else protocols):
        current = roots
        for g in range(1, generations + 1):
            fresh = stream(len(t), seed, g)
            first = replace(t, current[0], fresh, mode, steps)
            second = first if mode == "reset" else replace(t, current[1], fresh, mode, steps)
            current = [first, second]
            pair = [freeze(x) for x in current]
            scores = [measure(t, r, p) for r, p in zip(home, pair)]
            # The flipped and original founders differ only in their code.
            # Probe both descendants with the very same ancestral vectors.
            difference = int((pair[0].decode(home[0].msg) != pair[1].decode(home[0].msg)).sum())
            runs.append(dict(mode=mode, generation=g, normal=scores[0], mirror=scores[1],
                             different=difference))
    return dict(seed=seed, founder=measure(t, home[0], home[0]), runs=runs)


def summarize(records, limit):
    grouped = defaultdict(list)
    for record in records:
        for run in record["runs"]:
            grouped[run["mode"], run["generation"]].append(run)
    out = {}
    n = limit - 9
    for key, group in grouped.items():
        normal = [r["normal"] for r in group]
        both = [r[s] for r in group for s in ("normal", "mirror")]
        def rate(rows, field):
            return sum(r[field] for r in rows) / (len(rows)*n)
        out[key] = dict(read=rate(normal, "read"), write=rate(normal, "write"),
                        actions=rate(normal, "actions"),
                        exact=sum(r["gap"] == 0 for r in normal),
                        gap=rate(normal, "gap") * 60/7,
                        old=rate(normal, "old_cost") * 60/7,
                        new=rate(normal, "new_cost") * 60/7,
                        matched=rate(both, "read"), wrong=rate(both, "opposite"),
                        advantage=rate(both, "read") - rate(both, "opposite"),
                        different=rate(group, "different"),
                        distance=sum(r["distance"] for r in normal) / len(normal),
                        seven=sum(r["last"] == 7 for r in normal),
                        seven_read=sum(r["last_read"] == 7 for r in normal))
    return out


def report(rows, limit):
    print("D", limit, "read / write / same action / exact / seconds over optimum / "
          "swap costs / match / inverted / contrast / different / distance / last 7 / read 7")
    for (mode, generation), metrics in summarize(rows, limit).items():
        if generation in (1, 4, GENERATIONS, 16, 24):
            print(mode, generation, *(round(x, 4) for x in metrics.values()))


def snapshot(records):
    """Counts for the browser comparison at D=51."""
    data = {}
    scale = len(records) * 42
    for (mode, generation), scores in sorted(summarize(records, 51).items()):
        data.setdefault(mode, []).append([
            round(scale * scores["read"]), round(scale * scores["write"]),
            round(scale * 2 * scores["matched"]), round(scale * 2 * scores["wrong"]),
            scores["exact"]])
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--save", action="store_true")
    source.add_argument("--saved", action="store_true")
    parser.add_argument("--long", action="store_true", help="R652 independent 24-generation series")
    args = parser.parse_args()
    result = FOLLOWUP if args.long else RESULT
    data = json.loads(result.read_text(encoding="utf-8")) if args.saved else {}
    for limit in ((51,) if args.long else (51, 38)):
        if not args.saved:
            t = game(limit)
            if args.long:
                data[str(limit)] = [lineage(t, seed, generations=24, protocols=FOLLOWUP_MODES)
                                    for seed in FOLLOWUP_SEEDS]
            else:
                data[str(limit)] = [lineage(t, seed) for seed in SEEDS]
        report(data[str(limit)], limit)
    if args.save:
        result.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
