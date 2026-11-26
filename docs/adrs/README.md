# Architecture Decision Records

One file per decision that shapes the system and is costly to reverse. To change an accepted decision, add a new ADR and mark the old one `Superseded by ADR-nnnn`.

Spec gaps and provisional choices go to [DECISIONS](../DECISIONS.md); when one of them settles an architectural question, write an ADR and link it from there.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-local-python-stack.md) | Local, CPU-only Python with open-source libraries | Accepted |
| [0002](0002-cascade-fidelity-levels.md) | Cascade evaluation with fidelity levels L0–L3 | Accepted |
| [0003](0003-stable-contract-immutable-designs.md) | Stable `evaluate` contract and immutable designs | Accepted |
| [0004](0004-aero-database-cheap-loop.md) | Aero database per geometry + cheap loop on array kernels | Accepted |
| [0005](0005-single-aero-solver.md) | One aerodynamic solver for all topologies | Accepted |
| [0006](0006-scoring-rulesets-as-code.md) | Scoring rulesets as versioned Python | Accepted |
| [0007](0007-in-loop-reduced-monte-carlo.md) | Reduced Monte Carlo with common samples inside the loop | Accepted |
| [0008](0008-nsga2-per-topology.md) | Direct NSGA-II per topology; surrogate optional | Accepted |
| [0009](0009-constraint-handling.md) | Normalized hard constraints with stage sentinels | Accepted |
| [0010](0010-two-level-cache.md) | Two-level content-hashed cache with a single writer | Accepted |

## Pending

| Question | Decide at |
|---|---|
| Objective mode A or B | end of M1, revisit at M5a (D007) |
| Population on L0 → L1 switch: re-evaluate or forbid | M5a |
| Propulsion selection: genome `Choice` or internal enumeration | M5a |
| Build the surrogate | M5a benchmark |
| JSBSim or own 6-DOF | start of M7 |
| UI toolkit: NiceGUI or PySide6 | M8 |

## Template

```markdown
# ADR-nnnn: Title

**Status:** Proposed | Accepted | Superseded by ADR-nnnn
**Date:** YYYY-MM-DD

## Context
## Decision
## Alternatives considered
## Consequences
```
