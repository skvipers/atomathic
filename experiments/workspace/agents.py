"""R624–626. Safe routing and three independent learners in the same FIFO model."""
from collections import deque
from functools import lru_cache
from itertools import permutations, product
from random import Random
from statistics import mean
from typing import NamedTuple

from .coordination import continuations
from .routing import EVENTS, SEPARATE, run

TRAIN = range(10, 25, 2)
HOLDOUT = range(11, 24, 2)
STRESS = range(25, 31)
ROLES = tuple(permutations(range(3)))
SEEDS = range(16)
BATCHES = 2048
MODES = ("local", "team", "impact")


def safety(rule, cost=0, delays=range(10, 25), **options):
    """Count each physical case once, including seven without absence."""
    cases = [(0, r, None) for r in (None, *range(6))]
    cases.extend((d, r, p) for d in delays for r, p in EVENTS if p is not None)
    pairs = [(run(SEPARATE, "fixed", 0, r, p, delay=d)[0],
              run(SEPARATE, rule, cost, r, p, delay=d, **options)[0])
             for d, r, p in cases]
    return (len(pairs), max(y for x, y in pairs),
            sum(y < x for x, y in pairs), sum(y > x for x, y in pairs))


def bound(delay=21):
    """Best worst time without losses, even with central control and free transfers."""
    base = tuple(run(SEPARATE, "fixed", 0, r, 1, delay=delay)[0]
                 for r in (None, *range(6)))
    authors = tuple(a for a, _ in SEPARATE)
    feasible = [(end, *times) for end, times, _ in continuations(authors, 1, delay=delay)
                if all(t <= b for t, b in zip((end, *times), base))]
    return base, len(feasible), min(map(max, feasible))


class Agent:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.memory = {}

    def decide(self, state, learn):
        history = self.memory.get(state)
        if learn and self.rng.random() < 0.1:
            return self.rng.randrange(2)
        if history is None:
            return self.rng.randrange(2) if learn else 0
        stay, send = history
        if not stay or not send:
            return int(bool(stay)) if learn else 0
        return int(sum(send) * len(stay) < sum(stay) * len(send))

    def observe(self, state, action, minutes):
        if state not in self.memory:
            self.memory[state] = (deque(maxlen=16), deque(maxlen=16))
        self.memory[state][action].append(minutes)


class Outcome(NamedTuple):
    end: int
    response: int  # sum over six initial reviews
    transfers: int


def replay(actions, job, delay, returned, late):
    """Flip only this assignment, freezing the other five actions by job id."""
    def choose(j, wait):
        return actions[j] ^ (j == job)

    return run(SEPARATE, "fixed", 0, returned, late, delay=delay, choose=choose)[0]


def episode(team, roles, delay, returned, late, *, feedback=None, log=None):
    """Only the author chooses. Feedback arrives after all six jobs finish."""
    choices = {}

    def choose(job, wait):
        agent = team[roles[SEPARATE[job][0]]]
        state = job % 3, min(wait // 4, 8)
        action = agent.decide(state, feedback is not None)
        choices[job] = agent, state, action
        return action

    trace = []
    end, transfers = run(SEPARATE, "fixed", 0, returned, late, delay=delay,
                         trace=trace, choose=choose if team else None)
    if log is not None:
        log.extend(choices[j][2] for j in range(6))
    if feedback == "impact":
        actions = {j: choice[2] for j, choice in choices.items()}
    response = 0
    for e in trace:
        if e.stage != 1:
            continue
        response += e.end - e.ready
        if feedback is not None:
            agent, state, action = choices[e.job]
            if feedback == "impact":
                minutes = end - replay(actions, e.job, delay, returned, late)
            elif feedback == "team":
                minutes = end
            else:
                minutes = e.end - e.ready
            agent.observe(state, action, minutes)
    return Outcome(end, response, transfers)


def train(seed, feedback, batches=BATCHES):
    if feedback not in MODES:
        raise ValueError("unknown feedback")
    # Role and event draws must not depend on either policy's decisions.
    rng = Random(seed)
    team = [Agent(10000 + 3 * seed + i) for i in range(3)]
    for _ in range(batches):
        episode(team, rng.choice(ROLES), rng.choice(TRAIN), *rng.choice(EVENTS),
                feedback=feedback)
    return team


class Score(NamedTuple):
    minutes: float
    response: float
    transfers: float
    peak: int
    faster: int
    slower: int
    count: int


def validate(team, delays, *, audit=None):
    """Frozen policies. All 28 events at each delay, equally weighted."""
    values = []
    faster = slower = 0
    for d in delays:
        for r, p in EVENTS:
            base = episode(None, None, d, r, p)
            for roles in ROLES:
                log = [] if audit is not None else None
                result = episode(team, roles, d, r, p, log=log) if team else base
                if audit is not None:
                    audit(d, r, p, roles, tuple(log), result.end)
                values.append(result)
                faster += result.end < base.end
                slower += result.end > base.end
    return Score(mean(x.end for x in values), mean(x.response for x in values) / 6,
                 mean(x.transfers for x in values), max(x.end for x in values),
                 faster, slower, len(values))


@lru_cache(maxsize=8192)
def joint_gain(delay, returned, late, actions, end):
    """Offline diagnostic only. At most one flip per author."""
    scenario = delay, returned, late
    singles = [replay(actions, i, *scenario) for i in range(6)]
    if min(singles) < end:
        return 0
    best = end
    for i, j in product(range(3), range(3, 6)):
        changed = list(actions)
        changed[i] ^= 1
        best = min(best, replay(changed, j, *scenario))
    return end - best


def audit_group(group, grid):
    gains = []
    scores = []

    def audit(d, r, p, roles, actions, end):
        gain = joint_gain(d, r, p, actions, end)
        if gain:
            gains.append((gain, seed, d, r, p, roles, actions, end))

    for seed, team in enumerate(group):
        scores.append(validate(team, grid, audit=audit))
    return scores, gains


def report():
    print("cases / peak / faster / slower")
    for rule in ("fixed", "signal", "finish", "paired"):
        print(rule, safety(rule))
    for c in range(1, 4):
        print("paired", c, safety("paired", c))
    print("safe signal thresholds", [k for k in range(1, 33)
                                     if safety("signal", threshold=k)[-1] == 0])
    print("bound", bound())
    teams = {mode: [train(seed, mode) for seed in SEEDS] for mode in MODES}
    for grid in (HOLDOUT, STRESS):
        base = validate(None, grid)
        print(grid, "fixed", base)
        for rule in ("paired", "signal", "finish"):
            times = [run(SEPARATE, rule, 0, r, p, delay=d)[0]
                     for d in grid for r, p in EVENTS]
            print(rule, "mean / peak", mean(times), max(times))
        for mode, group in teams.items():
            scores, gains = audit_group(group, grid)
            times = [s.minutes for s in scores]
            print(mode, "mean / response / transfers / peak / faster / slower / n",
                  mean(times), mean(s.response for s in scores), mean(s.transfers for s in scores),
                  max(s.peak for s in scores), sum(s.faster for s in scores),
                  sum(s.slower for s in scores), sum(s.count for s in scores))
            print("seed range / wins", min(times), max(times), sum(t < base.minutes for t in times))
            print("joint wins / best", len(gains), max(gains, key=lambda x: x[0], default=None))


if __name__ == "__main__":
    report()
