<img src="assets/icon.svg" width="56" alt="">

# Atomathic

**How little does it take to build mathematics?**

An open laboratory for experimental mathematics and emergent computation.
Change a rule for adjacent cells, run a simulation, and try to prove what you see.

[По-русски](README.ru.md) · [Open problems](docs/OPEN_PROBLEMS.md) · [Contribute](CONTRIBUTING.md) · [Research index (RU)](docs/README.md) · [Related work](docs/RELATED_WORK.md)

![Space-time diagrams of three pair rules producing two ridges and a tilted fractal](assets/worlds.svg)

Each row shows one more tick. The two colors mark occupied states. Left to right,
the seeds are `121`, `1` and `1`. [Regenerate the diagrams](experiments/models/gallery.py)
with `python -m experiments.models.gallery`.

## Run locally

Use Python 3.10 or newer. The lab runs on the standard library.
The interface and detailed research notes are currently in Russian.

```sh
git clone https://github.com/skvipers/atomathic.git
cd atomathic
python lab.py
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). On Windows you can also
double-click `Atomathic.cmd`. The links below open experiments on your local server.
In **Химия** (Chemistry) or **Геометрия** (Geometry), press `/` to search
both sections. Try `rings`, `silence` or `fibonacci`. Use ↑, ↓, Enter and Esc.

## Experiments to try

| Open in the lab | What to change | What to look for |
| --- | --- | --- |
| [Geometry](http://127.0.0.1:8765/#geometry/face) | Change the observation speed | A ridge in a space-time diagram can look three-dimensional. [Model](docs/models/GEOMETRY.md) |
| [Silence](http://127.0.0.1:8765/#chemistry/silence) | Compare a chain of length 2 with a long chain | Two complete records can differ even when no finite wait can certify one answer. [Proof](docs/signals/READ_FAMILY.md) |
| [Rings](http://127.0.0.1:8765/#chemistry/rings) | Change the answers for `001011` and its mirror | Measure the number of states needed to read the input once in the best fixed order. [Analysis](docs/machines/RINGS.md) |
| [Diagnosis](http://127.0.0.1:8765/#geometry/logic/tape/mean) | Choose a threshold uniformly or derive it from a random recording error | See how often expensive checks occur and how much work they take. [Proof](docs/logic/NESTED_MEAN.md) |
| [Workspace](http://127.0.0.1:8765/#workspace) | Change the cost of switching between drafting and reviewing | Find the smallest possible peak workload for a team of three. [Model](docs/workspace/README.md) |

## Start with one rule

Run `python atomathic.py`. Whenever a lowercase letter sits immediately to
the left of an uppercase one, swap them. All matching pairs move simultaneously.

```text
aaAAA  →  aAaAA  →  AaAaA  →  AAaAa  →  AAAaa
```

Each lowercase letter crosses each uppercase letter exactly once. Two groups
of sizes 2 and 3 produce six swaps in four parallel steps. What would it take
for one calculation to **feed the next one** without an external counter?

That question led to [an atlas of 4,096 binary rules](docs/models/ATLAS.md),
[local clocks on graphs](docs/observers/CLOCK.md) and a [compiler for Boolean
formulas](docs/machines/BOOLEAN_PROGRAM.md) in a three-state pair automaton.
These are different models. Each result depends on its rule, input encoding,
boundary conditions and observation protocol.

## Research preview · 0.1.0

The [research log](ROADMAP.md) assigns stable R numbers to questions. A checked
item records a completed investigation, including negative results. We welcome
independent verification, counterexamples and pointers to prior work. Results
are project findings, with no blanket claim of novelty or external peer review.
Development and exploration have used AI assistance.

- [Pick a question](docs/OPEN_PROBLEMS.md) or [discuss a result](https://github.com/skvipers/atomathic/issues).
- [Reproduction and contribution guide](CONTRIBUTING.md) · [Agent map (RU)](AGENTS.md)
- [Web guide (RU)](docs/GUIDE.md) · [Diagnosis and memory (RU)](docs/2026-12-17.md) · [Signals and programs (RU)](docs/2026-12-16.md) · [Applications under study (RU)](docs/APPLICATIONS.md)

```sh
python -m experiments.models.worlds show 033-130 111 --ticks 4
python -m unittest tests.test_layout tests.test_worlds
python -m unittest discover
```

## Credit and licensing

Created by [skvipers](https://github.com/skvipers). See [CITATION.cff](CITATION.cff).
Code and accompanying machine-readable experiment data are distributed under
[Apache-2.0](LICENSE). Original project texts and illustrations are licensed
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[Scope and attribution](NOTICE.md).
