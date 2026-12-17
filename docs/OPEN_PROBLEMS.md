# Ten ways to contribute

[Contributing](../CONTRIBUTING.md) · [Research log (RU)](../ROADMAP.md) · [GitHub issues](https://github.com/skvipers/atomathic/issues)

Start with R594 for a small coding exercise. R449, R591, R594 and R595
invite independent checks. The others are open or partially answered.
Please search for the R number before starting a new issue.

For the tape experiments the [local rule](machines/CLEAN_MACHINE.md) is
`00 01 02 10 11 12 20 21 22 → 00 10 01 01 02 22 22 00 10`.
Update disjoint pairs, starting at even positions on the first half-step and
odd positions on the next. The tape is open and padded with zeros.

## R594 · Count the strings that disappear in two half-steps

Start with a binary word at x = 0 on the open tape, zeros outside. Count the words that leave the tape empty after exactly two pair updates, grouped by length and number of ones. Include the all-zero case separately. A brute-force table for small lengths with a test is a useful first contribution.

[Background (RU)](machines/ERASER.md) · [Derivation to check (RU)](machines/VANISHING.md#r594-два-полутакта) · good first issue · [Issue #1](https://github.com/skvipers/atomathic/issues/1)

## R449 · Reproduce the silent-chain counterexample

Implement the 53-bit example directly from the pair table, independently of the family solver. After 100 silent steps, check that the possible lengths up to 100 are exactly 2 and 25 through 100. Explain why a finite test alone cannot settle arbitrary lengths.

[Background (RU)](signals/READ_FAMILY.md) · verification · [Issue #2](https://github.com/skvipers/atomathic/issues/2)

## R607 · Compare the physical costs of two compilers

Compile the same small Boolean formula in two formats. Verify every input, then report reads, initial length, number of ones, final half-step and location of the answer. Preserve any trade-off between time and space.

[Background (RU)](machines/BOOLEAN_PROGRAM.md) · experiment · [Issue #3](https://github.com/skvipers/atomathic/issues/3)

## R430 · Find the first cheaper sampling deadline

Use the clean periodic receiver for lengths 1 through 5 with unknown start phase. Find the first deadline after step 102 that allows fewer than 63 samples. Supply the schedule and a lower bound for earlier deadlines.

[Background (RU)](signals/ADAPTIVE_SAMPLE.md) · experiment · [Issue #4](https://github.com/skvipers/atomathic/issues/4)

## R609 · Test active diagnosis in a simulated message queue

Simulate delayed processing and reordered delivery. Compare passive logs, fixed probes and adaptive probes at equal budgets. Include an unknown cause and allow abstention. Report confident errors, abstentions, latency and disruptions separately.

[Background (RU)](APPLICATIONS.md) · experiment · [Issue #5](https://github.com/skvipers/atomathic/issues/5)

## R595 · Follow erasure beyond two half-steps

Extend R594 to four and six half-steps. Distinguish the first empty frame from an empty frame after an earlier erasure. Look for a recurrence and test it on lengths excluded from fitting.

[Background (RU)](machines/ERASER.md) · [Derivation to check (RU)](machines/VANISHING.md#r595-сроки-от-трёх-до-шести) · experiment · [Issue #6](https://github.com/skvipers/atomathic/issues/6)

## R596 · Separate stored messages from transient ones

Construct a family whose messages stay distinguishable for arbitrary waiting times before an erasing signal. Specify who can see the data and what the erasure leaves on the output. Compare the number of bits stored per initial cell with R554.

[Background (RU)](machines/ERASER.md) · open problem · [Issue #7](https://github.com/skvipers/atomathic/issues/7)

## R380 · How much of a chain must a fixed query consume?

For a dense chain of m copies of 2121, fix one finite query whose output is not eventually constant in m. Prove that the surviving molecule count must be m/3 + O(1), or give a counterexample. Count isolated particles separately.

[Background (RU)](signals/READ_STRIP.md) · open problem · [Issue #8](https://github.com/skvipers/atomathic/issues/8)

## R601 · Do seven states and one reread suffice for six inputs?

For a Boolean function of six bits, choose a fixed sequence of at most seven reads, with transitions allowed to vary by step. Prove width seven always suffices or give a truth table and a certificate excluding every legal order. R605 is a necessary condition for one order type.

[Background (RU)](machines/SIX_BITS.md) · open problem · [Issue #9](https://github.com/skvipers/atomathic/issues/9)

## R591 · Audit the one-pass width bound independently

Check the reduction that rules out width 13 for six inputs. The existing programs share a reduction. A proof review, an independent implementation or a reproducible counterexample would each be useful. Separate the analytic argument from the finite search.

[Background (RU)](machines/SIX_BITS.md) · verification · [Issue #10](https://github.com/skvipers/atomathic/issues/10)
