"""R83. Build the fast six-pulse period counter in a temporary directory."""
from collections import Counter
import itertools
import json
from math import gcd, lcm
from pathlib import Path
import subprocess
import tempfile

from experiments.paths import NATIVE, TRIALS
from experiments.observers import relay
from experiments.observers import packet_clock as packet

DATA = TRIALS / 'orbit_trials.json'


def table(ports):
    edges = [(u, v) for v, row in enumerate(ports) for u in row]
    idx = {e: i for i, e in enumerate(edges)}
    lines = []
    for u, v in edges:
        ids = [idx[v, packet.turn(ports, u, v, hit)] for hit in (False, True)]
        lines.append(f"{v} {ids[0]} {ids[1]}")
    return edges, idx, lines


def scan(exe, ports, groups):
    edges, idx, lines = table(ports)
    lines.insert(0, f"{len(edges)} {len(groups)}")
    lines.append(str(idx[relay.A[0]]))
    lines.extend(" ".join(str(idx[e]) for e in group) for group in groups)
    result = subprocess.run([exe], input="\n".join(lines)+"\n", text=True,
                            capture_output=True, check=True)
    return dict(zip(groups, map(int, result.stdout.split()), strict=True))


def compile_counter(folder, name="orbit_scan"):
    exe = Path(folder) / (name+".exe")
    subprocess.run(["gcc", "-O3", "-std=c11", str(NATIVE / (name+".c")),
                    "-o", str(exe)], check=True)
    return exe


def check(exe, size):
    ports = relay.network(size)
    edges, idx, lines = table(ports)
    lines.insert(0, str(len(edges)))
    lines.append(" ".join(str(idx[e]) for e in relay.A + relay.B[size]))
    result = subprocess.run([exe], input="\n".join(lines)+"\n", text=True,
                            capture_output=True, check=True)
    duration, *rows = result.stdout.splitlines()
    ticks = []
    for row in rows:
        slot, edge, count, first, second = map(int, row.split())
        u, v = edges[edge]
        ticks.append(dict(slot=slot, corner=v, target=packet.turn(ports, u, v, True),
                          count=count, first=first, second=second or None))
    return dict(labelled=int(duration), ticks=ticks)


def census(periods, active):
    """Uniform over ordered silent inputs, then over their six slot permutations."""
    silent = {q: n for q, n in periods.items() if q not in active}
    hist = Counter(silent.values())
    exchanged = {q for q, n in silent.items() if 3 % gcd(n, 6) == 0}
    robust = Counter()
    for q in exchanged:
        perms = list(itertools.permutations(q))
        robust[sum(r in exchanged for r in perms)] += 1
    return dict(total=len(periods), silent=len(silent), exchanged=len(exchanged),
                permutations=dict(sorted(robust.items())), periods=dict(sorted(hist.items())),
                example=periods[relay.B[9]])


def study():
    ports = relay.network(9)
    active = set(packet.cycle(ports, relay.A))
    assert set(packet.packets(ports)) <= active
    edges = [(u, v) for v, row in enumerate(ports) for u in row]
    with tempfile.TemporaryDirectory() as folder:
        exe = compile_counter(folder)
        periods = scan(exe, ports, list(itertools.product(edges, repeat=3)))
        n = scan(exe, relay.network(27), [relay.B[27]])[relay.B[27]]
        large = check(compile_counter(folder, "orbit_check"), 27)
        if large["labelled"] != lcm(6, n):
            raise RuntimeError("The two period counters disagree")
    return dict(small=census(periods, active), large=dict(period=n, **large))


if __name__ == "__main__":
    DATA.write_text(json.dumps(study(), indent=2)+"\n", encoding="utf-8")
