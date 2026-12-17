"""R615. Two FIFO servers, one observable task flag and two hidden causes."""
from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from random import Random
from typing import NamedTuple


class Task(NamedTuple):
    flagged: bool
    would_return: bool


# Five flagged requests with three returns, fifteen others with one.
BLOCK = tuple(Task(i % 4 == 0, i in (0, 7, 8, 16)) for i in range(20))
POLICIES = {"none": (), "flagged": (True,), "ordinary": (False,), "all": (False, True)}


@dataclass(frozen=True)
class Scenario:
    draft: int = 8
    clarify: int = 2  # minutes per person
    gap: int = 11
    preventable: bool = True

    def __post_init__(self):
        if min(self.draft, self.clarify, self.gap) <= 0:
            raise ValueError("times must be positive")


def steps(task, policy, model):
    ask = task.flagged in POLICIES[policy]
    if ask:
        yield "reviewer", "specify", model.clarify
    yield "author", "draft", model.draft + (model.clarify if ask else 0)
    yield "reviewer", "review", 10
    if task.would_return and not (ask and model.preventable):
        yield "author", "fix", 12
        yield "reviewer", "recheck", 6


def workload(policy, model):
    minutes = {"author": 0, "reviewer": 0}
    for task in BLOCK:
        for role, _, duration in steps(task, policy, model):
            minutes[role] += duration
    return minutes["author"], minutes["reviewer"]


class Event(NamedTuple):
    job: int
    role: str
    stage: str
    ready: int
    start: int
    end: int


def simulate(policy, model, blocks=50, seed=None):
    """Append each ready stage at its arrival, including work sent back for repair."""
    if blocks < 1:
        raise ValueError("need at least one block")
    free = {"author": 0, "reviewer": 0}
    pending = []
    order = count()
    tasks = list(BLOCK * blocks)
    if seed is not None:
        Random(seed).shuffle(tasks)
    for job, task in enumerate(tasks):
        stages = deque(steps(task, policy, model))
        heappush(pending, (job * model.gap, next(order), job, stages))
    log = []
    while pending:
        ready, _, job, stages = heappop(pending)
        role, stage, duration = stages.popleft()
        start = max(ready, free[role])
        end = free[role] = start + duration
        log.append(Event(job, role, stage, ready, start, end))
        if stages:
            heappush(pending, (end, next(order), job, stages))
    return log


def report(policy, model, blocks=50, seed=None):
    events = simulate(policy, model, blocks, seed)
    finished = {}
    for e in events:
        finished[e.job] = e.end
    n = len(BLOCK) * blocks
    horizon = n * model.gap
    delays = sorted(t - job * model.gap for job, t in finished.items())
    waiting = [sum(e.start - e.ready for e in events if e.role == role) / n
               for role in ("author", "reviewer")]
    return {"minutes": workload(policy, model),
            "returns": sum(e.stage == "fix" for e in events),
            "unfinished": sum(t > horizon for t in finished.values()),
            "mean_wait": tuple(round(x, 2) for x in waiting),
            "p95": delays[(95 * n - 1) // 100]}


if __name__ == "__main__":
    for case in (Scenario(), Scenario(preventable=False), Scenario(draft=4), Scenario(clarify=4)):
        print(case)
        for rule in POLICIES:
            print(rule, report(rule, case))
    for preventable in (True, False):
        case = Scenario(preventable=preventable)
        for rule in POLICIES:
            tails = sorted(report(rule, case, seed=i)["p95"] for i in range(50))
            print(preventable, rule, "p95 min/max", tails[0], tails[-1])
