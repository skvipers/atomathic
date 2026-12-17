"""R621. Local review routing with FIFO queues, measured in whole minutes."""
from heapq import heappop, heappush
from itertools import product
from typing import NamedTuple

from .schedule import LINKS, plans

SHARED = ((0, 1), (0, 1), (1, 2), (1, 2), (2, 0), (2, 0))
MIXED = ((0, 1), (0, 1), (2, 1), (2, 0), (2, 1), (2, 1))
SEPARATE = ((0, 1),) * 3 + ((2, 1),) * 3
EVENTS = tuple(product((None, *range(6)), (None, 0, 1, 2)))


class Visit(NamedTuple):
    job: int
    stage: int
    owner: int
    person: int
    ready: int
    start: int
    end: int
    setup: int
    context: int


def run(plan, rule, cost, returned=None, late=None, *, trace=None, threshold=18,
        delay=16, choose=None):
    """Use only the two candidates' current queues. Never inspect a future return."""
    if len(plan) != 6 or any(pair not in LINKS for pair in plan):
        raise ValueError("invalid assignments")
    if min(cost, delay, threshold) < 0 or rule not in ("fixed", "wait", "finish", "signal", "swap_recheck", "paired"):
        raise ValueError("invalid policy")
    if rule == "paired":
        if plan != SEPARATE or choose is not None:
            raise ValueError("paired exchange requires the separate plan")
        # One bit announced by the designated reviewer at startup.
        exchange = late == 1 and delay >= 22 + cost
        rule = "fixed"
        choose = lambda job, wait: exchange and job in (0, 3)
    if returned not in (None, *range(6)) or late not in (None, 0, 1, 2):
        raise ValueError("invalid scenario")
    if choose is not None and rule != "fixed":
        raise ValueError("use only one routing policy")
    free = [0, 0, 0]
    if late is not None:
        free[late] = delay
    roles = [None] * 3
    pending = [(0, j, 0) for j in range(6)]
    transfers = 0
    reviewers = [pair[1] for pair in plan]
    while pending:
        ready, job, stage = heappop(pending)
        role = stage % 2
        author = plan[job][0]
        owner = reviewers[job] if role else author
        person = owner
        context = 0
        if stage == 1 and choose is not None and choose(job, max(0, free[owner] - ready)):
            person = reviewers[job] = 3 - author - owner
            context = cost
            transfers += 1
        if stage == 3 and rule == "swap_recheck":
            # Only for the free, centrally coordinated benchmark in R622.
            person = 3 - author - owner
            context = cost
            transfers += 1
        if role and rule == "signal" and max(0, free[owner] - ready) >= threshold:
            person = reviewers[job] = 3 - author - owner
            context = cost
            transfers += 1
        if role and rule in ("wait", "finish"):
            alt = 3 - author - owner
            saving = max(ready, free[owner]) - max(ready, free[alt])
            if rule == "finish":
                saving += 8 * ((roles[owner] == 0) - (roles[alt] == 0))
            if saving > cost:
                person = reviewers[job] = alt
                context = cost
                transfers += 1
        start = max(ready, free[person])
        setup = 8 if roles[person] not in (None, role) else 0
        end = start + setup + context + (8, 6, 12, 6)[stage]
        free[person], roles[person] = end, role
        if trace is not None:
            trace.append(Visit(job, stage, owner, person, ready, start, end, setup, context))
        if stage == 0 or stage == 2 or (stage == 1 and job == returned):
            heappush(pending, (end, job, stage + 1))
    # A missing reviewer who received no jobs cannot delay acceptance.
    return max(t for t, role in zip(free, roles) if role is not None), transfers


class Score(NamedTuple):
    clean: int
    returned_sum: int
    worst_return: int
    worst_delay: int
    worst: int
    transfers: int


def evaluate(plan, rule, cost, **options):
    times, counts = zip(*(run(plan, rule, cost, r, p, **options) for r, p in EVENTS))
    return Score(times[0], sum(times[4::4]), max(times[::4]), max(times[:4]),
                 max(times), sum(counts))


def sweep(rule, cost):
    return [(evaluate(plan, rule, cost), plan) for plan in plans()]


def compare(rule, cost, **options):
    changes = [run(SEPARATE, rule, cost, r, p, **options)[0]
               - run(SEPARATE, "fixed", 0, r, p, **options)[0] for r, p in EVENTS]
    return sum(d < 0 for d in changes), sum(d > 0 for d in changes)


if __name__ == "__main__":
    for rule in ("fixed", "wait", "finish", "signal"):
        print(rule, evaluate(SEPARATE, rule, 0), compare(rule, 0))
    for cost in range(17):
        print("cost", cost, [evaluate(SEPARATE, r, cost).worst
                             for r in ("fixed", "wait", "finish", "signal")])
    for delay in range(10, 25):
        print("delay", delay, [evaluate(SEPARATE, r, 0, delay=delay).worst
                               for r in ("fixed", "finish", "signal")])
    for threshold in range(1, 33):
        print("threshold", threshold, evaluate(SEPARATE, "signal", 0, threshold=threshold))
    for rule in ("fixed", "wait", "finish"):
        print("optimized initial plan", rule, min((s.worst, p) for s, p in sweep(rule, 0)))
