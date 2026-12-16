"""Render three reproducible space-time diagrams for the project README."""
from itertools import groupby

from experiments.models.evolution import simulate
from experiments.models.geometry import FACE, RIGHT, SHEAR
from experiments.paths import ROOT


def paths(rows, value):
    for y, row in enumerate(rows):
        x = 0
        for state, run in groupby(row):
            length = len(list(run))
            if state == value:
                yield f"M{x} {y}h{length}v1h-{length}z"
            x += length


def render():
    worlds = [(FACE, "121", 80), (SHEAR, "1", 127), (RIGHT, "1", 96)]
    yield """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 288" role="img">
<title>Three local rules. Each row is the next time step.</title>
<style>
text{font:16px monospace;fill:#d7deff;text-anchor:middle}
@media (prefers-reduced-motion:no-preference){
 .history{animation:grow 8s linear infinite}
 @keyframes grow{0%,100%{clip-path:inset(0 0 0 0)}10%{clip-path:inset(0 0 0 0)}11%{clip-path:inset(0 0 97% 0)}78%{clip-path:inset(0 0 0 0)}}
}
</style>
<rect width="1080" height="288" rx="18" fill="#101426"/>
<path d="M360 28V260M720 28V260" stroke="#313852"/>"""
    for i, (rule, seed, ticks) in enumerate(worlds):
        rows = list(simulate(rule, seed, ticks))
        left = min(len(r) - len(r.lstrip(b"\0")) for r in rows if any(r))
        right = max(len(r.rstrip(b"\0")) for r in rows)
        rows = [r[left:right] for r in rows]
        x = i * 360
        yield (f'<svg x="{x + 24}" y="24" width="312" height="202" '
               f'viewBox="0 0 {right-left} {len(rows)}" preserveAspectRatio="none">')
        yield '<g class="history">'
        for v, color in [(1, "#a798ff"), (2, "#55e3c2")]:
            yield f'<path fill="{color}" d="{"".join(paths(rows, v))}"/>'
        yield f'</g></svg><text x="{x + 180}" y="260">{rule}</text>'
    yield "</svg>"


if __name__ == "__main__":
    (ROOT / "assets" / "worlds.svg").write_text("\n".join(render()) + "\n", encoding="utf-8")
