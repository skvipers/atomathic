"""R619. Minimax completion times for six labelled jobs and three people."""
from heapq import heappop, heappush
from itertools import product
from fractions import Fraction
from typing import NamedTuple

from .team import LINKS, loads, optimize, profile


class Step(NamedTuple):
    job: int
    person: int
    stage: int
    ready: int
    start: int
    end: int
    setup: int


def schedule(plan, draft, review, switch, *, returned=None, late=None, delay=16,
             gap=0, fix=12, reset=False, trace=None):
    """FIFO by (ready minute, job number). Return makespan and total queue time."""
    if len(plan) != 6 or any(pair not in LINKS for pair in plan):
        raise ValueError("each of the six jobs needs a different author and reviewer")
    if returned not in (None, *range(6)) or late not in (None, 0, 1, 2):
        raise ValueError("unknown job or person")
    if min(draft, review, fix) <= 0 or min(switch, delay, gap) < 0:
        raise ValueError("invalid times")
    free = [0, 0, 0]
    if late is not None:
        free[late] = delay
    role = [None] * 3
    initial = [None] * 3
    costs = (draft, review, fix, review)
    pending = [(job * gap, job, 0) for job in range(6)]
    wait = finish = 0
    while pending:
        ready, job, stage = heappop(pending)
        task = stage % 2
        person = plan[job][task]
        start = max(ready, free[person])
        setup = switch if role[person] not in (None, task) else 0
        end = start + setup + costs[stage]
        if role[person] is None:
            initial[person] = task
        role[person] = task
        free[person] = end
        wait += start - ready
        finish = max(finish, end)
        if trace is not None:
            trace.append(Step(job, person, stage, ready, start, end, setup))
        if stage < (3 if job == returned else 1):
            heappush(pending, (end, job, stage + 1))
    if reset:
        # A participant can reset while others are still working.
        for i in range(3):
            if initial[i] != role[i]:
                finish = max(finish, free[i] + switch)
    return finish, wait


def plans():
    # Exactly one representative per orbit under all six staff permutations.
    for tail in product(LINKS, repeat=5):
        yield (LINKS[0],) + tail


def cases(plan, draft, review, switch, **options):
    durations = {(r, p): schedule(plan, draft, review, switch, returned=r, late=p,
                                  **options)[0]
                 for r in (None, *range(6)) for p in (None, 0, 1, 2)}
    return (durations[None, None],
            max(durations[r, None] for r in (None, *range(6))),
            max(durations[None, p] for p in (None, 0, 1, 2)),
            max(durations.values()))


def search(draft=8, review=6, switch=4, **options):
    """Relabel participants so job 0 goes from person 0 to person 1."""
    peak = optimize(draft, review, switch, 0)[0]
    rows = []
    for plan in plans():
        load = max(loads(plan, draft, review, switch, 0))
        rows.append((plan, load, cases(plan, draft, review, switch, **options)))
    return peak, rows


def summary(peak, rows):
    for i, name in enumerate(("base", "return", "delay", "joint")):
        best = min(t[i] for _, _, t in rows)
        restricted = [t[i] for _, cost, t in rows if cost == peak]
        winners = [(p, cost, times) for p, cost, times in rows if times[i] == best]
        yield name, best, (min(restricted), max(restricted)), winners


def risk_frontier(draft=8, review=6, switch=8, **options):
    """Nondominated pairs (clean finish, mean finish given exactly one return)."""
    groups = {}
    for plan in plans():
        base = schedule(plan, draft, review, switch, **options)[0]
        total = sum(schedule(plan, draft, review, switch, returned=j, **options)[0]
                    for j in range(6))
        groups.setdefault((base, Fraction(total, 6)), []).append(plan)
    frontier = {}
    lowest = None
    for key in sorted(groups):
        if lowest is None or key[1] < lowest:
            frontier[key] = groups[key]
            lowest = key[1]
    return frontier


if __name__ == "__main__":
    for d, v, s in ((8, 6, 1), (8, 6, 4), (8, 6, 8), (4, 6, 8)):
        peak, rows = search(d, v, s)
        print("draft/review/switch", d, v, s, "peak", peak)
        for label, best, old, winners in summary(peak, rows):
            plan, cost, times = min(winners, key=lambda row: (row[2][0], row[1], row[0]))
            print(label, best, "R618", old, "count", 6 * len(winners),
                  "sample", plan, profile(plan), cost, times, flush=True)
    for gap in (0, 2, 4):
        for reset in (False, True):
            values = [schedule(p, 8, 6, 8, gap=gap, reset=reset) for p in plans()]
            best = min(t for t, _ in values)
            waits = [w for t, w in values if t == best]
            print("gap", gap, "reset", reset, "best", best,
                  "count", 6 * len(waits), "wait", min(waits), max(waits))
    for key, group in risk_frontier().items():
        print("clean / one return", *key, "plans", 6 * len(group), group[0])
