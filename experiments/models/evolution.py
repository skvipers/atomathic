"""Pair automata with three states. Deterministic search, no third-party packages."""
import argparse
import json
import random
import re
import time
import zlib
from statistics import mean
from uuid import uuid4

from experiments.paths import ROOT

RUNS = ROOT / ".lab"
GOALS = ("balance", "memory", "surprise", "structure")
DEFAULT = "48480804-48480804"


def validate(code, seed):
    if not isinstance(code, str) or not re.fullmatch(r"[0-8]{8}-[0-8]{8}", code):
        raise ValueError("Правило состоит из двух групп по 8 цифр от 0 до 8.")
    if not isinstance(seed, str) or not re.fullmatch("[012]{1,48}", seed) or not seed.strip("0"):
        raise ValueError("Нужно от 1 до 48 клеток 0, 1, 2 и хотя бы одна частица.")


def tables(code):
    outputs = [int(x) for x in "0" + code]
    return tuple(bytes(fn(n) for n in outputs) + bytes(247)
                 for fn in (lambda n: n // 3, lambda n: n % 3))


def apply(row, table):
    # Each byte is one ternary digit. 3x+y <= 8 so there are no carries.
    x = int.from_bytes(row[::2], "little")
    y = int.from_bytes(row[1::2], "little")
    pairs = (3*x + y).to_bytes(len(row)//2, "little")
    out = bytearray(len(row))
    out[::2] = pairs.translate(table[0])
    out[1::2] = pairs.translate(table[1])
    return bytes(out)


def simulate(code, seed, ticks):
    validate(code, seed)
    if type(ticks) is not int or not 1 <= ticks <= 4096:
        raise ValueError("Допустимо от 1 до 4096 тактов.")
    first, second = map(tables, code.split("-"))
    pad = bytes(2*ticks + 2)
    row = pad + bytes(map(int, seed)) + bytes(len(seed) % 2) + pad
    yield row
    for _ in range(ticks):
        row = apply(row, first)
        row = b"\0" + apply(row[1:-1], second) + b"\0"
        yield row


def diagram(code, seed, ticks):
    if type(ticks) is not int or not 1 <= ticks <= 256:
        raise ValueError("Для диаграммы допустимо от 1 до 256 тактов.")
    rows = list(simulate(code, seed, ticks))
    left = min(len(r) - len(r.lstrip(b"\0")) for r in rows)
    right = max(len(r.rstrip(b"\0")) for r in rows)
    return ["".join(map(str, r[left:right])) for r in rows]


def probe(code, seed, ticks=4096):
    """Fit integer affine laws at geometric time intervals, then test later frames."""
    data = {}
    for t, row in enumerate(simulate(code, seed, ticks)):
        if t:
            data[t] = len(row) - row.count(0)
    findings = []
    for base in (2, 3):
        steps = []
        t = 1
        while t <= ticks:
            steps.append(t)
            t *= base
        for skip in range(3):
            points = steps[skip:]
            if len(points) < 5:
                break
            x, y = points[:2]
            slope, rem = divmod(data[y] - data[x], y - x)
            intercept = data[x] - slope*x
            if rem or slope <= 0 or any(data[t] != slope*t + intercept for t in points[2:]):
                continue
            findings.append(dict(base=base, slope=slope, intercept=intercept, ticks=points))
            break
    return findings


def assess(code, seed, goal):
    frames = list(simulate(code, seed, 48))
    counts = [len(r) - r.count(0) for r in frames]
    tail = frames[-16:]
    # Compare against a nearby input at the same coordinates.
    i = next(i for i, x in enumerate(seed) if x != "0")
    other = seed[:i] + ("1" if seed[i] == "2" else "2") + seed[i+1:]
    alt = list(simulate(code, other, 48))[-16:]
    survival = sum(bool(n) for n in counts[-16:])/16
    memory = mean(bool(a.strip(b"\0")) and bool(b.strip(b"\0")) and a != b
                  for a, b in zip(tail, alt))
    motifs = {r[i:i+4] for r in tail for i in range(len(r)-3)}
    complexity = min(1, (len(motifs)-1)/50)
    # Disconnected islands, scaled to suppress single travelling dots.
    islands = [len(re.findall(b"[\x01\x02]+", r)) for r in tail]
    structure = min(1, mean(islands)/10)
    # Choose the best repeating increment on training ticks, score the holdout.
    delta = [b-a for a, b in zip(counts, counts[1:])]
    lag = min(range(1, 9), key=lambda k: sum(abs(delta[t]-delta[t-k]) for t in range(8, 32)))
    error = mean(abs(delta[t]-delta[t-lag]) for t in range(32, 48))
    payload = b"".join(r.strip(b"\0") for r in frames)
    regularity = max(0, 1 - len(zlib.compress(payload, 1))/max(1, len(payload)))
    surprise = error/(error+4) * regularity
    metrics = dict(complexity=complexity, survival=survival, memory=memory,
                   structure=structure, surprise=surprise)
    score = mean(metrics.values())
    if goal != "balance":
        score = 0.4*score + 0.6*metrics[goal]
    return dict(code=code, score=round(100*score, 3),
                metrics={k: round(v*100, 1) for k, v in metrics.items()})


def breed(rng, a, b, mutation):
    child = []
    for x, y in zip(a, b):
        if x == "-":
            child.append("-")
            continue
        v = rng.choice((x, y))
        if rng.random() < mutation:
            v = str((int(v) + rng.randrange(1, 9)) % 9)
        child.append(v)
    return "".join(child)


def config(code=DEFAULT, seed="1", goal="balance", population=40, generations=20,
           mutation=12, rng_seed=42):
    validate(code, seed)
    for value, low, high in ((population, 8, 128), (generations, 1, 200),
                             (mutation, 1, 100), (rng_seed, 0, 2**31-1)):
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Допустимый диапазон {low}–{high}.")
    if goal not in GOALS:
        raise ValueError("Неизвестная цель отбора.")
    return dict(code=code, seed=seed, goal=goal, population=population,
                generations=generations, mutation=mutation, rng_seed=rng_seed)


def evolve(code, seed, goal, population, generations, mutation, rng_seed):
    rng = random.Random(rng_seed)
    pool = {code: None}
    while len(pool) < population:
        rate = 1 if len(pool) % 3 == 0 else mutation/100
        pool[breed(rng, code, code, rate)] = None
    cache = {}
    for generation in range(1, generations+1):
        for candidate in pool:
            if candidate not in cache:
                cache[candidate] = assess(candidate, seed, goal)
        ranked = sorted((cache[k] for k in pool), key=lambda w: -w["score"])
        yield dict(generation=generation, leaders=ranked[:6], evaluated=len(cache))
        parents = [w["code"] for w in ranked[:max(3, population//4)]]
        pool = dict.fromkeys(parents[:max(2, population//10)])
        while len(pool) < population:
            a, b = rng.sample(parents, 2)
            pool[breed(rng, a, b, mutation/100)] = None


def write_run(run):
    RUNS.mkdir(exist_ok=True)
    file = RUNS / (run["id"] + ".json")
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
    for attempt in range(10):
        try:
            tmp.replace(file)
            break
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.02)


def new_run(settings, source):
    run = dict(id=uuid4().hex, created=time.time(), source=source,
               settings=settings, history=[], status="running", generation=0, leaders=[])
    write_run(run)
    return run


def execute(run, stop=lambda: False):
    try:
        for report in evolve(**run["settings"]):
            run.update(report)
            run["history"].append(report["leaders"][0]["score"])
            if stop():
                run["status"] = "stopped"
                break
            write_run(run)
        else:
            run["status"] = "done"
    except Exception:
        run["status"] = "error"
        raise
    finally:
        write_run(run)
    return run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Atomathic Evolution")
    parser.add_argument("--probe", action="store_true", help="проверить рост до 4096 тактов")
    for key, default in config().items():
        parser.add_argument("--" + key.replace("_", "-"), default=default, type=type(default))
    args = vars(parser.parse_args())
    if args.pop("probe"):
        print(probe(args["code"], args["seed"]))
    else:
        result = execute(new_run(config(**args), "CLI"))
        print(result["id"], result["evaluated"], result["leaders"][0])
