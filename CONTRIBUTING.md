# Contributing to Atomathic

English and Russian are both welcome. You can start by checking a result,
finding a counterexample, translating an experiment, or improving the interface.
[Choose a question](docs/OPEN_PROBLEMS.md) and search [issues](https://github.com/skvipers/atomathic/issues)
by its R number. Mention the number in your pull request.

## A reproducible contribution

1. Describe the rule, seed, boundary conditions, clock, observer and stopping condition.
2. Include a small runnable example, the expected result and the result you obtained.
   For a search, specify the range, symmetry reductions, random seeds and tool versions.
3. Distinguish a sample, an exhaustive finite check and a proof for arbitrary inputs.
   State which assumptions could break the argument. A negative result is useful.
4. Include a regression test or independently checkable certificate. Cite prior work.
   If AI assisted the work, explain what it generated and what you checked independently.
5. Update [the log](ROADMAP.md) and [documentation index](docs/README.md) when applicable.
   Keep the R number stable. An incomplete question stays unchecked. For a new topic
   propose an unused number and check for collisions before merging.

## Development

From the repository root, run `python lab.py` or a module such as
`python -m experiments.models.worlds show 033-130 111 --ticks 4`.
[AGENTS.md](AGENTS.md) maps research topics to code and explains the time coordinates.

```sh
python -m unittest tests.test_layout tests.test_worlds
python -m unittest discover
```

Run focused tests while iterating. The full suite can take several minutes.
Some checks use Node.js and GCC/G++ with C++17. NumPy and SciPy are optional
for finding new certificates. Follow the relevant article to rerun expensive
searches. Keep reproducible evidence in `data/trials/` or `data/certificates/`.
Leave local saves in `.lab/` and temporary binaries in `build/`.

For navigation changes, run the browser test with a local server running.
It uses Playwright Core and a Chromium installation only for development.
The [workflow](.github/workflows/checks.yml) shows a clean setup.

```sh
node tests/menu.cjs
```

## Credit

Submit only materials you can share under the [project terms](NOTICE.md).
Identify any external components and licenses. Include a reference for an
existing result even if your implementation is independent.
