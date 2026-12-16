# Related work and scope

[Home](../README.md) · [Open problems](OPEN_PROBLEMS.md)

This is a starting bibliography for checking the models and terminology.
It does not establish priority for any of the project's numerical bounds.

| Reading | Connection to Atomathic | What still needs comparison |
| --- | --- | --- |
| T. Toffoli and N. Margolus, [Cellular Automata Machines](https://people.csail.mit.edu/nhm/cam-book.pdf#page=127), 1987 | Partitioning cellular automata update disjoint blocks and change the partition. Our [atlas](models/ATLAS.md) alternates two pair partitions on a line. | Our enumeration fixes the empty pair and permits a different rule on each half-step. Compare only under matching conventions. |
| D. A. Barrington, [Bounded-Width Polynomial-Size Branching Programs Recognize Exactly Those Languages in NC¹](https://people.cs.umass.edu/~barring/publications/bwbp.pdf), 1989 | The [Boolean compiler](machines/BOOLEAN_PROGRAM.md) uses the known five-state permutation construction. | Check the implementation on the specific pair rule, including the encoding, final position and resource counts. |
| R. E. Bryant, [Graph-Based Algorithms for Boolean Function Manipulation](https://aima.eecs.berkeley.edu/~russell/classes/cs289/f04/readings/Bryant%3A1986.pdf), 1986 | Identifying equal residual functions is central to ordered decision diagrams and our [one-pass memory calculation](machines/SIX_BITS.md). | The maximum number of states between reads and the total size of a reduced diagram are different objectives. Specify whether levels can be skipped. |
| M. Sampath et al., [Failure Diagnosis Using Discrete-Event Models](https://teneketzis.engin.umich.edu/wp-content/uploads/sites/370/2018/01/DiagnosisUsingDES-1996.pdf), 1996 | [R449](signals/READ_FAMILY.md) concerns what a receiver can conclude from finite observations. R609 proposes an experiment on diagnosis. | A guarantee for each chain length can have unbounded delay across lengths. State the quantifiers before comparing it with bounded-delay diagnosis. |

If you recognize an earlier result, please include a theorem or page number,
the mapping of inputs and outputs, and any differences in time, memory or boundary conditions.
