# Architecture

English working version of [`PROJECT_SPECS.md`](../../PROJECT_SPECS.md) v2.5. The spec is authoritative; section numbers (§) below point to it.

| Document | Content | Spec § |
|---|---|---|
| [overview](overview.md) | Goals, design principles, stack, deliverables | 1–3, 14 |
| [structure](structure.md) | Directory layout and module map | 4.1 |
| [data-model](data-model.md) | Conventions, schemas, fidelity levels, `evaluate` | 4.2, 5 |
| [scoring](scoring.md) | Official score, objectives, in-loop robustness | 6 |
| [pipeline](pipeline.md) | Cascade stages and cuts | 7 |
| [geometry-mass-structures](geometry-mass-structures.md) | Geometry, mass, CG, gear, structures | 7, 15 |
| [aerodynamics](aerodynamics.md) | Neutral point, aero database, stability | 7 |
| [propulsion-performance](propulsion-performance.md) | Powertrain, take-off, trim, mission | 7 |
| [robustness](robustness.md) | Atmosphere, uncertainty, Monte Carlo, ballast | 9 |
| [optimization](optimization.md) | Sensitivity, problem setup, constraints, surrogate | 8.1–8.3 |
| [cache-parallelism](cache-parallelism.md) | Two-level cache, Windows parallelism | 8.4, 8.5 |
| [simulation-telemetry](simulation-telemetry.md) | JSBSim, Digital Twin, CFD stub | 10–12 |
| [validation](validation.md) | Acceptance tests per module | 13 |

Related: [phases](../phases/README.md) (spec §16), [ADRs](../adrs/README.md), [assumptions and open items](../ASSUMPTIONS.md), [decisions](../DECISIONS.md). The full risk register is in spec §17.
