"""R659–663. Query a frozen listener and choose a message by observed costs."""
import json
from itertools import product

import numpy as np

from .feedback import RESULT, MODES, environment
from .questions import EVEN, ODD, lookup, predict, select
from .repertoire import witness
from .transfer import HOLDOUT

BUDGETS = (0, 4, 8, 16)
TRIALS = 256
SAMPLES = (1, 4, 16, 64, 256)


def listener(dst, shift=None):
    weights = np.array(dst["receiver"])
    bias = np.array(dst["bias"])
    if shift is not None:
        b, amount = shift
        bias[b] += amount
    return lambda x: (np.asarray(x) @ weights + bias).argmax(axis=-1)


def explore(ask, budget=16):
    """Four near corners, four edge centres, then split contrasting segments."""
    corners = .999 * np.array([[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]])
    points = list(corners)
    labels = list(ask(corners))
    edges = [(i, (i+1) % 4) for i in range(4)]
    if not 4 <= budget <= 16:
        raise ValueError(budget)
    for _ in range(budget-4):
        def priority(edge):
            i, j = edge
            return (np.max(abs(points[i]-points[j])), labels[i] != labels[j])
        # First visit all four edges. Afterwards favour changes of class.
        if len(points) < 8:
            i, j = edges.pop(0)
        else:
            i, j = max(edges, key=lambda e: priority(e)[::-1])
            edges.remove((i, j))
        k = len(points)
        points.append((points[i] + points[j]) / 2)
        labels.append(ask(points[-1]))
        edges.extend(((i, k), (k, j)))
    return np.array(points), np.array(labels)


def coverage(dst, expected, seed):
    ask = listener(dst)
    core = np.array(dst["b"])[EVEN]
    _, extra = explore(ask)
    rng = np.random.default_rng(seed)
    random = ask(rng.uniform(-1, 1, (TRIALS, 16, 2)))
    known = np.isin(expected, core)
    rows = []
    for k in BUDGETS:
        found = (expected[:, None] == extra[:k]).any(axis=-1)
        hits = (expected[None, :, None] == random[:, None, :k]).any(axis=-1)
        rows.append([sum(known | found), (known | hits).sum(axis=1).mean()])
    return np.array(rows)


def labels(source):
    x = np.array(source["msg"])
    i = EVEN[select(x[EVEN], 5)]
    return predict(x[i], np.array(source["b"])[i], x)


def policy(guess, library, measured, keep=True):
    """measured has shape (repetitions, even contexts, available actions)."""
    fallback = lookup(guess[ODD], library)
    choice = np.tile(fallback, (len(measured), 1))
    for mask in np.unique(guess[ODD]):
        train = guess[EVEN] == mask
        if not train.any() or (keep and mask in library):
            continue
        scores = measured[:, train].sum(axis=1)
        # Preserve the workload rule on a tie, then prefer the earlier message.
        test = guess[ODD] == mask
        base = fallback[test][0]
        pick = np.where(scores[:, base] == scores.min(axis=1), base, scores.argmin(axis=1))
        choice[:, test] = pick[:, None]
    return library[choice]


def score(times, expected, selected):
    i = np.arange(len(ODD))
    delta = times[i, selected] - times[i, expected]
    return np.stack(((expected == selected).sum(axis=-1), delta.sum(axis=-1),
                     (delta > 0).sum(axis=-1)), axis=-1)


def costs(row, mode, env, budget=16):
    src, dst = row["founder"], row["final"][mode]
    guess = labels(src)
    expected = np.array(src["b"])[ODD]
    extra = explore(listener(dst), budget)[1] if budget else []
    core = np.array(dst["b"])[EVEN]
    library = np.array(list(dict.fromkeys([*core, *extra[:budget]])))
    # Only the simulator knows the actual assignment of A and the event index.
    episodes = env[np.arange(42), np.array(src["a"])]
    test = episodes[ODD].sum(axis=-1)
    def evaluate(selected):
        return score(test, expected, selected)
    result = {"direct": evaluate(np.array(dst["direct"])[ODD]),
              "core": evaluate(core[lookup(guess[ODD], core)]),
              "volume": evaluate(library[lookup(guess[ODD], library)]),
              "oracle": evaluate(library[test[:, library].argmin(axis=1)])}
    # Independent repeats of calibration. Same exogenous event for each alternative.
    rng = np.random.default_rng([row["seed"], 660])
    observed = np.zeros((TRIALS, len(EVEN), len(library)), dtype=int)
    train = episodes[EVEN][:, library]
    for n in range(1, SAMPLES[-1] + 1):
        events = rng.integers(7, size=(TRIALS, len(EVEN)))
        observed += train[np.arange(len(EVEN)), :, events]
        if n in SAMPLES:
            for keep, key in ((True, "missing"), (False, "all")):
                result[key+str(n)] = evaluate(policy(guess, library, observed, keep)).mean(axis=0)
    result["pooled"] = evaluate(policy(guess, library, train.sum(axis=-1)[None], False)[0])
    return len(library), result


def adapt(dst, action, probes):
    """Tune one bias, using only replies on 21 calibration points and probes."""
    x = np.array(dst["msg"])[EVEN]
    before = np.array(dst["b"])[EVEN]
    low, high = 0., 64.
    for _ in range(24):
        mid = (low + high) / 2
        ask = listener(dst, (action, mid))
        if np.array_equal(ask(x), before):
            low = mid
        else:
            high = mid
    ask = listener(dst, (action, low))
    if action not in ask(probes):
        return None
    return low, np.count_nonzero(ask(np.array(dst["msg"])[ODD]) != np.array(dst["b"])[ODD])


def changes(row, mode):
    dst = row["final"][mode]
    points, found = explore(listener(dst))
    missing = set(labels(row["founder"])) - set(np.array(dst["b"])[EVEN]) - set(found)
    totals = np.zeros(6, dtype=int)
    for action in sorted(missing):
        # Offline audit only. Neither exploration nor adaptation uses the witness.
        impossible = witness(dst["receiver"], dst["bias"], action) is None
        change = adapt(dst, action, points)
        totals += [1, impossible, change is not None, impossible and change is not None,
                   change is not None and change[1] > 0, change[1] if change else 0]
    return totals


def groups():
    data = json.loads(RESULT.read_text(encoding="utf-8"))
    for name, rows in data.items():
        for mode in MODES:
            yield name, mode, rows
    yield "holdout", "slow", json.loads(HOLDOUT.read_text(encoding="utf-8"))


def report(rows, mode):
    env = environment()
    reach = sum(coverage(row["final"][mode], np.array(row["founder"]["b"])[ODD],
                         row["seed"]) for row in rows)
    stats = [costs(row, mode, env) for row in rows]
    metrics = {}
    for key in stats[0][1]:
        same, delta, worse = sum(s[key] for _, s in stats)
        metrics[key] = [same, delta*60/(7*len(rows)*len(ODD)), worse]
    return dict(reach=reach.tolist(), metrics=metrics, actions=sum(n for n, _ in stats),
                adaptation=sum(changes(row, mode) for row in rows).tolist())


if __name__ == "__main__":
    for group, mode, rows in groups():
        s = report(rows, mode)
        print(group, mode, s["actions"], s["adaptation"], s["reach"])
        for key, values in s["metrics"].items():
            print(key, *np.round(values, 3))
